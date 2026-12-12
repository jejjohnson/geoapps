"""The run-step flow and its deployments (workstream K); the database ones need GEOAPPS_TEST_DATABASE_URL."""

import json
import os

import pytest

from geoapps_core import kinds
from geoapps_db.testing import reset_database
from geoapps_flows import FLOW_NAME, StepFailed, deployments, run_step
from geoapps_steps.registry import REGISTRY

URL = os.environ.get("GEOAPPS_TEST_DATABASE_URL")


def test_k_one_deployment_per_step():
    """The API asks for run-step/<step>, so every registered step needs its deployment."""
    assert FLOW_NAME == "run-step"
    assert sorted(d.name for d in deployments()) == sorted(REGISTRY)


@pytest.fixture()
def db(monkeypatch):
    if not URL:
        pytest.skip("set GEOAPPS_TEST_DATABASE_URL to run database tests")
    reset_database(URL)
    monkeypatch.setenv("GEOAPPS_DATABASE_URL", URL)
    from geoapps_db.session import get_engine

    get_engine.cache_clear()
    yield URL
    get_engine.cache_clear()


def test_k_flow_run_executes_the_job_and_records_its_id(db, tmp_path, monkeypatch):
    """End to end on a temporary Prefect server: the flow run runs the job and is named on it."""
    # the temporary server would otherwise send usage analytics to prefect.io
    monkeypatch.setenv("PREFECT_SERVER_ANALYTICS_ENABLED", "false")
    from prefect.testing.utilities import prefect_test_harness

    from geoapps_steps.jobs import submit

    path = tmp_path / "empty.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": []}))
    kind = kinds()[0].name
    job_id = submit("import_detections", {"source": str(path), "kind": kind})
    with prefect_test_harness():
        job = run_step(job_id)
    assert job["state"] == "done" and job["result"]["imported"] == 0
    assert job["flow_run_id"]  # the Prefect run that executed it


def test_k_failed_step_fails_the_flow(db):
    """A failed job is red in Prefect too, with the job's error as the message."""
    from geoapps_steps.jobs import submit

    kind = kinds()[0].name
    job_id = submit("import_detections", {"source": "/nonexistent.geojson", "kind": kind})
    with pytest.raises(StepFailed, match="nonexistent"):
        run_step.fn(job_id)
