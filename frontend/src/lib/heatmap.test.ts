import { heatmap } from '../test/fixtures'
import { gridSpacing, heatPointsAt, peakScoreAt } from './heatmap'

describe('heatmap helpers', () => {
  const data = heatmap()

  it('re-indexes scores for an hour into [lat, lon, intensity]', () => {
    expect(heatPointsAt(data, 0)[0]).toEqual([38.5, -90.5, 0.2])
    expect(heatPointsAt(data, 12)[0]).toEqual([38.5, -90.5, 0.8])
    expect(heatPointsAt(data, 12)[1]?.[2]).toBeCloseTo(0.4)
  })

  it('clamps the hour index', () => {
    expect(heatPointsAt(data, 999)).toEqual(heatPointsAt(data, 48))
    expect(heatPointsAt(data, -3)).toEqual(heatPointsAt(data, 0))
  })

  it('derives the grid cell size', () => {
    expect(gridSpacing(data)).toEqual({ dLat: 0.5, dLon: 0.5 })
  })

  it('finds the peak score at an hour', () => {
    expect(peakScoreAt(data, 0)).toBe(2)
    expect(peakScoreAt(data, 20)).toBe(4)
  })
})
