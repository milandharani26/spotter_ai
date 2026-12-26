import { HEAT_GRADIENT, RISK_LEVELS, riskByLabel, riskByScore, scoreToIntensity } from './risk'

describe('risk styles', () => {
  it('has one style per level with scores 1–5', () => {
    expect(RISK_LEVELS.map((l) => [l.label, l.score])).toEqual([
      ['Low', 1],
      ['Moderate', 2],
      ['High', 3],
      ['Severe', 4],
      ['No Travel', 5],
    ])
  })

  it('looks up by label and by (clamped, rounded) score', () => {
    expect(riskByLabel('Severe').score).toBe(4)
    expect(riskByScore(2.6).label).toBe('High')
    expect(riskByScore(0).label).toBe('Low')
    expect(riskByScore(9).label).toBe('No Travel')
  })
})

describe('scoreToIntensity (spec: score 1–5 → 0.2–1.0)', () => {
  it.each([
    [1, 0.2],
    [2, 0.4],
    [3, 0.6],
    [4, 0.8],
    [5, 1],
  ])('score %i → %f', (score, intensity) => {
    expect(scoreToIntensity(score)).toBeCloseTo(intensity)
  })

  it('clamps out-of-range scores', () => {
    expect(scoreToIntensity(0)).toBeCloseTo(0.2)
    expect(scoreToIntensity(7)).toBe(1)
  })

  it('gradient runs green → yellow → orange → red → dark red at each score', () => {
    expect(HEAT_GRADIENT).toEqual({
      0.2: '#22c55e',
      0.4: '#eab308',
      0.6: '#f97316',
      0.8: '#dc2626',
      1: '#7f1d1d',
    })
  })
})
