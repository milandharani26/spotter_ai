# 00 — Delivery plan

Source of truth: [`Spotter build task MD.md`](../Spotter%20build%20task%20MD.md).

The work is split into phases. Each phase ends with passing tests and its own doc in this folder.

| # | Phase | Output | Doc | Status |
|---|-------|--------|-----|--------|
| 0 | Discovery and plan | API probes, this plan | `00-plan.md` | ✅ |
| 1 | Backend scaffold | Django + DRF project, settings, cache, tooling | [`01-architecture.md`](01-architecture.md) | ✅ |
| 2 | Risk engine | Pure risk classifier, 61 boundary tests | [`02-risk-engine.md`](02-risk-engine.md) | ✅ |
| 3 | Geometry, sampling and ETA | Haversine, cumulative distance, checkpoints, ETA interpolation | [`03-sampling-and-eta.md`](03-sampling-and-eta.md) | ✅ |
| 4 | External providers | Geocoding, OSRM routing and alternatives, Open-Meteo weather, caching | [`04-external-providers.md`](04-external-providers.md) | ✅ |
| 5 | Recommendation and use cases | Route scoring and ranking, reason text, plan and heatmap services | [`05-recommendation.md`](05-recommendation.md) | ✅ |
| 6 | HTTP API | `POST /api/plan`, `GET /api/heatmap`, validation, error contract | [`06-api.md`](06-api.md) | ✅ |
| 7 | Frontend | Vite + React + TS: form, route cards, Leaflet map, heatmap, slider, states | [`07-frontend.md`](07-frontend.md) | ✅ |
| 8 | Delivery | README, one-command run, deploy config, CI, screenshots, e2e | [`08-deployment.md`](08-deployment.md) | ✅ |

## Final verification (2026-12-23)

| Check | Result |
|---|---|
| Backend unit and integration tests | 269 passed, 99 % coverage |
| Backend live smoke test (real APIs) | passed |
| Frontend unit, component and integration tests | 69 passed, 97 % statement coverage |
| Playwright e2e (real stack) | 3 passed, including a slider drag with 0 `/api/` requests |
| Lint and types | ruff, oxlint, `tsc -b` (strict) and prettier all clean |
| `manage.py check --deploy` | no issues (3 silenced with documented reasons) |
| Acceptance check: load flips the recommendation | `TestAcceptanceLoadChangesRecommendation` (20,000 lb → fastest; 45,000 lb → northern) |

Decisions and assumptions that aren't in the spec are recorded in [`decisions.md`](decisions.md).

## Verified facts from discovery (2026-12-23)

- **Open-Meteo geocoding:** "Chicago" resolves to 41.85003, -87.65005, `America/Chicago`. A query like "Chicago, IL" needs the qualifier handled on our side.
- **OSRM:** Chicago → St. Louis with `alternatives=3` returned only **2** routes (294.6 mi and 309.2 mi). The via-waypoint fallback is required.
- **OSRM annotations:** `legs[].annotation.duration` has `len(coordinates) - 1` entries. This was verified for multi-leg (via) routes too: 1845 + 2604 = 4449 segments for 4450 vertices, so concatenated annotations line up with the `overview=full` geometry.
- **Open-Meteo forecast:** multi-location requests return a JSON array in input order. `start_hour` and `end_hour` (GMT) limit the window. A **POST** with 400 locations succeeds, so one batched call is feasible with no URL-length risk.

## Engineering principles applied

- **Domain logic is pure and framework-free** (`planner/domain`), so it can be unit-tested without Django or the network.
- **Ports and adapters:** the use cases depend on `Protocol` interfaces (geocoder, router, weather provider). HTTP clients implement them, and tests inject fakes. This follows dependency inversion.
- **Single responsibility per module:** risk, sampling, alternatives, recommendation and heatmap grid each live in their own module.
- **Decorator for caching:** `CachedWeatherProvider` and `CachedGeocoder` wrap the real clients (open/closed: caching is added without touching the clients).
- **A single composition root** (`planner/application/container.py`) wires the concrete implementations.
- **One explicit error contract** in which domain exceptions map to HTTP status codes and stable `code` strings.
