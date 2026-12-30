"""App 3: watches, alerts and the feedback that flows back into labels."""

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session

from geoapps_core import ALERT_FROM, SAME_PASS, get_kind
from geoapps_db.models import Alert, Detection, Feedback, Outbox, Source, Watch
from geoapps_db.repo._util import as_geojson, collection, geom, iso, sized
from geoapps_db.repo.coverage import SourceState


def create_watch(
    session: Session,
    *,
    owner: str,
    name: str,
    geometry: dict[str, Any],
    kind: str | None = None,
    min_size: float | None = None,
) -> Watch:
    """A watch over an area; ``min_size`` is in its kind's unit, so it needs a kind that has a size."""
    size = None if kind is None else get_kind(kind).size
    if min_size is not None and size is None:
        raise ValueError(
            "a minimum size needs an event kind to give its unit"
            if kind is None
            else f"{kind!r} has no size, so a watch of it takes no minimum"
        )
    watch = Watch(owner=owner, name=name, geom=geom(geometry), kind=kind, min_size=min_size)
    session.add(watch)
    session.flush()
    return watch


def watches_geojson(session: Session, owner: str | None = None) -> dict[str, Any]:
    stmt = select(Watch, as_geojson(Watch.geom))
    if owner:
        stmt = stmt.where(Watch.owner == owner)
    return collection(
        {
            "type": "Feature",
            "id": w.id,
            "geometry": g,
            "properties": {
                "owner": w.owner,
                "name": w.name,
                "kind": w.kind,
                "min_size": w.min_size,
            },
        }
        for w, g in session.execute(stmt).all()
    )


def list_alerts(
    session: Session, owner: str | None = None, limit: int = 200
) -> list[dict[str, Any]]:
    stmt = (
        select(
            Alert,
            Watch.name,
            Watch.owner,
            Detection.kind,
            Detection.marks,
            Detection.observed_at,
            Detection.source_id,
            Source.name,
        )
        .join(Watch, Watch.id == Alert.watch_id)
        .outerjoin(Detection, Detection.id == Alert.detection_id)
        .outerjoin(Source, Source.id == Alert.source_id)
        .order_by(Alert.created_at.desc())
        .limit(limit)
    )
    if owner:
        stmt = stmt.where(Watch.owner == owner)
    return [
        {
            "id": a.id,
            "rule": a.rule,
            "state": a.state,
            "reason": a.reason,
            "created_at": iso(a.created_at),
            "watch": {"id": a.watch_id, "name": wname, "owner": wowner},
            "detection": None
            if a.detection_id is None
            else {
                "id": a.detection_id,
                "kind": kind,
                "observed_at": iso(obs),
                "source_id": source_id,
                **(marks or {}),
                **sized(kind, marks),
            },
            "source": None if a.source_id is None else {"id": a.source_id, "name": source},
            "since": iso(a.since),
            "value": a.value,
        }
        for a, wname, wowner, kind, marks, obs, source_id, source in session.execute(stmt).all()
    ]


def raise_monitoring_alerts(session: Session, states: Mapping[int, SourceState]) -> int:
    """Alert every watch over a source that is overdue from o = 3, or whose target is broken (#102).

    One alert per watch, source and rule for each spell without a clear look; returns how many
    are new. What we learn later may move the start of a spell back, or by seconds (a look we
    hold is not at its catalog scene's time), which is still the same spell.
    """
    raised = 0
    for source_id, state in states.items():
        crossed: list[tuple[str, datetime, float]] = []
        if state.overdue is not None and state.overdue >= ALERT_FROM and state.last_look:
            crossed.append(("overdue", state.last_look.t, state.overdue))
        if state.target_broken and state.target_since and state.target_days:
            crossed.append(("target", state.target_since, state.target_days))
        for rule, since, value in crossed:
            same_spell = exists().where(
                Alert.watch_id == Watch.id,
                Alert.source_id == source_id,
                Alert.rule == rule,
                Alert.since > since - SAME_PASS,
            )
            watch_ids = session.scalars(
                select(Watch.id)
                .join(Source, func.ST_Covers(Watch.geom, Source.geom))
                .where(
                    Source.id == source_id,
                    or_(Watch.kind.is_(None), Watch.kind == Source.event_kind),
                    ~same_spell,
                )
                .order_by(Watch.id)
            ).all()
            for watch_id in watch_ids:
                alert = Alert(
                    watch_id=watch_id, source_id=source_id, rule=rule, since=since, value=value
                )
                session.add(alert)
                session.flush()
                session.add(
                    Outbox(
                        alert_id=alert.id, payload={"source_id": source_id, "watch_id": watch_id}
                    )
                )
                raised += 1
    session.flush()
    return raised


def add_feedback(
    session: Session,
    *,
    author: str,
    about: str,
    about_id: int,
    kind: str,
    body: str | None = None,
    action: str | None = None,
) -> Feedback:
    fb = Feedback(
        author=author, about=about, about_id=about_id, kind=kind, body=body, action=action
    )
    session.add(fb)
    session.flush()
    return fb


def set_alert_state(
    session: Session, alert_id: int, state: str, reason: str | None = None, *, by: str = "system"
) -> Alert:
    """Change an alert's state; a dismissal also becomes feedback, so it can turn into a label."""
    alert = session.get(Alert, alert_id)
    if alert is None:
        raise LookupError(f"alert {alert_id} not found")
    alert.state = state
    alert.reason = reason
    if state == "dismissed":
        add_feedback(
            session,
            author=by,
            about="alert",
            about_id=alert_id,
            kind=reason or "dismissed",
            action="review",
        )
    session.flush()
    return alert


def list_feedback(session: Session, limit: int = 200) -> list[dict[str, Any]]:
    return [
        {
            "id": f.id,
            "author": f.author,
            "about": f.about,
            "about_id": f.about_id,
            "kind": f.kind,
            "body": f.body,
            "action": f.action,
            "created_at": iso(f.created_at),
        }
        for f in session.scalars(select(Feedback).order_by(Feedback.created_at.desc()).limit(limit))
    ]
