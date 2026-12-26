import { checkpoint } from '../test/fixtures'
import { riskSegments } from './routes'

describe('riskSegments', () => {
  it('spans the road leading to each checkpoint, origin as a zero-length cap', () => {
    const segments = riskSegments([
      checkpoint(0, 'Moderate'),
      checkpoint(25),
      checkpoint(32, 'High'),
    ])
    expect(segments).toEqual([
      { risk: 'Moderate', fromMile: 0, toMile: 0 },
      { risk: 'Low', fromMile: 0, toMile: 25 },
      { risk: 'High', fromMile: 25, toMile: 32 },
    ])
  })

  it('handles an empty list', () => {
    expect(riskSegments([])).toEqual([])
  })
})
