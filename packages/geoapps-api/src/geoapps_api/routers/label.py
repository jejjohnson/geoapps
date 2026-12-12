"""Labeller (campaign phase 1, workstream E): the validation queue and verdicts."""

from typing import Annotated, cast

from fastapi import APIRouter, HTTPException, Query

from geoapps_api import schemas as S
from geoapps_api.deps import DB, User, parse_bbox
from geoapps_db import repo

router = APIRouter(tags=["label"])


@router.get("/api/detections", response_model=S.FeatureCollection)
def detections(
    session: DB,
    status: Annotated[str | None, Query(pattern="^(predicted|validated|rejected)$")] = None,
    kind: str | None = None,
    source_id: int | None = None,
    bbox: str | None = None,
    limit: Annotated[int, Query(ge=1, le=50000)] = 20000,
):
    return repo.detections_geojson(
        session, status=status, kind=kind, source_id=source_id, bbox=parse_bbox(bbox), limit=limit
    )


@router.get("/api/queue", response_model=S.FeatureCollection)
def validation_queue(
    session: DB, kind: str | None = None, limit: Annotated[int, Query(ge=1, le=500)] = 50
):
    return repo.queue(session, kind=kind, limit=limit)


@router.post("/api/detections/{detection_id}/verdict", response_model=S.VerdictOut)
def verdict(detection_id: int, body: S.VerdictIn, session: DB, user: User):
    try:
        res = repo.record_verdict(
            session,
            detection_id,
            verdict=body.verdict,
            analyst=user,
            geometry=body.geometry,
            note=body.note,
        )
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from None
    except repo.NotReviewable as exc:
        raise HTTPException(409, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    status = cast(S.StatusName, res.status)
    return S.VerdictOut(label_id=res.label_id, status=status, alerts_raised=res.alerts_raised)


@router.get("/api/detections/{detection_id}/relations", response_model=list[S.RelationOut])
def detection_relations(detection_id: int, session: DB):
    """Detections of the same thing at other scales or by other sensors, kept as separate rows."""
    return repo.relations_for(session, detection_id)
