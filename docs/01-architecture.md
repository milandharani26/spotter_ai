# 01 — Architecture

## System overview

```
┌──────────────────────── Browser ────────────────────────┐
│ React (Vite + TS)                                        │
│  form · route cards · Leaflet map · heatmap · slider     │
│  presentation and interaction only                        │
└───────────────┬──────────────────────────┬──────────────┘
                │ POST /api/plan           │ GET /api/heatmap (once per plan)
┌───────────────▼──────────────────────────▼──────────────┐
│ Django + DRF                                              │
│  api/          validate → call use case → present JSON   │
│  application/  PlanTripService · HeatmapService · RouteFinder
│  domain/       pure logic: risk, sampling, ETA, alternatives,
│                recommendation, heatmap grid               │
│  infrastructure/  HTTP adapters + caching decorators      │
└───────┬───────────────────┬────────────────────┬─────────┘
        │                   │                    │
  Open-Meteo Geocoding   OSRM public       Open-Meteo Forecast
  (cached 1 h)           (cached 1 h)      (per-point cache 1 h)
```

## Backend layers (`backend/planner/`)

| Layer | Depends on | Contents |
|---|---|---|
| `domain/` | nothing (stdlib only) | Value objects (`models.py`), `risk`, `geo`, `sampling`, `forecast`, `alternatives`, `recommendation`, `heatmap` |
| `application/` | domain, `ports` (Protocols) | Use cases `PlanTripService` and `HeatmapService`, `RouteFinder`, departure validation, the composition root `container.py` |
| `infrastructure/` | domain, ports | `JsonHttpClient`, `OpenMeteoGeocoder`, `OsrmRouter`, `OpenMeteoWeather`, `Cached*` decorators, `SystemClock` |
| `api/` | application | Serializers (input), presenters (output), views, the error handler |
| `exceptions.py` | nothing | Typed errors with stable `code` strings |

Dependencies point inward. The domain never imports Django or `requests`, and the use cases see only the `Geocoder`, `Router`, `WeatherProvider` and `Clock` protocols.

## How SOLID shows up here

- **S — single responsibility:** each domain module answers one question. For example, `risk.py` answers "how risky is this hour of weather for this load?", and `sampling.py` answers "where is the truck and when?".
- **O — open/closed:** caching is added by wrapping (`CachedWeatherProvider(OpenMeteoWeather(...))`), not by editing the adapters. Risk thresholds are data tables, so the classifier needs no edits when they change.
- **L — Liskov substitution:** every fake in `tests/fakes.py` satisfies the same Protocol as the production adapter, and the use cases can't tell them apart.
- **I — interface segregation:** each port is a single small method.
- **D — dependency inversion:** the use cases depend on Protocols, and `container.py` is the only module that names concrete classes. Views take a `service_factory` attribute that tests override.

## Request flow for `POST /api/plan`

1. `PlanRequestSerializer` checks shape, types, ranges and `spacing_mi ∈ {10, 25, 50}`.
2. `PlanTripService.plan`:
   1. validate the departure window (D11)
   2. geocode origin and destination (cached)
   3. `RouteFinder.find`: OSRM `alternatives=3`, plus the via-waypoint fallback when fewer than 3 routes come back (cached)
   4. choose spacing (auto-raised if any route would need more than 120 checkpoints)
   5. sample checkpoints with ETAs per route
   6. make **one** batched weather call for every checkpoint of every route (per-point cache)
   7. nearest-hour weather → `assess()` → per-route `summarize()` → `recommend()`
   8. corridor bbox padded by 0.5°, plus notices
3. `present_plan` produces the JSON contract (see [06-api.md](06-api.md)).

## Caching

Django's `DatabaseCache` lives in the same SQLite file. It survives restarts, is shared by gunicorn workers and needs no extra service. Weather is cached **per rounded location and hour window**, so a second plan along an overlapping corridor fetches only the new points. Tests use an in-memory `DictCache`.

## Error contract

Every non-2xx response has the same shape: `{"error": {"code", "message", "field"?, "fields"?, "retry_after_s"?}}`. The mapping from error class to status code lives in one table in `api/exceptions.py`. See [06-api.md](06-api.md).
