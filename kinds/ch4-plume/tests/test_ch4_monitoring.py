"""The EMIT monitoring steps (#8) on toy data: a scene's looks, plumes and lineage (S2, S3), and
confirmed plumes attached to sources with a backfill. No real granules: the chain's output is a
PlumeSceneResult written by hand, as the chain would return it."""

import json
import os
from datetime import UTC, datetime
from pathlib import Path

import pytest

from geoapps_ch4_plume.scene import PlumeSceneResult
from geoapps_db.testing import reset_database
from geoapps_steps.jobs import run_job, submit

URL = os.environ.get("GEOAPPS_TEST_DATABASE_URL")
T0 = datetime(2026, 9, 1, 17, 5, tzinfo=UTC)


def square(lon: float, lat: float, half: float = 0.01) -> dict:
    ring = [
        [lon - half, lat - half],
        [lon + half, lat - half],
        [lon + half, lat + half],
        [lon - half, lat + half],
        [lon - half, lat - half],
    ]
    return {"type": "Polygon", "coordinates": [ring]}


def point(lon: float, lat: float) -> dict:
    return {"type": "Point", "coordinates": [lon, lat]}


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


def run(step: str, params: dict) -> dict:
    job = run_job(submit(step, params))
    assert job["state"] == "done", job["error"]
    return job["result"]


def watch_areas() -> list[int]:
    from geoapps_db import repo, session_scope

    with session_scope() as s:
        return [
            repo.add_location(
                s, name=name, area=square(lon, 31.9), by="eman", status="monitored"
            ).id
            for name, lon in (("pad A", -103.6), ("pad B", -103.4), ("pad C", -103.2))
        ]


def scene_json(tmp_path, locations: list[int]) -> str:
    """One EMIT scene over three areas: a plume at A, clear at B, cloud at C."""
    a, b, c = locations
    scene = PlumeSceneResult(
        scene_id="EMIT_L1B_RAD_001_20260901T170512_TOY",
        sensor="EMIT (NASA)",
        observed_at=T0,
        stac_item_id="EMIT_L1B_RAD_001_20260901T170512_TOY",
        recipe={
            "content_hash": "c" * 64,
            "definition": {"h_pre": "1" * 64, "h_model": "2" * 64, "h_post": "3" * 64},
            "params": {"tau": 3.0, "min_pixels": 6},
            "model_kind": "detector",
            "model_hash": "m" * 64,
        },
        scene={"repo": "memory://emit-scenes", "snapshot_id": "SNAP-L1B", "group": "TOY"},
        evidence={"repo": "memory://evidence", "snapshot_id": "SNAP-EV", "group": "TOY"},
        looks=[
            {
                "location_id": a,
                "valid_fraction": 0.95,
                "detection_limit": 120.0,
                "pixel_size_m": 60.0,
                "conditions": {"u10_m_s": 2.0, "v10_m_s": 0.5},
            },
            {
                "location_id": b,
                "valid_fraction": 0.9,
                "detection_limit": 150.0,
                "pixel_size_m": 60.0,
            },
            {
                "location_id": c,
                "valid_fraction": 0.05,
                "invalid_reason": "cloud",
                "conditions": {"cloud_fraction": 0.95},
            },
        ],
        candidates=[
            {
                "geometry": square(-103.6, 31.9, 0.002),
                "origin": point(-103.601, 31.899),
                "marks": {"q_kg_h": 900.0, "q_sigma_kg_h": 250.0, "p": 0.92},
                "location_id": a,
                "pixel_size_m": 60.0,
                "attrs": {"d_norm": 1.4},
            }
        ],
    )
    path = tmp_path / "scene.json"
    path.write_text(scene.model_dump_json())
    return str(path)


def test_s2_s3_a_daily_run_records_looks_plumes_and_lineage(db, tmp_path):
    from sqlalchemy import select

    from geoapps_db import repo, session_scope
    from geoapps_db.models import Detection, Observation

    path = scene_json(tmp_path, watch_areas())
    out = run("record_emit_scene", {"path": path})
    assert (out["looks"], out["usable_looks"], out["detections"]) == (3, 2, 1)

    with session_scope() as s:
        (det,) = s.scalars(select(Detection)).all()
        assert det.status == "predicted" and det.scene_id.endswith("TOY")  # E4
        looks = s.scalars(select(Observation).order_by(Observation.location_id)).all()
        assert [lk.detection_id for lk in looks] == [det.id, None, None]
        assert [lk.invalid_reason for lk in looks] == [None, None, "cloud"]
        assert looks[0].conditions == {"u10_m_s": 2.0, "v10_m_s": 0.5}
        # one label, then S3: the detection leads to its recipe, model and snapshots
        repo.record_verdict(s, det.id, verdict="confirm", analyst="eman")
        lineage = repo.detection_lineage(s, det.id)
        assert lineage["recipe_hash"] == "c" * 64 and lineage["registry_hash"] == "m" * 64
        assert lineage["snapshots"] == ["SNAP-EV", "SNAP-L1B"]
        assert repo.run_products(s, lineage["run_id"]) == {
            "input": ["memory://emit-scenes#TOY"],
            "output": ["memory://evidence#TOY"],
        }

    # a retried flow run records nothing twice
    assert run("record_emit_scene", {"path": path}) == {
        "scene_id": "EMIT_L1B_RAD_001_20260901T170512_TOY",
        "unchanged": True,
        "log": ["EMIT_L1B_RAD_001_20260901T170512_TOY: already recorded by this recipe"],
    }
    with session_scope() as s:
        assert len(s.scalars(select(Observation)).all()) == 3


def test_l2_a_scene_with_bad_marks_records_nothing(db, tmp_path):
    from sqlalchemy import select

    from geoapps_db import session_scope
    from geoapps_db.models import Observation

    data = json.loads(Path(scene_json(tmp_path, watch_areas())).read_text())
    data["candidates"][0]["marks"]["p"] = 7.0
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(data))
    job = run_job(submit("record_emit_scene", {"path": str(bad)}))
    assert job["state"] == "failed" and "p" in job["error"]
    with session_scope() as s:
        assert s.scalars(select(Observation)).all() == []  # the looks rolled back with it


def test_e4_persistence_and_events_count_only_reviewed_plumes(db, tmp_path):
    """A look's plume counts once confirmed, a rejected one makes the look clear, a pending one
    counts for nothing."""
    from sqlalchemy import select

    from geoapps_db import repo, session_scope
    from geoapps_db.models import Detection

    a, _b, _c = watch_areas()
    run("record_emit_scene", {"path": scene_json(tmp_path, [a, _b, _c])})
    with session_scope() as s:
        (det,) = s.scalars(select(Detection)).all()
        pending = repo.persistence(s, a)
        assert (pending["n_valid"], pending["n_det"], pending["n_pending"]) == (0, 0, 1)
        repo.record_verdict(s, det.id, verdict="reject", analyst="eman")
        rejected = repo.persistence(s, a)
        assert (rejected["n_valid"], rejected["n_det"]) == (1, 0)


def test_scene_without_looks_is_recorded_once(db, tmp_path):
    """A swath that misses every watch area still records its plumes once."""
    from sqlalchemy import func, select

    from geoapps_db import session_scope
    from geoapps_db.models import Detection

    data = json.loads(Path(scene_json(tmp_path, watch_areas())).read_text())
    data["looks"] = []
    path = tmp_path / "no_looks.json"
    path.write_text(json.dumps(data))
    assert run("record_emit_scene", {"path": str(path)})["detections"] == 1
    assert run("record_emit_scene", {"path": str(path)})["unchanged"] is True
    with session_scope() as s:
        assert s.scalar(select(func.count()).select_from(Detection)) == 1


def test_a_scene_over_an_area_records_a_look_at_each_source(db, tmp_path):
    """Pad A's area holds two sources (#95): a look at each, the plume at the nearer one, and a
    clear look at the other only as good as the chain says it saw it; every area keeps a look
    of its own."""
    from sqlalchemy import select

    from geoapps_db import repo, session_scope
    from geoapps_db.models import Detection, Observation

    areas = watch_areas()
    with session_scope() as s:
        vent, tank = (
            repo.add_source(s, name, lon, lat, event_kind="ch4_plume").id
            for name, lon, lat in (("vent", -103.6015, 31.8992), ("tank", -103.595, 31.905))
        )
    data = json.loads(Path(scene_json(tmp_path, areas)).read_text())
    # the chain read the tank under a cloud the area's figures hide
    data["looks"][0]["sources"] = [
        {"source_id": vent, "valid_fraction": 1.0},
        {"source_id": tank, "valid_fraction": 0.2, "invalid_reason": "cloud"},
    ]
    path = tmp_path / "with_sources.json"
    path.write_text(json.dumps(data))
    out = run("record_emit_scene", {"path": str(path)})
    assert (out["looks"], out["source_looks"]) == (3, 5)

    with session_scope() as s:
        (det,) = s.scalars(select(Detection)).all()
        looks = s.scalars(select(Observation).order_by(Observation.id)).all()
        at_a = {lk.source_id: lk.detection_id for lk in looks if lk.location_id == areas[0]}
        assert at_a == {None: det.id, vent: det.id, tank: None}
        assert [lk.source_id for lk in looks if lk.location_id != areas[0]] == [None, None]
        assert [lk["status"] for lk in repo.source_looks(s, vent)] == ["predicted"]
        assert [(lk["valid"], lk["status"]) for lk in repo.source_looks(s, tank)] == [(False, None)]


def test_a_scene_json_without_a_sensor_is_recorded_as_emit(db, tmp_path):
    """The result contract requires a sensor (#83); an EMIT chain's JSON from before names none,
    and ``record_emit_scene`` records it as EMIT, as it did."""
    from sqlalchemy import select

    from geoapps_db import session_scope
    from geoapps_db.models import Sensor

    data = json.loads(Path(scene_json(tmp_path, watch_areas())).read_text())
    del data["sensor"]
    path = tmp_path / "no_sensor.json"
    path.write_text(json.dumps(data))
    assert run("record_emit_scene", {"path": str(path)})["detections"] == 1
    with session_scope() as s:
        assert s.scalars(select(Sensor.name)).all() == ["EMIT (NASA)"]
