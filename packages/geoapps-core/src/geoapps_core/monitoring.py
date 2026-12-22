"""Whether monitoring keeps up with a source: how overdue its next clear look is (#102).

For a source k with clear revisit τ̄_k and its last valid look at t_k, at the time t₁:

    o_k = (t₁ − t_k) / τ̄_k

where looks are a Poisson process, so a gap this long happens by chance with probability
exp(−o_k). The ratio adapts to each place, so it never flags one that is always badly covered; a
target ("a clear look every N days") does.
"""

from datetime import datetime, timedelta

OVERDUE_FROM = 2.0  # marked in the Explorer: exp(−2) ≈ 14 % by chance
ALERT_FROM = 3.0  # raises a Watchlist alert: exp(−3) ≈ 5 % by chance


def overdue(last_valid: datetime, revisit_days: float, t1: datetime) -> float:
    """o = (t₁ − t_k) / τ̄: the days since the last valid look, over the clear revisit."""
    return (t1 - last_valid) / timedelta(days=revisit_days)


def target_broken(last_valid: datetime, target_days: float, t1: datetime) -> bool:
    """Whether more than ``target_days`` have passed since the last valid look."""
    return t1 - last_valid > timedelta(days=target_days)
