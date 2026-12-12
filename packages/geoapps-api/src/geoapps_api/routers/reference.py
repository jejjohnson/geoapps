"""Reference layers every app shows: sources with their history, facilities, and events chained from validated detections."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from geoapps_api import schemas as S
from geoapps_api.deps import DB
from geoapps_db import repo

router = APIRouter(tags=["reference"])


@router.get("/api/sources", response_model=S.FeatureCollection)
def sources(session: DB):
    return repo.sources_geojson(session)


@router.get("/api/sources/{source_id}", response_model=S.SourceDetail)
def source(source_id: int, session: DB):
    out = repo.source_detail(session, source_id)
    if out is None:
        raise HTTPException(404, f"source {source_id} not found")
    return out


@router.get("/api/facilities", response_model=S.FeatureCollection)
def facilities(session: DB):
    return repo.facilities_geojson(session)


@router.get("/api/events", response_model=list[S.EventOut])
def events(
    session: DB,
    status: Annotated[str | None, Query(pattern="^(open|closed)$")] = None,
    limit: Annotated[int, Query(ge=1, le=5000)] = 500,
):
    return repo.list_events(session, status=status, limit=limit)
