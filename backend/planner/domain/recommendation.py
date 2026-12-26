"""Route summaries, ranking and the human-readable recommendation (pure).

Ranking key (spec + D5):
    (has_no_travel, severe_mi, high_mi, avg_risk, duration_min)

The reason is built from the criteria in that order, e.g.
"Fewest severe miles (0), then fewest high miles (50 vs 75/100)".
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from statistics import fmean

from planner.domain.models import (
    AssessedCheckpoint,
    AssessedRoute,
    Recommendation,
    RiskLevel,
    RouteSummary,
)
from planner.domain.risk import format_number

ALL_UNSAFE_NOTICE = "No fully safe route — consider delaying departure."


def summarize(checkpoints: Sequence[AssessedCheckpoint]) -> RouteSummary:
    """Mileage at each risk band plus average and worst risk.

    Values are rounded here (0.1 mi, 0.01 score) so that ranking compares
    exactly what the user sees; otherwise 49.99999 vs 50.0 could decide a
    "tie" the UI shows as equal.
    """
    if not checkpoints:
        raise ValueError("cannot summarize a route without checkpoints")

    def miles(predicate: Callable[[RiskLevel], bool]) -> float:
        return round(
            sum(cp.checkpoint.represented_mi for cp in checkpoints if predicate(cp.risk.level)), 1
        )

    levels = [cp.risk.level for cp in checkpoints]
    return RouteSummary(
        severe_mi=miles(lambda lvl: lvl >= RiskLevel.SEVERE),  # D4: includes No Travel
        high_mi=miles(lambda lvl: lvl is RiskLevel.HIGH),
        no_travel_mi=miles(lambda lvl: lvl is RiskLevel.NO_TRAVEL),
        avg_risk=round(fmean(int(lvl) for lvl in levels), 2),
        worst=max(levels),
    )


@dataclass(frozen=True, slots=True)
class Criterion:
    label: str
    key: Callable[[AssessedRoute], float]
    fmt: Callable[[float], str]


def format_duration(minutes: float) -> str:
    total = round(minutes)
    hours, mins = divmod(total, 60)
    return f"{hours}h {mins:02d}m" if hours else f"{mins}m"


CRITERIA: tuple[Criterion, ...] = (
    Criterion("fewest severe miles", lambda r: r.summary.severe_mi, lambda v: format_number(v, 1)),
    Criterion("fewest high miles", lambda r: r.summary.high_mi, lambda v: format_number(v, 1)),
    Criterion("lowest average risk", lambda r: r.summary.avg_risk, lambda v: f"{v:.2f}"),
    Criterion("shortest duration", lambda r: round(r.route.duration_min), format_duration),
)


def rank(routes: Sequence[AssessedRoute]) -> list[AssessedRoute]:
    return sorted(
        routes,
        key=lambda r: (r.summary.has_no_travel, *(c.key(r) for c in CRITERIA), r.id),
    )


def recommend(routes: Sequence[AssessedRoute]) -> Recommendation:
    if not routes:
        raise ValueError("cannot recommend from zero routes")

    ranked = rank(routes)
    winner = ranked[0]
    all_unsafe = all(r.summary.has_no_travel for r in routes)

    if len(ranked) == 1:
        summary = winner.summary
        reason = (
            f"Only route found: {format_number(summary.severe_mi, 1)} severe mi, "
            f"{format_number(summary.high_mi, 1)} high mi"
        )
        return Recommendation(route_id=winner.id, reason=reason, all_routes_unsafe=all_unsafe)

    phrases: list[str] = []
    remaining = ranked[1:]

    if not winner.summary.has_no_travel:
        blocked = [r for r in remaining if r.summary.has_no_travel]
        if blocked:
            noun = "route has" if len(blocked) == 1 else "routes have"
            phrases.append(f"avoids No Travel conditions ({len(blocked)} other {noun} them)")
            remaining = [r for r in remaining if not r.summary.has_no_travel]

    for criterion in CRITERIA:
        if not remaining:
            break
        best = criterion.key(winner)
        beaten = [r for r in remaining if criterion.key(r) > best]
        if beaten:
            others = "/".join(criterion.fmt(criterion.key(r)) for r in beaten)
            phrases.append(f"{criterion.label} ({criterion.fmt(best)} vs {others})")
        else:
            phrases.append(f"{criterion.label} ({criterion.fmt(best)})")
        remaining = [r for r in remaining if criterion.key(r) == best]

    if remaining:
        phrases.append("tied with another route on every criterion")

    reason = ", then ".join(phrases)
    reason = reason[0].upper() + reason[1:]
    return Recommendation(route_id=winner.id, reason=reason, all_routes_unsafe=all_unsafe)
