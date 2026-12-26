# 03 — Checkpoint sampling and ETA

Code: `backend/planner/domain/geo.py` and `backend/planner/domain/sampling.py`. Tests: `tests/domain/test_geo.py` and `tests/domain/test_sampling.py`.

## Pipeline for one route

```
OSRM geometry (lat/lon vertices) + per-segment durations
        │
        ▼
cumulative haversine miles per vertex ──► scaled to OSRM distance (D8)
        │
        ▼
timeline: cumulative seconds per vertex
   (annotations, or constant-speed fallback, D6)
        │
        ▼
mile marks 0, s, 2s, …, destination
        │  for each mark: binary-search the segment, interpolate position and time
        ▼
Checkpoint(point, mile, eta = departure + seconds, represented_mi)
```

## Rules

- **Mile marks** are 0, `spacing`, `2×spacing`, … and then the destination. If the destination lies within 0.5 mi of the previous mark, the destination replaces that mark, so there are no near-duplicate checkpoints.
- **Represented miles** (D3): the origin represents 0 mi, each later checkpoint represents the road leading to it, and the last one is pro-rated. The sum equals the route distance, and the tests check this.
- **Cap** (D9): at most 120 checkpoints per route. If the longest route would exceed that, spacing steps up to 25, 50, 75, … mi for **all** routes, and the API returns a notice, which the UI shows.
- **ETA**: interpolated linearly inside the segment that contains the mark. Annotations are used only when there are exactly `len(geometry) - 1` of them. Otherwise the fallback is constant speed (route distance ÷ route duration, or 55 mph). The response flags when the fallback was used.
- **Weather hour** (D7): the hourly entry nearest the ETA. The fetched window runs from departure (floored to the hour) to the last ETA plus one hour.

## Why interpolation and not nearest vertex

OSRM `overview=full` vertices are dense in cities but can be miles apart on straight interstates. Interpolating gives checkpoints exactly `spacing` apart, so `represented_mi` stays exact.
