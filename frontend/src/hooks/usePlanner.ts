import { useMutation, useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { fetchHeatmap, planTrip } from '../api/planner'
import type { PlanRequest, PlanResponse } from '../api/types'

export function usePlanTrip() {
  return useMutation({ mutationFn: (body: PlanRequest) => planTrip(body) })
}

/**
 * Heatmap for the current plan, fetched ONCE per plan. The forecast slider only
 * re-indexes the cached `scores` arrays, so dragging never hits the network.
 */
export function useHeatmap(plan: PlanResponse | undefined) {
  return useQuery({
    queryKey: ['heatmap', plan?.corridor, plan?.departure, plan?.load_lb],
    queryFn: ({ signal }) =>
      fetchHeatmap(
        { ...plan!.corridor, departure: plan!.departure, load_lb: plan!.load_lb },
        signal,
      ),
    enabled: plan !== undefined,
    staleTime: Infinity,
    gcTime: 30 * 60 * 1000,
  })
}

/** Whole seconds since `startedAt` while `active`; 0 otherwise. */
export function useElapsedSeconds(active: boolean, startedAt: number): number {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (!active) return
    const id = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(id)
  }, [active])
  return active ? Math.max(0, Math.floor((now - startedAt) / 1000)) : 0
}
