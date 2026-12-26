/** Wire types mirroring docs/06-api.md. Imperial units, ISO-8601 UTC times. */

export type RiskLabel = 'Low' | 'Moderate' | 'High' | 'Severe' | 'No Travel'
export type RiskScore = 1 | 2 | 3 | 4 | 5
export type Spacing = 10 | 25 | 50

export interface PlanRequest {
  origin: string
  destination: string
  departure: string
  load_lb: number
  spacing_mi: Spacing
}

export interface ResolvedPlace {
  name: string
  lat: number
  lon: number
}

export interface Checkpoint {
  lat: number
  lon: number
  mile: number
  eta: string
  wind_mph: number
  rain_in_hr: number
  snow_in_hr: number
  risk: RiskLabel
  score: RiskScore
  reason: string
}

export interface RouteSummary {
  severe_mi: number
  high_mi: number
  no_travel_mi: number
  avg_risk: number
  worst: RiskLabel
}

export interface Route {
  id: number
  label: string
  distance_mi: number
  duration_min: number
  geometry: [number, number][]
  checkpoints: Checkpoint[]
  summary: RouteSummary
}

export interface Corridor {
  south: number
  west: number
  north: number
  east: number
}

export interface PlanResponse {
  origin: ResolvedPlace
  destination: ResolvedPlace
  departure: string
  load_lb: number
  spacing_mi: number
  routes: Route[]
  recommended_route_id: number
  recommendation_reason: string
  all_routes_unsafe: boolean
  notices: string[]
  corridor: Corridor
}

export interface HeatmapPoint {
  lat: number
  lon: number
  scores: RiskScore[]
}

export interface HeatmapResponse {
  hours: string[]
  points: HeatmapPoint[]
}

export interface HeatmapQuery extends Corridor {
  departure: string
  load_lb: number
}

export interface ApiErrorBody {
  error: {
    code: string
    message: string
    field?: string
    fields?: Record<string, string[] | string>
    retry_after_s?: number
  }
}
