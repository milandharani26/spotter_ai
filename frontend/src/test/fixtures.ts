import type { Checkpoint, HeatmapResponse, PlanResponse, Route, RiskLabel } from '../api/types'

const SCORE: Record<RiskLabel, 1 | 2 | 3 | 4 | 5> = {
  Low: 1,
  Moderate: 2,
  High: 3,
  Severe: 4,
  'No Travel': 5,
}

export function checkpoint(mile: number, risk: RiskLabel = 'Low'): Checkpoint {
  return {
    lat: 41 - mile / 100,
    lon: -88 - mile / 100,
    mile,
    eta: '2026-12-23T16:00:00Z',
    wind_mph: 12,
    rain_in_hr: 0,
    snow_in_hr: 0,
    risk,
    score: SCORE[risk],
    reason: `Wind 12 mph (${risk})`,
  }
}

export function route(id: number, overrides: Partial<Route> = {}): Route {
  return {
    id,
    label: id === 0 ? 'Fastest' : 'Alternative',
    distance_mi: 294.6 + id * 10,
    duration_min: 333 + id * 10,
    geometry: [
      [41.85, -87.65],
      [38.63, -90.2],
    ],
    checkpoints: [checkpoint(0), checkpoint(25), checkpoint(50, 'High'), checkpoint(60)],
    summary: { severe_mi: 0, high_mi: 25, no_travel_mi: 0, avg_risk: 1.5, worst: 'High' },
    ...overrides,
  }
}

export function plan(overrides: Partial<PlanResponse> = {}): PlanResponse {
  return {
    origin: { name: 'Chicago, Illinois, US', lat: 41.85, lon: -87.65 },
    destination: { name: 'St Louis, Missouri, US', lat: 38.63, lon: -90.2 },
    departure: '2026-12-23T16:00:00Z',
    load_lb: 45000,
    spacing_mi: 25,
    routes: [route(0), route(1)],
    recommended_route_id: 1,
    recommendation_reason: 'Fewest severe miles (0), then fewest high miles (0 vs 25)',
    all_routes_unsafe: false,
    notices: [],
    corridor: { south: 38.1, west: -90.7, north: 42.4, east: -87.1 },
    ...overrides,
  }
}

export function heatmap(hours = 49): HeatmapResponse {
  const times = Array.from({ length: hours }, (_, h) =>
    new Date(Date.UTC(2026, 11, 23, 16 + h)).toISOString().replace('.000', ''),
  )
  return {
    hours: times,
    points: [
      { lat: 38.5, lon: -90.5, scores: times.map((_, h) => (h < 10 ? 1 : 4) as 1 | 4) },
      { lat: 38.5, lon: -90.0, scores: times.map(() => 2 as const) },
      { lat: 39.0, lon: -90.5, scores: times.map(() => 1 as const) },
    ],
  }
}
