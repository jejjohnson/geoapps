"""geoapps-flows: Prefect runs every job (workstream K, docs/design/05-repository-layout.md).

A job launched from the app is a flow run of ``run-step``, through the deployment named
after its step; a step registered with a schedule also runs as ``scheduled-step`` on its cron.
"""

from geoapps_flows.flows import (
    FLOW_NAME,
    SCHEDULED_FLOW_NAME,
    StepFailed,
    deployments,
    run_step,
    scheduled_step,
)

__all__ = [
    "FLOW_NAME",
    "SCHEDULED_FLOW_NAME",
    "StepFailed",
    "deployments",
    "run_step",
    "scheduled_step",
]
