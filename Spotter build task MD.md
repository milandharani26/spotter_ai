# Spotter.Ai Assessment — Build Task (give this whole file to Claude/Cursor)

Build a complete, working weather-aware truck routing web app: **React (Vite + TypeScript) frontend + Django + DRF backend**. One screen, done well. Prioritize correctness and clarity over extra features.

## What the app does
Inputs: origin, destination, departure date/time, load weight (lb), checkpoint spacing (10/25/50 miles, default 25).
Outputs:
1. **3 route options**
2. Weather sampled at checkpoints along each route, using the truck's **ETA at each checkpoint** (forecast hour = departure + travel time to that point, not weather now)
3. Risk per checkpoint from the rules below
4. **Recommended route** with a human-readable reason
5. Map with all routes, risk-coloured checkpoints, ETAs, route summaries
6. **Weather heatmap** along the corridor with a **0–48 hour forecast slider**

Out of scope: auth, saved trips, traffic, turn-by-turn, truck road restrictions, extra pages.

## Architecture
- Backend owns ALL logic (geocode, routing, sampling, ETA, weather, risk, recommendation) — testable pure functions.
- Frontend is presentation + interaction (Leaflet map, form, route cards, heatmap, slider).
- `POST /api/plan` body: `{origin, destination, departure, load_lb, spacing_mi}`
- `GET /api/heatmap` for corridor grid weather.
- Cache geocode + weather (SQLite/Django cache, TTL ~1h). Imperial units end-to-end (mph, in/hr, lb, miles).

## Free APIs (no keys)
- **Geocoding:** Open-Meteo Geocoding API (verified: Chicago 41.85003,-87.65005 America/Chicago).
- **Routing:** OSRM public server `router.project-osrm.org/route/v1/driving/{coords}?alternatives=3&overview=full&geometries=geojson&annotations=duration,distance`
  - IMPORTANT verified catch: `alternatives=3` usually returns only 1–2 routes. Fix: if <3, generate corridor alternatives via offset via-waypoints from route midpoint (perpendicular offsets ±0.6°/±1.2°), request each as normal route, dedupe (drop if distance within ~2% AND geometry overlaps), keep 3 most distinct. Verified Chicago→St. Louis: direct 296.6mi, via Springfield 298.1, via Champaign 313.5, via Peoria 334.2.
- **Weather:** Open-Meteo `api.open-meteo.com/v1/forecast`, hourly wind_speed_10m, rain, snowfall with `wind_speed_unit=mph&precipitation_unit=inch`. Batch ALL checkpoints of all routes into ONE multi-coordinate call. Cache aggressively; handle 429 with clear retry message.
- **Map:** Leaflet + OpenStreetMap tiles; heatmap via `leaflet.heat`.

## Checkpoint sampling + ETA
1. Cumulative distance along route polyline (haversine).
2. Checkpoints at 0, spacing, 2×spacing, …, destination. Cap ~120/route (auto-raise spacing with UI note on very long trips).
3. ETA via OSRM per-segment duration annotations; fallback constant avg speed. Document fallback.
4. Weather = Open-Meteo hourly entry nearest ETA hour.
5. Validate departure not in past / within forecast horizon, clear error messages.

## Risk rules (implement EXACTLY, unit-test every boundary)
Per checkpoint classify each condition, take worst, then load rules:

| Condition | Low | Moderate | High | Severe | No Travel |
|---|---|---|---|---|---|
| Wind | <25 mph | 25–34 | 35–44 | 45–54 | ≥55 |
| Rain | <0.10 in/hr | 0.10–0.25 | 0.25–0.50 | 0.50–1.00 | >1.00 |
| Snow | <0.5 in/hr | 0.5–1.0 | 1.0–2.0 | 2.0–3.0 | >3.0 |

Load rules:
- Wind ≥55 → No Travel (any load)
- Wind 45–54 AND load >30,000 lb → No Travel
- Wind 35–44 AND load >40,000 lb → Severe
- Boundaries: rain exactly 0.10 = Moderate; load exactly 30,000 is NOT >30,000.
- Scores: Low=1 Moderate=2 High=3 Severe=4 No Travel=5.
- Severe/High miles: each checkpoint represents spacing_mi miles (last pro-rated).
- If all routes have No Travel: recommend least-bad + banner "No fully safe route — consider delaying departure."

## Recommendation
Sort ascending by `(severe_mi, high_mi, avg_risk, duration_min)`. Generate reason from first differing criterion, e.g. "Fewest severe miles (0), then fewest high miles (50 vs 75/100)". Every checkpoint also gets a `reason` string like "Wind 31 mph (Moderate)".

## API response shape
```json
{"routes":[{"id":0,"distance_mi":412.5,"duration_min":398,"geometry":[[lat,lon]],
"checkpoints":[{"lat":0,"lon":0,"mile":25.0,"eta":"2026-12-23T14:20:00Z","wind_mph":31,"rain_in_hr":0.12,"snow_in_hr":0.0,"risk":"Moderate","reason":"Wind 31 mph (Moderate)"}],
"summary":{"severe_mi":0,"high_mi":50,"avg_risk":1.4,"worst":"High"}}],
"recommended_route_id":1,"recommendation_reason":"..."}
```

## Heatmap + slider
- Corridor bbox of all routes padded ~0.5°, grid max ~12×8=96 points, ONE batched Open-Meteo call for 48h hourly.
- Fetch once; slider (0–48h from departure) re-indexes locally, zero network on drag.
- Intensity = risk score 1–5 → 0.2–1.0; gradient green→yellow→orange→red→dark red + legend; heatmap toggle; slider label as absolute date/time.

## UI (one screen)
- Left: form (origin, destination, departure, load, spacing segmented control), Plan button, route cards (distance, duration, severe/high miles, avg risk, worst, Recommended badge + reason), legend.
- Right: Leaflet map, recommended route thick/solid, others muted, checkpoint markers coloured by risk with popup (mile, ETA, wind/rain/snow, risk+reason), heatmap under routes, slider overlaid bottom.
- States: loading, API error + retry, "only N routes found", all-unsafe banner, empty state prefilled Chicago → St. Louis heavy load example.
- Consistent risk colours everywhere.

## Deliverables in repo
- `backend/` + `frontend/`, README: setup (one-command local run), architecture, API choices, assumptions (checkpoint-miles, nearest-hour weather, ETA fallback, via-waypoint alternatives design decision), risk table, screenshots.
- Unit tests for risk engine covering every threshold boundary + load rule.
- No secrets needed (keyless APIs) — state in README.
- Honest AI-use note in README: "Built by Milan Dharani. I used AI coding assistants (Cursor/Claude) for scaffolding, boilerplate and debugging, as in my day-to-day work; architecture, risk/recommendation logic, API choices and final review/testing are mine."
- Deploy-ready: frontend static (Vercel/Netlify), Django Render/Railway free tier, CORS + env API URL, cold-start note.

## Acceptance check
Same trip Chicago→St. Louis at 20,000 lb vs 45,000 lb should be able to change the recommendation via load rules. Slider drags smoothly with no network calls. Risk tests pass.
