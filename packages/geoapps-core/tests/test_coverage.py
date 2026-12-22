"""Coverage statistics over a window (#97; the Explorer's "Coverage statistics")."""

import math
from datetime import UTC, datetime, timedelta

import pytest

from geoapps_core import (
    aggregate_stats,
    cell_at,
    cell_parent,
    cell_polygon,
    cells_in,
    chance_of_look,
    distinct_looks,
    likely_clear,
    sensor_key,
    window_stats,
)

T0 = datetime(2026, 9, 17, tzinfo=UTC)
T1 = T0 + timedelta(days=90)
# pad 7's clear looks in the design's toy Permian, in days from the window's start: ten we hold,
# and one likely clear scene we do not (day 83)
PAD_7 = [4, 11, 17, 40, 45, 51, 57, 63, 69, 72, 83]


def days(*offsets: float) -> list[datetime]:
    return [T0 + timedelta(days=d) for d in offsets]


def stats(*offsets: float, **counts):
    return window_stats(days(*offsets), T0, T1, **{"scenes": 1, "held": 1, **counts})


def test_pad_7_over_90_days():
    s = stats(*PAD_7, scenes=16, held=15, likely=1)
    assert (s.valid, s.likely, s.held) == (11, 1, 15)
    assert s.revisit_days == pytest.approx(90 / 11)  # 8.2 d
    assert s.longest_gap_days == 23
    assert s.days_since == 7
    assert chance_of_look(7, s.revisit_days) == pytest.approx(0.575, abs=1e-3)


def test_a_place_never_seen_has_no_revisit():
    s = stats()
    assert (s.revisit_days, s.days_since, s.share_unseen) == (None, None, 1.0)
    assert s.longest_gap_days == 90
    assert chance_of_look(7, None) == 0.0


def test_the_gap_counts_the_ends_of_the_window():
    assert stats(1, 2).longest_gap_days == 88
    assert stats(80).longest_gap_days == 80


def test_an_empty_window_is_refused():
    with pytest.raises(ValueError, match="end after it starts"):
        window_stats([], T1, T0, scenes=0, held=0)
    with pytest.raises(ValueError, match="leave the window"):
        stats(90)


def test_a_globe_cell_takes_the_median_revisit_and_the_worst_gap():
    children = [stats(10), stats(10, 40), stats(10, 40, 70)]  # τ̄ = 90, 45, 30
    s = aggregate_stats(children)
    assert s.revisit_days == 45
    assert s.longest_gap_days == 80
    assert s.share_unseen == 0


def test_a_mostly_unseen_globe_cell_is_never_seen():
    s = aggregate_stats([stats(10), stats(), stats()])
    assert s.revisit_days is None and s.share_unseen == pytest.approx(2 / 3)
    with pytest.raises(ValueError, match="no cells"):
        aggregate_stats([])


def test_likely_clear_is_below_30_percent():
    assert likely_clear(29.9) and likely_clear(0.0)
    assert not likely_clear(30.0)
    # unknown, or a catalog's fill value
    assert not likely_clear(None) and not likely_clear(-1.0) and not likely_clear(math.nan)


def test_looks_within_the_hour_count_once():
    a = T0
    times = [a + timedelta(minutes=m) for m in (59, 0, 30, 60, 300)]
    assert distinct_looks(times) == [a, a + timedelta(minutes=60), a + timedelta(minutes=300)]


def test_sensor_key_drops_the_agency():
    assert [sensor_key(n) for n in ("EMIT (NASA)", "Sentinel-2 (ESA)", "Tanager")] == [
        "EMIT",
        "Sentinel-2",
        "Tanager",
    ]


def test_cells_cover_an_area_and_nest():
    ring = [[-103.6, 31.8], [-103.4, 31.8], [-103.4, 32.0], [-103.6, 32.0], [-103.6, 31.8]]
    area = {"type": "Polygon", "coordinates": [ring]}
    cells = cells_in(area)
    assert 60 < len(cells) < 100  # about 420 km² at 5.2 km² a cell
    assert cell_at(-103.5, 31.9) in cells
    assert {cell_parent(c) for c in cells} >= {cell_parent(cell_at(-103.5, 31.9))}
    # an area smaller than a cell still has one
    tiny = {"type": "Polygon", "coordinates": [[[0, 0], [1e-4, 0], [1e-4, 1e-4], [0, 0]]]}
    assert cells_in(tiny) == {cell_at(0, 0)}


def test_a_cell_across_the_antimeridian_stays_in_one_piece():
    ring = cell_polygon(cell_at(180.0, 10.0, 3))["coordinates"][0]
    assert ring[0] == ring[-1]
    assert max(p[0] for p in ring) - min(p[0] for p in ring) < 5
