# 04 — External providers

All three APIs are free and keyless. Every call goes through `JsonHttpClient` (`infrastructure/http.py`):

- 20 s timeout and a generic `User-Agent` (no personal data)
- 2 retries with backoff on 502/503/504 and connection errors
- **429 never retries.** It becomes `UpstreamRateLimitedError` → HTTP 503 with `Retry-After`, and the UI shows "rate-limiting … retry in about N s".
- Responses that aren't JSON, or have an unexpected shape, become `UpstreamBadResponseError` → HTTP 502.

## Geocoding — Open-Meteo (`infrastructure/geocoding.py`)

`GET https://geocoding-api.open-meteo.com/v1/search?name=…&count=10`

- **Coordinates** ("41.85, -87.65") skip the network entirely.
- **"City, Qualifier"**: Open-Meteo matches only the name, so the qualifier is matched on our side against `admin1` (state), a US postal abbreviation (IL → Illinois), `country` or `country_code` (D15).
- If there's no qualifier, the most populous result wins. That makes "Springfield" resolve to Springfield, MO (pop. 169 k) rather than Springfield, IL (pop. 116 k).
- Results are cached per normalised query.

## Routing — OSRM public server (`infrastructure/routing.py`, `application/route_finder.py`)

`GET https://router.project-osrm.org/route/v1/driving/{lon,lat;…}?alternatives=3&overview=full&geometries=geojson&annotations=duration,distance`

- GeoJSON is `[lon, lat]`. The adapter converts it to `LatLon(lat, lon)` once, at the boundary.
- `legs[].annotation.duration` arrays are concatenated. Verified: for a 2-leg via route the total is `len(coordinates) - 1` (1845 + 2604 = 4449 for 4450 vertices), so via routes get exact ETAs too.
- `NoRoute` and `NoSegment` → `RouteNotFoundError` → HTTP 422.

### Alternatives fallback

`alternatives=3` returned **2** routes for Chicago → St. Louis on 2026-12-23. When OSRM returns fewer than 3:

1. Midpoint of the fastest route (by distance).
2. Four via-points, offset perpendicular to the origin→destination line by +0.6°, −0.6°, +1.2° and −1.2°.
3. Each via point is routed separately (`origin;via;destination`). These calls are **sequential** to respect the public server's ~1 req/s policy, and the results are cached.
4. Candidates are dropped if they are more than 50 % longer than the fastest route, or duplicate a kept route (distance within 2 % **and** at least 80 % path overlap).
5. The remaining slots are filled with the **shortest candidate that is meaningfully distinct** (D12).

**Overlap** is measured on a 0.02° grid (~1.4 mi). The reference polyline is rasterised with densified segments, because straight interstate segments can be miles long, and then the share of the candidate's 200 sample points that fall in or next to an occupied cell is counted. This is O(n) and needs no geometry library.

Live result (Chicago → St. Louis):

| Route | Distance | Source |
|---|---|---|
| Fastest | 294.6 mi | OSRM |
| Alternative | 309.2 mi | OSRM |
| Corridor to the southeast | 318.6 mi | via (40.02, −88.48), the Champaign area |

The other candidates (357.7, 366.5 and 398.6 mi) passed the distinctness gate but were longer.

Failure handling: a via point that can't be routed is skipped, a rate-limit stops generating further alternatives, and the plan always continues with the routes it already has. When fewer than 3 remain, the UI shows "Only N distinct routes found".

## Weather — Open-Meteo forecast (`infrastructure/weather.py`)

`POST https://api.open-meteo.com/v1/forecast` (form body)

```
latitude=…,…  longitude=…,…  hourly=wind_speed_10m,rain,snowfall
wind_speed_unit=mph  precipitation_unit=inch  timezone=GMT
start_hour=YYYY-MM-DDTHH:00  end_hour=…
```

- **One call per plan** covers every checkpoint of every route. POST was chosen over GET because a URL with up to 360 coordinates is risky; a POST with 400 locations was verified to work.
- The response is a list in input order, or a bare object for a single location. Both are handled.
- `rain` and `snowfall` are totals for the preceding hour, so the value **is** in/hr. `snowfall` is snow depth in inches, not water equivalent.
- `null` values are treated as 0 and logged (D10).

### Caching (`infrastructure/caching.py`)

`CachedWeatherProvider` rounds each point to 2 decimals (~0.7 mi, finer than the model grid), de-duplicates, looks every key up in one `get_many`, and fetches **only the misses**, still in a single upstream call. The key is `(lat, lon, window start hour, window end hour)` with a 1 h TTL. Re-planning the same trip with a different load costs zero upstream calls.
