import {
  defaultDeparture,
  formatDuration,
  formatMiles,
  formatPounds,
  localInputToIso,
  toLocalInputValue,
} from './format'

describe('format', () => {
  it.each([
    [45, '45m'],
    [60, '1h 00m'],
    [398, '6h 38m'],
    [332.6, '5h 33m'],
  ])('formatDuration(%f) = %s', (minutes, text) => {
    expect(formatDuration(minutes)).toBe(text)
  })

  it('formats miles and pounds', () => {
    expect(formatMiles(1234.56)).toBe('1,234.6 mi')
    expect(formatMiles(0)).toBe('0 mi')
    expect(formatPounds(45000)).toBe('45,000 lb')
  })

  it('round-trips datetime-local values through ISO', () => {
    const local = new Date(2026, 11, 23, 16, 30)
    const value = toLocalInputValue(local)
    expect(value).toBe('2026-12-23T16:30')
    expect(new Date(localInputToIso(value)).getTime()).toBe(local.getTime())
  })

  it('defaults departure to the next whole hour at least 30 min away', () => {
    expect(defaultDeparture(new Date(2026, 11, 23, 10, 10)).getHours()).toBe(11)
    expect(defaultDeparture(new Date(2026, 11, 23, 10, 45)).getHours()).toBe(12)
    expect(defaultDeparture(new Date(2026, 11, 23, 10, 45)).getMinutes()).toBe(0)
  })
})
