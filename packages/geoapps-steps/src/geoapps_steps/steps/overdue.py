"""The Watchlist's third alert (#102): a monitored source that has gone too long without a clear look."""

from datetime import UTC, date, datetime, timedelta

from pydantic import BaseModel, Field

from geoapps_db import repo
from geoapps_steps.registry import StepContext, etl


class OverdueParams(BaseModel):
    # the window holds the spell without looks too, so for looks every τ days o peaks at
    # window / 4τ: over 90 days a source seen every 8 days or more would never reach 3
    window_days: int = Field(
        default=365,
        ge=1,
        le=3700,
        description="Days over which a source's clear revisit is taken; one seen every τ days "
        "can only alert when this is over 12 τ",
    )
    end: date | None = Field(
        default=None, description="Check as of the start of this day, UTC; now when left out"
    )


@etl(
    name="check_overdue",
    params=OverdueParams,
    writes=("notify.alert", "notify.outbox"),
    version="0.1.0",
    # after the daily `coverage` run (05:00), whose counts it reads
    schedule="0 6 * * *",
)
def check_overdue(p: OverdueParams, ctx: StepContext) -> dict:
    """Alert the watches over every monitored source that is overdue, or whose target is broken."""
    s = ctx.session
    end = datetime.now(UTC) if p.end is None else repo.midnight(p.end)
    states = repo.source_states(
        s, list(repo.monitored_sources(s)), end - timedelta(days=p.window_days), end
    )
    raised = repo.raise_monitoring_alerts(s, states)
    ctx.info(f"{len(states)} monitored sources, {raised} new alerts")
    return {"sources": len(states), "raised": raised}
