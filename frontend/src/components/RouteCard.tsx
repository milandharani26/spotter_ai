import clsx from 'clsx'
import { Sparkles } from 'lucide-react'

import type { Route } from '../api/types'
import { formatDuration, formatMiles } from '../lib/format'
import { riskByLabel } from '../lib/risk'
import { ROUTE_LETTERS, riskSegments } from '../lib/routes'
import { RiskBadge } from './ui'

/** Risk profile along the route; segment width ∝ the miles it represents. */
export function RiskStrip({ route }: { route: Route }) {
  const segments = riskSegments(route.checkpoints)
  return (
    <div
      className="flex h-1.5 w-full gap-px overflow-hidden rounded-full bg-zinc-100"
      role="img"
      aria-label={`Risk along route: ${segments.map((s) => s.risk).join(', ')}`}
    >
      {segments.map((segment) => (
        <div
          key={segment.toMile}
          className="h-full min-w-[3px]"
          style={{
            flexGrow: segment.toMile - segment.fromMile,
            flexBasis: 0,
            background: riskByLabel(segment.risk).color,
          }}
          title={`Miles ${segment.fromMile}–${segment.toMile}: ${segment.risk}`}
        />
      ))}
    </div>
  )
}

function Stat({ label, value, tone }: { label: string; value: string; tone?: 'danger' | 'warn' }) {
  return (
    <div className="min-w-0">
      <dt className="text-[11px] font-medium tracking-wide text-zinc-500 uppercase">{label}</dt>
      <dd
        className={clsx(
          'tabular mt-0.5 text-sm font-semibold',
          tone === 'danger' && 'text-red-600',
          tone === 'warn' && 'text-orange-600',
        )}
      >
        {value}
      </dd>
    </div>
  )
}

export function RouteCard({
  route,
  index,
  recommended,
  reason,
  selected,
  onSelect,
}: {
  route: Route
  index: number
  recommended: boolean
  reason?: string
  selected: boolean
  onSelect: () => void
}) {
  const { summary } = route
  return (
    <button
      type="button"
      onClick={onSelect}
      aria-pressed={selected}
      className={clsx(
        'group w-full rounded-xl bg-white p-4 text-left shadow-xs ring-1 transition',
        selected ? 'ring-2 ring-zinc-900' : 'ring-zinc-200 hover:ring-zinc-300 hover:shadow-sm',
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 items-center gap-2.5">
          <span
            className={clsx(
              'grid size-6 shrink-0 place-items-center rounded-md text-xs font-bold',
              recommended ? 'bg-accent text-white' : 'bg-zinc-100 text-zinc-600',
            )}
          >
            {ROUTE_LETTERS[index] ?? index + 1}
          </span>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-zinc-900">{route.label || 'Route'}</p>
            <p className="tabular text-xs text-zinc-500">
              {formatMiles(route.distance_mi)} · {formatDuration(route.duration_min)}
            </p>
          </div>
        </div>
        {recommended ? (
          <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-accent-soft px-2 py-0.5 text-xs font-semibold text-accent ring-1 ring-accent/20 ring-inset">
            <Sparkles className="size-3" /> Recommended
          </span>
        ) : (
          <RiskBadge risk={summary.worst} />
        )}
      </div>

      <div className="mt-3">
        <RiskStrip route={route} />
      </div>

      <dl className="mt-3 grid grid-cols-[repeat(3,minmax(0,1fr))_auto] gap-2">
        <Stat
          label="Severe"
          value={formatMiles(summary.severe_mi)}
          tone={summary.severe_mi > 0 ? 'danger' : undefined}
        />
        <Stat
          label="High"
          value={formatMiles(summary.high_mi)}
          tone={summary.high_mi > 0 ? 'warn' : undefined}
        />
        <Stat label="Avg risk" value={summary.avg_risk.toFixed(2)} />
        <div className="min-w-0">
          <dt className="text-[11px] font-medium tracking-wide text-zinc-500 uppercase">Worst</dt>
          <dd className="mt-0.5">
            <RiskBadge risk={summary.worst} className="px-1.5" />
          </dd>
        </div>
      </dl>

      {summary.no_travel_mi > 0 && (
        <p className="mt-2 text-xs font-medium text-red-700">
          Includes {formatMiles(summary.no_travel_mi)} of No Travel conditions
        </p>
      )}

      {recommended && reason && (
        <p className="mt-3 rounded-lg bg-zinc-50 px-3 py-2 text-xs leading-relaxed text-zinc-600">
          <span className="font-semibold text-zinc-800">Why: </span>
          {reason}
        </p>
      )}
    </button>
  )
}
