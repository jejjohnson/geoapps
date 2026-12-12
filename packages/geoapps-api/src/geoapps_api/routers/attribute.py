"""Attribution (campaign phase 4, workstream F): proposals and decisions on entity links."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from geoapps_api import schemas as S
from geoapps_api.deps import DB, User
from geoapps_db import repo

router = APIRouter(tags=["attribute"])


@router.post("/api/sources/{source_id}/propose", response_model=list[S.Proposal])
def propose(source_id: int, session: DB, radius_m: Annotated[float, Query(gt=0, le=20000)] = 2000):
    try:
        return repo.propose_source_facilities(session, source_id, radius_m=radius_m)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from None


@router.post("/api/attributions/{link_id}", response_model=S.AttributionLink)
def decide(link_id: int, body: S.DecisionIn, session: DB, user: User):
    try:
        link = repo.decide_proposal(
            session, link_id, confirm=body.confirm, decided_by=user, valid_from=body.valid_from
        )
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None
    return next(lk for lk in repo.links_for_source(session, link.source_id) if lk["id"] == link.id)
