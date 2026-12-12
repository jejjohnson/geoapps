"""Registry and job tests; the database ones need GEOAPPS_TEST_DATABASE_URL."""

import json
import os

import pydantic
import pytest
from pydantic import BaseModel, Field

from geoapps_core import EventKind, register_kind
from geoapps_db.testing import reset_database
from geoapps_steps.jobs import run_job, submit
from geoapps_steps.registry import REGISTRY

URL = os.environ.get("GEOAPPS_TEST_DATABASE_URL")


class _BlobMarks(BaseModel):
    p: float = Field(ge=0, le=1)


# a kind made up for these tests, so the workers are tested without any real kind
BLOB = register_kind(
    EventKind(
        name="test_blob",
        title="Blob",
        geometry="Polygon",
        marks=_BlobMarks,
        link="overlap",
        entities=(),
    )
)
SQUARE = {
    "type": "Polygon",
    "coordinates": [
        [[-103.4, 31.9], [-103.39, 31.9], [-103.39, 31.91], [-103.4, 31.91], [-103.4, 31.9]]
    ],
}


def test_registry_has_steps_with_schemas():
    assert "import_detections" in REGISTRY
    for step in REGISTRY.values():
        schema = step.params.model_json_schema()
        assert schema["type"] == "object"


def test_import_requires_a_kind():
    """No step falls back on a kind's name (rule 15)."""
    schema = REGISTRY["import_detections"].params.model_json_schema()
    assert "kind" in schema["required"]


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


def test_import_as_a_job(db, tmp_path):
    from geoapps_db import repo, session_scope

    good = {
        "type": "Feature",
        "geometry": SQUARE,
        "properties": {"observed_at": "2026-09-30T17:05:00Z", "p": 0.8},
    }
    bad_marks = {**good, "properties": {**good["properties"], "p": 7}}
    no_time = {**good, "properties": {"p": 0.5}}
    path = tmp_path / "mine.geojson"
    path.write_text(
        json.dumps({"type": "FeatureCollection", "features": [good, bad_marks, no_time]})
    )

    job_id = submit("import_detections", {"source": str(path), "kind": BLOB.name})
    assert run_job(job_id, flow_run_id="flow-run-1")["state"] == "done"
    with pytest.raises(ValueError, match="not queued"):
        run_job(job_id)  # a job runs once, even if its flow run is retried
    with session_scope() as s:
        job = repo.get_job(s, job_id)
        assert job["flow_run_id"] == "flow-run-1"
        assert job["result"]["imported"] == 1
        assert job["result"]["skipped_total"] == 2
        assert repo.counts(s)["predicted"] == 1


def test_failed_step_rolls_back(db):
    from geoapps_db import repo, session_scope

    params = {"source": "/nonexistent.geojson", "kind": BLOB.name}
    job_id = submit("import_detections", params)
    run_job(job_id)
    with session_scope() as s:
        job = repo.get_job(s, job_id)
        assert job["state"] == "failed"
        assert "nonexistent" in job["error"]
        assert repo.counts(s)["predicted"] == 0


def test_h1_invalid_parameters_never_make_a_job(db):
    from geoapps_db import repo, session_scope

    with pytest.raises(pydantic.ValidationError):
        submit("import_detections", {"source": "x.geojson"})  # no kind
    with pytest.raises(KeyError):
        submit("no_such_step", {})
    with session_scope() as s:
        assert repo.counts(s)["queued_jobs"] == 0


def test_cli_runs_a_step_here(db, tmp_path):
    from geoapps_steps.cli import app

    path = tmp_path / "empty.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": []}))
    job = app(["run", "import_detections", json.dumps({"source": str(path), "kind": BLOB.name})])
    assert (job["state"], job["result"]["imported"]) == ("done", 0)
    with pytest.raises(SystemExit):
        app(
            ["run", "import_detections", json.dumps({"source": "/nope.geojson", "kind": BLOB.name})]
        )
