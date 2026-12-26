# 02 — Risk engine

Code: `backend/planner/domain/risk.py`. Tests: `backend/tests/domain/test_risk.py` (61 cases).

## Rules

| Condition | Low | Moderate | High | Severe | No Travel |
|---|---|---|---|---|---|
| Wind (mph) | < 25 | 25 – < 35 | 35 – < 45 | 45 – < 55 | **≥ 55** |
| Rain (in/hr) | < 0.10 | 0.10 – < 0.25 | 0.25 – < 0.50 | 0.50 – 1.00 | **> 1.00** |
| Snow (in/hr) | < 0.5 | 0.5 – < 1.0 | 1.0 – < 2.0 | 2.0 – 3.0 | **> 3.0** |

Scores: Low = 1, Moderate = 2, High = 3, Severe = 4, No Travel = 5. `RiskLevel` is an `IntEnum`, so the score is the enum value and `max()` gives the worst level.

### Band-edge interpretation

The spec's ranges share their end values (for example "0.10–0.25" and "0.25–0.50"). The spec settles one case explicitly: rain at exactly 0.10 is Moderate. Applying the same rule everywhere, **a value on a shared edge belongs to the higher band**. Each band's lower bound is inclusive.

The one exception is the No Travel column for rain and snow. The spec writes it as a strict `> 1.00` and `> 3.0`, so 1.00 in/hr of rain and 3.0 in/hr of snow are still Severe. Wind No Travel is `≥ 55` as written.

Thresholds are data (`Threshold(value, level, inclusive)` tuples), not chains of `if` statements. Changing a rule therefore means changing one line, and the classifier stays a single generic function.

## Algorithm for one checkpoint

1. Classify wind, rain and snow independently.
2. Compute the load-rule level:
   - wind in the 45–54 band and load **> 30,000 lb** gives No Travel
   - wind in the 35–44 band and load **> 40,000 lb** gives Severe
   - wind ≥ 55 is already No Travel for any load (from the table)
3. The result is the `max` of all four. A load rule can raise risk but never lower it.

Exactly 30,000 lb is not "> 30,000", so it stays Severe at 45 mph. Exactly 40,000 lb likewise stays High at 35 mph. Both cases are tested.

## Reason strings

Every checkpoint gets a human-readable reason that names whatever produced the worst level:

| Situation | Example |
|---|---|
| Single driver | `Wind 31 mph (Moderate)` |
| Load rule | `Wind 47 mph with 45,000 lb load (No Travel)` |
| Tie between drivers | `Wind 30 mph + Snow 0.7 in/hr (Moderate)` |
| All low | `Wind 12.4 mph, no significant precipitation (Low)` |

Numbers are printed with trailing zeros trimmed and are never rounded across a band edge. A wind of 34.96 mph prints as "34.96 mph (Moderate)", not "35 mph (Moderate)", so the text never contradicts its label.
