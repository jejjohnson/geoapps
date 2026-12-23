"""The methane steps through the job queue; the database ones need GEOAPPS_TEST_DATABASE_URL.

The Eye on Methane fixture's rows are invented (source ids TST…); see test_eye_on_methane.py.
"""

import json
import os
import zipfile
from pathlib import Path

import pytest

from geoapps_ch4_plume.steps.demo import plume_polygon
from geoapps_db.testing import reset_database
from geoapps_steps.jobs import run_job, submit

URL = os.environ.get("GEOAPPS_TEST_DATABASE_URL")
FIXTURE = Path(__file__).parent / "data" / "eye_on_methane_fixture.csv"


def test_plume_polygon_is_closed_ring():
    ring = plume_polygon(-103.5, 31.9, 45.0, 1000.0)["coordinates"][0]
    assert ring[0] == ring[-1]
    assert len(ring) > 10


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


def _run(step: str, params: dict) -> dict:
    job = run_job(submit(step, params))
    assert job["state"] == "done", job["error"]
    return job["result"]


def test_seed_demo_then_import_through_queue(db, tmp_path):
    """The demo plumes and a bring-your-own import land side by side, all predicted (E4)."""
    from geoapps_db import repo, session_scope

    seeded = _run("seed_demo", {"n": 5, "seed": 1})
    assert (seeded["detections"], seeded["sources"]) == (5, 5)
    good = {
        "type": "Feature",
        "geometry": plume_polygon(-103.4, 31.9, 90, 800),
        "properties": {
            "observed_at": "2026-09-30T17:05:00Z",
            "q_kg_h": 400,
            "q_sigma_kg_h": 90,
            "p": 0.8,
        },
    }
    path = tmp_path / "mine.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": [good]}))
    assert _run("import_detections", {"source": str(path), "kind": "ch4_plume"})["imported"] == 1
    with session_scope() as s:
        assert repo.counts(s)["predicted"] == 6


def test_eye_on_methane_import_then_reimport(db, tmp_path):
    from geoapps_db import repo, session_scope

    first = _run("import_eye_on_methane", {"path": str(FIXTURE)})
    assert (first["rows"], first["imported"], first["skipped_total"]) == (6, 4, 2)
    assert first["sources_created"] == 2
    assert first["sensors"] == ["EMIT (NASA)", "Sentinel-2 (ESA)"]
    assert first["licence"] == "CC BY-NC-SA 4.0"
    with session_scope() as s:
        assert repo.counts(s)["predicted"] == 4  # an import never skips review (E4)
        (ds,) = repo.list_datasets(s)
        assert ds["n_detections"] == 4 and ds["attribution"].startswith("UNEP")
        sources = repo.sources_geojson(s)["features"]
        assert sorted(f["properties"]["n_detections"] for f in sources) == [1, 3]

    # the same bytes again: nothing to do
    assert _run("import_eye_on_methane", {"path": str(FIXTURE)})["unchanged_file"] is True

    # the provider revises one plume and adds one
    text = FIXTURE.read_text(encoding="utf-8-sig").splitlines()
    text[1] = (
        text[1]
        .replace(",1200,400,", ",1300,380,")
        .replace("2025-05-20T09:00:00Z", "2025-06-01T09:00:00Z")
    )
    text.append(text[2].replace("fixture-0002", "fixture-0007").replace("2025-05-10", "2025-05-12"))
    revised = tmp_path / "revised.csv"
    revised.write_text("\n".join(text) + "\n")
    again = _run("import_eye_on_methane", {"path": str(revised)})
    assert (again["imported"], again["updated"], again["unchanged"]) == (1, 1, 3)
    with session_scope() as s:
        q = [f["properties"].get("q_kg_h") for f in repo.detections_geojson(s)["features"]]
        assert 1300.0 in q and 1200.0 not in q


def test_eye_on_methane_accept_provider_validation_builds_events(db):
    from geoapps_db import repo, session_scope

    out = _run("import_eye_on_methane", {"path": str(FIXTURE), "accept_provider_validation": True})
    assert out["imported"] == 4 and out["validated_by_provider"]
    with session_scope() as s:
        assert repo.counts(s)["validated"] == 4
        tst001 = repo.xref_lookup(s, "unep-mars", "source", "TST001")
        detail = repo.source_detail(s, tst001)
        # 1 and 10 May chain into one event; 1 August is more than 30 days later
        assert [e["n_detections"] for e in detail["events"]] == [2, 1]
        assert detail["first_seen"].startswith("2025-05-01")
        assert detail["xrefs"] == [
            {"provider": "unep-mars", "record_id": "TST001", "match_score": None}
        ]
        ls = repo.freeze_label_set(s, "mars", analyst_prefix="provider:unep-mars")
        assert ls.n_labels == 4


def test_eye_on_methane_sources_file_types_the_sources(db, tmp_path):
    from sqlalchemy import select

    from geoapps_db import repo, session_scope
    from geoapps_db.models import Assertion

    listed = (
        "source_id,sector,source_type,persistency,emission_status\n"
        "TST001,Oil and Gas,Flare,0.65,Ongoing\n"
        "TST002,Met Coal,Venting shaft,,Undetermined\n"
        ",Coal,Pit,,\n"  # no id: skipped
        "TST999,Waste,Landfill,1.0,Ongoing\n"  # no plume in the list: no source is made
    )
    path = tmp_path / "plumes.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("unep_methanedata_detected_plumes.csv", FIXTURE.read_bytes())
        z.writestr("unep_methanedata_detected_sources.csv", listed)
    out = _run("import_eye_on_methane", {"path": str(path)})
    assert (out["imported"], out["sources_created"], out["sources_listed"]) == (4, 2, 3)
    with session_scope() as s:
        by_name = {
            f["properties"]["name"]: f["properties"] for f in repo.sources_geojson(s)["features"]
        }
        assert {n: (p["source_type"], p["sector"]) for n, p in by_name.items()} == {
            "TST001": ("Flare", "Oil and Gas"),
            "TST002": ("Venting shaft", "Met Coal"),  # finer than the plume list's "Coal"
        }
        claims = s.scalars(select(Assertion).where(Assertion.claim == "source")).all()
        assert {a.record_id: a.payload for a in claims} == {
            "TST001": {
                "source_type": "Flare",
                "sector": "Oil and Gas",
                "persistency": "0.65",
                "emission_status": "Ongoing",
            },
            "TST002": {
                "source_type": "Venting shaft",
                "sector": "Met Coal",
                "emission_status": "Undetermined",
            },
        }


def test_eye_on_methane_geojson_import_keeps_outlines(db, tmp_path):
    from geoapps_db import repo, session_scope

    outline = {
        "type": "Polygon",
        # a bow-tie: self-intersecting, as provider outlines sometimes are
        "coordinates": [
            [
                [-103.48, 31.87],
                [-103.47, 31.875],
                [-103.47, 31.87],
                [-103.48, 31.875],
                [-103.48, 31.87],
            ]
        ],
    }
    fc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": outline,
                "properties": {
                    "id_plume": "g-1",
                    "source_id": "TST010",
                    "satellite": "EMIT (NASA)",
                    "plume_date_utc": "2025-08-01T19:05:00Z",
                    "lat": 31.87,
                    "lon": -103.48,
                    "ch4_fluxrate": 1500,
                },
            }
        ],
    }
    path = tmp_path / "plumes.geojson"
    path.write_text(json.dumps(fc))
    out = _run("import_eye_on_methane", {"path": str(path)})
    assert out["imported"] == 1 and out["with_outline"] == 1
    with session_scope() as s:
        (f,) = repo.detections_geojson(s)["features"]
        assert f["geometry"]["type"] == "MultiPolygon"  # repaired into two valid triangles
        assert len(f["geometry"]["coordinates"]) == 2
        src = repo.source_detail(s, f["properties"]["source_id"])
        assert src["geometry"]["coordinates"] == [-103.48, 31.87]  # the source stays a point
