"""Running one job (workstream K): what a Prefect flow run, or the command line, executes.

A job is a ``core.job`` row: the step and its validated parameters (gate H1). Running it
marks it running, runs the step inside one transaction and records the result; a failed
step rolls back everything it wrote and marks the job failed. Which process runs it,
and when, is Prefect's business (``geoapps-flows``), not this module's.
"""

import traceback
from typing import Any

from loguru import logger

from geoapps_db import repo, session_scope
from geoapps_steps import steps  # noqa: F401  (registers every step, the kinds' included)
from geoapps_steps.registry import REGISTRY, StepContext, sync_registry


def submit(step: str, params: dict[str, Any], *, submitted_by: str = "cli") -> int:
    """Validate the parameters against the step, then record a queued job; returns its id (H1)."""
    if step not in REGISTRY:
        raise KeyError(f"unknown step {step!r}; known: {', '.join(sorted(REGISTRY))}")
    validated = REGISTRY[step].params.model_validate(params).model_dump(mode="json")
    with session_scope() as session:
        sync_registry(session)
        return repo.enqueue_job(session, etl=step, params=validated, submitted_by=submitted_by).id


def run_job(job_id: int, *, flow_run_id: str | None = None) -> dict[str, Any]:
    """Run a queued job's step and record how it ended; returns the job as ``repo.get_job`` gives it."""
    with session_scope() as session:
        job = repo.start_job(session, job_id, flow_run_id=flow_run_id)
        etl_name, params, submitted_by = job.etl, dict(job.params), job.submitted_by

    step = REGISTRY.get(etl_name)
    if step is None:
        with session_scope() as session:
            repo.finish_job(session, job_id, error=f"step {etl_name!r} is not registered here")
    else:
        try:
            with session_scope() as session:
                run = repo.start_run(session, etl=step.name, versions={step.name: step.version})
                ctx = StepContext(session=session, run_id=run.id, submitted_by=submitted_by)
                result = step.run(params, ctx)
                repo.finish_job(session, job_id, result={**result, "log": ctx.log}, run_id=run.id)
            logger.info("job {} ({}) done", job_id, etl_name)
        except Exception as exc:
            logger.warning("job {} ({}) failed: {}", job_id, etl_name, exc)
            with session_scope() as session:
                error = "".join(traceback.format_exception_only(exc)).strip()
                repo.finish_job(session, job_id, error=error)

    with session_scope() as session:
        out = repo.get_job(session, job_id)
    assert out is not None  # the row was read above, and jobs are never deleted
    return out
