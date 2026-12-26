import type { Checkpoint } from '../api/types'

export const ROUTE_LETTERS = ['A', 'B', 'C', 'D', 'E'] as const

export interface RiskSegment {
  risk: Checkpoint['risk']
  fromMile: number
  toMile: number
}

/**
 * One segment per checkpoint, spanning the road that leads to it (the same
 * "represented miles" the backend uses for severe/high miles). The origin
 * represents 0 mi but is kept as a zero-length cap so its risk stays visible.
 */
export function riskSegments(checkpoints: Checkpoint[]): RiskSegment[] {
  return checkpoints.map((cp, i) => ({
    risk: cp.risk,
    fromMile: i === 0 ? cp.mile : checkpoints[i - 1]!.mile,
    toMile: cp.mile,
  }))
}
