import type { PlanRequest, Spacing } from '../api/types'
import { defaultDeparture, localInputToIso, toLocalInputValue } from './format'

/** Form state, validation and mapping to/from the API (pure; unit-tested). */

export interface TripFormValues {
  origin: string
  destination: string
  departure: string // datetime-local value (viewer's wall time)
  load: string
  spacing: Spacing
}

/** Empty state: prefilled heavy-load example from the spec. */
export function initialFormValues(now: Date = new Date()): TripFormValues {
  return {
    origin: 'Chicago, IL',
    destination: 'St. Louis, MO',
    departure: toLocalInputValue(defaultDeparture(now)),
    load: '45000',
    spacing: 25,
  }
}

export const MAX_LOAD_LB = 100_000

export type FormErrors = Partial<Record<keyof TripFormValues, string>>

export function validate(values: TripFormValues, now: Date = new Date()): FormErrors {
  const errors: FormErrors = {}
  if (!values.origin.trim()) errors.origin = 'Enter an origin.'
  if (!values.destination.trim()) errors.destination = 'Enter a destination.'
  else if (values.origin.trim().toLowerCase() === values.destination.trim().toLowerCase())
    errors.destination = 'Destination must be different from origin.'

  const departure = new Date(values.departure)
  if (!values.departure || Number.isNaN(departure.getTime()))
    errors.departure = 'Pick a departure time.'
  else if (departure.getTime() < now.getTime() - 15 * 60 * 1000)
    errors.departure = 'Departure time is in the past.'

  const load = Number(values.load)
  if (values.load.trim() === '' || !Number.isFinite(load)) errors.load = 'Enter the load in pounds.'
  else if (load < 0 || load > MAX_LOAD_LB)
    errors.load = `Load must be 0–${MAX_LOAD_LB.toLocaleString()} lb.`
  return errors
}

export function toPlanRequest(values: TripFormValues): PlanRequest {
  return {
    origin: values.origin.trim(),
    destination: values.destination.trim(),
    departure: localInputToIso(values.departure),
    load_lb: Number(values.load),
    spacing_mi: values.spacing,
  }
}

/** Server field names → form field names, so API validation errors land on inputs. */
const SERVER_FIELD: Record<string, keyof TripFormValues> = {
  origin: 'origin',
  destination: 'destination',
  departure: 'departure',
  load_lb: 'load',
  spacing_mi: 'spacing',
}

export function serverErrors(
  fields?: Record<string, string>,
  field?: string,
  message?: string,
): FormErrors {
  const errors: FormErrors = {}
  for (const [key, value] of Object.entries(fields ?? {})) {
    const mapped = SERVER_FIELD[key]
    if (mapped) errors[mapped] = value
  }
  const mapped = field ? SERVER_FIELD[field] : undefined
  if (mapped && message) errors[mapped] = message
  return errors
}
