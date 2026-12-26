import clsx from 'clsx'
import { Layers, Pause, Play } from 'lucide-react'
import { useEffect, useId } from 'react'

import { formatDateTime } from '../lib/format'
import { riskByScore } from '../lib/risk'
import { RiskLegend } from './states'
import { Spinner } from './ui'

export const PLAY_INTERVAL_MS = 700

export function ForecastSlider({
  hours,
  value,
  onChange,
  visible,
  onToggleVisible,
  playing,
  onTogglePlaying,
  loading,
  error,
  peakScore,
}: {
  hours: string[]
  value: number
  onChange: (index: number) => void
  visible: boolean
  onToggleVisible: (visible: boolean) => void
  playing: boolean
  onTogglePlaying: (playing: boolean) => void
  loading: boolean
  error?: string
  peakScore?: number
}) {
  const sliderId = useId()
  const max = Math.max(0, hours.length - 1)
  const ready = hours.length > 0 && !loading

  // Autoplay steps through the cached hours; stops at the end.
  useEffect(() => {
    if (!playing || !ready) return
    if (value >= max) {
      onTogglePlaying(false)
      return
    }
    const id = window.setTimeout(() => onChange(value + 1), PLAY_INTERVAL_MS)
    return () => window.clearTimeout(id)
  }, [playing, ready, value, max, onChange, onTogglePlaying])

  const current = hours[value]
  const progress = max === 0 ? 0 : (value / max) * 100
  const peak = peakScore ? riskByScore(peakScore) : undefined

  return (
    <section
      aria-label="Weather forecast timeline"
      className="w-full rounded-2xl bg-white/90 p-3.5 shadow-float ring-1 ring-zinc-900/5 backdrop-blur-md sm:p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold text-zinc-800 select-none">
          <span className="relative inline-flex">
            <input
              type="checkbox"
              role="switch"
              className="peer sr-only"
              checked={visible}
              onChange={(e) => onToggleVisible(e.target.checked)}
            />
            <span className="h-5 w-9 rounded-full bg-zinc-300 transition peer-checked:bg-zinc-900 peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent" />
            <span className="absolute top-0.5 left-0.5 size-4 rounded-full bg-white shadow transition peer-checked:translate-x-4" />
          </span>
          <Layers className="size-3.5 text-zinc-500" aria-hidden />
          Weather heatmap
        </label>

        <div className="flex min-w-0 items-center gap-2 text-xs">
          {loading ? (
            <span className="inline-flex items-center gap-1.5 text-zinc-500">
              <Spinner className="size-3.5" /> Loading 48 h forecast…
            </span>
          ) : error ? (
            <span className="text-red-600">{error}</span>
          ) : current ? (
            <>
              <output htmlFor={sliderId} className="tabular truncate font-semibold text-zinc-900">
                {formatDateTime(current)}
              </output>
              <span className="tabular rounded-md bg-zinc-100 px-1.5 py-0.5 font-medium text-zinc-600">
                +{value}h
              </span>
              {peak && (
                <span className="hidden items-center gap-1 text-zinc-500 sm:inline-flex">
                  · peak
                  <span
                    className="size-2 rounded-full"
                    style={{ background: peak.color }}
                    aria-hidden
                  />
                  {peak.label}
                </span>
              )}
            </>
          ) : null}
        </div>
      </div>

      <div className="mt-3 flex items-center gap-3">
        <button
          type="button"
          onClick={() => {
            if (!playing && value >= max) onChange(0)
            onTogglePlaying(!playing)
          }}
          disabled={!ready}
          aria-label={playing ? 'Pause forecast animation' : 'Play forecast animation'}
          className="grid size-8 shrink-0 place-items-center rounded-full bg-zinc-900 text-white shadow-sm transition hover:bg-zinc-700 disabled:opacity-40"
        >
          {playing ? <Pause className="size-3.5" /> : <Play className="size-3.5 translate-x-px" />}
        </button>
        <input
          id={sliderId}
          type="range"
          min={0}
          max={max}
          step={1}
          value={value}
          disabled={!ready}
          onChange={(e) => {
            onTogglePlaying(false)
            onChange(Number(e.target.value))
          }}
          aria-label="Hours after departure"
          aria-valuetext={
            current ? `${formatDateTime(current)}, ${value} hours after departure` : undefined
          }
          className={clsx('range w-full', !ready && 'opacity-50')}
          style={{ '--progress': `${progress}%` } as React.CSSProperties}
        />
      </div>

      <div className="mt-2.5 flex items-center justify-between gap-3">
        <RiskLegend compact />
        <span className="hidden text-[11px] text-zinc-400 sm:inline">0–48 h from departure</span>
      </div>
    </section>
  )
}
