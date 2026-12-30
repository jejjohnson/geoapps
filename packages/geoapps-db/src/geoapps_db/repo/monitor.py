"""Locations, observations, events and persistence (data model §6 and §7)."""

import json
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
from geoalchemy2 import Geography, Geometry
from sqlalchemy import and_, cast, delete, func, or_, select, update
from sqlalchemy.orm import Session

from geoapps_core import (
    bounds,
    chain_by_gap,
    get_kind,
    inverse_variance_mean,
    persistence_posterior,
)
from geoapps_db.models import (
    CoverageExtent,
    Detection,
    Event,
    Location,
    LocationStatus,
    Observation,
    PersistenceEstimate,
    Recipe,
    Run,
    Source,
    SourceMove,
)
from geoapps_db.repo._util import geography_at, geom, iso, point

EVENT_GAP_DAYS = 30.0
MIN_VALID_FRACTION = 0.5  # of a look's ground, for the look to count as clear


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
    radius_m: float | None = None,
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
        radius_m=radius_m,
        params=params,
    )
    session.add(loc)
    session.flush()
    session.add(LocationStatus(location_id=loc.id, status=status, by=by, reason="created"))
    session.flush()
    return loc


def find_location(session: Session, location_id: int) -> Location:
    loc = session.get(Location, location_id)
    if loc is None:
        raise LookupError(f"location {location_id} not found")
    return loc


def set_location_status(
    session: Session, location_id: int, status: str, *, by: str, reason: str | None = None
) -> None:
    """Every lifecycle transition is a row, so "when did we stop watching?" is a query."""
    loc = find_location(session, location_id)
    loc.status = status
    session.add(LocationStatus(location_id=location_id, status=status, by=by, reason=reason))
    session.flush()


def switch_sensor(
    session: Session, location_id: int, sensor: str, *, on: bool, by: str
) -> Location:
    """Start or stop monitoring a location with a sensor; the switch is a row of its history."""
    loc = find_location(session, location_id)
    if (sensor in loc.sensors) != on:
        # a new list: SQLAlchemy does not see a change inside the old one
        loc.sensors = [*loc.sensors, sensor] if on else [s for s in loc.sensors if s != sensor]
        reason = f"{sensor} switched {'on' if on else 'off'}"
        session.add(LocationStatus(location_id=loc.id, status=loc.status, by=by, reason=reason))
        session.flush()
    return loc


def add_point(
    session: Session,
    source_id: int,
    *,
    by: str,
    radius_m: float = 5_000.0,
    sensors: list[str] | None = None,
    status: str = "candidate",
) -> Location:
    """A point location: a buffer of ``radius_m`` metres around one source, the close look at it.

    The radius is kept, so ``move_source`` redraws the polygon when the source moves; 5 km is
    also the crop for its scenes.
    """
    src = session.get(Source, source_id)
    if src is None:
        raise LookupError(f"source {source_id} not found")
    lon, lat = _lon_lat(session, source_id)
    area = area_around(session, lon=lon, lat=lat, radius_m=radius_m)
    return add_location(
        session,
        name=src.name,
        area=area,
        by=by,
        source_id=source_id,
        sensors=sensors,
        radius_m=radius_m,
        status=status,
    )


def move_source(
    session: Session, source_id: int, *, lon: float, lat: float, by: str, reason: str | None = None
) -> list[int]:
    """Move a source to (lon, lat), and its points with it; returns the points redrawn.

    The move is a ``ref.source_move`` row (from where to where, by whom, why), whether or not
    the source has a point. Each redrawn point also gets a status row (its status unchanged), so
    its history says when its polygon changed; the old polygon is the old position and its
    radius.
    """
    if session.get(Source, source_id) is None:
        raise LookupError(f"source {source_id} not found")
    old_lon, old_lat = _lon_lat(session, source_id)
    session.add(
        SourceMove(
            source_id=source_id,
            from_geom=geom(point(old_lon, old_lat)),
            to_geom=geom(point(lon, lat)),
            by=by,
            reason=reason,
        )
    )
    session.execute(update(Source).where(Source.id == source_id).values(geom=geom(point(lon, lat))))
    points = session.scalars(
        select(Location)
        .where(Location.source_id == source_id, Location.radius_m.is_not(None))
        .order_by(Location.id)
    ).all()
    note = f"moved with its source from ({old_lon:.6f}, {old_lat:.6f}) to ({lon:.6f}, {lat:.6f})"
    for loc in points:
        radius_m = loc.radius_m or 0.0
        loc.area = geom(area_around(session, lon=lon, lat=lat, radius_m=radius_m))
        set_location_status(
            session, loc.id, loc.status, by=by, reason=f"{note}: {reason}" if reason else note
        )
    # the catalogs were searched over the old ground, not here
    session.execute(
        delete(CoverageExtent).where(CoverageExtent.location_id.in_([loc.id for loc in points]))
    )
    return [loc.id for loc in points]


def _lon_lat(session: Session, source_id: int) -> tuple[float, float]:
    stmt = select(func.ST_X(Source.geom), func.ST_Y(Source.geom)).where(Source.id == source_id)
    lon, lat = session.execute(stmt).one()
    return float(lon), float(lat)


def _contains_source(source_geom):
    # a source sits in its own points and in every area (a location with no source) covering it;
    # another source's point is that source's close look, not this one's
    return or_(
        Location.source_id == Source.id,
        and_(Location.source_id.is_(None), func.ST_Covers(Location.area, source_geom)),
    )


def sources_in_location(
    session: Session, location_id: int, *, event_kind: str | None = None
) -> list[int]:
    """The sources a look at this location looks at: a point's own source, or every source inside an area."""
    stmt = (
        select(Source.id)
        .join(Location, _contains_source(Source.geom))
        .where(Location.id == location_id)
        .order_by(Source.id)
    )
    if event_kind is not None:
        stmt = stmt.where(Source.event_kind == event_kind)
    return list(session.scalars(stmt))


def source_sensors(
    session: Session, source_id: int, *, statuses: tuple[str, ...] = ("monitored",)
) -> set[str]:
    """The sensors monitoring a source: the union of ``sensors`` over the locations containing it.

    Pad 7 gets EMIT through its basin and Sentinel-2 through its own point.
    """
    rows = session.scalars(
        select(Location.sensors)
        .join(Source, _contains_source(Source.geom))
        .where(Source.id == source_id, Location.status.in_(statuses))
    )
    return {sensor for sensors in rows for sensor in sensors or []}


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
    source_id: int | None = None,
    detection_limit: float | None = None,
    pixel_size_m: float | None = None,
    sensor_id: int | None = None,
    scene_id: str | None = None,
    detection_id: int | None = None,
    run_id: int | None = None,
    invalid_reason: str | None = None,
    conditions: dict[str, Any] | None = None,
) -> Observation:
    """One look at a location, at ``source_id`` when it names one (a point's, or one under an area)."""
    ob = Observation(
        location_id=location_id,
        source_id=source_id,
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
    # what its catalog scene had us expect, kept beside what the look showed (#97)
    from geoapps_db.repo.coverage import record_look_estimates

    record_look_estimates(session, ob.id)
    return ob


# why a look at a source inside an area cannot count as clear: the scene said how the area looked,
# not how the source did
UNSEEN_AT_SOURCE = "not read at the source"


def add_looks(
    session: Session,
    *,
    location_id: int,
    event_kind: str,
    observed_at: datetime,
    valid_fraction: float,
    invalid_reason: str | None = None,
    detection_ids: list[int] | None = None,
    at_sources: dict[int, tuple[float, str | None]] | None = None,
    attach_radius_m: float = 500.0,
    **look: Any,
) -> list[Observation]:
    """A look at a location, recorded as a look at each source of ``event_kind`` it holds.

    A point's look is a look at its source. An area keeps a look of its own (``source_id``
    None, with its first plume), which its persistence counts, and gets a look at each source
    inside it. Each plume goes to the look at the source nearest its origin (its outline's
    centroid when it has none) within ``attach_radius_m``, the radius ``attach_sources``
    attaches by, so a plume at one pad is not a detection at its neighbours, and one far from
    every source stays the area's alone. A look names one plume, the first.

    How well a source was seen is ``at_sources[source_id]`` (valid fraction, invalid reason)
    when the chain read it, and a source it leaves out was not seen (no look, unless a plume
    came from it). Without ``at_sources``, a source looks as the area did when the whole area
    was usable or a plume came from it; otherwise its look is recorded unusable
    (``UNSEEN_AT_SOURCE``), since it may sit in the part the scene did not see. A source seen
    through its point and its area in one scene gets a look from each, so each location keeps
    its own history; ``source_looks`` and ``rechain_events`` count that scene once.
    """
    loc = session.get(Location, location_id)
    if loc is None:
        raise LookupError(f"location {location_id} not found")
    sources = sources_in_location(session, location_id, event_kind=event_kind)
    plume_at: dict[int | None, int] = {}
    for detection_id in detection_ids or []:
        plume_at.setdefault(
            _nearest_of(session, detection_id, sources, attach_radius_m), detection_id
        )

    def record(source_id: int | None, fraction: float, reason: str | None, plume: int | None):
        return add_observation(
            session,
            location_id=location_id,
            source_id=source_id,
            observed_at=observed_at,
            valid_fraction=fraction,
            invalid_reason=reason,
            detection_id=plume,
            **look,
        )

    first_plume = detection_ids[0] if detection_ids else None
    if loc.source_id is not None:
        # a point: its look is its source's look
        return [record(loc.source_id, valid_fraction, invalid_reason, first_plume)]
    looks = [record(None, valid_fraction, invalid_reason, first_plume)]
    whole_area_usable = invalid_reason is None and valid_fraction >= 1.0
    for source_id in sources:
        plume = plume_at.get(source_id)
        if at_sources is not None and source_id in at_sources:
            fraction, reason = at_sources[source_id]
        elif plume is not None or (at_sources is None and whole_area_usable):
            fraction, reason = valid_fraction, invalid_reason
        elif at_sources is None:
            fraction, reason = 0.0, UNSEEN_AT_SOURCE
        else:
            continue
        looks.append(record(source_id, fraction, reason, plume))
    return looks


def _nearest_of(
    session: Session, detection_id: int, source_ids: list[int], radius_m: float
) -> int | None:
    """The source of ``source_ids`` nearest a detection's origin (or its outline's centroid)
    within ``radius_m``, if any."""
    where = select(func.coalesce(Detection.origin, func.ST_Centroid(Detection.geom))).where(
        Detection.id == detection_id
    )
    here = cast(where.scalar_subquery(), Geography)
    stmt = (
        select(Source.id)
        .where(
            Source.id.in_(source_ids),
            func.ST_DWithin(cast(Source.geom, Geography), here, radius_m),
        )
        .order_by(func.ST_Distance(cast(Source.geom, Geography), here), Source.id)
        .limit(1)
    )
    return session.scalar(stmt)


def persistence(
    session: Session,
    location_id: int,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
    min_valid_fraction: float = MIN_VALID_FRACTION,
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
        select(
            Observation.id,
            Observation.scene_id,
            Observation.sensor_id,
            Observation.observed_at,
            Observation.detection_limit,
            Detection.status,
        )
        .join(Location, Location.id == Observation.location_id)
        .outerjoin(Detection, Detection.id == Observation.detection_id)
        .where(
            Observation.location_id == location_id,
            # the location's own looks: an area's (no source) or a point's at its source, never
            # an area's looks at the sources inside it, which say how one source was seen
            or_(
                Observation.source_id.is_(None),
                Observation.source_id == Location.source_id,
            ),
            Observation.valid_fraction >= min_valid_fraction,
        )
    )
    if start:
        stmt = stmt.where(Observation.observed_at >= start)
    if end:
        stmt = stmt.where(Observation.observed_at < end)
    looks = session.execute(stmt).all()
    if threshold is not None:
        # a look whose detection limit is above the threshold says nothing about snapshots that
        # size; dropped before a scene's looks are merged, so it cannot stand for the scene
        looks = [
            lk for lk in looks if lk.detection_limit is not None and lk.detection_limit <= threshold
        ]
    looks = _one_per_scene(looks)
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


# what a look at an area saw, from its looks at the sources inside: a plume anywhere wins
_SAW = {"validated": 3, "predicted": 2, "rejected": 1, None: 0}


def _rank(row: Any) -> tuple[int, bool, float]:
    # what the look saw first, then whether it was usable, then how much of it was valid
    usable = getattr(row, "invalid_reason", None) is None
    return (_SAW.get(row.status, 0), usable, getattr(row, "valid_fraction", 1.0))


def _one_per_scene(rows: Sequence[Any]) -> list[Any]:
    """Looks from one scene, as one look (#95), whatever the rows were selected by.

    A scene over an area records a look at each source inside it, and a source seen through its
    point and its area gets a look from each: a location's or a source's history counts the
    scene once, as a detection when any of its looks had a validated plume, pending when any
    had a predicted one, and clear otherwise; among looks that saw the same, a usable one (no
    invalid reason, the most valid area) stands for the scene. A scene is its id, sensor and
    time, so looks recorded without a scene id group by sensor and time.
    """
    by_scene: dict[Any, Any] = {}
    for row in rows:
        key = (row.scene_id, row.sensor_id, row.observed_at)
        kept = by_scene.get(key)
        if kept is None or _rank(row) > _rank(kept):
            by_scene[key] = row
    return list(by_scene.values())


def source_looks(
    session: Session,
    source_id: int,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
    min_valid_fraction: float = MIN_VALID_FRACTION,
) -> list[dict[str, Any]]:
    """Every look at a source, oldest first: what a persistence fit reads.

    A look is at the source when it names it (a point's look, or one of an area's looks), or,
    when it names no source, when its location is the source's point (looks recorded before
    looks named their source), so a source has the same looks through a point or an area.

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
            Observation.scene_id,
            Detection.status,
            Detection.marks,
        )
        .join(Location, Location.id == Observation.location_id)
        .outerjoin(Detection, Detection.id == Observation.detection_id)
        .where(_looks_at(source_id))
        .order_by(Observation.observed_at, Observation.id)
    )
    if start:
        stmt = stmt.where(Observation.observed_at >= start)
    if end:
        stmt = stmt.where(Observation.observed_at < end)
    looks = sorted(_one_per_scene(session.execute(stmt).all()), key=lambda r: (r.observed_at, r.id))
    return [
        {
            "observation_id": r.id,
            "observed_at": r.observed_at,
            "valid": r.invalid_reason is None and r.valid_fraction >= min_valid_fraction,
            "sensor_id": r.sensor_id,
            "status": r.status,
            "marks": r.marks,
        }
        for r in looks
    ]


def _looks_at(source_id: int):
    # a look names its source; one that names none is its location's, when that is a point
    return or_(
        Observation.source_id == source_id,
        and_(Observation.source_id.is_(None), Location.source_id == source_id),
    )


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
    looks = session.execute(
        select(
            Observation.id,
            Observation.scene_id,
            Observation.sensor_id,
            Observation.observed_at,
            Detection.status,
        )
        .join(Location, Location.id == Observation.location_id)
        .outerjoin(Detection, Detection.id == Observation.detection_id)
        .where(_looks_at(source_id), Observation.valid_fraction >= MIN_VALID_FRACTION)
    ).all()
    clear = [
        lk.observed_at
        for lk in _one_per_scene(looks)
        if lk.status is None or lk.status == "rejected"
    ]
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
        kind = get_kind(members[0].kind)
        # float arrays, where a size or σ nobody gave (None) is NaN
        s = np.array([kind.size_of(m.marks) for m in members], dtype=float)  # (Kₖ,)
        sigma = np.array([kind.size_sigma_of(m.marks) for m in members], dtype=float)  # (Kₖ,)
        mean = inverse_variance_mean(s, sigma)
        digits = kind.size.digits + 1 if kind.size else 0  # one more than is shown
        # closed once a clear look follows it, or once the gap has passed with nothing new
        closed = t_d is not None or (now - t_c) > timedelta(days=gap_days)
        ev = Event(
            kind=kind.name,
            source_id=source_id,
            t_a=_from_days(t_a),
            t_b=t_b,
            t_c=t_c,
            t_d=_from_days(t_d),
            status="closed" if closed else "open",
            n_detections=len(members),
            size_mean=None if mean is None else round(mean.mean, digits),
            size_sigma=None if mean is None or mean.sigma is None else round(mean.sigma, digits),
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
    return [{**event_dict(e), "source_id": e.source_id} for e in session.scalars(stmt)]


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
