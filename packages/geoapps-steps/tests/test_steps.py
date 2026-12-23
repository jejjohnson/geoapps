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
    assert {"import_detections", "attach_sources"} <= set(REGISTRY)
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


def test_attach_sources_founds_joins_and_waits_for_review(db):
    """Validated detections join the nearest source or found one (naming its discovery, with a
    candidate watch area); predicted and rejected ones wait (E4)."""
    from datetime import UTC, datetime

    from geoapps_db import repo, session_scope
    from geoapps_db.models import Detection, Location, Source

    def blob(s, lon, lat, day, verdict=None):
        det = repo.add_detection(
            s,
            kind=BLOB.name,
            geometry={"type": "Point", "coordinates": [lon, lat]},
            marks={"p": 0.9},
            observed_at=datetime(2026, 8, day, tzinfo=UTC),
        )
        if verdict is not None:
            repo.record_verdict(s, det.id, verdict=verdict, analyst="eman")
        return det.id

    with session_scope() as s:
        near = repo.add_source(s, "near", -103.0, 31.5, event_kind=BLOB.name)
        repo.add_source(s, "farther", -103.003, 31.5, event_kind=BLOB.name)  # ~280 m away
        joins_near = blob(s, -103.0005, 31.5, 20, "confirm")  # 50 m from near, 240 m from farther
        earlier = blob(s, -103.5003, 31.9002, 2)  # predicted: waits for review
        rejected = blob(s, -103.5004, 31.9001, 3, "reject")
        founder = blob(s, -103.5, 31.9, 10, "confirm")
        follower = blob(s, -103.5001, 31.9001, 25, "confirm")

    out = run_job(submit("attach_sources", {"kind": BLOB.name, "radius_m": 500.0}))["result"]
    assert (out["attached"], len(out["founded"])) == (3, 1)
    with session_scope() as s:
        source_of = {d.id: d.source_id for d in s.query(Detection).all()}
        assert source_of[joins_near] == near.id  # the nearer of two sources in range
        new = s.get(Source, source_of[founder])
        assert new.discovery_detection_id == founder and source_of[follower] == new.id
        assert source_of[earlier] is None and source_of[rejected] is None
        assert s.query(Location).filter(Location.source_id == new.id).one().status == "candidate"
        with pytest.raises(ValueError, match="already belongs"):
            repo.attach_detection(s, founder, near.id)  # attached once, never moved

    # the earlier plume joins once review confirms it
    with session_scope() as s:
        repo.record_verdict(s, earlier, verdict="confirm", analyst="eman")
    again = run_job(submit("attach_sources", {"kind": BLOB.name}))["result"]
    assert (again["attached"], again["founded"]) == (1, [])
    with session_scope() as s:
        assert s.get(Detection, earlier).source_id == source_of[founder]


def test_reference_areas_are_imported_once_and_join_by_name(db, tmp_path):
    from sqlalchemy import func, select

    from geoapps_db import repo, session_scope
    from geoapps_db.models import RefArea

    def feature(name, geometry):
        return {"type": "Feature", "properties": {"NAME": name}, "geometry": geometry}

    ring = SQUARE["coordinates"][0]
    apart, half_over = ([[[lon + by, lat] for lon, lat in ring]] for by in (1, 0.005))
    features = [
        feature("Permian", SQUARE),
        feature("AMU-DAR'YA", SQUARE),
        feature("AMU-DAR'YA", {"type": "Polygon", "coordinates": half_over}),
        feature("Permian", {"type": "MultiPolygon", "coordinates": [apart]}),
        feature(None, SQUARE),
        feature("a point", {"type": "Point", "coordinates": [0, 0]}),
    ]
    path = tmp_path / "basins.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}))
    params = {"source": str(path), "kind": "basin", "dataset": "basins", "licence": "CC BY 4.0"}

    results = []
    named = {"name_property": "NAME"}
    for extra in (named, named, {}, named | {"kind": "country"}):
        job_id = submit("import_reference_areas", params | extra)
        run_job(job_id)
        with session_scope() as s:
            results.append(repo.get_job(s, job_id))
    first, again, unnamed, other_kind = results
    assert first["result"]["areas"] == 2
    assert first["result"]["skipped"] == {"no name": 1, "not a polygon": 1}
    assert again["result"]["unchanged_file"]
    assert unnamed["state"] == "failed" and "no polygon with a name in 'name'" in unnamed["error"]
    assert other_kind["state"] == "failed" and "already holds this file" in other_kind["error"]
    with session_scope() as s:
        rows = s.execute(select(RefArea.name, func.ST_NumGeometries(RefArea.area))).all()
        sizes = s.execute(select(RefArea.name, func.ST_Area(RefArea.area))).all()
        (dataset,) = repo.list_datasets(s)
    assert {name: n for name, n in rows} == {"Permian": 2, "Amu-Dar'ya": 1}
    size = {name: area for name, area in sizes}
    # two squares that half overlap are one area of one and a half, without a hole
    assert size["Amu-Dar'ya"] == pytest.approx(0.75 * size["Permian"])
    assert (dataset["n_areas"], dataset["n_detections"]) == (2, 0)
