import { AlertTriangle, Info, OctagonAlert, RotateCw, Route as RouteIcon } from 'lucide-react'

import { ApiError } from '../api/client'
import { RISK_LEVELS } from '../lib/risk'

export function Notices({ notices, allUnsafe }: { notices: string[]; allUnsafe: boolean }) {
  if (notices.length === 0) return null
  return (
    <div className="space-y-2">
      {notices.map((notice) => {
        const danger = allUnsafe && notice.startsWith('No fully safe route')
        const Icon = danger ? OctagonAlert : Info
        return (
          <div
            key={notice}
            role={danger ? 'alert' : 'status'}
            className={
              danger
                ? 'flex gap-2.5 rounded-xl bg-red-50 px-3.5 py-3 text-sm font-medium text-red-800 ring-1 ring-red-200 ring-inset'
                : 'flex gap-2.5 rounded-xl bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900 ring-1 ring-amber-200 ring-inset'
            }
          >
            <Icon className="mt-px size-4 shrink-0" aria-hidden />
            <span>{notice}</span>
          </div>
        )
      })}
    </div>
  )
}

export function ErrorState({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  const apiError = error instanceof ApiError ? error : undefined
  const retryable = !apiError || apiError.isTransient
  return (
    <div role="alert" className="rounded-xl bg-white p-4 shadow-xs ring-1 ring-red-200">
      <div className="flex gap-3">
        <div className="grid size-8 shrink-0 place-items-center rounded-full bg-red-50 text-red-600">
          <AlertTriangle className="size-4" aria-hidden />
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold text-zinc-900">Couldn't plan this trip</p>
          <p className="mt-0.5 text-sm text-zinc-600">{error.message}</p>
          {retryable && onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-white px-3 py-1.5 text-xs font-semibold text-zinc-900 shadow-xs ring-1 ring-zinc-200 transition hover:bg-zinc-50"
            >
              <RotateCw className="size-3.5" aria-hidden /> Retry
            </button>
          )}
        </div>
      </div>
    </div>
  )
}

export function LoadingState({ elapsedS }: { elapsedS: number }) {
  const step =
    elapsedS < 2 ? 'Finding routes' : elapsedS < 5 ? 'Sampling checkpoints' : 'Fetching forecasts'
  return (
    <div className="space-y-3" aria-busy="true" aria-live="polite">
      <p className="text-xs font-medium text-zinc-500">
        {step}…
        {elapsedS >= 8 && (
          <span className="mt-1 block font-normal">
            Still working. A free-tier backend can take up to a minute to wake up.
          </span>
        )}
      </p>
      {[0, 1, 2].map((i) => (
        <div key={i} className="animate-pulse rounded-xl bg-white p-4 ring-1 ring-zinc-200">
          <div className="flex items-center gap-2.5">
            <div className="size-6 rounded-md bg-zinc-100" />
            <div className="space-y-1.5">
              <div className="h-3 w-28 rounded bg-zinc-100" />
              <div className="h-2.5 w-20 rounded bg-zinc-100" />
            </div>
          </div>
          <div className="mt-4 h-1.5 rounded-full bg-zinc-100" />
          <div className="mt-4 grid grid-cols-4 gap-2">
            {[0, 1, 2, 3].map((j) => (
              <div key={j} className="h-6 rounded bg-zinc-100" />
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}

export function EmptyState() {
  return (
    <div className="rounded-xl border border-dashed border-zinc-300 px-5 py-8 text-center">
      <div className="mx-auto grid size-10 place-items-center rounded-full bg-white shadow-xs ring-1 ring-zinc-200">
        <RouteIcon className="size-5 text-zinc-500" aria-hidden />
      </div>
      <p className="mt-3 text-sm font-semibold text-zinc-900">Compare up to three routes</p>
      <p className="mx-auto mt-1 max-w-64 text-xs leading-relaxed text-zinc-500">
        We forecast the weather at each checkpoint for the hour your truck actually gets there, then
        recommend the safest option.
      </p>
    </div>
  )
}

export function RiskLegend({ compact = false }: { compact?: boolean }) {
  return (
    <ul className={compact ? 'flex flex-wrap gap-x-3 gap-y-1' : 'flex flex-wrap gap-x-4 gap-y-1.5'}>
      {RISK_LEVELS.map((level) => (
        <li key={level.label} className="flex items-center gap-1.5 text-xs text-zinc-600">
          <span aria-hidden className="size-2.5 rounded-full" style={{ background: level.color }} />
          {level.label}
        </li>
      ))}
    </ul>
  )
}
