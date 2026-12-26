import { initialFormValues, serverErrors, toPlanRequest, validate } from './tripForm'

const NOW = new Date(2026, 11, 23, 10, 0)
const valid = { ...initialFormValues(NOW) }

describe('initialFormValues', () => {
  it('prefills the Chicago → St. Louis heavy-load example', () => {
    expect(valid).toMatchObject({
      origin: 'Chicago, IL',
      destination: 'St. Louis, MO',
      load: '45000',
      spacing: 25,
      departure: '2026-12-23T11:00',
    })
  })
})

describe('validate', () => {
  it('accepts the defaults', () => {
    expect(validate(valid, NOW)).toEqual({})
  })

  it.each([
    [{ origin: '  ' }, 'origin', 'Enter an origin.'],
    [{ destination: '' }, 'destination', 'Enter a destination.'],
    [{ destination: 'chicago, il' }, 'destination', 'Destination must be different from origin.'],
    [{ departure: '' }, 'departure', 'Pick a departure time.'],
    [{ departure: '2026-12-23T09:40' }, 'departure', 'Departure time is in the past.'],
    [{ load: '' }, 'load', 'Enter the load in pounds.'],
    [{ load: '-5' }, 'load', 'Load must be 0–100,000 lb.'],
    [{ load: '100001' }, 'load', 'Load must be 0–100,000 lb.'],
  ])('%o → %s error', (override, field, message) => {
    expect(validate({ ...valid, ...override }, NOW)).toEqual({ [field]: message })
  })

  it('allows a 15-minute grace for time spent filling the form', () => {
    expect(validate({ ...valid, departure: '2026-12-23T09:50' }, NOW)).toEqual({})
  })
})

describe('toPlanRequest', () => {
  it('trims text, converts load and departure', () => {
    const request = toPlanRequest({ ...valid, origin: ' Chicago, IL ', load: '20000', spacing: 10 })
    expect(request).toEqual({
      origin: 'Chicago, IL',
      destination: 'St. Louis, MO',
      departure: new Date(2026, 11, 23, 11, 0).toISOString(),
      load_lb: 20000,
      spacing_mi: 10,
    })
  })
})

describe('serverErrors', () => {
  it('maps API field names onto form fields', () => {
    expect(serverErrors({ load_lb: 'Too big', spacing_mi: 'Bad', unknown: 'x' })).toEqual({
      load: 'Too big',
      spacing: 'Bad',
    })
  })

  it('maps a single business-rule field + message', () => {
    expect(serverErrors(undefined, 'origin', 'Couldn’t find “Atlantis”.')).toEqual({
      origin: 'Couldn’t find “Atlantis”.',
    })
  })

  it('ignores errors without a field', () => {
    expect(serverErrors(undefined, undefined, 'Upstream down')).toEqual({})
  })
})
