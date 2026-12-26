import { ArrowDownUp, MapPin, Navigation } from 'lucide-react'
import { type FormEvent, useState } from 'react'

import type { PlanRequest } from '../api/types'
import { browserTimeZone } from '../lib/format'
import { LOAD_RULE_HINT } from '../lib/risk'
import {
  type FormErrors,
  initialFormValues,
  MAX_LOAD_LB,
  toPlanRequest,
  type TripFormValues,
  validate,
} from '../lib/tripForm'
import { inputClass } from '../lib/styles'
import { Field, SegmentedControl, Spinner } from './ui'

const SPACING_OPTIONS = [
  { value: 10, label: '10 mi' },
  { value: 25, label: '25 mi' },
  { value: 50, label: '50 mi' },
] as const

export function TripForm({
  onSubmit,
  isSubmitting,
  externalErrors,
}: {
  onSubmit: (request: PlanRequest) => void
  isSubmitting: boolean
  externalErrors?: FormErrors
}) {
  const [values, setValues] = useState<TripFormValues>(() => initialFormValues())
  const [errors, setErrors] = useState<FormErrors>({})
  const shownErrors = { ...externalErrors, ...errors }

  function update<K extends keyof TripFormValues>(key: K, value: TripFormValues[K]) {
    setValues((current) => ({ ...current, [key]: value }))
    setErrors((current) => ({ ...current, [key]: undefined }))
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const found = validate(values)
    setErrors(found)
    if (Object.values(found).some(Boolean)) return
    onSubmit(toPlanRequest(values))
  }

  function swap() {
    setValues((current) => ({
      ...current,
      origin: current.destination,
      destination: current.origin,
    }))
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4" aria-label="Trip details">
      <div className="relative space-y-3">
        <Field label="Origin" error={shownErrors.origin}>
          {(props) => (
            <div className="relative">
              <Navigation className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-zinc-400" />
              <input
                {...props}
                className={`${inputClass} pl-9`}
                value={values.origin}
                onChange={(e) => update('origin', e.target.value)}
                placeholder="City, ST or lat, lon"
                autoComplete="off"
              />
            </div>
          )}
        </Field>
        <Field label="Destination" error={shownErrors.destination}>
          {(props) => (
            <div className="relative">
              <MapPin className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-zinc-400" />
              <input
                {...props}
                className={`${inputClass} pl-9`}
                value={values.destination}
                onChange={(e) => update('destination', e.target.value)}
                placeholder="City, ST or lat, lon"
                autoComplete="off"
              />
            </div>
          )}
        </Field>
        <button
          type="button"
          onClick={swap}
          aria-label="Swap origin and destination"
          title="Swap origin and destination"
          className="absolute top-[52px] right-2 grid size-7 place-items-center rounded-full bg-white text-zinc-500 shadow-sm ring-1 ring-zinc-200 transition hover:text-zinc-900 hover:ring-zinc-300"
        >
          <ArrowDownUp className="size-3.5" />
        </button>
      </div>

      <div className="grid grid-cols-[minmax(0,1fr)_7.5rem] gap-3">
        <Field
          label="Departure"
          error={shownErrors.departure}
          hint={`Your local time · ${browserTimeZone()}`}
        >
          {(props) => (
            <input
              {...props}
              type="datetime-local"
              className={`${inputClass} tabular min-w-0`}
              value={values.departure}
              onChange={(e) => update('departure', e.target.value)}
            />
          )}
        </Field>
        <Field label="Load" error={shownErrors.load}>
          {(props) => (
            <div className="relative">
              <input
                {...props}
                type="number"
                inputMode="numeric"
                min={0}
                max={MAX_LOAD_LB}
                step={500}
                className={`${inputClass} tabular pr-9`}
                value={values.load}
                onChange={(e) => update('load', e.target.value)}
              />
              <span className="pointer-events-none absolute top-1/2 right-3 -translate-y-1/2 text-xs text-zinc-400">
                lb
              </span>
            </div>
          )}
        </Field>
      </div>
      <p className="-mt-1 text-xs leading-relaxed text-zinc-500">{LOAD_RULE_HINT}</p>

      <SegmentedControl
        label="Checkpoint spacing"
        options={SPACING_OPTIONS}
        value={values.spacing}
        onChange={(spacing) => update('spacing', spacing)}
      />

      <button
        type="submit"
        disabled={isSubmitting}
        className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-zinc-900 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-zinc-800 active:scale-[0.99] disabled:cursor-progress disabled:opacity-70"
      >
        {isSubmitting ? (
          <>
            <Spinner className="size-4" /> Planning…
          </>
        ) : (
          'Plan route'
        )}
      </button>
    </form>
  )
}
