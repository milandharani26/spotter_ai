# 06 — HTTP API

Base path `/api`. JSON in and out. Imperial units throughout. All times are ISO-8601 UTC (`…Z`).

## `POST /api/plan`

### Request

```json
{
  "origin": "Chicago, IL",
  "destination": "St. Louis, MO",
  "departure": "2026-12-23T16:00:00Z",
  "load_lb": 45000,
  "spacing_mi": 25
}
```

| Field | Rules |
|---|---|
| `origin`, `destination` | 1–200 chars; a city ("Chicago, IL") or "lat, lon"; must differ |
| `departure` | ISO-8601 with a timezone; ≥ now − 15 min; ≤ now + 13 days |
| `load_lb` | 0 – 100,000 |
| `spacing_mi` | 10, 25 or 50 (default 25) |

### Response `200`

```json
{
  "origin": {"name": "Chicago, Illinois, US", "lat": 41.85003, "lon": -87.65005},
  "destination": {"name": "St Louis, Missouri, US", "lat": 38.62727, "lon": -90.19789},
  "departure": "2026-12-23T16:00:00Z",
  "load_lb": 45000.0,
  "spacing_mi": 25.0,
  "routes": [{
    "id": 0,
    "label": "Fastest",
    "distance_mi": 294.6,
    "duration_min": 333,
    "geometry": [[41.85003, -87.65005], "…"],
    "checkpoints": [{
      "lat": 41.62, "lon": -87.95, "mile": 25.0, "eta": "2026-12-23T16:31:12Z",
      "wind_mph": 31.0, "rain_in_hr": 0.12, "snow_in_hr": 0.0,
      "risk": "Moderate", "score": 2, "reason": "Wind 31 mph + Rain 0.12 in/hr (Moderate)"
    }],
    "summary": {"severe_mi": 0, "high_mi": 50, "no_travel_mi": 0, "avg_risk": 1.4, "worst": "High"}
  }],
  "recommended_route_id": 1,
  "recommendation_reason": "Fewest severe miles (0), then fewest high miles (50 vs 75/100)",
  "all_routes_unsafe": false,
  "notices": ["Only 2 distinct routes found for this trip."],
  "corridor": {"south": 38.12, "west": -90.70, "north": 42.35, "east": -87.15}
}
```

This is a superset of the spec's shape. The additions are `label`, `score`, `no_travel_mi`, the resolved places, `all_routes_unsafe`, `notices` and `corridor`. The frontend passes `corridor` straight to the heatmap endpoint.

## `GET /api/heatmap`

`?south=&west=&north=&east=&departure=&load_lb=`

```json
{
  "hours": ["2026-12-23T16:00:00Z", "… 49 entries (0–48 h)"],
  "points": [{"lat": 38.39, "lon": -90.55, "scores": [1, 1, 2, "… 49 risk scores"]}]
}
```

- The grid has at most 96 points (12 × 8, with the long side along the corridor's longer ground dimension) and is fetched with **one** weather call.
- Scores apply the same risk engine and load rules as the checkpoints.
- The client fetches this once per plan and indexes `scores[hour]` locally while the slider moves, so dragging makes **no network calls**.

## `GET /api/health`

`{"status": "ok"}`. This is the liveness probe, and the frontend pings it on load to wake a sleeping free-tier backend.

## Errors

Every error uses one envelope:

```json
{"error": {"code": "invalid_trip", "message": "Departure time is in the past.", "field": "departure"}}
```

| HTTP | `code` | When |
|---|---|---|
| 400 | `validation_error` | Schema or type problems. `fields` maps each field to its messages |
| 400 | `invalid_trip` | Business rule (past or far-future departure, same place, arrival beyond the forecast, bad corridor). `field` names the input |
| 422 | `location_not_found` | Geocoder found no match |
| 422 | `route_not_found` | OSRM `NoRoute` / `NoSegment` |
| 502 | `upstream_unavailable` / `upstream_bad_response` | An external API failed or returned something unexpected |
| 503 | `upstream_rate_limited` | An external API returned 429. Includes `retry_after_s` and a `Retry-After` header |
| 405 | `method_not_allowed` | Wrong HTTP verb |
| 500 | `internal_error` | Unexpected. Details are logged, never returned |
