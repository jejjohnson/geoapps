"""Labeller (campaign phase 1, workstream E): the validation queue and verdicts."""

from typing import Annotated, cast

from fastapi import APIRouter, HTTPException, Query

from geoapps_api import schemas as S
from geoapps_api.deps import DB, Cfg, User, parse_bbox
from geoapps_db import repo

router = APIRouter(tags=["label"])


@router.get("/api/detections", response_model=S.FeatureCollection)
def detections(
    session: DB,
    status: Annotated[str | None, Query(pattern="^(predicted|validated|rejected)$")] = None,
    rung: Annotated[str | None, Query(pattern="^(candidate|labelled|confirmed|public)$")] = None,
    kind: str | None = None,
    source_id: int | None = None,
    bbox: str | None = None,
    limit: Annotated[int, Query(ge=1, le=50000)] = 20000,
):
    return repo.detections_geojson(
        session,
        status=status,
        rung=rung,
        kind=kind,
        source_id=source_id,
        bbox=parse_bbox(bbox),
        limit=limit,
    )


@router.get("/api/queue", response_model=S.FeatureCollection)
def validation_queue(
    session: DB,
    kind: str | None = None,
    rung: Annotated[str, Query(pattern="^(candidate|labelled)$")] = "candidate",
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
):
    """Candidates to label, or (``rung=labelled``) labelled detections waiting for a second opinion."""
    return repo.queue(session, kind=kind, rung=rung, limit=limit)


@router.post("/api/detections/{detection_id}/verdict", response_model=S.VerdictOut)
def verdict(detection_id: int, body: S.VerdictIn, session: DB, user: User, cfg: Cfg):
    try:
        res = repo.record_verdict(
            session,
            detection_id,
            verdict=body.verdict,
            analyst=user,
            geometry=body.geometry,
            note=body.note,
            solo=cfg.solo,
        )
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from None
    except repo.NotReviewable as exc:
        raise HTTPException(409, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    return S.VerdictOut(
        label_id=res.label_id,
        status=cast(S.StatusName, res.status),
        rung=cast(S.RungName, res.rung),
        self_confirmed=res.self_confirmed,
        alerts_raised=res.alerts_raised,
    )


@router.post("/api/labels/{label_id}/retract", response_model=S.RetractOut)
def retract(label_id: int, body: S.RetractIn, session: DB, user: User, cfg: Cfg):
    """Close a verdict, keeping it as history; the detection steps down its ladder."""
    try:
        rung = repo.retract_verdict(
            session, label_id, analyst=user, reason=body.reason, solo=cfg.solo
        )
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from None
    except repo.NotReviewable as exc:
        raise HTTPException(409, str(exc)) from None
    return S.RetractOut(label_id=label_id, rung=cast(S.RungName, rung))


@router.get("/api/detections/{detection_id}/draft", response_model=S.Feature | None)
def get_draft(detection_id: int, session: DB, user: User):
    """The user's own draft of a detection; nobody else's is ever returned."""
    return repo.draft_for(session, detection_id, analyst=user)


@router.put("/api/detections/{detection_id}/draft", response_model=S.DraftOut)
def put_draft(detection_id: int, body: S.DraftIn, session: DB, user: User):
    """Save the user's outline without signing it; the detection does not move."""
    try:
        draft_id = repo.save_draft(
            session, detection_id, analyst=user, geometry=body.geometry, note=body.note
        )
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from None
    return S.DraftOut(id=draft_id)


@router.delete("/api/detections/{detection_id}/draft", status_code=204)
def delete_draft(detection_id: int, session: DB, user: User):
    repo.discard_draft(session, detection_id, analyst=user)


@router.get("/api/detections/{detection_id}/relations", response_model=list[S.RelationOut])
def detection_relations(detection_id: int, session: DB):
    """Detections of the same thing at other scales or by other sensors, kept as separate rows."""
    return repo.relations_for(session, detection_id)
