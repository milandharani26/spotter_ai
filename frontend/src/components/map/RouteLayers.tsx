import type { Polyline as LeafletPolyline } from 'leaflet'
import { Fragment, useEffect, useRef } from 'react'
import { CircleMarker, Polyline, Popup, Tooltip } from 'react-leaflet'

import type { Checkpoint, PlanResponse, Route } from '../../api/types'
import { formatDateTime, formatMiles } from '../../lib/format'
import { riskByLabel } from '../../lib/risk'
import { ROUTE_LETTERS } from '../../lib/routes'
import { RiskBadge } from '../ui'

const RECOMMENDED_COLOR = '#2563eb'
const MUTED_COLOR = '#71717a'

function CheckpointPopup({ checkpoint, routeName }: { checkpoint: Checkpoint; routeName: string }) {
  return (
    <div className="min-w-52 text-zinc-800">
      <div className="flex items-baseline justify-between gap-3">
        <p className="text-sm font-semibold">Mile {checkpoint.mile}</p>
        <p className="text-[11px] text-zinc-500">{routeName}</p>
      </div>
      <p className="tabular text-xs text-zinc-500">ETA {formatDateTime(checkpoint.eta)}</p>
      <dl className="tabular mt-2 grid grid-cols-3 gap-2 rounded-lg bg-zinc-50 p-2 text-center">
        <div>
          <dt className="text-[10px] text-zinc-500 uppercase">Wind</dt>
          <dd className="text-xs font-semibold">{checkpoint.wind_mph} mph</dd>
        </div>
        <div>
          <dt className="text-[10px] text-zinc-500 uppercase">Rain</dt>
          <dd className="text-xs font-semibold">{checkpoint.rain_in_hr} in/hr</dd>
        </div>
        <div>
          <dt className="text-[10px] text-zinc-500 uppercase">Snow</dt>
          <dd className="text-xs font-semibold">{checkpoint.snow_in_hr} in/hr</dd>
        </div>
      </dl>
      <div className="mt-2 flex flex-col items-start gap-1">
        <RiskBadge risk={checkpoint.risk} />
        <p className="text-xs text-zinc-600">{checkpoint.reason}</p>
      </div>
    </div>
  )
}

/**
 * Leaflet stacks SVG paths in insertion order, and React keeps existing layers
 * when the selection changes. So every selection change re-raises the lines in
 * rank order: muted (0) → selected (1) → recommended (2, always on top).
 */
function RouteLine({
  route,
  recommended,
  selected,
  selectionKey,
  onSelect,
}: {
  route: Route
  recommended: boolean
  selected: boolean
  selectionKey: number
  onSelect: () => void
}) {
  const casingRef = useRef<LeafletPolyline>(null)
  const lineRef = useRef<LeafletPolyline>(null)

  useEffect(() => {
    if (recommended || selected) {
      casingRef.current?.bringToFront()
      lineRef.current?.bringToFront()
    }
  }, [recommended, selected, selectionKey])

  const handlers = { click: onSelect }
  if (recommended) {
    return (
      <>
        {/* White casing keeps the line legible over the heatmap. */}
        <Polyline
          ref={casingRef}
          positions={route.geometry}
          pathOptions={{ color: '#fff', weight: 10, opacity: 0.9 }}
          interactive={false}
        />
        <Polyline
          ref={lineRef}
          positions={route.geometry}
          eventHandlers={handlers}
          pathOptions={{
            color: RECOMMENDED_COLOR,
            weight: selected ? 6 : 5,
            opacity: 1,
            lineCap: 'round',
          }}
        />
      </>
    )
  }
  return (
    <Polyline
      ref={lineRef}
      positions={route.geometry}
      eventHandlers={handlers}
      pathOptions={{
        color: selected ? '#18181b' : MUTED_COLOR,
        weight: selected ? 5 : 4,
        opacity: selected ? 0.85 : 0.5,
        dashArray: selected ? undefined : '2 8',
        lineCap: 'round',
      }}
    />
  )
}

export function RouteLayers({
  plan,
  selectedRouteId,
  onSelectRoute,
}: {
  plan: PlanResponse
  selectedRouteId: number
  onSelectRoute: (id: number) => void
}) {
  // Draw order: muted alternatives → selected → recommended on top.
  const ordered = [...plan.routes].sort((a, b) => rank(a) - rank(b))
  function rank(route: Route) {
    if (route.id === plan.recommended_route_id) return 2
    return route.id === selectedRouteId ? 1 : 0
  }

  return (
    <>
      {ordered.map((route) => (
        <RouteLine
          key={`line-${route.id}`}
          route={route}
          recommended={route.id === plan.recommended_route_id}
          selected={route.id === selectedRouteId}
          selectionKey={selectedRouteId}
          onSelect={() => onSelectRoute(route.id)}
        />
      ))}

      {ordered.map((route) => {
        const active = route.id === selectedRouteId
        const index = plan.routes.findIndex((r) => r.id === route.id)
        const routeName = `Route ${ROUTE_LETTERS[index] ?? index + 1}`
        // Keyed fragment: without it React would remount every marker (and
        // close an open popup) whenever the route order changes.
        return (
          <Fragment key={`cps-${route.id}`}>
            {route.checkpoints.map((cp, i) => (
              <CircleMarker
                key={`cp-${route.id}-${i}`}
                center={[cp.lat, cp.lon]}
                radius={active ? 6 : 4}
                pathOptions={{
                  color: '#fff',
                  weight: active ? 2 : 1.5,
                  fillColor: riskByLabel(cp.risk).color,
                  fillOpacity: active ? 1 : 0.7,
                  opacity: active ? 1 : 0.8,
                }}
                eventHandlers={{ click: () => onSelectRoute(route.id) }}
              >
                <Tooltip direction="top" offset={[0, -6]}>
                  {routeName} · {formatMiles(cp.mile)} · {cp.risk}
                </Tooltip>
                <Popup>
                  <CheckpointPopup checkpoint={cp} routeName={routeName} />
                </Popup>
              </CircleMarker>
            ))}
          </Fragment>
        )
      })}

      {[
        { place: plan.origin, label: 'Origin' },
        { place: plan.destination, label: 'Destination' },
      ].map(({ place, label }) => (
        <CircleMarker
          key={label}
          center={[place.lat, place.lon]}
          radius={8}
          pathOptions={{ color: '#18181b', weight: 3, fillColor: '#fff', fillOpacity: 1 }}
        >
          <Tooltip direction="top" offset={[0, -8]} permanent className="font-medium">
            {place.name.split(',')[0]}
          </Tooltip>
        </CircleMarker>
      ))}
    </>
  )
}
