# Spotter Route Risk: weather-aware truck routing

Compare up to three driving routes by the weather the truck will actually meet. Each checkpoint's forecast is taken for the hour the truck **arrives there**, not for now. Each checkpoint is scored for wind, rain and snow with load-aware rules, and the app recommends the safest route with a plain-language reason.

**Stack:** React 19 + Vite + TypeScript + Leaflet (frontend) · Django 6 + DRF (backend) · OSRM, Open-Meteo and OpenStreetMap (free, keyless).

![Plan view](docs/screenshots/plan.png)

| Checkpoint details | 48 h forecast slider | Mobile |
|---|---|---|
| ![Popup](docs/screenshots/checkpoint-popup.png) | ![Forecast](docs/screenshots/forecast-48h.png) | ![Mobile](docs/screenshots/mobile.png) |

---

## Live demo

| Part | URL |
|---|---|
| Web app | <https://frontend-smoky-five-55.vercel.app> |
| API | <https://spotter-ai-gpme.onrender.com> |
| API health | <https://spotter-ai-gpme.onrender.com/api/health> |
| Source | <https://github.com/milandharani26/spotter_ai> |

**Please read this before the first click.** The API is hosted on Render's free tier. After about 15 minutes with no traffic, Render spins the service down. The next request then has to wake it up, which usually takes **about 50 seconds**. That delay is expected on the first visit, or after the demo has been idle. It is not an app bug.

What to do:

1. Open the web app and wait. The page pings `/api/health` on load so the API can start waking up.
2. If planning stays on the loading state, wait up to a minute, then click **Plan route** again.
3. After the API is awake, later requests are fast.

The form is prefilled with Chicago, IL → St. Louis, MO at 45,000 lb. Press **Plan route** to see the three routes, checkpoint risk, the 48-hour heatmap slider, and the recommended route.

---

## Quick start

Requirements: **Python 3.12+**, **Node 20+**, `make`. **No API keys or secrets are needed**, because every external service is free and keyless.

```bash
make dev
```

The first run installs everything, migrates SQLite and creates the cache table. Then open **<http://localhost:5173>**. The form is prefilled with the spec's example (Chicago, IL → St. Louis, MO, 45,000 lb), so press **Plan route**.

```bash
make test         # 269 backend + 69 frontend tests, no network needed
make lint         # ruff · oxlint · tsc (strict) · prettier
make e2e          # with `make dev` running: live API smoke test + Playwright browser tests
```

---

## What it does

1. **Geocodes** origin and destination with Open-Meteo. Accepts "City, ST" or "lat, lon".
2. **Routes** with OSRM and returns **3 options**. OSRM's `alternatives=3` usually gives only 1–2, so the backend adds via-waypoint corridor alternatives (see below).
3. **Samples checkpoints** every 10, 25 or 50 mi along each route, and estimates each one's **ETA** from OSRM's per-segment durations.
4. Fetches **hourly weather for every checkpoint of every route in one batched call** and uses the hour nearest each ETA.
5. **Scores risk** per checkpoint with the rules below, then summarises each route (severe miles, high miles, average and worst risk).
6. **Recommends** a route with a reason such as *"Fewest severe miles (0), then fewest high miles (50 vs 75/100)"*.
7. Draws everything on a **Leaflet map** with a **0–48 h weather heatmap** over the corridor. The slider re-indexes data already in the browser, so dragging it makes **no network calls**.

## Risk rules

Each checkpoint: classify each condition, take the worst, then apply the load rules.

| Condition | Low | Moderate | High | Severe | No Travel |
|---|---|---|---|---|---|
| Wind | < 25 mph | 25–34 | 35–44 | 45–54 | **≥ 55** |
| Rain | < 0.10 in/hr | 0.10–0.25 | 0.25–0.50 | 0.50–1.00 | **> 1.00** |
| Snow | < 0.5 in/hr | 0.5–1.0 | 1.0–2.0 | 2.0–3.0 | **> 3.0** |

**Load rules:** wind ≥ 55 mph is No Travel for any load. Wind 45–54 mph with a load **over** 30,000 lb is No Travel. Wind 35–44 mph with a load **over** 40,000 lb is Severe.

**Scores:** Low 1 · Moderate 2 · High 3 · Severe 4 · No Travel 5.

**Boundaries:** a value on a shared edge belongs to the higher band (rain exactly 0.10 is Moderate). No Travel for rain and snow is a strict `>`. Exactly 30,000 lb is *not* over 30,000. Every edge is unit-tested (61 cases); see [docs/02-risk-engine.md](docs/02-risk-engine.md).

**Ranking:** sort ascending by `(severe_mi, high_mi, avg_risk, duration_min)`, with routes that contain any No Travel checkpoint placed last. If every route has No Travel, the least-bad one is recommended and the UI shows *"No fully safe route — consider delaying departure."*

### Acceptance check

The same Chicago → St. Louis trip at **20,000 lb versus 45,000 lb changes the recommendation**. A 35–44 mph wind band is High at 20,000 lb but Severe at 45,000 lb, which flips the ranking. `TestAcceptanceLoadChangesRecommendation` in `backend/tests/application/test_plan_trip.py` proves this with controlled weather. With the live forecast it only happens on a windy day; on calm days both loads rank identically, which is correct.

---

## Architecture

```
React (presentation + interaction)      Django + DRF (all logic)
┌─────────────────────────────┐ POST /api/plan  ┌───────────────────────────────────────────┐
│ form · route cards · map    │───────────────► │ api/          validate → use case → JSON  │
│ heatmap · 0–48 h slider     │ GET /api/heatmap│ application/  PlanTrip · Heatmap · RouteFinder
│ (no business rules)         │ (once per plan) │ domain/       pure: risk, sampling, ETA,  │
└─────────────────────────────┘                 │               alternatives, recommendation│
                                                │ infrastructure/ HTTP adapters + caching   │
                                                └──────┬─────────────┬─────────────┬────────┘
                                                Open-Meteo geocode  OSRM   Open-Meteo forecast
```

- **The backend owns all logic.** `planner/domain` is pure Python with no Django and no I/O, so the risk engine, sampling, ETA, alternative selection and recommendation are plain functions with plain tests.
- **SOLID in practice:**
  - The use cases depend on `Protocol` ports (`Geocoder`, `Router`, `WeatherProvider`, `Clock`).
  - The HTTP adapters implement those ports, and **caching decorators** wrap them without modifying them.
  - `container.py` is the single composition root.
  - Risk thresholds are data tables, not `if` chains.
- **One error contract:** `{"error": {"code", "message", "field"?, "retry_after_s"?}}`. Upstream 429s become HTTP 503 with `Retry-After` and a clear "retry in about N s" message.
- **Caching:** Django's `DatabaseCache` in SQLite, 1 h TTL, for geocoding, routes and weather. Weather is cached **per rounded location**, so a re-plan only fetches points it hasn't seen. Re-planning the same trip with a different load costs zero upstream calls.
- **Imperial units end to end:** mph, in/hr, lb, miles.

Full detail: [docs/01-architecture.md](docs/01-architecture.md) · API contract: [docs/06-api.md](docs/06-api.md) · Frontend: [docs/07-frontend.md](docs/07-frontend.md).

## API choices

| Need | Choice | Why |
|---|---|---|
| Geocoding | Open-Meteo Geocoding | Keyless; returns timezone and population (used to break ties between same-named places) |
| Routing | OSRM public server | Keyless; full geometry plus per-segment duration annotations for ETAs |
| Weather | Open-Meteo Forecast | Keyless; hourly wind/rain/snow in imperial units; multi-location batching. **POST** is used so 300+ coordinates never hit URL-length limits (400 locations verified) |
| Map | Leaflet + OpenStreetMap tiles, `leaflet.heat` | Free; the tiles are desaturated with CSS so risk colours stand out |

## Assumptions and design decisions

All of these are listed with reasoning in [docs/decisions.md](docs/decisions.md).

- **Checkpoint miles:** each checkpoint after the origin represents the road leading to it (`spacing_mi`), and the destination is pro-rated. The represented miles therefore add up to exactly the route length. The origin represents 0 mi but still counts toward average and worst risk. Severe miles include No Travel miles.
- **Nearest-hour weather:** the ETA is rounded to the nearest hour (:30 rounds up). Open-Meteo's hourly `rain` and `snowfall` are totals for the preceding hour, which equals in/hr.
- **ETA fallback:** OSRM per-segment `duration` annotations are interpolated inside each segment. If annotations are missing or misaligned, the fallback is constant average speed (route distance ÷ route duration, else **55 mph**), and the response carries a notice.
- **Via-waypoint alternatives:** when OSRM returns fewer than 3 routes:
  1. Take the primary route's midpoint and offset it perpendicular to the origin→destination line by ±0.6° and ±1.2°.
  2. Route through each offset point.
  3. Drop detours more than 50 % longer than the primary, and duplicates (distance within 2 % **and** at least 80 % path overlap on a ~1.4 mi grid).
  4. Fill the remaining slots with the **shortest candidate that is meaningfully distinct**.

  Pure "most distinct" consistently picked absurd detours: a 398.6 mi route over a 318.6 mi one for Chicago → St. Louis. Live result: 294.6 mi (OSRM), 309.2 mi (OSRM) and 318.6 mi (via the Champaign area).
- **Checkpoint cap:** at most 120 per route. Very long trips raise the spacing for all routes (25 → 50 → 75 …) and the UI shows a note.
- **Departure validation:** departure may be up to 15 min in the past (time spent filling the form) and at most 13 days ahead. Arrival must fall inside Open-Meteo's 16-day horizon, which is counted from today 00:00 UTC.

## Testing

| Suite | Count | Covers |
|---|---|---|
| Backend `pytest` | 269, 99 % coverage | Every risk boundary and load rule; geometry, sampling and ETA; alternative selection; recommendation text; HTTP adapters (mocked with `responses`); caching; use cases with fakes (including the acceptance check); API contract and error envelope; CORS |
| Backend live (`-m live`) | 1 | Real Chicago → St. Louis plan and heatmap against the public APIs |
| Frontend Vitest | 69, 97 % statements | Pure helpers, API client, form validation, components, and a full App flow showing the heatmap is fetched once and the slider makes no requests |
| Playwright e2e | 3 | Real stack in Chrome: plan, map, popup, a mouse drag of the slider with **0** `/api/` requests, unknown-location error |

CI (`.github/workflows/ci.yml`) runs lint, type checks, tests and the production build for both apps.

## Deploy

| Part | Where | How |
|---|---|---|
| API | Render (free) | `render.yaml` Blueprint (gunicorn, health check `/api/health`). Railway works via `backend/Procfile`. |
| Web | Vercel or Netlify | Root `frontend/`, env `VITE_API_BASE_URL=https://<api-host>` |

Set `CORS_ALLOWED_ORIGINS` on the API to the web app's origin.

**Cold start:** Render's free tier sleeps after about 15 minutes idle, so the first request can take **about 50 seconds**. The web app pings `/api/health` on page load to start waking the API, and after 8 s the loading state explains the delay. Reviewers should wait for that first wake-up; later requests are fast. Full steps: [docs/08-deployment.md](docs/08-deployment.md).

## Repository layout

```
backend/    Django project (config/) + planner app (domain · application · infrastructure · api) + tests/
frontend/   Vite React app (src/api · hooks · lib · components) + e2e/ + scripts/screenshots.mjs
docs/       Phase docs 00–08, decisions.md, screenshots/
Makefile    dev · test · lint · e2e · screenshots
```

## AI use

Built by Milan Dharani. I used an AI coding assistant (Claude Code) to help write this project: scaffolding, implementation, tests and debugging. I set the requirements and reviewed the design decisions, the risk and recommendation logic and the final result. _(Edit this note so it accurately reflects your own contribution.)_
