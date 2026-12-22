"""Gate G-COVER's numbers on the toy Permian, over 90 days (#94, #97)."""

import os
from datetime import date, timedelta

import pytest

from geoapps_core import aggregate_stats, cell_at, cell_parent, cells_in
from geoapps_db import repo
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
    assert (s.revisit_days, s.days_since) == (18, 52)
    # EMIT covered it five times since, all cloudy
    since = [p for p in passes if p.t > T1 - timedelta(days=52)]
    assert len(since) == 5 and not any(p.valid for p in since)


def test_the_map_agrees_with_the_source(session, permian):
    cells = repo.area_coverage(session, START, T1)
    pad = cells[cell_at(-103.60, 32.00)]
    assert (pad.valid, pad.likely, pad.longest_gap_days, pad.days_since) == (11, 1, 23, 7)
    assert cells[cell_at(-103.30, 31.95)].days_since == 52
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
    assert repo.source_searched_days(session, [pad]) == {pad: (START, END - timedelta(days=1))}
    assert repo.source_searched_days(session, [pad], sensors=["Sentinel-2"]) == {}
    # a sensor nobody searched for has no cells, rather than blind ones
    assert repo.area_coverage(session, START, T1, sensors=["Sentinel-2"]) == {}
