"""geoapps-flows: Prefect runs every job (workstream K, docs/design/05-repository-layout.md).

A job launched from the app is a flow run of ``run-step``, through the deployment named
after its step; the scheduled families (discovery, monitoring, reanalysis, backfill) join
here as flows over the same steps.
"""

from geoapps_flows.flows import FLOW_NAME, StepFailed, deployments, run_step

__all__ = ["FLOW_NAME", "StepFailed", "deployments", "run_step"]
