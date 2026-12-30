"""App 1: detections, the validation queue, verdicts and frozen label sets."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from geoalchemy2 import functions as gf
from sqlalchemy import case, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from geoapps_core import (
    EventKind,
    LabelView,
    Rung,
    Status,
    Verdict,
    confirming_pair,
    get_kind,
    may_give_verdict,
    priority,
    rung_after,
    rungs_from,
    status_after,
)
from geoapps_db.models import (
    Alert,
    Detection,
    DetectionRelation,
    Draft,
    Label,
    LabelSet,
    LabelSetMember,
    Outbox,
    Sensor,
    Watch,
)
from geoapps_db.repo._util import as_geojson, collection, geom, iso, sized

# Queue settings (E5). Hours; tuned per instance later through configuration.
TAU_HOURS = 72.0
LAMBDA_HOURS = 48.0
BETA = 1.0


def _large_enough(size: float | None):
    # a watch with a minimum names its kind, so both sides are in that kind's unit; a size nobody
    # measured passes no minimum above 0
    return or_(Watch.min_size.is_(None), Watch.min_size <= (size or 0.0))


def _would_notify(session: Session, kind: str, geom_expr, size: float | None) -> bool:
    """n_d: would validating this detection fire at least one watch rule?"""
    stmt = select(func.count(Watch.id)).where(
        gf.ST_Intersects(Watch.geom, geom_expr),
        or_(Watch.kind.is_(None), Watch.kind == kind),
        _large_enough(size),
    )
    return (session.scalar(stmt) or 0) > 0


def queue_priority(
    kind: EventKind, marks: dict[str, Any], age_h: float, would_notify: bool
) -> float:
    # π_d = p_d · v_d · g(Ŝ_d) · (1 + β n_d) · u(a_d); an event nobody measured ranks as Ŝ = S_ref
    s_ref = kind.size.typical if kind.size else 1.0
    s = kind.size_of(marks)
    return float(
        priority(
            [marks.get("p", 1.0)],
            [marks.get("viability", 1.0)],
            [s_ref if s is None else s],
            [int(would_notify)],
            [age_h],
            tau=TAU_HOURS,
            lam=LAMBDA_HOURS,
            beta=BETA,
            size_ref=s_ref,
        )[0]
    )


def add_detection(
    session: Session,
    *,
    kind: str,
    geometry: dict[str, Any],
    marks: dict[str, Any],
    observed_at: datetime,
    scene_id: str | None = None,
    origin: dict[str, Any] | None = None,
    sensor_id: int | None = None,
    source_id: int | None = None,
    dataset_id: int | None = None,
    attrs: dict[str, Any] | None = None,
    supersedes_id: int | None = None,
    pixel_size_m: float | None = None,
    run_id: int | None = None,
    now: datetime | None = None,
) -> Detection:
    """Store a detection as a ``predicted`` candidate with its queue priority π_d (E4, E5).

    Marks are validated against the kind's schema first; a bad row is refused (L2).
    The geometry is the kind's outline, or a point when only the location is known.
    """
    event_kind = get_kind(kind)
    if not event_kind.accepts_geometry(geometry.get("type", "")):
        raise ValueError(
            f"{kind} detections are {event_kind.geometry} or Point, not {geometry.get('type')}"
        )
    marks = event_kind.validate_marks(marks)
    geom_expr = geom(geometry)
    if geometry.get("type") in ("Polygon", "MultiPolygon"):
        # provider outlines can self-intersect; keep only the repaired polygonal part
        geom_expr = gf.ST_Multi(gf.ST_CollectionExtract(gf.ST_MakeValid(geom_expr), 3))
    now = now or datetime.now(UTC)
    age_h = max((now - observed_at).total_seconds() / 3600.0, 0.0)
    n_d = _would_notify(session, kind, geom_expr, event_kind.size_of(marks))
    det = Detection(
        kind=kind,
        status=Status.PREDICTED.value,
        rung=Rung.CANDIDATE.value,
        scene_id=scene_id,
        observed_at=observed_at,
        geom=geom_expr,
        origin=geom(origin) if origin else None,
        marks=marks,
        attrs=attrs or {},
        priority=queue_priority(event_kind, marks, age_h, n_d),
        sensor_id=sensor_id,
        source_id=source_id,
        dataset_id=dataset_id,
        supersedes_id=supersedes_id,
        pixel_size_m=pixel_size_m,
        run_id=run_id,
    )
    session.add(det)
    session.flush()
    return det


def _detection_feature(d: Detection, g: dict, sensor: str | None) -> dict[str, Any]:
    return {
        "type": "Feature",
        "id": d.id,
        "geometry": g,
        "properties": {
            "kind": d.kind,
            "status": d.status,
            "rung": d.rung,
            "scene_id": d.scene_id,
            "observed_at": iso(d.observed_at),
            "priority": round(d.priority, 6),
            "sensor": sensor,
            "source_id": d.source_id,
            "event_id": d.event_id,
            "dataset_id": d.dataset_id,
            "pixel_size_m": d.pixel_size_m,
            **d.marks,
            **sized(d.kind, d.marks),
        },
    }


def _select_features():
    return select(Detection, as_geojson(Detection.geom), Sensor.name).outerjoin(
        Sensor, Sensor.id == Detection.sensor_id
    )


def detections_geojson(
    session: Session,
    *,
    status: str | None = None,
    rung: str | None = None,
    kind: str | None = None,
    source_id: int | None = None,
    bbox: tuple[float, float, float, float] | None = None,
    limit: int = 20000,
) -> dict[str, Any]:
    stmt = _select_features().order_by(Detection.observed_at.desc())
    if status:
        stmt = stmt.where(Detection.status == status)
    if rung:
        stmt = stmt.where(Detection.rung == rung)
    if kind:
        stmt = stmt.where(Detection.kind == kind)
    if source_id is not None:
        stmt = stmt.where(Detection.source_id == source_id)
    if bbox:
        stmt = stmt.where(gf.ST_Intersects(Detection.geom, gf.ST_MakeEnvelope(*bbox, 4326)))
    return collection(_detection_feature(*r) for r in session.execute(stmt.limit(limit)).all())


def queue(
    session: Session,
    *,
    kind: str | None = None,
    rung: Rung | str = Rung.CANDIDATE,
    limit: int = 50,
) -> dict[str, Any]:
    """The validation queue, highest priority first, newest on ties.

    ``rung="candidate"`` (the default) lists detections nobody has labelled; ``rung="labelled"``
    lists the second opinions, labelled detections waiting for a verdict that confirms them.
    """
    rung = Rung(rung)
    if rung not in (Rung.CANDIDATE, Rung.LABELLED):
        raise ValueError("the queue holds candidates and second opinions only")
    stmt = (
        _select_features()
        .where(Detection.rung == rung.value)
        .order_by(Detection.priority.desc(), Detection.observed_at.desc(), Detection.id)
    )
    if kind:
        stmt = stmt.where(Detection.kind == kind)
    return collection(_detection_feature(*r) for r in session.execute(stmt.limit(limit)).all())


@dataclass
class VerdictResult:
    label_id: int
    status: str
    alerts_raised: int
    rung: str = Rung.LABELLED.value
    self_confirmed: bool = False


class NotReviewable(ValueError):
    pass


def _outline_iou(session: Session, a_id: int, b_id: int) -> float:
    """IoU(G_a, G_b) of two labels' outlines: the vector form of ``geoapps_core.iou`` (E1).

    Two equal points or lines (no area) overlap fully, so two analysts who both confirm a
    point detection as drawn agree.
    """
    a = select(Label.geom).where(Label.id == a_id).scalar_subquery()
    b = select(Label.geom).where(Label.id == b_id).scalar_subquery()
    union_area = func.ST_Area(func.ST_Union(a, b))
    value = session.scalar(
        select(
            case(
                (union_area > 0, func.ST_Area(func.ST_Intersection(a, b)) / union_area),
                (func.ST_Equals(a, b), 1.0),
                else_=0.0,
            )
        )
    )
    return float(value or 0.0)


def _standing_labels(session: Session, detection_id: int) -> list[Label]:
    """A detection's labels that still count (not retracted), oldest first."""
    return list(
        session.scalars(
            select(Label)
            .where(Label.detection_id == detection_id, Label.retracted_at.is_(None))
            # by id, not created_at: now() is the transaction's start, so a verdict whose
            # transaction began earlier but committed later would sort before its predecessor
            .order_by(Label.id)
        ).all()
    )


def _view(label: Label) -> LabelView:
    return LabelView(verdict=Verdict(label.verdict), analyst=label.analyst)


def _climb(session: Session, det: Detection, *, solo: bool) -> Label | None:
    """Set a detection's status and rung from its standing labels; returns the confirming label.

    Two people's labels that agree confirm it and give its status; otherwise the first standing
    label says what it is. The later label of the agreeing pair is marked self-confirmed when
    both are the same analyst's (solo instance); no other standing label keeps that mark.
    """
    standing = _standing_labels(session, det.id)
    views = [_view(lab) for lab in standing]
    n = len(standing)
    # ious[i][j] = IoU(G_i, G_j), symmetric, only the upper triangle read
    ious = [[1.0] * n for _ in range(n)]
    for j in range(n):
        for i in range(j):
            ious[i][j] = ious[j][i] = _outline_iou(session, standing[i].id, standing[j].id)
    tau = get_kind(det.kind).agreement_iou
    pair = confirming_pair(views, ious, iou_threshold=tau, solo=solo)
    det.rung = rung_after(views, ious, iou_threshold=tau, solo=solo).value
    for lab in standing:
        lab.self_confirmed = False
    if pair is None:
        det.status = (status_after(views[0].verdict) if views else Status.PREDICTED).value
        return None
    i, j = pair
    det.status = status_after(views[j].verdict).value
    confirming = standing[j]
    confirming.self_confirmed = confirming.analyst == standing[i].analyst
    return confirming


def record_verdict(
    session: Session,
    detection_id: int,
    *,
    verdict: Verdict | str,
    analyst: str,
    geometry: dict[str, Any] | None = None,
    note: str | None = None,
    solo: bool = False,
    rechain: bool = True,
) -> VerdictResult:
    """A verdict: label, new rung and status, the source's events and any watch alerts, in one transaction.

    The first verdict makes the detection labelled (E4) and says whether it is a plume. Once two
    people's verdicts agree (both "not a plume", or outlines with IoU ≥ the kind's
    ``agreement_iou``) it is confirmed, with their status; until then it stays labelled,
    waiting for another opinion (#129). A provider's accepted review labels a detection but
    never confirms one. On a team instance each analyst gives one verdict per detection;
    with ``solo=True`` the one person may confirm their own in a separate step, and the label
    is marked self-confirmed. Watch rules fire when a plume is confirmed (G3, G4). The
    analyst's draft of the detection, if any, is discarded. A redraw is stored on the label,
    so the candidate's own outline is kept.

    ``rechain=False`` lets a bulk import rebuild each source's events once at the end.
    """
    verdict = Verdict(verdict)
    det = session.scalar(select(Detection).where(Detection.id == detection_id).with_for_update())
    if det is None:
        raise LookupError(f"detection {detection_id} not found")
    if det.rung in rungs_from(Rung.CONFIRMED):
        raise NotReviewable(f"detection {detection_id} is already {det.rung}")
    if verdict is Verdict.REDRAW and geometry is None:
        raise ValueError("a redraw needs the corrected geometry")
    standing = [_view(lab) for lab in _standing_labels(session, det.id)]
    if not may_give_verdict(standing, analyst, solo=solo):
        raise NotReviewable(
            f"{analyst} has already given a verdict on detection {detection_id}; "
            "a second opinion must come from another analyst"
        )

    old_status = det.status
    label = Label(
        detection_id=det.id,
        scene_id=det.scene_id,
        geom=geom(geometry) if geometry else det.geom,
        verdict=verdict.value,
        analyst=analyst,
        note=note,
    )
    session.add(label)
    session.flush()
    old_rung = det.rung
    _climb(session, det, solo=solo)
    session.execute(delete(Draft).where(Draft.detection_id == det.id, Draft.analyst == analyst))
    session.flush()

    if rechain and det.source_id is not None and det.status != old_status:
        _rechain(session, det.source_id)

    # the rung moved up to confirmed with this verdict, whichever label of the pair it was
    confirmed_now = old_rung not in rungs_from(Rung.CONFIRMED) and det.rung == Rung.CONFIRMED.value
    raised = (
        _raise_alerts(session, det) if confirmed_now and det.status == Status.VALIDATED.value else 0
    )
    return VerdictResult(
        label_id=label.id,
        status=det.status,
        alerts_raised=raised,
        rung=det.rung,
        self_confirmed=label.self_confirmed,
    )


def _rechain(session: Session, source_id: int) -> None:
    from geoapps_db.repo.monitor import rechain_events
    from geoapps_db.repo.ref import refresh_source_seen

    rechain_events(session, source_id)
    refresh_source_seen(session, [source_id])


def retract_verdict(
    session: Session, label_id: int, *, analyst: str, reason: str, solo: bool = False
) -> str:
    """Close a verdict (history kept) and step the detection down its ladder; returns its new rung.

    The label stays, with who retracted it, when and why; the detection's rung and status are
    worked out again from the labels that still stand, so retracting the only verdict returns it
    to candidate and retracting the confirming one returns it to labelled. A published
    detection is refused: it is withdrawn under its kind's publish policy first.
    """
    if not reason:
        raise ValueError("a retraction needs a reason")
    detection_id = session.scalar(select(Label.detection_id).where(Label.id == label_id))
    # the detection is locked before its label, as record_verdict locks it before writing any
    # label, so two retractions on one detection queue up instead of deadlocking
    det = (
        session.get(Detection, detection_id, with_for_update=True)
        if detection_id is not None
        else None
    )
    label = session.get(Label, label_id, with_for_update=True)
    if label is None:
        raise LookupError(f"label {label_id} not found")
    if label.retracted_at is not None:
        raise NotReviewable(f"label {label_id} was already retracted")
    if det is not None and det.rung == Rung.PUBLIC.value:
        raise NotReviewable(f"detection {det.id} is public; withdraw it before retracting")
    label.retracted_at = datetime.now(UTC)
    label.retracted_by = analyst
    label.retraction_reason = reason
    session.flush()
    if det is None:
        return Rung.CANDIDATE.value
    old_status = det.status
    _climb(session, det, solo=solo)
    session.flush()
    if det.source_id is not None and det.status != old_status:
        _rechain(session, det.source_id)
    return det.rung


def save_draft(
    session: Session,
    detection_id: int,
    *,
    analyst: str,
    geometry: dict[str, Any],
    note: str | None = None,
) -> int:
    """Save an analyst's outline of a detection without signing it; one draft per analyst, replaced.

    A draft moves nothing: the detection keeps its rung and status, and nobody else reads it.
    """
    if session.get(Detection, detection_id) is None:
        raise LookupError(f"detection {detection_id} not found")
    draft_id = session.scalar(
        pg_insert(Draft)
        .values(detection_id=detection_id, analyst=analyst, geom=geom(geometry), note=note)
        .on_conflict_do_update(
            index_elements=["detection_id", "analyst"],
            set_={"geom": geom(geometry), "note": note, "updated_at": func.now()},
        )
        .returning(Draft.id)
    )
    assert draft_id is not None  # an upsert always returns its row
    return draft_id


def draft_for(session: Session, detection_id: int, *, analyst: str) -> dict[str, Any] | None:
    """An analyst's own draft of a detection, as a GeoJSON feature, or ``None``."""
    row = session.execute(
        select(Draft, as_geojson(Draft.geom)).where(
            Draft.detection_id == detection_id, Draft.analyst == analyst
        )
    ).first()
    if row is None:
        return None
    d, g = row
    return {
        "type": "Feature",
        "id": d.id,
        "geometry": g,
        "properties": {
            "detection_id": d.detection_id,
            "analyst": d.analyst,
            "note": d.note,
            "updated_at": iso(d.updated_at),
        },
    }


def discard_draft(session: Session, detection_id: int, *, analyst: str) -> bool:
    """Delete an analyst's draft of a detection; drafts are the one thing review deletes."""
    result = session.execute(
        delete(Draft).where(Draft.detection_id == detection_id, Draft.analyst == analyst)
    )
    return bool(getattr(result, "rowcount", 0))


def _raise_alerts(session: Session, det: Detection) -> int:
    """Evaluate watch rules on a confirmed plume; one alert per (watch, detection) (G5, #129)."""
    size = get_kind(det.kind).size_of(det.marks or {})
    watch_ids = session.scalars(
        select(Watch.id).where(
            gf.ST_Intersects(
                Watch.geom, select(Detection.geom).where(Detection.id == det.id).scalar_subquery()
            ),
            or_(Watch.kind.is_(None), Watch.kind == det.kind),
            _large_enough(size),
        )
    ).all()
    raised = 0
    for wid in watch_ids:
        alert_id = session.scalar(
            pg_insert(Alert)
            .values(watch_id=wid, detection_id=det.id)
            .on_conflict_do_nothing(index_elements=["watch_id", "detection_id"])
            .returning(Alert.id)
        )
        if alert_id is not None:
            session.add(
                Outbox(
                    alert_id=alert_id,
                    channel="in_app",
                    payload={"detection_id": det.id, "watch_id": wid},
                )
            )
            raised += 1
    session.flush()
    return raised


def freeze_label_set(
    session: Session,
    name: str,
    *,
    analyst_prefix: str | None = None,
    before: datetime | None = None,
) -> LabelSet:
    """𝓛ₖ = freeze(labels where t ≤ tₖ), optionally only one analyst group (e.g. "provider:")."""
    before = before or datetime.now(UTC)
    # a label retracted after the freeze still stood at it, so the set stays reproducible
    stmt = select(Label.id).where(
        Label.created_at <= before,
        or_(Label.retracted_at.is_(None), Label.retracted_at > before),
    )
    if analyst_prefix:
        stmt = stmt.where(Label.analyst.startswith(analyst_prefix))
    ids = session.scalars(stmt).all()
    ls = LabelSet(
        name=name,
        frozen_at=before,
        filter={"analyst_prefix": analyst_prefix, "before": before.isoformat()},
        n_labels=len(ids),
    )
    session.add(ls)
    session.flush()
    if ids:
        session.execute(
            pg_insert(LabelSetMember), [{"label_set_id": ls.id, "label_id": i} for i in ids]
        )
    return ls


def refresh_imported_detection(
    session: Session,
    detection_id: int,
    *,
    marks: dict[str, Any],
    attrs: dict[str, Any],
    now: datetime | None = None,
) -> bool:
    """A provider revised a record: update a still-predicted detection; returns False once reviewed.

    A reviewed detection is never changed underneath its label; the caller reports it instead.
    """
    det = session.scalar(select(Detection).where(Detection.id == detection_id).with_for_update())
    if det is None:
        raise LookupError(f"detection {detection_id} not found")
    if det.status != Status.PREDICTED.value:
        return False
    kind = get_kind(det.kind)
    det.marks = kind.validate_marks(marks)
    det.attrs = attrs
    age_h = max(((now or datetime.now(UTC)) - det.observed_at).total_seconds() / 3600.0, 0.0)
    det.priority = queue_priority(
        kind,
        det.marks,
        age_h,
        _would_notify(session, det.kind, det.geom, kind.size_of(det.marks)),
    )
    session.flush()
    return True


def detection_attr(session: Session, ids: list[int], key: str) -> dict[int, str | None]:
    """One attribute of many detections, e.g. the provider's ``last_update`` for re-imports."""
    if not ids:
        return {}
    return dict(
        session.execute(
            select(Detection.id, Detection.attrs[key].astext).where(Detection.id.in_(ids))
        ).all()
    )


def relate_detections(
    session: Session,
    a_id: int,
    b_id: int,
    *,
    relation: str,
    method: str,
    score: float | None = None,
    decided_by: str | None = None,
) -> DetectionRelation:
    """Link two detections of one thing without merging them; each keeps its own scale and marks."""
    from geoapps_db.models import RELATIONS

    if relation not in RELATIONS:
        raise ValueError(f"relation must be one of {RELATIONS}")
    existing = session.scalar(
        select(DetectionRelation).where(
            DetectionRelation.a_id == a_id,
            DetectionRelation.b_id == b_id,
            DetectionRelation.relation == relation,
        )
    )
    if existing is not None:
        return existing
    rel = DetectionRelation(
        a_id=a_id, b_id=b_id, relation=relation, method=method, score=score, decided_by=decided_by
    )
    session.add(rel)
    session.flush()
    return rel


def relations_for(session: Session, detection_id: int) -> list[dict[str, Any]]:
    """Every relation a detection takes part in, read from its side (a or b)."""
    rows = session.scalars(
        select(DetectionRelation).where(
            or_(DetectionRelation.a_id == detection_id, DetectionRelation.b_id == detection_id)
        )
    ).all()
    return [
        {
            "id": r.id,
            "relation": r.relation,
            "role": "a" if r.a_id == detection_id else "b",  # in "contains", a is the coarser
            "other_id": r.b_id if r.a_id == detection_id else r.a_id,
            "method": r.method,
            "score": r.score,
            "decided_by": r.decided_by,
        }
        for r in rows
    ]


# ── attaching detections to sources (#8) ─────────────────────────────────────
def _location(detection: type[Detection] = Detection):
    """Where a detection is: its origin when known, else the centre of its outline."""
    return func.coalesce(detection.origin, func.ST_PointOnSurface(detection.geom))


def unattached_detections(
    session: Session, *, kind: str, status: str = "validated"
) -> list[dict[str, Any]]:
    """Detections of ``kind`` with ``status`` and no source yet, oldest first, with where each one is."""
    loc = _location()
    rows = session.execute(
        select(Detection.id, Detection.observed_at, func.ST_X(loc), func.ST_Y(loc))
        .where(Detection.kind == kind, Detection.status == status, Detection.source_id.is_(None))
        .order_by(Detection.observed_at, Detection.id)
    ).all()
    return [{"id": i, "observed_at": t, "lon": x, "lat": y} for i, t, x, y in rows]


def attach_detection(session: Session, detection_id: int, source_id: int) -> None:
    """Give a detection its source; one already attached elsewhere is refused, never moved."""
    det = session.get(Detection, detection_id, with_for_update=True)
    if det is None:
        raise LookupError(f"detection {detection_id} not found")
    if det.source_id not in (None, source_id):
        raise ValueError(f"detection {detection_id} already belongs to source {det.source_id}")
    det.source_id = source_id
    session.flush()
