"""Watchlist (campaign phase 3, workstream G): watches, alerts and the feedback dismissals give."""

from fastapi import APIRouter, HTTPException

from geoapps_api import schemas as S
from geoapps_api.deps import DB, User
from geoapps_db import repo

router = APIRouter(tags=["watch"])


@router.get("/api/watches", response_model=S.FeatureCollection)
def watches(session: DB, user: User, mine: bool = True):
    return repo.watches_geojson(session, owner=user if mine else None)


@router.post("/api/watches", response_model=S.WatchOut, status_code=201)
def create_watch(body: S.WatchIn, session: DB, user: User):
    if body.geometry.get("type") != "Polygon":
        raise HTTPException(422, "a watch area must be a Polygon")
    try:
        w = repo.create_watch(
            session,
            owner=user,
            name=body.name,
            geometry=body.geometry,
            kind=body.kind,
            min_size=body.min_size,
        )
    except (KeyError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from None
    return S.WatchOut(id=w.id)


@router.get("/api/alerts", response_model=list[S.AlertOut])
def alerts(session: DB, user: User, mine: bool = True):
    return repo.list_alerts(session, owner=user if mine else None)


@router.patch("/api/alerts/{alert_id}", response_model=S.AlertOut)
def patch_alert(alert_id: int, body: S.AlertPatch, session: DB, user: User):
    try:
        repo.set_alert_state(session, alert_id, body.state, body.reason, by=user)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from None
    return next(a for a in repo.list_alerts(session) if a["id"] == alert_id)


@router.get("/api/feedback", response_model=list[S.FeedbackOut])
def feedback(session: DB):
    return repo.list_feedback(session)
