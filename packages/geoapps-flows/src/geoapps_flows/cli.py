"""``geoapps-flows`` command line: serve the deployments that run every job.

geoapps-flows serve        # register the steps, then serve one deployment per step
geoapps-flows list         # show the deployments it would serve

``serve`` is the process worker of the local profile: it needs ``PREFECT_API_URL``
pointing at a Prefect server, and runs each flow run in a subprocess.
"""

import cyclopts
from loguru import logger
from prefect import serve as prefect_serve

from geoapps_db import session_scope
from geoapps_flows.flows import FLOW_NAME, deployments
from geoapps_steps.registry import sync_registry

app = cyclopts.App(name="geoapps-flows", help=__doc__.splitlines()[0], result_action="return_value")


@app.command(name="list")
def list_deployments() -> list[str]:
    """Show the deployments ``serve`` would serve."""
    names = [f"{FLOW_NAME}/{d.name}" for d in deployments()]
    for name in names:
        logger.info(name)
    return names


@app.command(name="serve")
def serve_deployments() -> None:
    """Mirror the steps into core.etl, then serve their deployments until stopped."""
    with session_scope() as session:
        n = sync_registry(session)
    logger.info("registered {} steps; serving their deployments", n)
    prefect_serve(*deployments())


def main() -> None:
    app()


if __name__ == "__main__":
    main()
