"""Locations, observations, events and persistence (data model §6 and §7)."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
from geoalchemy2 import Geometry
from sqlalchemy import cast, delete, func, or_, select, update
from sqlalchemy.orm import Session

from geoapps_core import bounds, chain_by_gap, inverse_variance_mean, persistence_posterior
from geoapps_db.models import (
    Detection,
    Event,
    Location,
    LocationStatus,
    Observation,
    PersistenceEstimate,
    Recipe,
    Run,
)
from geoapps_db.repo._util import geography_at, geom, iso

EVENT_GAP_DAYS = 30.0


def _days(t: datetime) -> float:
    return t.timestamp() / 86400.0


def _from_days(d: float | None) -> datetime | None:
    return None if d is None else datetime.fromtimestamp(d * 86400.0, tz=UTC)


# ── locations ───────────────────────────────────────────────────────────────
def add_location(
    session: Session,
    *,
    name: str,
    area: dict[str, Any],
    by: str,
    source_id: int | None = None,
    facility_id: int | None = None,
    sensors: list[str] | None = None,
    revisit_days: float | None = None,
    status: str = "candidate",
    params: dict[str, Any] | None = None,
) -> Location:
    loc = Location(
        name=name,
        area=geom(area),
        status=status,
        source_id=source_id,
        facility_id=facility_id,
        sensors=sensors or [],
        revisit_days=revisit_days,
        params=params,
    )
    session.add(loc)
    session.flush()
    session.add(LocationStatus(location_id=loc.id, status=status, by=by, reason="created"))
    session.flush()
    return loc


def set_location_status(
    session: Session, location_id: int, status: str, *, by: str, reason: str | None = None
) -> None:
    """Every lifecycle transition is a row, so "when did we stop watching?" is a query."""
    loc = session.get(Location, location_id)
    if loc is None:
        raise LookupError(f"location {location_id} not found")
    loc.status = status
    session.add(LocationStatus(location_id=location_id, status=status, by=by, reason=reason))
    session.flush()


def watched_locations(
    session: Session, *, statuses: tuple[str, ...] = ("monitored",)
) -> list[dict[str, Any]]:
    """The locations a monitoring flow looks at: id, area (GeoJSON), sensors and κ overrides."""
    rows = session.execute(
        select(Location.id, func.ST_AsGeoJSON(Location.area), Location.sensors, Location.params)
        .where(Location.status.in_(statuses))
        .order_by(Location.id)
    ).all()
    return [
        {"id": lid, "area": json.loads(area), "sensors": list(sensors or []), "params": params}
        for lid, area, sensors, params in rows
    ]


def add_observation(
    session: Session,
    *,
    location_id: int,
    observed_at: datetime,
    valid_fraction: float,
    detection_limit: float | None = None,
    pixel_size_m: float | None = None,
    sensor_id: int | None = None,
    scene_id: str | None = None,
    detection_id: int | None = None,
    run_id: int | None = None,
    invalid_reason: str | None = None,
    conditions: dict[str, Any] | None = None,
) -> Observation:
    ob = Observation(
        location_id=location_id,
        observed_at=observed_at,
        valid_fraction=valid_fraction,
        detection_limit=detection_limit,
        pixel_size_m=pixel_size_m,
        sensor_id=sensor_id,
        scene_id=scene_id,
        detection_id=detection_id,
        run_id=run_id,
        invalid_reason=invalid_reason,
        conditions=conditions,
    )
    session.add(ob)
    session.flush()
    return ob


def persistence(
    session: Session,
    location_id: int,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
    min_valid_fraction: float = 0.5,
    threshold: float | None = None,
) -> dict[str, Any]:
    """P(q) | data ~ Beta(1 + N_det, 1 + N_valid − N_det), over the looks able to see size q.

    Without a threshold, every valid look counts, which mixes sensors of very different
    sensitivity; with one, a look counts only if its detection limit L ≤ q (in the kind's
    limit mark), so a site watched by a coarse sensor does not look less persistent.

    Only review decides what a look saw (E4): a look counts as a detection when its plume was
    validated, as clear when it had none or its plume was rejected, and not at all while its
    plume is still predicted (``n_pending``).
    """
    stmt = (
        select(Observation.detection_limit, Detection.status)
        .outerjoin(Detection, Detection.id == Observation.detection_id)
        .where(
            Observation.location_id == location_id,
            Observation.valid_fraction >= min_valid_fraction,
        )
    )
    if start:
        stmt = stmt.where(Observation.observed_at >= start)
    if end:
        stmt = stmt.where(Observation.observed_at < end)
    looks = session.execute(stmt).all()
    if threshold is not None:
        # a look whose detection limit is above the threshold says nothing about snapshots that size
        looks = [
            lk for lk in looks if lk.detection_limit is not None and lk.detection_limit <= threshold
        ]
    n_pending = sum(1 for lk in looks if lk.status == "predicted")
    looks = [lk for lk in looks if lk.status != "predicted"]
    n_valid = len(looks)
    n_det = sum(1 for lk in looks if lk.status == "validated")
    post = persistence_posterior(n_det, n_valid)
    lo, hi = post.ppf([0.05, 0.95])
    return {
        "location_id": location_id,
        "n_valid": n_valid,
        "n_det": n_det,
        "n_pending": n_pending,
        "mean": float(post.mean()),
        "p05": float(lo),
        "p95": float(hi),
        "threshold": threshold,
    }


def source_looks(
    session: Session,
    source_id: int,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
    min_valid_fraction: float = 0.5,
) -> list[dict[str, Any]]:
    """Every look at a source's locations, oldest first: what a persistence fit reads.

    ``valid`` is the look's own verdict (no invalid reason and enough valid area); ``status``
    is what review decided its plume was (``None`` when it found none), and ``marks`` that
    plume's marks. A look whose plume is still ``predicted`` is returned as such: the caller
    leaves it out (E4).
    """
    stmt = (
        select(
            Observation.id,
            Observation.observed_at,
            Observation.valid_fraction,
            Observation.invalid_reason,
            Observation.sensor_id,
            Detection.status,
            Detection.marks,
        )
        .join(Location, Location.id == Observation.location_id)
        .outerjoin(Detection, Detection.id == Observation.detection_id)
        .where(Location.source_id == source_id)
        .order_by(Observation.observed_at, Observation.id)
    )
    if start:
        stmt = stmt.where(Observation.observed_at >= start)
    if end:
        stmt = stmt.where(Observation.observed_at < end)
    return [
        {
            "observation_id": r.id,
            "observed_at": r.observed_at,
            "valid": r.invalid_reason is None and r.valid_fraction >= min_valid_fraction,
            "sensor_id": r.sensor_id,
            "status": r.status,
            "marks": r.marks,
        }
        for r in session.execute(stmt)
    ]


def sources_with_validated(
    session: Session, *, kind: str, start: datetime | None = None, end: datetime | None = None
) -> list[int]:
    """The sources with at least one validated detection of this kind in the period."""
    stmt = select(Detection.source_id).where(
        Detection.kind == kind, Detection.status == "validated", Detection.source_id.is_not(None)
    )
    if start:
        stmt = stmt.where(Detection.observed_at >= start)
    if end:
        stmt = stmt.where(Detection.observed_at < end)
    return sorted({sid for sid in session.scalars(stmt.distinct()) if sid is not None})


# ── events ──────────────────────────────────────────────────────────────────
def rechain_events(
    session: Session,
    source_id: int,
    *,
    gap_days: float = EVENT_GAP_DAYS,
    now: datetime | None = None,
) -> list[int]:
    """Rebuild a source's events from its validated detections and clear looks.

    Events are derived rows: rebuilding them from detections and observations is
    always safe, and keeps one rule for live data, imports and reanalysis.
    """
    now = now or datetime.now(UTC)
    dets = session.execute(
        select(Detection.id, Detection.observed_at, Detection.marks, Detection.kind)
        .where(Detection.source_id == source_id, Detection.status == "validated")
        .order_by(Detection.observed_at, Detection.id)
    ).all()
    # a clear look found nothing, or found a plume that review rejected; a look whose
    # plume is still predicted is undecided and bounds nothing (E4)
    clear = session.scalars(
        select(Observation.observed_at)
        .join(Location, Location.id == Observation.location_id)
        .outerjoin(Detection, Detection.id == Observation.detection_id)
        .where(
            Location.source_id == source_id,
            Observation.valid_fraction >= 0.5,
            or_(Observation.detection_id.is_(None), Detection.status == "rejected"),
        )
    ).all()
    session.execute(delete(Event).where(Event.source_id == source_id))
    session.flush()
    if not dets:
        return []

    t = np.array([_days(d.observed_at) for d in dets])  # (K,) days
    c = np.array([_days(x) for x in clear]) if clear else None  # (C,) days
    idx = chain_by_gap(t, gap_days, c)  # (K,) event index
    ids = []
    # chain indices are a cumulative sum, so the last one is the largest
    for k in range(int(idx[-1]) + 1):
        members = [d for d, i in zip(dets, idx, strict=True) if i == k]
        t_b, t_c = members[0].observed_at, members[-1].observed_at
        t_a, t_d = bounds(_days(t_b), _days(t_c), c)
        q = [m.marks.get("q_kg_h", np.nan) for m in members]
        s = [m.marks.get("q_sigma_kg_h", np.nan) for m in members]
        rate = inverse_variance_mean(np.array(q, dtype=float), np.array(s, dtype=float))
        # closed once a clear look follows it, or once the gap has passed with nothing new
        closed = t_d is not None or (now - t_c) > timedelta(days=gap_days)
        ev = Event(
            kind=members[0].kind,
            source_id=source_id,
            t_a=_from_days(t_a),
            t_b=t_b,
            t_c=t_c,
            t_d=_from_days(t_d),
            status="closed" if closed else "open",
            n_detections=len(members),
            q_mean_kg_h=None if rate is None else round(rate.mean, 1),
            q_sigma_kg_h=None if rate is None or rate.sigma is None else round(rate.sigma, 1),
        )
        session.add(ev)
        session.flush()
        session.execute(
            update(Detection)
            .where(Detection.id.in_([m.id for m in members]))
            .values(event_id=ev.id)
        )
        ids.append(ev.id)
    return ids


def events_for_source(session: Session, source_id: int) -> list[dict[str, Any]]:
    from geoapps_db.repo.ref import event_dict

    return [
        event_dict(e)
        for e in session.scalars(
            select(Event).where(Event.source_id == source_id).order_by(Event.t_b)
        )
    ]


def list_events(
    session: Session, *, status: str | None = None, limit: int = 500
) -> list[dict[str, Any]]:
    from geoapps_db.repo.ref import event_dict

    stmt = select(Event).order_by(Event.t_c.desc()).limit(limit)
    if status:
        stmt = stmt.where(Event.status == status)
    return [
        {**event_dict(e), "source_id": e.source_id, "kind": e.kind} for e in session.scalars(stmt)
    ]


def area_around(session: Session, *, lon: float, lat: float, radius_m: float) -> dict[str, Any]:
    """A polygon of radius ``radius_m`` metres around (lon, lat), as GeoJSON, for a new location."""
    here = geography_at(lon, lat)
    area = func.ST_AsGeoJSON(cast(func.ST_Buffer(here, radius_m), Geometry))
    return json.loads(session.scalar(select(area)))


def scene_recorded(session: Session, *, scene_id: str, recipe_hash: str) -> bool:
    """Whether a run of this recipe already recorded this scene (``versions["scene_id"]``),
    looks or none, so a rerun is a no-op."""
    stmt = (
        select(Run.id)
        .join(Recipe, Recipe.id == Run.recipe_id)
        .where(Run.versions["scene_id"].astext == scene_id, Recipe.content_hash == recipe_hash)
        .limit(1)
    )
    return session.scalar(stmt) is not None


# ── persistence fits (monitor.persistence_estimate) ───────────────────────────
def add_persistence_estimate(
    session: Session,
    *,
    source_id: int,
    period_start: datetime,
    period_end: datetime,
    model_version_id: int,
    pi_on: float,
    n_looks: int,
    n_valid: int,
    pi_on_lo: float | None = None,
    pi_on_hi: float | None = None,
    run_id: int | None = None,
    params: dict[str, Any] | None = None,
) -> PersistenceEstimate:
    """Store one fit of π_on; a second fit of the same source, period and model version is refused."""
    estimate = PersistenceEstimate(
        source_id=source_id,
        period_start=period_start,
        period_end=period_end,
        model_version_id=model_version_id,
        run_id=run_id,
        pi_on=pi_on,
        pi_on_lo=pi_on_lo,
        pi_on_hi=pi_on_hi,
        n_looks=n_looks,
        n_valid=n_valid,
        params=params or {},
    )
    session.add(estimate)
    session.flush()
    return estimate


def persistence_estimates(session: Session, source_id: int) -> list[dict[str, Any]]:
    """Every stored fit for a source, newest period first."""
    rows = session.scalars(
        select(PersistenceEstimate)
        .where(PersistenceEstimate.source_id == source_id)
        .order_by(PersistenceEstimate.period_end.desc(), PersistenceEstimate.id.desc())
    )
    return [
        {
            "id": e.id,
            "period_start": iso(e.period_start),
            "period_end": iso(e.period_end),
            "model_version_id": e.model_version_id,
            "run_id": e.run_id,
            "pi_on": e.pi_on,
            "pi_on_lo": e.pi_on_lo,
            "pi_on_hi": e.pi_on_hi,
            "n_looks": e.n_looks,
            "n_valid": e.n_valid,
            "params": e.params,
        }
        for e in rows
    ]
