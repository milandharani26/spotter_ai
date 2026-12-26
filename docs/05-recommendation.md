# 05 — Route summary and recommendation

Code: `backend/planner/domain/recommendation.py`. Tests: `tests/domain/test_recommendation.py` and `tests/application/test_plan_trip.py` (acceptance).

## Summary per route

| Field | Definition |
|---|---|
| `severe_mi` | Σ represented miles of checkpoints at **Severe or No Travel** (D4) |
| `high_mi` | Σ represented miles at **High** |
| `no_travel_mi` | Σ represented miles at No Travel (shown on the card) |
| `avg_risk` | mean checkpoint score (1–5), unweighted |
| `worst` | max checkpoint level |

Values are rounded **before** ranking (0.1 mi, 0.01 score), so ranking compares exactly what the user sees.

## Ranking

```
sort ascending by (has_no_travel, severe_mi, high_mi, avg_risk, duration_min, id)
```

`has_no_travel` comes first (D5): a drivable route always beats one with a No Travel checkpoint. If every route has No Travel, the least-bad one is still recommended, `all_routes_unsafe` is `true`, and the UI shows the banner *"No fully safe route — consider delaying departure."*

## Reason text

The criteria are walked in order, keeping only the routes still tied with the winner:

- if some of them are worse on the criterion: `"<criterion> (<winner> vs <their values>)"`, and those routes are removed
- if all are tied: `"<criterion> (<winner>)"`, and the walk continues

It stops as soon as no rivals remain.

| Situation | Reason |
|---|---|
| Spec example | `Fewest severe miles (0), then fewest high miles (50 vs 75/100)` |
| Decided at once | `Fewest severe miles (0 vs 25)` |
| Decided by time | `… then shortest duration (5h 33m vs 6h 40m)` |
| No Travel avoided | `Avoids No Travel conditions (1 other route has them)` |
| One route | `Only route found: 0 severe mi, 25 high mi` |

## Acceptance check: load changes the recommendation

`TestAcceptanceLoadChangesRecommendation` builds the same two-route trip with:

- a **40 mph wind** band across the fastest route (75 mi of road)
- **0.3 in/hr of rain** (High) across a longer stretch of the northern route

| Load | Fastest route | Northern route | Recommended |
|---|---|---|---|
| 20,000 lb | High 75 mi, Severe 0 | High > 75 mi, Severe 0 | **Fastest** (fewer high miles) |
| 45,000 lb | wind 35–44 with load > 40,000 → **Severe** 75 mi | Severe 0 | **Northern** (fewer severe miles) |

In the live app this depends on the actual forecast. Calm days rank identically at both loads, which is correct behaviour.
