"""The one-step flow every job runs as, and its deployments (workstream K).

``run-step`` takes a ``core.job`` id, runs the job's step through ``geoapps_steps.jobs``
and fails in Prefect when the step fails, so a failed job is red in both places. Each
registered step gets a deployment of its own (``run-step/<step>``), which is what the
API asks Prefect to run and where per-step concurrency or work pools will be set.
"""

from typing import Any, cast

from prefect import flow
from prefect.deployments.runner import RunnerDeployment
from prefect.runtime import flow_run

from geoapps_steps.jobs import run_job
from geoapps_steps.registry import REGISTRY

FLOW_NAME = "run-step"


class StepFailed(RuntimeError):
    """The job's step raised; its message is the job's recorded error."""


@flow(name=FLOW_NAME)
def run_step(job_id: int) -> dict[str, Any]:
    """Run one queued job; the job row, not Prefect's history, is the record."""
    job = run_job(job_id, flow_run_id=flow_run.get_id())
    if job["state"] != "done":
        raise StepFailed(f"job {job_id} ({job['etl']}): {job['error']}")
    return job


def deployments() -> list[RunnerDeployment]:
    """One deployment of ``run-step`` per registered step, named after the step."""
    # to_deployment is async-dispatched; called from sync code it returns the deployment itself
    return [cast(RunnerDeployment, run_step.to_deployment(name=name)) for name in sorted(REGISTRY)]
