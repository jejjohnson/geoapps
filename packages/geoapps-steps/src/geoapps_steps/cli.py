"""``geoapps-steps`` command line: list and register the steps, or run one now.

geoapps-steps list                                   # show registered steps
geoapps-steps sync                                   # mirror registered steps into core.etl
geoapps-steps run seed_demo '{"n": 20}'              # record a job and run it in this process

Jobs launched from the app run as Prefect flow runs (``geoapps-flows``); ``run`` is the
same job, recorded the same way, for a laptop with no Prefect server.
"""

import json

import cyclopts
from loguru import logger

from geoapps_db import session_scope
from geoapps_steps.jobs import run_job, submit
from geoapps_steps.registry import REGISTRY, sync_registry

app = cyclopts.App(name="geoapps-steps", help=__doc__.splitlines()[0], result_action="return_value")


@app.command(name="list")
def list_steps() -> None:
    """Show the registered steps."""
    for step in REGISTRY.values():
        writes = ", ".join(step.writes) or "-"
        logger.info("{:20} {:8} writes {}  {}", step.name, step.version, writes, step.description)


@app.command
def sync() -> int:
    """Mirror the registered steps into core.etl."""
    with session_scope() as session:
        n = sync_registry(session)
    logger.info("registered {} steps", n)
    return n


@app.command
def run(step: str, params: str = "{}") -> dict:
    """Record a job for STEP with PARAMS (JSON) and run it here; exits non-zero if it fails."""
    job = run_job(submit(step, json.loads(params)))
    if job["state"] != "done":
        logger.error("job {} failed: {}", job["id"], job["error"])
        raise SystemExit(1)
    logger.info("job {} done: {}", job["id"], json.dumps(job["result"], default=str))
    return job


def main() -> None:
    app()


if __name__ == "__main__":
    main()
