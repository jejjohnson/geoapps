"""API tests. The full loop (seed → verdict → alert) needs GEOAPPS_TEST_DATABASE_URL."""

import os

import pytest
from fastapi.testclient import TestClient

from geoapps_api.main import app
from geoapps_db.testing import reset_database

URL = os.environ.get("GEOAPPS_TEST_DATABASE_URL")


def test_openapi_contract_lists_routes():
    spec = app.openapi()
    paths = set(spec["paths"])
    for p in (
        "/api/queue",
        "/api/detections/{detection_id}/verdict",
        "/api/watches",
        "/api/alerts",
        "/api/etl/{name}/jobs",
        "/api/explore/search",
        "/api/sources/{source_id}",
        "/api/events",
        "/api/datasets",
        "/api/attributions/{link_id}",
        "/api/detections/{detection_id}/relations",
    ):
        assert p in paths


class _EntryPoint:
    """Stands in for an installed plug-in's ``geoapps.routers`` entry point."""

    def __init__(self, name, target):
        self.name, self._target = name, target

    def load(self):
        return self._target


def test_plugin_routers_mount_under_their_name(monkeypatch):
    """#47: a plug-in's router answers under /api/plugins/<name>/ and is in the OpenAPI schema."""
    from fastapi import APIRouter, FastAPI

    from geoapps_api import plugins

    router = APIRouter()

    @router.get("/hello")
    def hello() -> dict:
        return {"hello": "outreach"}

    monkeypatch.setattr(plugins, "entry_points", lambda group: [_EntryPoint("outreach", router)])
    test_app = FastAPI()
    assert plugins.include_plugin_routers(test_app) == ["outreach"]
    assert TestClient(test_app).get("/api/plugins/outreach/hello").json() == {"hello": "outreach"}
    assert test_app.openapi()["paths"]["/api/plugins/outreach/hello"]["get"]["tags"] == ["outreach"]


def test_plugin_routers_refuse_a_shared_name_and_a_non_router(monkeypatch):
    from fastapi import APIRouter, FastAPI

    from geoapps_api import plugins

    twice = [_EntryPoint("outreach", APIRouter()), _EntryPoint("outreach", APIRouter())]
    monkeypatch.setattr(plugins, "entry_points", lambda group: twice)
    with pytest.raises(ValueError, match="outreach"):
        plugins.include_plugin_routers(FastAPI())
    monkeypatch.setattr(plugins, "entry_points", lambda group: [_EntryPoint("bad", object())])
    with pytest.raises(TypeError, match="APIRouter"):
        plugins.include_plugin_routers(FastAPI())


@pytest.fixture()
def client(monkeypatch, tmp_path):
    if not URL:
        pytest.skip("set GEOAPPS_TEST_DATABASE_URL to run database tests")
    reset_database(URL)
    from geoapps_db.session import get_engine

    monkeypatch.setenv("GEOAPPS_DATABASE_URL", URL)
    monkeypatch.setenv("GEOAPPS_CONFIG", str(tmp_path / "missing.toml"))
    get_engine.cache_clear()
    with TestClient(app) as c:
        yield c
    get_engine.cache_clear()


@pytest.fixture()
def flow_runs(monkeypatch):
    """Prefect stands in: record each flow run asked for; the test runs the job itself."""
    from geoapps_api import prefect

    asked: list[tuple[str, int]] = []

    def create_flow_run(api_url: str, step: str, job_id: int) -> str:
        asked.append((step, job_id))
        return f"flow-run-{job_id}"

    monkeypatch.setenv("PREFECT_API_URL", "http://prefect.test/api")
    monkeypatch.setattr(prefect, "create_flow_run", create_flow_run)
    return asked


def test_full_loop(client, flow_runs):
    from geoapps_db import session_scope
    from geoapps_steps.jobs import run_job
    from geoapps_steps.registry import sync_registry

    with session_scope() as s:
        sync_registry(s)

    # H1: invalid parameters never create a job
    r = client.post("/api/etl/seed_demo/jobs", json={"params": {"n": -3}})
    assert r.status_code == 422
    assert client.get("/api/stats").json()["queued_jobs"] == 0

    r = client.post("/api/etl/seed_demo/jobs", json={"params": {"n": 6, "seed": 2}})
    assert r.status_code == 202
    job_id = r.json()["id"]
    assert (r.json()["state"], r.json()["flow_run_id"]) == ("queued", f"flow-run-{job_id}")
    assert flow_runs == [("seed_demo", job_id)]
    run_job(job_id)  # what the flow run does
    assert client.get(f"/api/jobs/{job_id}").json()["state"] == "done"

    queue = client.get("/api/queue").json()["features"]
    assert len(queue) == 6
    pri = [f["properties"]["priority"] for f in queue]
    assert pri == sorted(pri, reverse=True)

    # a watch around the whole demo basin, owned by "eman"
    area = {
        "type": "Polygon",
        "coordinates": [[[-104, 31.5], [-103, 31.5], [-103, 32.5], [-104, 32.5], [-104, 31.5]]],
    }
    hdr = {"X-Geoapps-User": "eman"}
    assert (
        client.post(
            "/api/watches", json={"name": "Permian demo", "geometry": area}, headers=hdr
        ).status_code
        == 201
    )

    # a minimum is in the kind's unit, so it needs the kind
    bounded = {"name": "large", "geometry": area, "min_size": 1e9}
    assert client.post("/api/watches", json=bounded, headers=hdr).status_code == 422
    bounded["kind"] = "ch4_plume"
    old = {"name": "old", "geometry": area, "kind": "ch4_plume", "min_q_kg_h": 1e9}
    assert client.post("/api/watches", json=old, headers=hdr).status_code == 422
    assert client.post("/api/watches", json=bounded, headers=hdr).status_code == 201

    top, second = queue[0]["id"], queue[1]["id"]
    # an unsigned draft moves nothing, and only its author sees it
    draft = {"geometry": queue[0]["geometry"], "note": "half done"}
    assert client.put(f"/api/detections/{top}/draft", json=draft, headers=hdr).status_code == 200
    assert client.get(f"/api/detections/{top}/draft", headers=hdr).json()["properties"]["note"]
    assert client.get(f"/api/detections/{top}/draft").json() is None

    r = client.post(f"/api/detections/{second}/verdict", json={"verdict": "reject"}, headers=hdr)
    assert r.json() == {
        "label_id": r.json()["label_id"],
        "status": "rejected",
        "rung": "labelled",
        "self_confirmed": False,
        "alerts_raised": 0,
    }
    # one analyst's verdict labels a plume; the Watchlist waits for a second (#129)
    r = client.post(f"/api/detections/{top}/verdict", json={"verdict": "confirm"}, headers=hdr)
    assert (r.json()["status"], r.json()["rung"], r.json()["alerts_raised"]) == (
        "validated",
        "labelled",
        0,
    )
    first_label = r.json()["label_id"]
    assert client.get(f"/api/detections/{top}/draft", headers=hdr).json() is None
    seconds = client.get("/api/queue", params={"rung": "labelled"}).json()["features"]
    assert {f["id"] for f in seconds} == {top, second}
    assert (
        client.post(
            f"/api/detections/{top}/verdict", json={"verdict": "confirm"}, headers=hdr
        ).status_code
        == 409
    )
    other = {"X-Geoapps-User": "ana"}
    r = client.post(f"/api/detections/{top}/verdict", json={"verdict": "confirm"}, headers=other)
    assert (r.json()["rung"], r.json()["self_confirmed"], r.json()["alerts_raised"]) == (
        "confirmed",
        False,
        1,
    )
    assert (
        client.post(f"/api/detections/{top}/verdict", json={"verdict": "confirm"}).status_code
        == 409
    )
    assert (
        client.post("/api/detections/999999/verdict", json={"verdict": "confirm"}).status_code
        == 404
    )
    r = client.post(f"/api/labels/{r.json()['label_id']}/retract", json={"reason": "misread"})
    assert r.json()["rung"] == "labelled"
    assert client.post(f"/api/labels/{first_label}/retract", json={"reason": ""}).status_code == 422

    alerts = client.get("/api/alerts", headers=hdr).json()
    assert len(alerts) == 1 and alerts[0]["detection"]["id"] == top
    r = client.patch(
        f"/api/alerts/{alerts[0]['id']}",
        json={"state": "dismissed", "reason": "not a plume"},
        headers=hdr,
    )
    assert r.json()["state"] == "dismissed"

    assert client.get("/api/stats").json() == {
        "predicted": 4,
        "validated": 1,
        "rejected": 1,
        "sources": 5,
        "alerts": 1,
        "queued_jobs": 0,
    }
    validated = client.get("/api/detections", params={"status": "validated"}).json()["features"]
    assert [f["id"] for f in validated] == [top]
    assert client.get("/api/sources").json()["features"]
    sizes = {k["name"]: k["size"] for k in client.get("/api/kinds").json()}
    assert (sizes["ch4_plume"]["name"], sizes["ch4_plume"]["unit"]) == ("Flux", "kg/h")

    # the dismissal came back as feedback, and the confirmed plume opened an event at its source
    fb = client.get("/api/feedback").json()
    assert [(f["about"], f["kind"], f["author"]) for f in fb] == [("alert", "not a plume", "eman")]
    src_id = validated[0]["properties"]["source_id"]
    detail = client.get(f"/api/sources/{src_id}").json()
    assert detail["events"][0]["n_detections"] == 1 and detail["who"] is None
    assert client.get("/api/sources/999999").status_code == 404
    assert client.get("/api/events", params={"status": "open"}).json()[0]["source_id"] == src_id


def test_attribution_through_the_api(client):
    from datetime import UTC, datetime

    from geoapps_db import repo, session_scope

    with session_scope() as s:
        src = repo.add_source(s, "S-1", -103.48, 31.87, event_kind="ch4_plume")
        repo.add_facility(s, name="Well Pad 17-B", lon=-103.481, lat=31.871)
        repo.add_detection(
            s,
            kind="ch4_plume",
            geometry={"type": "Point", "coordinates": [-103.48, 31.87]},
            marks={"p": 0.9, "q_kg_h": 900},
            observed_at=datetime(2026, 9, 14, tzinfo=UTC),
            source_id=src.id,
        )
        src_id = src.id
    props = client.post(f"/api/sources/{src_id}/propose").json()
    assert len(props) == 1 and props[0]["score"] > 0.5
    r = client.post(
        f"/api/attributions/{props[0]['id']}",
        json={"confirm": True, "valid_from": "2026-09-01T00:00:00Z"},
        headers={"X-Geoapps-User": "eman"},
    )
    assert (
        r.status_code == 200
        and r.json()["status"] == "confirmed"
        and r.json()["decided_by"] == "eman"
    )
    assert (
        client.post(f"/api/attributions/{props[0]['id']}", json={"confirm": True}).status_code
        == 409
    )
    who = client.get(f"/api/sources/{src_id}").json()["who"]
    assert who["facility"]["name"] == "Well Pad 17-B" and who["operator"] is None


def test_eye_on_methane_import_through_the_api(client, flow_runs):
    from pathlib import Path

    from geoapps_db import session_scope
    from geoapps_steps.jobs import run_job
    from geoapps_steps.registry import sync_registry

    with session_scope() as s:
        sync_registry(s)
    fixture = (
        Path(__file__).parents[3]
        / "kinds"
        / "ch4-plume"
        / "tests"
        / "data"
        / "eye_on_methane_fixture.csv"
    )
    r = client.post("/api/etl/import_eye_on_methane/jobs", json={"params": {"path": str(fixture)}})
    assert r.status_code == 202
    run_job(r.json()["id"])
    (ds,) = client.get("/api/datasets").json()
    assert ds["licence"] == "CC BY-NC-SA 4.0" and ds["n_detections"] == 4
    assert {s["name"] for s in client.get("/api/sensors").json()} == {
        "EMIT (NASA)",
        "Sentinel-2 (ESA)",
    }
    feats = client.get("/api/detections").json()["features"]
    assert {f["geometry"]["type"] for f in feats} == {"Point"}
    assert {f["properties"]["sensor"] for f in feats} == {"EMIT (NASA)", "Sentinel-2 (ESA)"}


def test_k_job_without_prefect_is_recorded_failed(client, monkeypatch):
    """No Prefect server: the request is refused, and the job says why rather than waiting."""
    from geoapps_db import session_scope
    from geoapps_steps.registry import sync_registry

    monkeypatch.delenv("PREFECT_API_URL", raising=False)
    with session_scope() as s:
        sync_registry(s)
    r = client.post("/api/etl/seed_demo/jobs", json={"params": {"n": 1}})
    assert r.status_code == 503 and "PREFECT_API_URL" in r.json()["detail"]
    assert client.get("/api/jobs/1").json()["state"] == "failed"
    assert client.get("/api/stats").json()["queued_jobs"] == 0


def test_k_create_flow_run_talks_to_prefect():
    """The REST calls the API makes: find run-step/<step>, then create a flow run for the job."""
    import httpx

    from geoapps_api.prefect import PrefectUnavailable, create_flow_run

    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path, request.content))
        if request.url.path.endswith("/deployments/name/run-step/seed_demo"):
            return httpx.Response(200, json={"id": "dep-1"})
        if request.url.path.endswith("/deployments/dep-1/create_flow_run"):
            return httpx.Response(201, json={"id": "run-7"})
        return httpx.Response(404, json={"detail": "not found"})

    transport = httpx.MockTransport(handler)
    assert create_flow_run("http://p/api/", "seed_demo", 3, transport=transport) == "run-7"
    assert [(m, p) for m, p, _ in seen] == [
        ("GET", "/api/deployments/name/run-step/seed_demo"),
        ("POST", "/api/deployments/dep-1/create_flow_run"),
    ]
    assert b'"job_id":3' in seen[1][2].replace(b" ", b"")
    with pytest.raises(PrefectUnavailable, match="geoapps-flows serve"):
        create_flow_run("http://p/api", "no_such_step", 3, transport=transport)
