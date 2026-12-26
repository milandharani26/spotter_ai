import type { HeatmapResponse } from '../api/types'
import { scoreToIntensity } from './risk'

/** [lat, lon, intensity] tuples for one forecast hour, computed locally (no network). */
export function heatPointsAt(
  heatmap: HeatmapResponse,
  hourIndex: number,
): [number, number, number][] {
  const index = Math.min(Math.max(0, hourIndex), heatmap.hours.length - 1)
  return heatmap.points.map((p) => [p.lat, p.lon, scoreToIntensity(p.scores[index] ?? 1)])
}

/** Grid cell size in degrees (smallest gap between distinct lats / lons). */
export function gridSpacing(heatmap: HeatmapResponse): { dLat: number; dLon: number } {
  const step = (values: number[]) => {
    const sorted = [...new Set(values)].sort((a, b) => a - b)
    let min = Infinity
    for (let i = 1; i < sorted.length; i++) min = Math.min(min, sorted[i]! - sorted[i - 1]!)
    return Number.isFinite(min) ? min : 0.5
  }
  return {
    dLat: step(heatmap.points.map((p) => p.lat)),
    dLon: step(heatmap.points.map((p) => p.lon)),
  }
}

/** Highest risk anywhere on the grid at this hour (drives the slider caption). */
export function peakScoreAt(heatmap: HeatmapResponse, hourIndex: number): number {
  return heatmap.points.reduce((max, p) => Math.max(max, p.scores[hourIndex] ?? 1), 1)
}
