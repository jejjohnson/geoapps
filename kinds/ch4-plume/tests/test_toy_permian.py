"""Gate G-COVER's numbers on the toy Permian, over 90 days (#94, #97)."""

import os
from datetime import date, timedelta

import pytest
from sqlalchemy import select, update

from geoapps_core import aggregate_stats, cell_at, cell_parent, cells_in
from geoapps_db import repo
from geoapps_db.models import Alert, CoverageExtent, Location
from geoapps_db.testing import reset_database
from geoapps_steps import steps  # noqa: F401  (registers every step)
from geoapps_steps.registry import REGISTRY, StepContext

URL = os.environ.get("GEOAPPS_TEST_DATABASE_URL")
END = date(2026, 12, 16)
START = END - timedelta(days=90)
T0, T1 = repo.midnight(START), repo.midnight(END)


@pytest.fixture()
def session():
    if not URL:
        pytest.skip("set GEOAPPS_TEST_DATABASE_URL to run database tests")
    reset_database(URL)
    from geoapps_db import session_scope

    with session_scope(URL) as s:
        yield s


@pytest.fixture()
def permian(session) -> dict:
    step = REGISTRY["seed_permian"]
    ctx = StepContext(
        session=session, run_id=repo.start_run(session, etl=step.name, versions={}).id
    )
    out = step.run({"end": END.isoformat()}, ctx)
    assert step.run({}, ctx) == {"unchanged": True}
    return out


def test_g_cover_pad_7(session, permian):
    pad = permian["sources"]["pad 7"]
    passes = repo.source_passes(session, [pad], T0, T1)[pad]
    s = repo.source_stats(passes, T0, T1)
    assert (s.valid, s.valid - s.likely, s.likely) == (11, 10, 1)
    assert round(s.revisit_days, 1) == 8.2
    assert s.longest_gap_days == 23
    assert sum(p.plume == "validated" for p in passes) == 5
    not_held = [p for p in passes if not p.held]
    assert [(p.scene_cloud, p.valid) for p in not_held] == [(4.0, True)]


def test_g_cover_compressor_station_12(session, permian):
    cs12 = permian["sources"]["compressor station 12"]
    passes = repo.source_passes(session, [cs12], T0, T1)[cs12]
    s = repo.source_stats(passes, T0, T1)
    assert (round(s.revisit_days), round(s.days_since)) == (18, 52)
    # EMIT covered it five times since, all cloudy
    since = [p for p in passes if p.t > T1 - timedelta(days=52)]
    assert len(since) == 5 and not any(p.valid for p in since)


def test_g_cover_overdue(session, permian):
    ids = permian["sources"]
    states = repo.source_states(session, list(ids.values()), T0, T1)
    assert round(states[ids["pad 7"]].overdue, 1) == 0.9
    assert round(states[ids["compressor station 12"]].overdue, 1) == 2.9
    # nothing monitors them with Sentinel-2, and nobody searched for it
    s2 = repo.source_states(session, [ids["pad 7"]], T0, T1, sensors=["Sentinel-2"])[ids["pad 7"]]
    assert (s2.stats, s2.overdue, s2.passes) == (None, None, [])


def alerts_at(session, end: date, **params) -> list[tuple]:
    step = REGISTRY["check_overdue"]
    run_id = repo.start_run(session, etl=step.name, versions={}).id
    step.run({"end": end.isoformat(), **params}, StepContext(session=session, run_id=run_id))
    return [
        (a["source"]["name"], a["rule"], round(a["value"], 2))
        for a in reversed(repo.list_alerts(session))
    ]


def searched_until(session, end: date) -> None:
    (area,) = repo.coverage_areas(session)
    repo.record_search(session, area, "EMIT", END, end - timedelta(days=1))


def test_overdue_alerts_from_three(session, permian):
    box = repo.coverage_areas(session)[0].area
    repo.create_watch(session, owner="eman", name="basin", geometry=box)
    repo.create_watch(session, owner="eman", name="other kind", geometry=box, kind="ch4_plume")
    # 45 days dark: o = 45 / (83 / 5) = 2.7
    assert alerts_at(session, END - timedelta(days=7), window_days=90) == []
    # the search stopped at the window's end, so the days after it say nothing
    assert alerts_at(session, END + timedelta(days=2), window_days=90) == []
    searched_until(session, END + timedelta(days=2))
    # 54 days dark at a revisit of 18: o = 3, one alert per watch
    raised = [("compressor station 12", "overdue", 3.0)] * 2
    assert alerts_at(session, END + timedelta(days=2), window_days=90) == raised
    # the same spell, a day later
    searched_until(session, END + timedelta(days=3))
    assert alerts_at(session, END + timedelta(days=3), window_days=90) == raised


def test_a_broken_target_alerts_whatever_overdue_says(session, permian):
    box = repo.coverage_areas(session)[0].area
    repo.create_watch(session, owner="eman", name="basin", geometry=box)
    pad = permian["sources"]["pad 7"]
    point = repo.add_point(session, source_id=pad, by="t", sensors=["EMIT"], status="monitored")
    point.revisit_days = 7.1  # its last valid look was seven days and an hour ago
    session.flush()
    assert alerts_at(session, END) == []
    point.revisit_days = 5.0
    session.flush()
    assert alerts_at(session, END) == [("pad 7", "target", 5.0)]


def regular(session, *, every: int, dark: int, since: int = 400, **location) -> int:
    """A source seen clear every so many days from ``since`` days ago, then dark for ``dark``."""
    area = {
        "type": "Polygon",
        "coordinates": [[[-103, 31], [-102, 31], [-102, 32], [-103, 32], [-103, 31]]],
    }
    repo.create_watch(session, owner="eman", name="basin", geometry=area)
    source = repo.add_source(session, "regular", -102.5, 31.5, event_kind="ch4_plume").id
    loc = repo.add_location(
        session, name="a", area=area, by="t", sensors=["EMIT"], status="monitored", **location
    )
    (covered,) = repo.coverage_areas(session)
    repo.record_search(
        session, covered, "EMIT", END - timedelta(days=since), END - timedelta(days=1)
    )
    sensor = repo.upsert_sensor(session, "EMIT (NASA)", detection_limits={})
    for days_ago in range(dark, since, every):
        repo.add_observation(
            session,
            location_id=loc.id,
            source_id=source,
            observed_at=T1 - timedelta(days=days_ago),
            valid_fraction=1.0,
            sensor_id=sensor,
        )
    return loc.id


@pytest.mark.parametrize(("every", "dark"), [(10, 33), (20, 75)])
def test_a_source_seen_regularly_alerts_once_it_goes_dark(session, every, dark):
    regular(session, every=every, dark=dark)
    ((name, rule, o),) = alerts_at(session, END)
    assert (name, rule) == ("regular", "overdue") and o >= 3


def test_a_sensor_no_longer_searched_is_not_a_dark_source(session):
    lid = regular(session, every=5, dark=46)
    (covered,) = repo.coverage_areas(session)
    loc = session.get(Location, lid)
    loc.sensors = ["EMIT", "Sentinel-2"]
    # EMIT's search ended with its last look; Sentinel-2's goes on and finds nothing
    session.execute(update(CoverageExtent).values(last_day=END - timedelta(days=46)))
    repo.record_search(
        session, covered, "Sentinel-2", END - timedelta(days=400), END - timedelta(days=1)
    )
    session.flush()
    assert alerts_at(session, END) == []


def test_a_search_that_stopped_before_the_window_breaks_no_target(session):
    regular(session, every=10, dark=367, since=500, revisit_days=30)
    session.execute(update(CoverageExtent).values(last_day=END - timedelta(days=367)))
    assert alerts_at(session, END) == []


def test_a_search_that_stopped_before_the_window_says_nothing_of_its_end(session):
    lid = regular(session, every=10, dark=33)
    (covered,) = repo.coverage_areas(session)
    session.get(Location, lid).sensors = ["EMIT", "Sentinel-2"]
    repo.record_search(
        session, covered, "Sentinel-2", END - timedelta(days=400), END - timedelta(days=370)
    )
    assert alerts_at(session, END) == []


def test_a_target_longer_than_the_window_reads_a_sensor_switched_off_since(session):
    lid = regular(session, every=10, dark=380, since=500, revisit_days=390)
    loc = session.get(Location, lid)
    loc.sensors, loc.created_at = ["Sentinel-2"], T1 - timedelta(days=500)
    session.flush()
    assert alerts_at(session, END) == []


def test_switching_a_sensor_off_keeps_what_it_saw(session, permian):
    pad = permian["sources"]["pad 7"]
    session.get(Location, permian["location"]).sensors = ["Sentinel-2"]
    session.flush()
    state = repo.source_states(session, [pad], T0, T1)[pad]
    assert state.sensors == ("EMIT", "Sentinel-2") and len(state.passes) == 15
    # nothing monitors it: every sensor counts, held looks or only listed scenes
    session.get(Location, permian["location"]).status = "paused"
    session.flush()
    assert len(repo.source_states(session, [pad], T0, T1)[pad].passes) == 15


def test_a_long_target_reads_looks_from_before_the_window(session):
    regular(session, every=50, dark=380, since=440, revisit_days=390)
    assert alerts_at(session, END) == []
    searched_until(session, END + timedelta(days=11))
    assert alerts_at(session, END + timedelta(days=11)) == [("regular", "target", 390.0)]


def test_a_spell_keeps_its_alert_when_its_last_look_moves_by_seconds(session):
    regular(session, every=5, dark=40)
    assert len(alerts_at(session, END)) == 1
    alert = session.scalars(select(Alert)).one()
    alert.since -= timedelta(seconds=12)  # raised from the catalog's scene, before we held it
    session.flush()
    assert len(alerts_at(session, END)) == 1


def test_a_stricter_target_does_not_hide_a_broken_one(session):
    box = {
        "type": "Polygon",
        "coordinates": [[[-103, 31], [-102, 31], [-102, 32], [-103, 32], [-103, 31]]],
    }
    repo.create_watch(session, owner="eman", name="basin", geometry=box)
    repo.add_source(session, "blind", -102.5, 31.5, event_kind="ch4_plume")
    for name, days, age in (("old", 30, 40), ("new", 20, 5)):
        loc = repo.add_location(
            session, name=name, area=box, by="t", revisit_days=days, status="monitored"
        )
        loc.created_at = T1 - timedelta(days=age)
    session.flush()
    assert alerts_at(session, END) == [("blind", "target", 30.0)]


def test_a_target_nothing_ever_met_counts_from_when_it_was_set(session):
    square = [[-103, 31], [-102, 31], [-102, 32], [-103, 32], [-103, 31]]
    area = {"type": "Polygon", "coordinates": [square]}
    repo.create_watch(session, owner="eman", name="basin", geometry=area)
    repo.add_source(session, "blind", -102.5, 31.5, event_kind="ch4_plume")
    loc = repo.add_location(
        session, name="a", area=area, by="t", sensors=["EMIT"], revisit_days=30, status="monitored"
    )
    set_on = loc.created_at.date()
    assert alerts_at(session, set_on + timedelta(days=30)) == []
    assert alerts_at(session, set_on + timedelta(days=32)) == [("blind", "target", 30.0)]


def test_the_map_agrees_with_the_source(session, permian):
    cells = repo.area_coverage(session, START, T1)
    pad = cells[cell_at(-103.60, 32.00)]
    # the map counts whole days, from the start of the day of a look at 23:00
    assert (pad.valid, pad.likely, pad.longest_gap_days, pad.days_since) == (11, 1, 23, 8)
    assert cells[cell_at(-103.30, 31.95)].days_since == 53
    assert cells_in(repo.coverage_areas(session)[0].area) == cells.keys()


def test_two_adjacent_windows_add_up(session, permian):
    mid = START + timedelta(days=40)
    whole = repo.area_coverage(session, START, T1)
    first = repo.area_coverage(session, START, repo.midnight(mid))
    second = repo.area_coverage(session, mid, T1)
    for cell, s in whole.items():
        for count in ("scenes", "held", "valid", "likely"):
            assert getattr(s, count) == getattr(first[cell], count) + getattr(second[cell], count)


def test_a_globe_cell_is_its_childrens_median(session, permian):
    from statistics import median

    cells = repo.area_coverage(session, START, T1)
    parent = cell_parent(cell_at(-103.60, 32.00))
    children = [s for c, s in cells.items() if cell_parent(c) == parent]
    globe = aggregate_stats(children)
    revisits = sorted(float("inf") if s.revisit_days is None else s.revisit_days for s in children)
    assert globe.revisit_days == median(revisits)
    assert globe.longest_gap_days == max(s.longest_gap_days for s in children)


def test_a_window_starts_no_earlier_than_its_search(session, permian):
    early = repo.area_coverage(session, START - timedelta(days=275), T1)
    assert early[cell_at(-103.60, 32.00)].window_days == 90
    pad = permian["sources"]["pad 7"]
    assert repo.source_searched_days(session, [pad]) == {
        pad: {"EMIT": [(START, END - timedelta(days=1))]}
    }
    # a sensor nobody searched for has no cells, rather than blind ones
    assert repo.area_coverage(session, START, T1, sensors=["Sentinel-2"]) == {}
