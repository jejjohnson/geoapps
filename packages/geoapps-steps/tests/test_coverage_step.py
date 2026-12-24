"""The coverage step (#97): catalog rows and our looks, counted per day, cell and sensor."""

import os
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import Text, cast, func, select, text
from sqlalchemy.dialects.postgresql import ARRAY

from geoapps_core import cell_at, cells_in, cloud_percent, globe_sample, is_middle
from geoapps_db import repo
from geoapps_db.models import CatalogScene, CoverageDay, CoverageExtent, LookEstimate
from geoapps_db.models.monitor import MIDDLE_CELL
from geoapps_db.testing import reset_database
from geoapps_steps.registry import REGISTRY, StepContext
from geoapps_steps.steps import coverage as cov

URL = os.environ.get("GEOAPPS_TEST_DATABASE_URL")
END = date(2026, 12, 15)
KIND = "ch4_plume"
CONFIG = """
[[sources]]
name = "cmr"
kind = "cmr"
url = "https://cmr.test"
collections = ["EMITL2ARFL"]
sensors = { EMITL2ARFL = "EMIT" }

[[sources]]
name = "forward stream"
kind = "cmr"
url = "https://cmr.test"
collections = ["EMIT_NRT"]
sensors = { EMIT_NRT = "EMIT" }

[[sources]]
name = "stac"
url = "https://stac.test"
collections = ["sentinel-2-l2a"]
"""


def box(west: float, south: float, east: float, north: float) -> dict:
    ring = [[west, south], [east, south], [east, north], [west, north], [west, south]]
    return {"type": "Polygon", "coordinates": [ring]}


BASIN = box(-103.6, 31.8, -103.4, 32.0)
WEST_HALF, EAST_HALF = (-103.55, 31.9), (-103.45, 31.9)


def row(scene_id: str, days_ago: int, cloud: float | None, bounds=(-104, 31, -103, 33), hour=18):
    """A catalog's row, as geocatalog's SourceRow gives it."""
    import pandas as pd
    import shapely

    t = pd.Timestamp(datetime(END.year, END.month, END.day, hour, tzinfo=UTC)) - pd.Timedelta(
        days=days_ago
    )
    return SimpleNamespace(
        id=scene_id,
        geometry=shapely.box(*bounds),
        interval=pd.Interval(t, t + pd.Timedelta(seconds=12), closed="both"),
        properties={} if cloud is None else {"eo:cloud_cover": cloud},
    )


@pytest.fixture()
def session(monkeypatch, tmp_path):
    if not URL:
        pytest.skip("set GEOAPPS_TEST_DATABASE_URL to run database tests")
    reset_database(URL)
    (tmp_path / "geoapps.toml").write_text(CONFIG)
    monkeypatch.setenv("GEOAPPS_CONFIG", str(tmp_path / "geoapps.toml"))
    from geoapps_db import session_scope

    with session_scope(URL) as s:
        yield s


@pytest.fixture()
def catalogs(monkeypatch):
    """The catalogs' answers by collection, and every search asked of them."""
    listed: dict[str, list | Exception] = {
        "EMITL2ARFL": [],
        "EMIT_NRT": [],
        "sentinel-2-l2a": [],
    }
    asked: list[tuple] = []

    def search_catalog(src, collection, bbox, first, last):
        asked.append((collection, first, last))
        found = listed[collection]
        if isinstance(found, Exception):
            raise found
        return [r for r in found if first <= r.interval.left.date() <= last]

    monkeypatch.setattr(cov, "search_catalog", search_catalog)
    return SimpleNamespace(listed=listed, asked=asked)


def run(session, **params) -> dict:
    step = REGISTRY["coverage"]
    run_id = repo.start_run(session, etl=step.name, versions={}).id
    return step.run({"end": END.isoformat(), **params}, StepContext(session=session, run_id=run_id))


def basin(session) -> int:
    return repo.add_location(
        session, name="basin", area=BASIN, by="t", sensors=["EMIT"], status="monitored"
    ).id


def counts_at(session, lon_lat: tuple[float, float], sensor: str = "EMIT") -> list[tuple]:
    c = CoverageDay
    return [
        tuple(r)
        for r in session.execute(
            select(c.day, c.scenes, c.held, c.clear, c.likely_clear)
            .where(c.cell == cell_at(*lon_lat), c.sensor == sensor)
            .order_by(c.day)
        )
    ]


def test_counts_what_the_catalog_lists(session, catalogs):
    basin(session)
    catalogs.listed["EMITL2ARFL"] = [
        row("clear", 2, 10.0),
        row("cloudy", 1, 80.0),
        row("no cloud cover", 0, None),
        # two tiles of one overpass, both over the west half
        row("tile 1", 3, 90.0, bounds=(-104, 31, -103.5, 33)),
        row("tile 2", 3, 5.0, bounds=(-104, 31, -103.5, 33)),
    ]
    out = run(session)
    assert (out["scenes"], out["failed"]) == (5, [])
    day = [END - timedelta(days=k) for k in range(4)]
    assert counts_at(session, WEST_HALF) == [
        (day[3], 1, 0, 0, 1),
        (day[2], 1, 0, 0, 1),
        (day[1], 1, 0, 0, 0),
        (day[0], 1, 0, 0, 0),
    ]
    assert [r[0] for r in counts_at(session, EAST_HALF)] == [day[2], day[1], day[0]]
    # only the area's own cells, though every scene reaches far outside it
    assert set(session.scalars(select(CoverageDay.cell))) == cells_in(BASIN)
    # a rerun counts the same days again, not twice
    assert run(session)["rows"] == out["rows"]
    assert session.scalar(select(func.count()).select_from(CatalogScene)) == 5


def test_our_look_replaces_the_guess_over_its_own_ground(session, catalogs):
    lid = basin(session)
    pad = repo.add_source(session, "pad", *EAST_HALF, event_kind=KIND).id
    emit = repo.upsert_sensor(session, "EMIT (NASA)", detection_limits={KIND: 500.0})
    catalogs.listed["EMITL2ARFL"] = [row("scene", 1, 10.0)]
    repo.add_looks(
        session,
        location_id=lid,
        event_kind=KIND,
        observed_at=datetime(2026, 12, 14, 18, 0, 5, tzinfo=UTC),
        valid_fraction=0.9,
        sensor_id=emit,
        scene_id="scene",
        detection_limit=260.0,
        at_sources={pad: (0.0, "cloud")},
    )
    run(session, kind=KIND)
    day = END - timedelta(days=1)
    # the basin was clear, the pad under a cloud: its own cell says so
    assert counts_at(session, WEST_HALF) == [(day, 1, 1, 1, 0)]
    assert counts_at(session, EAST_HALF) == [(day, 1, 1, 0, 0)]
    limits = dict(session.execute(select(CoverageDay.cell, CoverageDay.detection_limit)).all())
    assert limits[cell_at(*WEST_HALF)] == 260.0 and limits[cell_at(*EAST_HALF)] is None


def test_a_look_over_a_basin_saw_only_the_part_its_scene_covered(session, catalogs):
    lid = basin(session)
    emit = repo.upsert_sensor(session, "EMIT (NASA)", detection_limits={KIND: 500.0})
    catalogs.listed["EMITL2ARFL"] = [row("west", 1, 50.0, bounds=(-104, 31, -103.5, 33))]
    repo.add_observation(
        session,
        location_id=lid,
        observed_at=datetime(2026, 12, 14, 18, tzinfo=UTC),
        valid_fraction=0.9,
        sensor_id=emit,
        scene_id="west",
    )
    run(session)
    assert counts_at(session, WEST_HALF) == [(END - timedelta(days=1), 1, 1, 1, 0)]
    assert counts_at(session, EAST_HALF) == []


def test_ingesting_a_likely_clear_scene_records_the_pair(session, catalogs):
    lid = basin(session)
    emit = repo.upsert_sensor(session, "EMIT (NASA)", detection_limits={})
    catalogs.listed["EMITL2ARFL"] = [row("listed first", 1, 40.0), row("held first", 4, 60.0)]
    before = repo.add_observation(
        session,
        location_id=lid,
        observed_at=datetime(2026, 12, 11, 18, tzinfo=UTC),
        valid_fraction=1.0,
        sensor_id=emit,
        scene_id="held first",
    )
    # held before any catalog was searched: the run pairs it
    assert run(session)["pairs"] == 1
    # listed, then ingested: the look is paired as it is recorded
    after = repo.add_observation(
        session,
        location_id=lid,
        observed_at=datetime(2026, 12, 14, 18, tzinfo=UTC),
        valid_fraction=0.1,
        invalid_reason="cloud",
        sensor_id=emit,
        scene_id="listed first",
    )
    c = LookEstimate
    pairs = {
        oid: tuple(rest)
        for oid, *rest in session.execute(
            select(c.observation_id, c.scene_cloud, c.likely_clear, c.clear)
        )
    }
    # 40 % is under EMIT's own limit, not the one the other sensors share
    assert pairs == {before.id: (60.0, False, True), after.id: (40.0, True, False)}


def test_a_source_nobody_read_makes_no_pair(session, catalogs):
    lid = basin(session)
    repo.add_source(session, "pad", *EAST_HALF, event_kind=KIND)
    emit = repo.upsert_sensor(session, "EMIT (NASA)", detection_limits={})
    catalogs.listed["EMITL2ARFL"] = [row("scene", 1, 10.0)]
    run(session)
    # the area was partly seen, so the look at the pad is UNSEEN_AT_SOURCE
    looks = repo.add_looks(
        session,
        location_id=lid,
        event_kind=KIND,
        observed_at=datetime(2026, 12, 14, 18, tzinfo=UTC),
        valid_fraction=0.7,
        sensor_id=emit,
    )
    assert len(looks) == 2
    assert session.scalars(select(LookEstimate.observation_id)).all() == [looks[0].id]


def test_a_failed_catalog_keeps_the_others(session, catalogs):
    basin(session)
    catalogs.listed["EMITL2ARFL"] = ConnectionError("no route")
    catalogs.listed["sentinel-2-l2a"] = [row("s2", 1, 5.0)]
    assert run(session)["failed"] == ["EMIT"]
    assert counts_at(session, WEST_HALF, "sentinel-2-l2a") == [
        (END - timedelta(days=1), 1, 0, 0, 1)
    ]
    # the days EMIT was not read are not claimed as searched
    assert session.scalars(select(CoverageExtent.sensor)).all() == ["sentinel-2-l2a"]
    catalogs.listed["sentinel-2-l2a"] = ConnectionError("no route")
    with pytest.raises(RuntimeError, match="every catalog failed"):
        run(session)


def test_a_run_after_a_pause_reads_the_days_in_between(session, catalogs):
    basin(session)
    run(session, end=(END - timedelta(days=60)).isoformat(), days=5)
    catalogs.asked.clear()
    catalogs.listed["EMITL2ARFL"] = [row("in the pause", 30, 5.0)]
    run(session, days=5)
    assert catalogs.asked[0] == ("EMITL2ARFL", END - timedelta(days=59), END)
    assert counts_at(session, WEST_HALF) == [(END - timedelta(days=30), 1, 0, 0, 1)]


def look(session, location_id: int, days_ago: int, *, clear: bool = True, **kw) -> None:
    emit = repo.upsert_sensor(session, "EMIT (NASA)", detection_limits={})
    repo.add_observation(
        session,
        location_id=location_id,
        observed_at=datetime(2026, 12, 15, 18, tzinfo=UTC) - timedelta(days=days_ago),
        valid_fraction=0.9 if clear else 0.1,
        invalid_reason=None if clear else "cloud",
        sensor_id=emit,
        **kw,
    )


def test_a_look_at_one_granule_says_nothing_of_the_next(session, catalogs):
    lid = basin(session)
    catalogs.listed["EMITL2ARFL"] = [
        row("west", 1, 5.0, bounds=(-104, 31, -103.5, 33)),
        row("east", 1, 95.0, bounds=(-103.5, 31, -103, 33)),
    ]
    look(session, lid, 1, scene_id="west")
    run(session)
    day = END - timedelta(days=1)
    assert counts_at(session, WEST_HALF) == [(day, 1, 1, 1, 0)]
    assert counts_at(session, EAST_HALF) == [(day, 1, 0, 0, 0)]
    look(session, lid, 1, clear=False, scene_id="east")
    run(session)
    assert counts_at(session, EAST_HALF) == [(day, 1, 1, 0, 0)]


def test_a_run_over_older_days_counts_up_to_the_newer_ones(session, catalogs):
    basin(session)
    run(session, days=5)
    catalogs.listed["EMITL2ARFL"] = [row("in between", 30, 5.0)]
    out = run(session, end=(END - timedelta(days=60)).isoformat(), days=5)
    assert (out["first"], out["last"]) == ("2026-10-12", "2026-12-10")
    assert counts_at(session, WEST_HALF) == [(END - timedelta(days=30), 1, 0, 0, 1)]


def test_every_collection_of_a_sensor_reads_the_pause(session, catalogs):
    basin(session)
    run(session, end=(END - timedelta(days=60)).isoformat(), days=5)
    catalogs.listed["EMIT_NRT"] = [row("in the pause", 30, 5.0)]
    run(session, days=5)
    assert counts_at(session, WEST_HALF) == [(END - timedelta(days=30), 1, 0, 0, 1)]
    # one of them failing leaves the sensor's days unsearched
    catalogs.listed["EMIT_NRT"] = ConnectionError("no route")
    last = select(CoverageExtent.last_day).where(CoverageExtent.sensor == "EMIT")
    run(session, end=(END + timedelta(days=1)).isoformat(), days=5)
    assert session.scalar(last) == END


def test_a_search_that_stopped_is_not_a_place_that_went_dark(session, catalogs):
    basin(session)
    catalogs.listed["EMITL2ARFL"] = [row(f"s{k}", k, 5.0) for k in range(60, 90, 5)]
    run(session, end=(END - timedelta(days=60)).isoformat(), days=30)
    start, end = END - timedelta(days=89), repo.midnight(END + timedelta(days=1))
    s = repo.area_coverage(session, start, end)[cell_at(*WEST_HALF)]
    assert (s.window_days, s.valid, s.revisit_days, s.days_since) == (30, 6, 5, 1)


def test_a_look_from_a_backfill_is_counted_on_its_old_day(session, catalogs):
    lid = basin(session)
    catalogs.listed["EMITL2ARFL"] = [row("old", 45, 5.0)]
    run(session, days=90)
    assert counts_at(session, WEST_HALF) == [(END - timedelta(days=45), 1, 0, 0, 1)]
    look(session, lid, 45, clear=False, scene_id="old")
    run(session)
    assert counts_at(session, WEST_HALF) == [(END - timedelta(days=45), 1, 1, 0, 0)]


def test_a_backfilled_look_after_midnight_recounts_the_day_its_overpass_began(session, catalogs):
    lid = basin(session)
    late = row("late", 46, 5.0, hour=23)
    late.interval = type(late.interval)(
        late.interval.left + timedelta(minutes=50), late.interval.right + timedelta(minutes=50)
    )
    catalogs.listed["EMITL2ARFL"] = [late]
    run(session, days=90)
    began = END - timedelta(days=46)
    # at dusk, so not likely clear
    assert counts_at(session, WEST_HALF) == [(began, 1, 0, 0, 0)]
    repo.add_observation(
        session,
        location_id=lid,
        observed_at=repo.midnight(began + timedelta(days=1)) + timedelta(minutes=10),
        valid_fraction=0.1,
        invalid_reason="cloud",
        sensor_id=repo.upsert_sensor(session, "EMIT (NASA)", detection_limits={}),
    )
    run(session)
    assert counts_at(session, WEST_HALF) == [(began, 1, 1, 0, 0)]


def test_a_scene_elsewhere_does_not_split_an_overpass(session, catalogs):
    basin(session)
    repo.add_location(session, name="sea", area=box(60, 20, 60.2, 20.2), by="t", status="monitored")
    t = [row(k, 1, 5.0) for k in ("a", "b")]
    for r, minutes in zip(t, (-1, 1), strict=True):
        r.interval = type(r.interval)(
            *(x + timedelta(minutes=minutes) for x in (r.interval.left, r.interval.right))
        )
    # 61 minutes before the second tile, 59 before the first
    sea = row("sea", 1, 5.0, bounds=(59, 19, 61, 21), hour=17)
    catalogs.listed["EMITL2ARFL"] = [*t, sea]
    run(session)
    assert counts_at(session, WEST_HALF) == [(END - timedelta(days=1), 1, 0, 0, 1)]


def test_looks_from_before_the_search_stay_out_of_its_window(session, catalogs):
    lid = basin(session)
    run(session, days=30)
    for days_ago in (80, 70, 10):
        look(session, lid, days_ago)
    catalogs.listed["EMITL2ARFL"] = ConnectionError("no route")
    run(session, days=90)
    start, end = END - timedelta(days=89), repo.midnight(END + timedelta(days=1))
    s = repo.area_coverage(session, start, end, sensors=["EMIT"])[cell_at(*WEST_HALF)]
    assert (s.window_days, s.held, s.valid) == (30, 1, 1)


def test_areas_searched_over_different_days_each_keep_their_own_window(session):
    cells = {}
    for name, west, first_ago in (("long", -103.55, 29), ("short", -100.55, 9)):
        repo.add_location(
            session,
            name=name,
            area=box(west, 31.9, west + 0.005, 31.905),
            by="t",
            status="monitored",
        )
        area = repo.coverage_areas(session)[-1]
        first = END - timedelta(days=first_ago)
        repo.record_search(session, area, "EMIT", first, END)
        (cell,) = cells_in(area.area)
        # the look before the short search is outside its window
        days = [END - timedelta(days=20), END - timedelta(days=4)]
        rows = [(cell, day, "EMIT", 2, 0, 0, 2, None) for day in days]
        repo.replace_coverage(session, [cell], days[0], END, rows)
        cells[name] = cell
    end = repo.midnight(END + timedelta(days=1))
    got = repo.area_coverage(session, END - timedelta(days=29), end)
    long, short = got[cells["long"]], got[cells["short"]]
    assert (long.window_days, long.valid, long.longest_gap_days, long.days_since) == (30, 4, 16, 5)
    assert (short.window_days, short.valid, short.longest_gap_days, short.days_since) == (
        10,
        2,
        5,
        5,
    )


def test_the_globes_sample_has_the_same_statistics_as_the_whole(session, catalogs):
    basin(session)
    catalogs.listed["EMITL2ARFL"] = [row("a", 3, 5.0), row("b", 9, 5.0)]
    tiny = box(-100.55, 31.9, -100.545, 31.905)  # one cell, and not a middle one
    assert not any(is_middle(c) for c in cells_in(tiny))
    repo.add_location(session, name="tiny", area=tiny, by="t", status="monitored")
    run(session)
    window = END - timedelta(days=29), repo.midnight(END + timedelta(days=1))
    whole = repo.area_coverage(session, *window)
    sample = repo.area_coverage(session, *window, sampled=True)
    assert set(sample) == globe_sample(whole) < set(whole)
    assert sample == {c: whole[c] for c in sample}
    assert any(s.valid for c, s in sample.items() if is_middle(c))


def test_postgres_and_h3_agree_on_the_middle_cells(session):
    cells = sorted(cells_in(BASIN))
    asked = select(func.unnest(cast(cells, ARRAY(Text))).label("cell")).subquery()
    found = session.scalars(select(asked.c.cell).where(text(MIDDLE_CELL)))
    assert set(found) == {c for c in cells if is_middle(c)} != set()


def test_an_area_smaller_than_a_cell_is_counted(session, catalogs):
    tiny = box(-103.55, 31.9, -103.545, 31.905)
    repo.add_location(session, name="tiny", area=tiny, by="t", status="monitored")
    catalogs.listed["EMITL2ARFL"] = [row("scene", 1, 5.0)]
    assert run(session)["rows"] == 1
    end = repo.midnight(END + timedelta(days=1))
    (s,) = repo.area_coverage(session, END - timedelta(days=10), end).values()
    assert (s.scenes, s.valid) == (1, 1)


def test_a_moved_point_is_searched_again(session, catalogs):
    pad = repo.add_source(session, "pad", *WEST_HALF, event_kind=KIND).id
    repo.add_point(session, source_id=pad, radius_m=500.0, by="t", status="monitored")
    catalogs.listed["EMITL2ARFL"] = [row("scene", 1, 5.0)]
    run(session, days=90)
    end = repo.midnight(END + timedelta(days=1))
    first = END - timedelta(days=89)
    assert repo.source_searched_days(session, [pad]) == {
        pad: {"EMIT": [(first, END)], "sentinel-2-l2a": [(first, END)]}
    }
    repo.move_source(session, pad, lon=-103.3, lat=31.9, by="t")
    assert repo.source_searched_days(session, [pad]) == {pad: {}}
    run(session)
    (s,) = repo.area_coverage(session, first, end).values()
    assert (s.window_days, s.valid) == (30, 1)


def test_the_best_limit_wins_where_clear_looks_overlap(session, catalogs):
    lid = basin(session)
    pad = repo.add_source(session, "pad", *WEST_HALF, event_kind=KIND).id
    for limit in (400.0, 260.0, 500.0):  # the best one neither first nor last
        look(session, lid, 1, detection_limit=limit, scene_id=f"{limit}")
        look(session, lid, 1, detection_limit=limit, scene_id=f"{limit}", source_id=pad)
    run(session)
    limits = session.scalars(select(CoverageDay.detection_limit).distinct()).all()
    assert limits == [260.0]
    (seen,) = repo.source_passes(
        session, [pad], repo.midnight(END - timedelta(days=2)), repo.midnight(END)
    )[pad]
    assert seen.detection_limit == 260.0


def test_a_source_reads_an_overpass_once_across_the_edge_of_two_windows(session, catalogs):
    lid = basin(session)
    pad = repo.add_source(session, "pad", *WEST_HALF, event_kind=KIND).id
    late = row("late", 2, 5.0, hour=23)
    late.interval = type(late.interval)(
        *(x + timedelta(minutes=50) for x in (late.interval.left, late.interval.right))
    )
    catalogs.listed["EMITL2ARFL"] = [late]
    run(session)
    emit = repo.upsert_sensor(session, "EMIT (NASA)", detection_limits={})
    edge = repo.midnight(END - timedelta(days=1))
    repo.add_observation(
        session,
        location_id=lid,
        source_id=pad,
        observed_at=edge + timedelta(minutes=10),
        valid_fraction=0.0,
        invalid_reason="cloud",
        sensor_id=emit,
    )
    day = timedelta(days=1)
    (before,) = repo.source_passes(session, [pad], edge - day, edge)[pad]
    assert (before.held, before.valid) == (True, False)
    assert repo.source_passes(session, [pad], edge, edge + day)[pad] == []


def test_an_overpass_across_midnight_is_one_on_its_first_day(session, catalogs):
    basin(session)
    late = row("late", 2, 5.0, hour=23)
    late.interval = type(late.interval)(
        late.interval.left + timedelta(minutes=50), late.interval.right + timedelta(minutes=50)
    )
    catalogs.listed["EMITL2ARFL"] = [late, row("early", 1, 5.0, hour=0)]
    run(session)
    assert counts_at(session, WEST_HALF) == [(END - timedelta(days=2), 1, 0, 0, 0)]  # dusk
    # also when the run starts on the second day
    run(session, days=2)
    assert counts_at(session, WEST_HALF) == [(END - timedelta(days=2), 1, 0, 0, 0)]


def test_a_scene_in_the_dark_counts_as_a_scene_and_not_as_likely_clear(session, catalogs):
    basin(session)
    catalogs.listed["EMITL2ARFL"] = [row("night", 3, 0.0, hour=6), row("day", 2, 0.0)]
    run(session)
    assert counts_at(session, WEST_HALF) == [
        (END - timedelta(days=3), 1, 0, 0, 0),
        (END - timedelta(days=2), 1, 0, 0, 1),
    ]


def test_a_cloudy_tile_whose_share_of_the_area_is_all_clear_in_its_neighbour_adds_nothing(
    session, catalogs
):
    basin(session)
    # over the basin the clear tile wins, and what is left of the cloudy one lies outside it
    catalogs.listed["EMITL2ARFL"] = [
        row("clear", 2, 0.0),
        row("cloudy", 2, 90.0, bounds=(-103.5, 31, -102, 33)),
    ]
    run(session)
    for half in (WEST_HALF, EAST_HALF):
        assert counts_at(session, half) == [(END - timedelta(days=2), 1, 0, 0, 1)]


def test_catalog_values_are_read_defensively():
    assert [cloud_percent(v) for v in (12, "7.5", None, -1, 101, float("nan"), "n/a")] == [
        12.0,
        7.5,
        *[None] * 5,
    ]


def test_a_catalog_that_lists_scenes_late_is_read_further_back(session, catalogs, tmp_path):
    late = 'collections = ["sentinel-2-l2a"]\nlate_days = 40\n'
    config = CONFIG.replace('collections = ["sentinel-2-l2a"]\n', late)
    (tmp_path / "geoapps.toml").write_text(config)
    basin(session)
    run(session, days=5)
    catalogs.asked.clear()
    # published since the first run, and older than the days asked for
    catalogs.listed["sentinel-2-l2a"] = [row("late", 35, 10.0)]
    out = run(session, days=5)
    first = END - timedelta(days=4)
    assert ("EMITL2ARFL", first, END) in catalogs.asked
    assert ("sentinel-2-l2a", first - timedelta(days=40), END) in catalogs.asked
    assert out["first"] == str(first - timedelta(days=40))
    day = END - timedelta(days=35)
    assert counts_at(session, WEST_HALF, "sentinel-2-l2a") == [(day, 1, 0, 0, 1)]


def test_search_goes_through_geocatalog(monkeypatch):
    from geocatalog import sources

    from geoapps_core.config import SourceConfig

    asked = {}

    class Fake:
        def __init__(self, *args, **kwargs):
            asked["init"] = (args, kwargs)

        def query(self, bbox, interval, *, collection, filters):
            asked["query"] = (
                bbox,
                interval.left.isoformat(),
                interval.right.isoformat(),
                collection,
                filters,
            )
            return iter(())

    monkeypatch.setattr(sources, "STACSource", Fake, raising=False)
    monkeypatch.setattr(sources, "CMRSource", Fake, raising=False)
    bbox = (-104.0, 31.0, -103.0, 32.0)
    tanager = {"cm:scene:instrument": {"eq": "tan"}}
    for kind, init, query in (
        ("cmr", ((), {"endpoint": "https://c.test"}), {}),
        ("stac", (("https://c.test",), {"name": "c"}), tanager),
    ):
        src = SourceConfig(name="c", kind=kind, url="https://c.test", query=query)
        assert list(cov.search_catalog(src, "X", bbox, date(2026, 1, 1), date(2026, 1, 2))) == []
        assert asked["init"] == init
        assert asked["query"] == (
            bbox,
            "2026-01-01T00:00:00+00:00",
            "2026-01-02T23:59:59+00:00",
            "X",
            query or None,
        )
