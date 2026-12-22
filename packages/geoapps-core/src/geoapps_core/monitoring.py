"""Whether monitoring keeps up with a source: how overdue its next clear look is (#102).

For a source k with clear revisit τ̄_k and its last valid look at t_k, at the time t₁:

    o_k = (t₁ − t_k) / τ̄_k

where looks are a Poisson process, so a gap this long happens by chance with probability
exp(−o_k). The ratio adapts to each place, so it never flags one that is always badly covered; a
target ("a clear look every N days") does.
"""

from datetime import datetime, timedelta

from geoapps_core.coverage import chance_of_look

OVERDUE_FROM = 2.0  # marked in the Explorer: exp(−2) ≈ 14 % by chance
ALERT_FROM = 3.0  # raises a Watchlist alert: exp(−3) ≈ 5 % by chance
NEXT_DAYS = 14.0  # how far ahead a free look is waited for: about a tasking request's own delay


def overdue(last_valid: datetime, revisit_days: float, t1: datetime) -> float:
    """o = (t₁ − t_k) / τ̄: the days since the last valid look, over the clear revisit."""
    return (t1 - last_valid) / timedelta(days=revisit_days)


def target_broken(last_valid: datetime, target_days: float, t1: datetime) -> bool:
    """Whether more than ``target_days`` have passed since the last valid look."""
    return t1 - last_valid > timedelta(days=target_days)


def no_free_look(free_revisit_days: float | None, days: float = NEXT_DAYS) -> float:
    """exp(−d / τ̄_free): the chance that no sensor monitoring a source gets a clear look in time.

    ``free_revisit_days`` is None when none monitors it, or none ever saw it clear: the chance is 1.
    """
    return 1.0 - chance_of_look(days, free_revisit_days)


def tasking_priority(o: float, free_revisit_days: float | None, *, weight: float = 1.0) -> float:
    """π = w · o · exp(−d / τ̄_free): high where a source is overdue and no free look is coming."""
    return weight * o * no_free_look(free_revisit_days)
