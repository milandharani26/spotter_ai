"""Risk engine: classify one checkpoint's weather + load into a risk level.

Rules implemented exactly as specified (see docs/02-risk-engine.md):

| Condition | Low       | Moderate  | High      | Severe    | No Travel |
|-----------|-----------|-----------|-----------|-----------|-----------|
| Wind mph  | <25       | 25-34     | 35-44     | 45-54     | >=55      |
| Rain in/h | <0.10     | 0.10-0.25 | 0.25-0.50 | 0.50-1.00 | >1.00     |
| Snow in/h | <0.5      | 0.5-1.0   | 1.0-2.0   | 2.0-3.0   | >3.0      |

Band interpretation: the lower bound of each band is inclusive (rain exactly
0.10 is Moderate, as the spec requires), so a value on a shared edge belongs
to the higher band. The only exception is No Travel for rain and snow, which
the spec defines with a strict ``>``: rain exactly 1.00 stays Severe.

Load rules (applied after taking the worst condition):
- wind >= 55                       -> No Travel (any load; already in the table)
- 45 <= wind < 55 and load > 30,000 -> No Travel
- 35 <= wind < 45 and load > 40,000 -> Severe
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from planner.domain.models import RiskAssessment, RiskLevel, WeatherSample


@dataclass(frozen=True, slots=True)
class Threshold:
    """A value at/above (or strictly above) which ``level`` applies."""

    value: float
    level: RiskLevel
    inclusive: bool = True

    def reached_by(self, measurement: float) -> bool:
        return measurement >= self.value if self.inclusive else measurement > self.value


WIND_THRESHOLDS_MPH: tuple[Threshold, ...] = (
    Threshold(25, RiskLevel.MODERATE),
    Threshold(35, RiskLevel.HIGH),
    Threshold(45, RiskLevel.SEVERE),
    Threshold(55, RiskLevel.NO_TRAVEL),
)

RAIN_THRESHOLDS_IN_HR: tuple[Threshold, ...] = (
    Threshold(0.10, RiskLevel.MODERATE),
    Threshold(0.25, RiskLevel.HIGH),
    Threshold(0.50, RiskLevel.SEVERE),
    Threshold(1.00, RiskLevel.NO_TRAVEL, inclusive=False),
)

SNOW_THRESHOLDS_IN_HR: tuple[Threshold, ...] = (
    Threshold(0.5, RiskLevel.MODERATE),
    Threshold(1.0, RiskLevel.HIGH),
    Threshold(2.0, RiskLevel.SEVERE),
    Threshold(3.0, RiskLevel.NO_TRAVEL, inclusive=False),
)

# Load rules
HEAVY_LOAD_NO_TRAVEL_LB = 30_000  # with wind in the Severe band
HEAVY_LOAD_SEVERE_LB = 40_000  # with wind in the High band


def classify(measurement: float, thresholds: Sequence[Threshold]) -> RiskLevel:
    """Return the highest level whose threshold ``measurement`` reaches."""
    level = RiskLevel.LOW
    for threshold in thresholds:
        if threshold.reached_by(measurement):
            level = threshold.level
    return level


def classify_wind(wind_mph: float) -> RiskLevel:
    return classify(wind_mph, WIND_THRESHOLDS_MPH)


def classify_rain(rain_in_hr: float) -> RiskLevel:
    return classify(rain_in_hr, RAIN_THRESHOLDS_IN_HR)


def classify_snow(snow_in_hr: float) -> RiskLevel:
    return classify(snow_in_hr, SNOW_THRESHOLDS_IN_HR)


def load_rule_level(wind_mph: float, load_lb: float) -> RiskLevel:
    """Risk floor imposed by wind *combined with* the truck's load.

    Returns ``LOW`` when no load rule applies. Wind >= 55 is No Travel for any
    load and is already covered by ``classify_wind``.
    """
    wind_band = classify_wind(wind_mph)
    if wind_band is RiskLevel.SEVERE and load_lb > HEAVY_LOAD_NO_TRAVEL_LB:
        return RiskLevel.NO_TRAVEL
    if wind_band is RiskLevel.HIGH and load_lb > HEAVY_LOAD_SEVERE_LB:
        return RiskLevel.SEVERE
    return RiskLevel.LOW


def assess(weather: WeatherSample, load_lb: float) -> RiskAssessment:
    """Classify each condition, take the worst, then apply load rules."""
    wind = classify_wind(weather.wind_mph)
    rain = classify_rain(weather.rain_in_hr)
    snow = classify_snow(weather.snow_in_hr)
    load = load_rule_level(weather.wind_mph, load_lb)

    level = max(wind, rain, snow, load)
    return RiskAssessment(
        level=level, reason=_reason(weather, load_lb, level, wind, rain, snow, load)
    )


def _reason(
    weather: WeatherSample,
    load_lb: float,
    level: RiskLevel,
    wind: RiskLevel,
    rain: RiskLevel,
    snow: RiskLevel,
    load: RiskLevel,
) -> str:
    wind_text = f"Wind {format_number(weather.wind_mph, 2)} mph"
    if level is RiskLevel.LOW:
        return f"{wind_text}, no significant precipitation (Low)"

    drivers: list[str] = []
    if load == level:
        drivers.append(f"{wind_text} with {load_lb:,.0f} lb load")
    elif wind == level:
        drivers.append(wind_text)
    if rain == level:
        drivers.append(f"Rain {format_number(weather.rain_in_hr, 3)} in/hr")
    if snow == level:
        drivers.append(f"Snow {format_number(weather.snow_in_hr, 3)} in/hr")
    return f"{' + '.join(drivers)} ({level.label})"


def format_number(value: float, max_decimals: int) -> str:
    """Trim trailing zeros so the shown value matches the classified value."""
    text = f"{value:.{max_decimals}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in {"-0", ""} else text
