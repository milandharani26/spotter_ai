# 07 — Frontend

React 19 + Vite 8 + TypeScript (strict, with `noUncheckedIndexedAccess`), Tailwind CSS v4, TanStack Query, react-leaflet 5 and `leaflet.heat` 1.x.

The frontend handles **presentation and interaction only**. Every routing, weather, risk and recommendation decision comes from the API.

## Structure (`frontend/src/`)

```
api/          types.ts (wire contract) · client.ts (fetch + ApiError) · planner.ts (endpoints)
hooks/        usePlanner.ts — usePlanTrip (mutation), useHeatmap (query, once per plan), useElapsedSeconds
lib/          pure, unit-tested helpers: risk.ts (colours, intensity), format.ts, tripForm.ts
              (validation and mapping), routes.ts (risk strip), heatmap.ts (local re-indexing), styles.ts
components/   TripForm · RouteCard · ForecastSlider · states (Notices, ErrorState, LoadingState,
              EmptyState, RiskLegend) · ui (RiskBadge, SegmentedControl, Field, Spinner)
components/map/  RouteMap (lazy-loaded) · RouteLayers · HeatmapLayer
App.tsx       layout and screen state
```

Logic sits in `lib/` as pure functions, and components stay thin. That keeps fast-refresh boundaries clean (oxlint `only-export-components`) and makes the rules testable without rendering anything.

## Layout

| Breakpoint | Layout |
|---|---|
| ≥ 1024 px | CSS grid. Left column (420 px): header plus a scrolling panel (form → notices → route cards → legend). Right column: full-height map with the forecast slider floating at the bottom. |
| < 1024 px | Single column: header → map (62 vh) → panel. After a plan completes, the page scrolls the results into view. |

The visual language follows current product UIs such as Linear and Vercel: a neutral zinc palette, one accent colour (blue, used only for the recommended route), Inter variable font, hairline rings instead of heavy borders, tabular numbers for stats, and a floating glass panel for the timeline. The OSM basemap is desaturated with a CSS filter so the risk colours carry the meaning.

## Risk colours, one source

`lib/risk.ts → RISK_LEVELS` drives the markers, route-card strips, badges, legends and the heatmap gradient:

| Level | Colour |
|---|---|
| Low | `#22c55e` green |
| Moderate | `#eab308` yellow |
| High | `#f97316` orange |
| Severe | `#dc2626` red |
| No Travel | `#7f1d1d` dark red |

## Map

- **Recommended route:** blue, 5–6 px, solid, with a white casing so it stays legible over the heatmap.
- **Other routes:** grey, dotted, semi-transparent. The **selected** route (chosen by clicking its card or its line) is drawn dark and solid.
- **Z-order:** React keeps Leaflet layers mounted, so `bringToFront()` re-raises lines in rank order on every selection change: muted → selected → recommended.
- **Checkpoints** are `CircleMarker`s filled with the risk colour. Hovering shows a tooltip (route · mile · risk). Clicking opens a popup with mile, ETA (viewer's timezone), wind/rain/snow, the risk badge and the reason. Markers sit in keyed fragments, so changing the selection never remounts them or closes an open popup.
- **Heatmap:** lives in a custom pane at z-index 350, below the overlay pane (400) where the routes are, with 60 % opacity.
  - The radius is about half a grid cell in screen pixels and is recomputed on zoom, so neighbouring points touch without stacking. Stacked alpha would overstate risk.
  - `maxZoom: 0` pins full intensity at every zoom. Otherwise the plugin fades points by `2^(maxZoom − zoom)`, which would hide a country-scale grid.
- `fitBounds` runs on each new plan, with bottom padding that clears the slider overlay.

## Forecast slider: zero network on drag

1. `useHeatmap(plan)` fetches `/api/heatmap` **once** per plan (`staleTime: Infinity`, keyed by corridor + departure + load).
2. The slider changes only `hourIndex` in React state.
3. `heatPointsAt(data, hourIndex)` re-indexes the cached `scores` arrays, and `HeatmapLayer` calls `setLatLngs` on the existing layer.

This is verified three ways:

- the App integration test asserts the `fetch` call count is unchanged after five slider moves
- the Playwright e2e test drags the real slider with the mouse and asserts there were no `/api/` requests
- a manual run counted 0 requests across 20 keyboard steps

The slider is labelled with the absolute local date/time plus `+Nh`, shows the peak risk on the grid at that hour, has a play/pause animation, a heatmap on/off switch and the colour legend.

## UI states

| State | Behaviour |
|---|---|
| Empty | Form prefilled with Chicago, IL → St. Louis, MO, 45,000 lb, 25 mi, next full hour; an explainer card; US map |
| Loading | Skeleton cards, a staged caption (routes → checkpoints → forecasts), a map pill, the button disabled. After 8 s: "free-tier backend can take up to a minute to wake up" |
| API error | Error card with the server's message. **Retry** only for transient errors (network, 5xx, rate-limit); input errors land under the matching field (`field` / `fields` from the API) |
| Only N routes | Amber notice from `notices` |
| All unsafe | Red alert banner: "No fully safe route — consider delaying departure." |
| Cold start | `GET /api/health` fires on page load to start waking a sleeping dyno before the user clicks |

## Accessibility

- Every input has a `<label>`, and errors are linked through `aria-describedby` with `aria-invalid`.
- The segmented control is a radio group, and the heatmap toggle is a `role="switch"`.
- The slider has `aria-valuetext` with the date/time.
- Route cards are buttons with `aria-pressed`.
- Focus is visible everywhere.
- `prefers-reduced-motion` is respected.

## Tests

`npm test` runs 69 Vitest + Testing Library tests (97 % statement coverage):

- pure `lib` helpers and the API client
- components: form validation and submission, route card, notices and errors, slider playback
- an App integration test of the full flow with mocked `fetch`

The Leaflet map is covered by the Playwright e2e tests (`npm run e2e`) against the real stack.
