import type { RiskLabel, RiskScore } from '../api/types'

export interface RiskStyle {
  label: RiskLabel
  score: RiskScore
  /** Solid colour used for markers, strips and the heatmap gradient. */
  color: string
  /** Tailwind classes for the pill badge (tinted background + readable text). */
  badge: string
}

/** The single source of truth for risk colours: map, cards, legend and heatmap all use it. */
export const RISK_LEVELS: readonly RiskStyle[] = [
  {
    label: 'Low',
    score: 1,
    color: '#22c55e',
    badge: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  },
  {
    label: 'Moderate',
    score: 2,
    color: '#eab308',
    badge: 'bg-yellow-50 text-yellow-800 ring-yellow-600/25',
  },
  {
    label: 'High',
    score: 3,
    color: '#f97316',
    badge: 'bg-orange-50 text-orange-700 ring-orange-600/25',
  },
  { label: 'Severe', score: 4, color: '#dc2626', badge: 'bg-red-50 text-red-700 ring-red-600/20' },
  { label: 'No Travel', score: 5, color: '#7f1d1d', badge: 'bg-red-950 text-red-50 ring-red-950' },
]

const BY_LABEL = new Map(RISK_LEVELS.map((level) => [level.label, level]))
const BY_SCORE = new Map(RISK_LEVELS.map((level) => [level.score, level]))

export function riskByLabel(label: RiskLabel): RiskStyle {
  return BY_LABEL.get(label) ?? RISK_LEVELS[0]!
}

export function riskByScore(score: number): RiskStyle {
  const clamped = Math.min(5, Math.max(1, Math.round(score))) as RiskScore
  return BY_SCORE.get(clamped)!
}

/** Spec: heatmap intensity maps risk score 1–5 linearly onto 0.2–1.0. */
export function scoreToIntensity(score: number): number {
  const clamped = Math.min(5, Math.max(1, score))
  return clamped / 5
}

/** leaflet.heat gradient: green → yellow → orange → red → dark red, stop per score. */
export const HEAT_GRADIENT: Record<number, string> = Object.fromEntries(
  RISK_LEVELS.map((level) => [scoreToIntensity(level.score), level.color]),
)

export const LOAD_RULE_HINT =
  'Loads over 30,000 lb make 45–54 mph winds No Travel; over 40,000 lb make 35–44 mph winds Severe.'
