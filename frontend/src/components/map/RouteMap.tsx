import { latLngBounds } from 'leaflet'
import { useEffect } from 'react'
import { MapContainer, Pane, TileLayer, useMap, ZoomControl } from 'react-leaflet'

import type { HeatmapResponse, PlanResponse } from '../../api/types'
import { HEATMAP_PANE, HeatmapLayer } from './HeatmapLayer'
import { RouteLayers } from './RouteLayers'

const US_CENTER: [number, number] = [39.5, -96]

/** Fit the view to every route whenever a new plan arrives. */
function FitToPlan({ plan }: { plan: PlanResponse }) {
  const map = useMap()
  useEffect(() => {
    const bounds = latLngBounds(plan.routes.flatMap((r) => r.geometry))
    if (bounds.isValid()) {
      // Extra bottom padding keeps routes clear of the forecast slider overlay.
      map.fitBounds(bounds, { paddingTopLeft: [40, 40], paddingBottomRight: [40, 150] })
    }
  }, [map, plan])
  return null
}

/** Leaflet caches its size; tell it when the container resizes (responsive layout). */
function InvalidateOnResize() {
  const map = useMap()
  useEffect(() => {
    const observer = new ResizeObserver(() => map.invalidateSize())
    observer.observe(map.getContainer())
    return () => observer.disconnect()
  }, [map])
  return null
}

export interface RouteMapProps {
  plan?: PlanResponse
  selectedRouteId?: number
  onSelectRoute: (id: number) => void
  heatmap?: HeatmapResponse
  heatmapVisible: boolean
  hourIndex: number
}

export default function RouteMap({
  plan,
  selectedRouteId,
  onSelectRoute,
  heatmap,
  heatmapVisible,
  hourIndex,
}: RouteMapProps) {
  return (
    <MapContainer
      center={US_CENTER}
      zoom={5}
      minZoom={3}
      zoomControl={false}
      className="h-full w-full"
      aria-label="Route map"
    >
      <TileLayer
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        maxZoom={19}
      />
      <ZoomControl position="topleft" />
      <InvalidateOnResize />
      {/* Heatmap pane sits below the default overlay pane (400), i.e. under routes. */}
      <Pane name={HEATMAP_PANE} style={{ zIndex: 350, opacity: 0.6 }}>
        {heatmap && heatmapVisible && <HeatmapLayer data={heatmap} hourIndex={hourIndex} />}
      </Pane>
      {plan && (
        <>
          <RouteLayers
            plan={plan}
            selectedRouteId={selectedRouteId ?? plan.recommended_route_id}
            onSelectRoute={onSelectRoute}
          />
          <FitToPlan plan={plan} />
        </>
      )}
    </MapContainer>
  )
}
