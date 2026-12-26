import { ArrowRight, CloudSun } from 'lucide-react'
import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from 'react'

import { ApiError } from './api/client'
import { wakeBackend } from './api/planner'
import type { PlanRequest } from './api/types'
import { ForecastSlider } from './components/ForecastSlider'
import { RouteCard } from './components/RouteCard'
import { EmptyState, ErrorState, LoadingState, Notices, RiskLegend } from './components/states'
import { TripForm } from './components/TripForm'
import { Spinner } from './components/ui'
import { useElapsedSeconds, useHeatmap, usePlanTrip } from './hooks/usePlanner'
import { peakScoreAt } from './lib/heatmap'
import { serverErrors } from './lib/tripForm'

// Leaflet is the heaviest dependency; split it so the form paints first.
const RouteMap = lazy(() => import('./components/map/RouteMap'))

export default function App() {
  const planMutation = usePlanTrip()
  const plan = planMutation.data
  const heatmapQuery = useHeatmap(plan)

  const [lastRequest, setLastRequest] = useState<PlanRequest>()
  const [selectedRouteId, setSelectedRouteId] = useState<number>()
  const [hourIndex, setHourIndex] = useState(0)
  const [heatmapVisible, setHeatmapVisible] = useState(true)
  const [playing, setPlaying] = useState(false)
  const elapsed = useElapsedSeconds(planMutation.isPending, planMutation.submittedAt)

  useEffect(wakeBackend, [])

  const submit = useCallback(
    (request: PlanRequest) => {
      setLastRequest(request)
      setPlaying(false)
      planMutation.mutate(request, {
        onSuccess: (result) => {
          setSelectedRouteId(result.recommended_route_id)
          setHourIndex(0)
          // Small screens stack the panel under the map: bring results into view.
          if (window.matchMedia?.('(max-width: 1023px)').matches) {
            document.getElementById('results-heading')?.scrollIntoView({ behavior: 'smooth' })
          }
        },
      })
    },
    [planMutation],
  )

  const fieldErrors = useMemo(() => {
    const error = planMutation.error
    return error instanceof ApiError ? serverErrors(error.fields, error.field, error.message) : {}
  }, [planMutation.error])

  const heatmap = heatmapQuery.data
  const peakScore = useMemo(
    () => (heatmap ? peakScoreAt(heatmap, hourIndex) : undefined),
    [heatmap, hourIndex],
  )

  return (
    <div className="flex min-h-full flex-col lg:grid lg:h-full lg:grid-cols-[420px_minmax(0,1fr)] lg:grid-rows-[auto_minmax(0,1fr)]">
      <header className="order-1 flex items-center gap-2.5 border-b border-zinc-200 bg-zinc-50 px-5 py-3.5 lg:col-start-1 lg:row-start-1 lg:border-r">
        <div className="grid size-8 place-items-center rounded-lg bg-zinc-900 text-white">
          <CloudSun className="size-4.5" aria-hidden />
        </div>
        <div>
          <h1 className="text-sm font-semibold tracking-tight">Spotter Route Risk</h1>
          <p className="text-xs text-zinc-500">Weather-aware truck routing</p>
        </div>
      </header>

      <aside className="order-3 flex w-full flex-col border-zinc-200 bg-zinc-50 lg:col-start-1 lg:row-start-2 lg:overflow-y-auto lg:border-r">
        <div className="flex-1 space-y-6 px-5 py-5">
          <section className="rounded-2xl bg-white p-4 shadow-xs ring-1 ring-zinc-200">
            <TripForm
              onSubmit={submit}
              isSubmitting={planMutation.isPending}
              externalErrors={fieldErrors}
            />
          </section>

          <section aria-labelledby="results-heading" className="space-y-3">
            <div className="flex items-center justify-between">
              <h2
                id="results-heading"
                className="text-xs font-semibold tracking-wide text-zinc-500 uppercase"
              >
                Routes
              </h2>
              {plan && !planMutation.isPending && (
                <p className="flex items-center gap-1 truncate text-xs text-zinc-500">
                  {plan.origin.name.split(',')[0]}
                  <ArrowRight className="size-3" aria-hidden />
                  {plan.destination.name.split(',')[0]}
                </p>
              )}
            </div>

            {planMutation.isPending ? (
              <LoadingState elapsedS={elapsed} />
            ) : planMutation.isError ? (
              <ErrorState
                error={planMutation.error}
                onRetry={lastRequest ? () => submit(lastRequest) : undefined}
              />
            ) : plan ? (
              <>
                <Notices notices={plan.notices} allUnsafe={plan.all_routes_unsafe} />
                <div className="space-y-2.5">
                  {plan.routes.map((route, index) => (
                    <RouteCard
                      key={route.id}
                      route={route}
                      index={index}
                      recommended={route.id === plan.recommended_route_id}
                      reason={plan.recommendation_reason}
                      selected={route.id === selectedRouteId}
                      onSelect={() => setSelectedRouteId(route.id)}
                    />
                  ))}
                </div>
              </>
            ) : (
              <EmptyState />
            )}
          </section>

          <section
            aria-labelledby="legend-heading"
            className="rounded-xl bg-white p-4 ring-1 ring-zinc-200"
          >
            <h2
              id="legend-heading"
              className="mb-2.5 text-xs font-semibold tracking-wide text-zinc-500 uppercase"
            >
              Risk legend
            </h2>
            <RiskLegend />
            <p className="mt-3 text-xs leading-relaxed text-zinc-500">
              Each checkpoint takes the worst of wind, rain and snow at its ETA, then applies the
              load rules. Severe and high miles count the road leading to each checkpoint.
            </p>
          </section>
        </div>

        <footer className="px-5 pb-5 text-[11px] text-zinc-400">
          Routing © OSRM · Weather & geocoding © Open-Meteo · Map © OpenStreetMap
        </footer>
      </aside>

      <main className="relative order-2 h-[62vh] min-h-80 lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:h-full">
        <Suspense
          fallback={
            <div className="grid h-full place-items-center bg-zinc-100 text-sm text-zinc-500">
              Loading map…
            </div>
          }
        >
          <RouteMap
            plan={plan}
            selectedRouteId={selectedRouteId}
            onSelectRoute={setSelectedRouteId}
            heatmap={heatmap}
            heatmapVisible={heatmapVisible}
            hourIndex={hourIndex}
          />
        </Suspense>

        {planMutation.isPending && (
          <div className="pointer-events-none absolute top-4 left-1/2 z-[500] -translate-x-1/2">
            <div className="flex items-center gap-2 rounded-full bg-white/95 px-3.5 py-2 text-xs font-medium text-zinc-700 shadow-float ring-1 ring-zinc-900/5">
              <Spinner className="size-3.5" /> Planning routes & sampling weather…
            </div>
          </div>
        )}

        {plan && !planMutation.isPending && (
          <div className="absolute inset-x-3 bottom-3 z-[500] mx-auto max-w-2xl sm:inset-x-6 sm:bottom-6">
            <ForecastSlider
              hours={heatmap?.hours ?? []}
              value={hourIndex}
              onChange={setHourIndex}
              visible={heatmapVisible}
              onToggleVisible={setHeatmapVisible}
              playing={playing}
              onTogglePlaying={setPlaying}
              loading={heatmapQuery.isPending}
              error={heatmapQuery.isError ? heatmapQuery.error.message : undefined}
              peakScore={peakScore}
            />
          </div>
        )}
      </main>
    </div>
  )
}
