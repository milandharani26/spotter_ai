import { request } from './client'
import type { HeatmapQuery, HeatmapResponse, PlanRequest, PlanResponse } from './types'

export function planTrip(body: PlanRequest, signal?: AbortSignal): Promise<PlanResponse> {
  return request<PlanResponse>('/api/plan', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })
}

export function fetchHeatmap(query: HeatmapQuery, signal?: AbortSignal): Promise<HeatmapResponse> {
  const params = new URLSearchParams(
    Object.entries(query).map(([key, value]) => [key, String(value)]),
  )
  return request<HeatmapResponse>(`/api/heatmap?${params}`, { signal })
}

/** Fire-and-forget warm-up so a sleeping free-tier backend starts booting early. */
export function wakeBackend(): void {
  void request('/api/health').catch(() => undefined)
}
