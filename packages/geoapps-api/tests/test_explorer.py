"""The Explorer's routes on the toy Permian (#94); they need GEOAPPS_TEST_DATABASE_URL."""

import os
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from geoapps_api.main import app
from geoapps_api.schemas import Num
from geoapps_db.testing import reset_database

URL = os.environ.get("GEOAPPS_TEST_DATABASE_URL")
END = date(2026, 12, 16)
WINDOW = {"t0": str(END - timedelta(days=90)), "t1": str(END)}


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
def permian(client) -> str:
    """The toy Permian, as the ``area`` the region routes take."""
    from geoapps_db import repo, session_scope
    from geoapps_steps import steps  # noqa: F401  (registers every step)
    from geoapps_steps.registry import REGISTRY, StepContext

    with session_scope() as s:
        run = repo.start_run(s, etl="seed_permian", versions={})
        ctx = StepContext(session=s, run_id=run.id)
        out = REGISTRY["seed_permian"].run({"end": str(END)}, ctx)
    return f"location:{out['location']}"


def test_an_estimate_says_what_it_rests_on():
    with pytest.raises(ValidationError, match="what it rests on"):
        Num(value=1, kind="estimate")
    assert Num(value=1, kind="catalog").rests_on is None


def sources(client, area: str, **params) -> list[dict]:
    r = client.get("/api/explore/region/sources", params={"area": area, **WINDOW, **params})
    assert r.status_code == 200, r.text
    return r.json()


def test_pad_7_has_held_catalog_and_estimate_numbers(client, permian):
    pad = next(r for r in sources(client, permian) if r["name"] == "pad 7")
    shown = {
        k: (round(v["value"], 1), v["kind"])
        for k, v in pad.items()
        if isinstance(v, dict) and "value" in v
    }
    assert shown == {
        "scenes_held": (14, "held"),
        "clear": (10, "held"),
        "plumes": (5, "held"),
        "not_held": (1, "catalog"),
        "likely_clear": (1, "estimate"),
        "valid": (11, "estimate"),
        "revisit_days": (8.2, "estimate"),
        "longest_gap_days": (23, "estimate"),
        "days_since": (7, "estimate"),
        "cloudy_since": (0, "held"),
        "overdue": (0.9, "estimate"),
        "no_free_look": (0.2, "estimate"),
        "priority": (0.2, "estimate"),
    }
    assert all(
        v["rests_on"]
        for v in pad.values()
        if isinstance(v, dict) and v["kind"] == "estimate" and "value" in v
    )
    assert (pad["last_look"]["at"][:10], pad["last_look"]["kind"]) == ("2026-12-09", "estimate")


def test_the_most_overdue_source_comes_first(client, permian):
    rows = sources(client, permian)
    assert len(rows) == 5
    first = rows[0]
    assert first["name"] == "compressor station 12"
    assert (round(first["overdue"]["value"], 1), first["overdue"]["kind"]) == (2.9, "estimate")
    # we hold every scene here, so all but the ratio is a fact
    assert (first["revisit_days"]["value"], first["revisit_days"]["kind"]) == (18, "held")
    assert (first["cloudy_since"]["value"], first["cloudy_since"]["kind"]) == (5, "held")
    # a sensor nobody searched for never saw anything
    assert {r["overdue"] is None for r in sources(client, permian, sensors="Tanager")} == {True}


def test_a_drawn_box_is_a_region_too(client, permian):
    rows = sources(client, "-103.65,31.9,-103.55,32.1")
    assert [r["name"] for r in rows] == ["pad 7"]


def test_the_region_and_the_window_are_checked(client):
    def status(**params) -> int:
        return client.get("/api/explore/region/sources", params=WINDOW | params).status_code

    assert status(area="location:99") == status(area="ref:99") == 404
    for area in ("nowhere", "location:x", "1,2,3", "-103,31,-104,32"):
        assert status(area=area) == 422
    assert status(area="0,0,1,1", t0=WINDOW["t1"]) == 422


def test_the_options_list_our_areas_and_the_sensors_searched(client, permian):
    options = client.get("/api/explore/options").json()
    assert options["sensors"] == ["EMIT"]
    (region,) = options["regions"]
    assert (region["area"], region["monitored"]) == (permian, True)
    assert region["bbox"] == [-104.0, 31.6, -103.0, 32.3]


def test_looks_per_week_at_a_source_and_over_a_region(client, permian):
    def weeks(**params) -> list[dict]:
        r = client.get("/api/explore/weeks", params=WINDOW | params)
        assert r.status_code == 200, r.text
        return r.json()

    pad = next(r for r in sources(client, permian) if r["name"] == "pad 7")
    at_pad = weeks(source=pad["id"])
    assert sum(w["looks"]["value"] for w in at_pad) == 11
    # only the week of the scene we do not hold is a guess
    assert [w["week"] for w in at_pad if w["looks"]["kind"] == "estimate"] == ["2026-12-07"]
    assert all(date.fromisoformat(w["week"]).weekday() == 0 for w in at_pad)
    region = weeks(area=permian)
    assert region == weeks() and 0 < max(w["looks"]["value"] for w in region) <= 7
    assert weeks(sensors="Tanager") == []


def add_scene(sensor: str, day: date, cloud: float) -> None:
    from geoapps_db import repo, session_scope
    from geoapps_db.models import CatalogScene
    from geoapps_db.repo._util import geom

    ring = [[-105, 31], [-102, 31], [-102, 33], [-105, 33], [-105, 31]]
    t = repo.midnight(day) + timedelta(hours=17)
    with session_scope() as s:
        s.add(
            CatalogScene(
                sensor=sensor,
                scene_id=f"{sensor} {day}",
                t_start=t,
                t_end=t,
                scene_cloud=cloud,
                footprint=geom({"type": "Polygon", "coordinates": [ring]}),
                catalog="test",
                collection=sensor,
            )
        )


def test_a_scene_taken_for_cloudy_is_a_guess_too(client, permian):
    add_scene("EMIT", END - timedelta(days=3), 80)
    first = sources(client, permian)[0]
    assert (first["name"], first["not_held"]["value"]) == ("compressor station 12", 1)
    assert first["valid"]["kind"] == first["revisit_days"]["kind"] == "estimate"


def test_a_sensor_that_does_not_monitor_a_source_leaves_its_overdue_alone(client, permian):
    from geoapps_db import repo, session_scope

    with session_scope() as s:
        area = repo.coverage_areas(s)[0]
        repo.record_search(s, area, "Sentinel-2", END - timedelta(days=90), END)
    add_scene("Sentinel-2", END - timedelta(days=2), 0)
    first = sources(client, permian)[0]
    assert (first["name"], round(first["overdue"]["value"], 1)) == ("compressor station 12", 2.9)
    pooled = sources(client, permian, sensors="EMIT,Sentinel-2")
    assert max(r["overdue"]["value"] for r in pooled) < 2


def test_a_source_nobody_searched_for_comes_last(client, permian):
    from geoapps_db import session_scope
    from geoapps_db.models import Source

    with session_scope() as s:
        s.add(Source(name="elsewhere", event_kind="test", geom="SRID=4326;POINT(-100 32)"))
    rows = sources(client, "-105,31,-99,33")
    assert [rows[0]["name"], rows[-1]["name"]] == ["compressor station 12", "elsewhere"]
    assert rows[-1]["longest_gap_days"] is None


def test_a_view_wider_than_the_world_holds_every_look(client, permian):
    def weeks(area: str) -> list[dict]:
        return client.get("/api/explore/weeks", params=WINDOW | {"area": area}).json()

    assert weeks("-196.5,-80,216.5,80") == weeks(permian) != []


def globe(client, **params) -> dict[str, dict]:
    r = client.get("/api/explore/coverage", params=WINDOW | params)
    assert r.status_code == 200, r.text
    return {c["cell"]: c for c in r.json()["cells"]}


def test_the_globe_shows_the_permian_with_its_cells_median_revisit(client, permian):
    from statistics import median

    from geoapps_core import cell_at, cell_parent
    from geoapps_db import repo, session_scope

    parent = cell_at(-103.5, 32.0, 3)
    cell = globe(client)[parent]
    with session_scope() as s:
        fine = repo.area_coverage(s, END - timedelta(days=90), repo.midnight(END))
    revisits = [
        float("inf") if v.revisit_days is None else v.revisit_days
        for c, v in fine.items()
        if cell_parent(c) == parent
    ]
    assert cell["value"] == pytest.approx(median(revisits))
    assert (cell["kind"], cell["regions"]) == ("estimate", [permian])
    assert globe(client, stat="limit")[parent]["value"] == 260
    # one scene of the window is not held, so its limit would be its sensor's nominal one
    assert globe(client, stat="limit")[parent]["kind"] == "estimate"


def test_a_place_emit_never_passes_is_blind_for_emit_alone(client):
    from geoapps_core import cell_at
    from geoapps_db import repo, session_scope

    ring = [[10, 60], [11, 60], [11, 61], [10, 61], [10, 60]]
    first, last = END - timedelta(days=90), END - timedelta(days=1)
    with session_scope() as s:
        repo.add_location(
            s,
            name="north of 52°",
            area={"type": "Polygon", "coordinates": [ring]},
            by="t",
            status="monitored",
        )
        (area,) = repo.coverage_areas(s)
        repo.record_search(s, area, "EMIT", first, last)
        repo.record_search(s, area, "Sentinel-2", first, last)
        cells = repo.area_coverage(s, first, repo.midnight(END))
        day = END - timedelta(days=9)
        rows = [(c, day, "Sentinel-2", 1, 1, 1, 0, None) for c in cells]
        repo.replace_coverage(s, set(cells), first, last, rows)
    cell = cell_at(10.5, 60.5, 3)
    blind = globe(client, stat="unseen", sensors="EMIT")[cell]
    assert (blind["value"], blind["kind"]) == (1, "catalog")
    assert globe(client, sensors="EMIT")[cell]["value"] is None
    assert globe(client, stat="unseen")[cell]["value"] == 0


def region(client, area: str, **params) -> dict:
    r = client.get("/api/explore/region", params={"area": area, **WINDOW, **params})
    assert r.status_code == 200, r.text
    return r.json()


def test_a_region_has_its_summary_and_its_cells(client, permian):
    r = region(client, permian)
    assert (r["name"], r["sensors"]) == ("Permian Basin (toy)", ["EMIT"])
    values = [c["value"] for c in r["map"]["cells"]]
    # EMIT never passed over a part of the basin, and saw the rest clear within the window
    assert None in values and 0 < min(v for v in values if v is not None) < 90
    assert 0 < r["share_unseen"]["value"] < 1
    assert values.count(None) / len(values) == pytest.approx(r["share_unseen"]["value"])


def test_switching_emit_off_keeps_the_past_and_raises_the_priority(client, permian):
    from geoapps_db import repo, session_scope

    # scenes of a sensor that monitors nothing and that we hold none of change none of this
    with session_scope() as s:
        area = repo.coverage_areas(s)[0]
        repo.record_search(s, area, "Sentinel-2", END - timedelta(days=90), END)
    for days_ago in range(2, 90, 5):
        add_scene("Sentinel-2", END - timedelta(days=days_ago), 0)
    before = {r["name"]: r for r in sources(client, permian)}
    station, pad = before["compressor station 12"], before["pad 7"]
    assert [round(r["priority"]["value"], 2) for r in (station, pad)] == [1.33, 0.15]
    assert (station["is_overdue"], pad["is_overdue"]) == (True, False)
    (monitor,) = pad["monitored_by"]
    assert (monitor["name"], monitor["point"]) == ("Permian Basin (toy)", False)

    url = f"/api/locations/{monitor['location_id']}/sensors"
    off = client.post(url, json={"sensor": "EMIT", "on": False})
    assert off.json()["sensors"] == region(client, permian)["sensors"] == []
    after = {r["name"]: r for r in sources(client, permian)}
    for name, row in after.items():
        assert row["scenes_held"] == before[name]["scenes_held"]
        assert row["priority"]["value"] > before[name]["priority"]["value"]
    assert client.post(url, json={"sensor": "EMIT", "on": True}).json()["sensors"] == ["EMIT"]
    missing = client.post("/api/locations/99/sensors", json={"sensor": "EMIT", "on": True})
    assert missing.status_code == 404

    from sqlalchemy import select

    from geoapps_db.models import LocationStatus

    with session_scope() as s:
        reasons = list(s.scalars(select(LocationStatus.reason).order_by(LocationStatus.id)))
    assert reasons == ["created", "EMIT switched off", "EMIT switched on"]


def test_a_drawn_box_is_monitored_once_asked(client, permian):
    box = "-103.65,31.9,-103.55,32.1"
    drawn = region(client, box)
    assert (drawn["location_id"], drawn["sensors"]) == (None, []) and drawn["map"]["cells"]
    made = client.post("/api/locations", json={"area": box, "name": "around pad 7"})
    assert made.status_code == 201 and made.json()["sensors"] == []
    area = f"location:{made.json()['id']}"
    assert region(client, area)["map"] == drawn["map"]
    # asked again, for the box or for the area it became: no second one
    again = client.post("/api/locations", json={"area": box, "name": "again"})
    assert (again.status_code, again.json()) == (200, made.json())
    ours = client.post("/api/locations", json={"area": area, "name": "again"})
    assert ours.status_code == 409


def passes(client, area: str, **params) -> list[dict]:
    r = client.get("/api/explore/region/passes", params={"area": area, **WINDOW, **params})
    assert r.status_code == 200, r.text
    return r.json()


def test_an_overpass_shows_what_each_source_under_it_looked_like(client, permian):
    listed = passes(client, permian)
    assert [p["t"] for p in listed] == sorted((p["t"] for p in listed), reverse=True)

    def looks(day: str) -> tuple[bool, dict[str, tuple[str, str]]]:
        (p,) = (p for p in listed if p["t"].startswith(day))
        return p["held"], {k["source"]: (k["look"], k["kind"]) for k in p["looks"]}

    # 45 days back a plume at two sources, 56 days back a clear look and two cloudy ones
    assert looks("2026-11-01")[1]["pad 7"] == ("plume", "held")
    held, at = looks("2026-10-21")
    assert held and at["tank battery 9"] == ("clear", "held") and at["pad 7"] == ("cloudy", "held")
    # 7 days back is the scene we do not hold
    assert looks("2026-12-09") == (False, {"pad 7": ("likely_clear", "estimate")})
    add_scene("EMIT", END - timedelta(days=3), 80)
    newest = passes(client, permian)[0]
    assert not newest["held"] and newest["scene_cloud"] == 80 and len(newest["looks"]) == 5
    assert {k["look"] for k in newest["looks"]} == {"likely_cloudy"}
    assert passes(client, permian, sensors="Tanager") == []


def test_a_scene_that_missed_the_region_is_no_overpass_of_it(client, permian):
    # the basin's eastern edge, which none of its scenes reached
    assert passes(client, "-103.02,31.7,-103.005,32.2") == []


def test_a_plume_nobody_reviewed_is_not_called_clear(client, permian):
    from sqlalchemy import update

    from geoapps_db import session_scope
    from geoapps_db.models import Detection

    with session_scope() as s:
        s.execute(update(Detection).values(status="predicted"))
    (p,) = (p for p in passes(client, permian) if p["t"].startswith("2026-11-01"))
    assert {k["look"] for k in p["looks"] if k["source"] in ("pad 7", "tank battery 9")} == {
        "undecided"
    }


def test_a_globe_cell_across_the_antimeridian_finds_the_regions_on_both_sides(client):
    from geoapps_core import cell_parent, cells_in
    from geoapps_db import repo, session_scope

    ring = [[-179.9, 51], [-179, 51], [-179, 52], [-179.9, 52], [-179.9, 51]]
    area = {"type": "Polygon", "coordinates": [ring]}
    with session_scope() as s:
        key = f"location:{repo.add_location(s, name='Aleutians', area=area, by='t').id}"
        found = repo.regions_over(s, {cell_parent(c) for c in cells_in(area)})
    assert set(map(tuple, found.values())) == {(key,)}
