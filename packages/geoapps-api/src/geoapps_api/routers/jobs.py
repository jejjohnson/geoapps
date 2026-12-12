"""Registered steps and jobs (H1, K): validate, record, and hand the job to Prefect."""

import jsonschema
from fastapi import APIRouter, HTTPException

from geoapps_api import prefect
from geoapps_api import schemas as S
from geoapps_api.deps import DB, User
from geoapps_db import repo

router = APIRouter(tags=["jobs"])


@router.get("/api/etl", response_model=list[S.EtlOut])
def etls(session: DB):
    return repo.list_etls(session)


@router.post(
    "/api/etl/{name}/jobs",
    response_model=S.JobOut,
    status_code=202,
    responses={503: {"description": "Prefect could not take the job; it is recorded as failed"}},
)
def submit_job(name: str, body: S.JobIn, session: DB, user: User):
    """Validate parameters against the step's schema before any job exists (gate H1), then hand
    the job to Prefect as a flow run of the step's deployment."""
    step = repo.get_etl(session, name)
    if step is None:
        raise HTTPException(404, f"no registered step named {name!r}")
    try:
        jsonschema.validate(body.params, step.params_schema)
    except jsonschema.ValidationError as exc:
        raise HTTPException(422, f"invalid parameters: {exc.message}") from None
    job = repo.enqueue_job(session, etl=name, params=body.params, submitted_by=user)
    # the record exists before Prefect is asked, so a flow run never points at nothing
    session.commit()
    try:
        api_url = prefect.prefect_api_url()
        if api_url is None:
            raise prefect.PrefectUnavailable(
                "PREFECT_API_URL is not set; run jobs with `geoapps-steps run` instead"
            )
        flow_run_id = prefect.create_flow_run(api_url, name, job.id)
    except prefect.PrefectUnavailable as exc:
        repo.finish_job(session, job.id, error=str(exc))
        session.commit()
        raise HTTPException(503, str(exc)) from None
    repo.set_job_flow_run(session, job.id, flow_run_id)
    return repo.get_job(session, job.id)


@router.get("/api/jobs/{job_id}", response_model=S.JobOut)
def job(job_id: int, session: DB):
    out = repo.get_job(session, job_id)
    if out is None:
        raise HTTPException(404, f"job {job_id} not found")
    return out
