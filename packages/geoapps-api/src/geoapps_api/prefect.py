"""Submitting a job to Prefect (workstream K): one flow run of the step's deployment.

The API never imports Prefect or the steps. It asks Prefect's REST API for a flow run
of ``run-step/<step>``, the deployment ``geoapps-flows serve`` keeps for every step,
and records the flow run's id on the job.
"""

import os

import httpx

# the flow geoapps-flows serves; named here so the API need not import it
_FLOW_NAME = "run-step"


class PrefectUnavailable(RuntimeError):
    """Prefect could not take the job: no server configured, unreachable, or no deployment."""


def prefect_api_url() -> str | None:
    """Prefect's own setting, so the API, the flows and the Prefect CLI read the same one."""
    return os.environ.get("PREFECT_API_URL") or None


def create_flow_run(
    api_url: str, step: str, job_id: int, *, transport: httpx.BaseTransport | None = None
) -> str:
    """Create a flow run of ``run-step/<step>`` for one job; returns the flow run's id."""
    deployment = f"{_FLOW_NAME}/{step}"
    try:
        with httpx.Client(base_url=api_url.rstrip("/"), timeout=10, transport=transport) as client:
            found = client.get(f"/deployments/name/{deployment}")
            if found.status_code == 404:
                raise PrefectUnavailable(
                    f"Prefect has no deployment {deployment!r}; is `geoapps-flows serve` running?"
                )
            found.raise_for_status()
            created = client.post(
                f"/deployments/{found.json()['id']}/create_flow_run",
                json={"parameters": {"job_id": job_id}},
            )
            created.raise_for_status()
    except httpx.HTTPError as exc:
        raise PrefectUnavailable(f"could not reach Prefect at {api_url}: {exc}") from exc
    return str(created.json()["id"])
