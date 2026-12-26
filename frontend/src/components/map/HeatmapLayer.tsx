import type { Layer } from 'leaflet'
import { HeatLayer } from 'leaflet.heat'
import { useEffect, useMemo, useRef } from 'react'
import { useMap } from 'react-leaflet'

import type { HeatmapResponse } from '../../api/types'
import { gridSpacing, heatPointsAt } from '../../lib/heatmap'
import { HEAT_GRADIENT } from '../../lib/risk'

export const HEATMAP_PANE = 'heatmap'

/**
 * leaflet.heat 1.x ships a .d.ts that extends a generic `L.Layer<T>`, which
 * @types/leaflet doesn't declare, so inherited methods vanish from its type.
 * This is the surface we actually use.
 */
interface HeatLayerInstance extends Layer {
  setLatLngs(latlngs: [number, number, number][]): this
  setOptions(options: { radius?: number; blur?: number }): this
}

/**
 * Corridor weather heatmap. The layer is created once per dataset; moving the
 * slider only calls `setLatLngs` with locally re-indexed scores.
 */
export function HeatmapLayer({ data, hourIndex }: { data: HeatmapResponse; hourIndex: number }) {
  const map = useMap()
  const layerRef = useRef<HeatLayerInstance | null>(null)
  const spacing = useMemo(() => gridSpacing(data), [data])

  useEffect(() => {
    // Radius ≈ half a grid cell in screen pixels, so neighbouring points touch
    // without stacking (stacked alpha would overstate risk).
    const radiusOptions = () => {
      const centre = map.getCenter()
      const a = map.latLngToLayerPoint(centre)
      const b = map.latLngToLayerPoint([centre.lat + spacing.dLat, centre.lng + spacing.dLon])
      const cell = Math.max(8, Math.min(Math.abs(b.x - a.x), Math.abs(b.y - a.y)))
      return { radius: cell * 0.55, blur: cell * 0.5 }
    }

    const layer = new HeatLayer([], {
      pane: HEATMAP_PANE,
      gradient: HEAT_GRADIENT,
      max: 1,
      minOpacity: 0.05,
      // Pin full intensity at every zoom (the plugin otherwise fades points
      // by 2^(maxZoom - zoom), which hides a country-scale grid).
      maxZoom: 0,
      ...radiusOptions(),
    }) as unknown as HeatLayerInstance
    layer.addTo(map)
    layerRef.current = layer

    const onZoom = () => layer.setOptions(radiusOptions())
    map.on('zoomend', onZoom)
    return () => {
      map.off('zoomend', onZoom)
      layer.remove()
      layerRef.current = null
    }
  }, [map, spacing])

  useEffect(() => {
    layerRef.current?.setLatLngs(heatPointsAt(data, hourIndex))
  }, [data, hourIndex, spacing])

  return null
}
