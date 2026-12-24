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
        "since_clear": (7, "estimate"),
    }
    assert all(
        v["rests_on"]
        for v in pad.values()
        if isinstance(v, dict) and v["kind"] == "estimate" and "value" in v
    )
    assert (pad["last_look"]["at"][:10], pad["last_look"]["kind"]) == ("2026-12-08", "estimate")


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
    assert 0 < max(w["looks"]["value"] for w in region) <= 7
    # everywhere is this region, from one cell in seven: only cells on a look's edge move the mean
    world = weeks()
    assert [w["week"] for w in world] == [w["week"] for w in region]
    assert [w["looks"]["value"] for w in world] == pytest.approx(
        [w["looks"]["value"] for w in region], abs=0.05
    )
    assert weeks(sensors="Tanager") == []


def add_scene(sensor: str, day: date, cloud: float, hour: int = 17) -> None:
    from geoapps_db import repo, session_scope
    from geoapps_db.models import CatalogScene
    from geoapps_db.repo._util import geom

    ring = [[-105, 31], [-102, 31], [-102, 33], [-105, 33], [-105, 31]]
    t = repo.midnight(day) + timedelta(hours=hour)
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
    assert [round(r["priority"]["value"], 2) for r in (station, pad)] == [1.33, 0.16]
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
    assert looks("2026-10-31")[1]["pad 7"] == ("plume", "held")
    held, at = looks("2026-10-20")
    assert held and at["tank battery 9"] == ("clear", "held") and at["pad 7"] == ("cloudy", "held")
    # 7 days back is the scene we do not hold
    assert looks("2026-12-08") == (False, {"pad 7": ("likely_clear", "estimate")})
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
    (p,) = (p for p in passes(client, permian) if p["t"].startswith("2026-10-31"))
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


def report_plume(session, source: int, sensor: str, days_ago: float, q: float) -> None:
    """A plume a provider reported and we took as validated, with no look of ours."""
    from geoapps_db import repo

    repo.add_detection(
        session,
        kind="ch4_plume",
        geometry={"type": "Point", "coordinates": [-103.6, 32.0]},
        marks={"q_kg_h": q, "p": 0.9},
        observed_at=repo.midnight(END) - timedelta(days=days_ago),
        sensor_id=repo.upsert_sensor(session, sensor, detection_limits={}),
        source_id=source,
    ).status = "validated"


def test_a_source_is_in_one_group_by_what_the_window_showed(client, permian):
    from geoapps_db import session_scope

    def groups(**params) -> dict[str, str]:
        return {r["name"]: r["seen"] for r in sources(client, permian, **params)}

    assert groups()["pad 7"] == "plume"
    before = {r["name"]: r for r in sources(client, permian, t0=str(END - timedelta(days=8)))}
    pad, station = before["pad 7"], before["compressor station 12"]
    assert (pad["seen"], pad["since_clear"]["kind"], pad["too_recent"]) == (
        "clear",
        "estimate",
        True,
    )
    # not seen in the window, and its last clear look is from before it
    assert (station["seen"], station["last_look"], station["too_recent"]) == ("unseen", None, False)
    assert (round(station["since_clear"]["value"]), station["since_clear"]["kind"]) == (52, "held")
    # a plume counts whichever sensor saw it, and a sensor nobody searched for has no looks
    assert set(groups(sensors="Tanager").values()) == {"plume", "not_searched"}
    with session_scope() as s:
        report_plume(s, station["id"], "PRISMA", 2, 700.0)
    after = {r["name"]: r for r in sources(client, permian, sensors="PRISMA,EMIT")}
    row = after["compressor station 12"]
    assert (row["seen"], row["last_clear"]["sensor"], row["since_clear"]["value"]) == (
        "plume",
        "PRISMA",
        2,
    )


def test_an_unseen_source_says_why(client, permian):
    def why(days: int) -> dict[str, str | None]:
        rows = sources(client, permian, sensors="EMIT", t0=str(END - timedelta(days=days)))
        return {r["name"]: r["unseen_because"] for r in rows}

    # one was only passed over under cloud, and one was seen
    month = why(40)
    assert (month["compressor station 12"], month["pad 7"]) == ("cloudy", None)
    assert set(why(2).values()) == {"no_pass"}
    add_scene("EMIT", END - timedelta(days=1), 0, hour=6)
    assert set(why(2).values()) == {"dark"}
    # one pass by daylight is enough for the cloud to be the reason
    add_scene("EMIT", END - timedelta(days=2), 90)
    assert set(why(2).values()) == {"cloudy"}


def test_the_reach_of_the_sensors_says_which_see_small_plumes(client, permian):
    from geoapps_db import session_scope

    pad = next(r["id"] for r in sources(client, permian) if r["name"] == "pad 7")
    with session_scope() as s:
        for k in range(20):
            report_plume(s, pad, "EMIT (NASA)", k + 1, 600.0)
            report_plume(s, pad, "Sentinel-2 (ESA)", k + 1, 2500.0)
    r = client.get("/api/explore/reach", params={"area": permian}).json()
    assert [(x["sensor"], x["strength"], x["fine"]) for x in r["sensors"]] == [
        ("EMIT", 600, True),
        ("Sentinel-2", 2500, False),
    ]
    assert r["newest_plume"].startswith(str(END - timedelta(days=1)))
    assert client.get("/api/explore/reach", params={"area": "0,0,1,1"}).json()["sensors"] == []


def test_a_sensor_that_sees_small_plumes_does_so_in_every_region(client, permian):
    from geoapps_db import repo, session_scope

    pad = next(r["id"] for r in sources(client, permian) if r["name"] == "pad 7")
    with session_scope() as s:
        desert = repo.add_source(s, "desert", 5.0, 30.0, event_kind="ch4_plume").id
        for k in range(20):
            report_plume(s, desert, "EnMAP (DLR)", k + 1, 500.0)
            report_plume(s, pad, "EnMAP (DLR)", k + 1, 900.0)  # only stronger ones here
    for area, strength in ((permian, 900), ("4,29,6,31", 500)):
        r = client.get("/api/explore/reach", params={"area": area}).json()
        (enmap,) = (x for x in r["sensors"] if x["sensor"] == "EnMAP")
        assert (enmap["strength"], enmap["fine"]) == (strength, True)


def test_a_source_shows_every_pass_and_the_looks_since_its_plume(client, permian):
    from geoapps_db import session_scope

    def one(source: int, **params) -> dict:
        r = client.get(f"/api/explore/source/{source}", params=WINDOW | params)
        assert r.status_code == 200, r.text
        return r.json()

    ids = {r["name"]: r["id"] for r in sources(client, permian)}
    station = one(ids["compressor station 12"])
    assert station["since"] == {"cloudy": 5, "dark": 0, "unknown": 0}
    assert [p["look"] for p in station["passes"][-5:]] == ["cloudy"] * 5

    # pad 7's last plume is EMIT's of 18 days back, 600 kg/h; the newest of all is 5 days back
    with session_scope() as s:
        report_plume(s, ids["tank battery 9"], "PRISMA", 5, 700.0)
        for days_ago in range(101, 121):
            report_plume(s, ids["tank battery 9"], "Sentinel-2 (ESA)", days_ago, 2500.0)
    add_scene("Sentinel-2", END - timedelta(days=6), 0)  # which could not see one that weak
    add_scene("EMIT", END - timedelta(days=4), 0)
    add_scene("EMIT", END - timedelta(days=2), 0, hour=6)
    got = one(ids["pad 7"], sensors="EMIT")
    assert (got["row"]["name"], got["since"]) == ("pad 7", {"cloudy": 0, "dark": 1, "unknown": 0})
    assert [(p["sensor"], p["look"]) for p in got["passes"][-4:]] == [
        ("EMIT", "likely_clear"),
        ("Sentinel-2", "likely_clear"),
        ("EMIT", "likely_clear"),
        ("EMIT", "dark"),
    ]
    plume = got["last_plume"]
    assert (plume["sensor"], plume["strength"], plume["able"]) == ("EMIT", 600, ["EMIT"])
    # the scene we do not hold of a week back, and the one after the newest plume
    assert (plume["looks_after"]["value"], plume["looks_too_recent"]["value"]) == (1, 1)
    assert plume["looks_after"]["kind"] == "estimate"
    assert client.get("/api/explore/source/99", params=WINDOW).status_code == 404


def test_a_search_that_stopped_does_not_make_a_source_look_fresh(client, permian):
    from geoapps_db import repo, session_scope

    # EnMAP's catalog was read only until long before the window's last clear look
    with session_scope() as s:
        area = repo.coverage_areas(s)[0]
        repo.record_search(s, area, "EnMAP", END - timedelta(days=200), END - timedelta(days=80))
    rows = {r["name"]: r for r in sources(client, permian, sensors="EMIT,EnMAP")}
    station = rows["compressor station 12"]
    assert round(station["since_clear"]["value"]) == 52
    assert station["searched_to"].startswith(str(END))


def test_a_source_nobody_passed_in_the_window_was_still_seen_before_it(client, permian):
    from geoapps_db import repo, session_scope

    with session_scope() as s:
        far = repo.add_source(s, "far", -103.0, 40.0, event_kind="ch4_plume").id
        report_plume(s, far, "PRISMA", 200, 0.0)
    (row,) = sources(client, "-103.5,39.5,-102.5,40.5")
    assert (row["seen"], row["last_clear"]["sensor"]) == ("not_searched", "PRISMA")
    assert round(row["since_clear"]["value"]) == 200
    # a flux of 0 is one nobody could tell, so it says nothing of who could have seen it
    r = client.get(f"/api/explore/source/{far}", params=WINDOW).json()
    assert (r["last_plume"]["strength"], r["last_plume"]["able"]) == (None, ["PRISMA"])
