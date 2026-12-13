"""The one-step flow every job runs as, and its deployments (workstream K).

``run-step`` takes a ``core.job`` id, runs the job's step through ``geoapps_steps.jobs``
and fails in Prefect when the step fails, so a failed job is red in both places. Each
registered step gets a deployment of its own (``run-step/<step>``), which is what the
API asks Prefect to run and where per-step concurrency or work pools will be set.

A step registered with a ``schedule`` also gets ``scheduled-step/<step>``, on its cron: each
run submits a job with the step's default parameters and runs it, so a scheduled run is a
``core.job`` row like any other.
"""

from typing import Any, cast

from prefect import flow
from prefect.deployments.runner import RunnerDeployment
from prefect.runtime import flow_run

from geoapps_steps.jobs import run_job, submit
from geoapps_steps.registry import REGISTRY

FLOW_NAME = "run-step"
SCHEDULED_FLOW_NAME = "scheduled-step"


class StepFailed(RuntimeError):
    """The job's step raised; its message is the job's recorded error."""


@flow(name=FLOW_NAME)
def run_step(job_id: int) -> dict[str, Any]:
    """Run one queued job; the job row, not Prefect's history, is the record."""
    job = run_job(job_id, flow_run_id=flow_run.get_id())
    if job["state"] != "done":
        raise StepFailed(f"job {job_id} ({job['etl']}): {job['error']}")
    return job


@flow(name=SCHEDULED_FLOW_NAME)
def scheduled_step(step: str) -> dict[str, Any]:
    """Submit a job of the step with its default parameters, then run it like any other."""
    job = run_job(submit(step, {}, submitted_by="schedule"), flow_run_id=flow_run.get_id())
    if job["state"] != "done":
        raise StepFailed(f"job {job['id']} ({step}): {job['error']}")
    return job


def deployments() -> list[RunnerDeployment]:
    """``run-step/<step>`` for every registered step, and ``scheduled-step/<step>`` on its cron."""
    # to_deployment is async-dispatched; called from sync code it returns the deployment itself
    out = [cast(RunnerDeployment, run_step.to_deployment(name=name)) for name in sorted(REGISTRY)]
    for name in sorted(REGISTRY):
        cron = REGISTRY[name].schedule
        if cron is not None:
            deployment = scheduled_step.to_deployment(
                name=name, cron=cron, parameters={"step": name}
            )
            out.append(cast(RunnerDeployment, deployment))
    return out
