"""Coverage statistics over a window (#97; the Explorer's "Coverage statistics")."""

import math
from datetime import UTC, date, datetime, timedelta

import pytest

from geoapps_core import (
    aggregate_stats,
    cell_at,
    cell_parent,
    cell_polygon,
    cells_in,
    chance_of_look,
    day_stats,
    distinct_looks,
    globe_sample,
    in_the_dark,
    is_middle,
    likely_clear,
    searched_run,
    sensor_key,
    sun_elevation,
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


@pytest.mark.parametrize("offsets", [[], [0], [89], [3, 3, 4], PAD_7])
@pytest.mark.parametrize("end", [T1, T1 - timedelta(hours=11)])  # a window may end mid-day
def test_a_days_string_says_what_the_times_say(offsets, end):
    seen = "".join("1" if d in offsets else "0" for d in range(90))
    counts = {"scenes": 20, "held": 12, "likely": 2, "detection_limit": 100.0}
    assert day_stats(seen, T0, end, valid=len(offsets), **counts) == window_stats(
        days(*offsets), T0, end, **counts
    )


def test_a_days_string_that_does_not_fit_is_refused():
    counts = {"scenes": 1, "held": 1}
    with pytest.raises(ValueError, match="end after it starts"):
        day_stats("", T1, T0, valid=0, **counts)
    with pytest.raises(ValueError, match="leaves the window"):
        day_stats("0" * 90 + "1", T0, T1, valid=1, **counts)
    with pytest.raises(ValueError, match="do not fit"):
        day_stats("010", T0, T1, valid=0, **counts)


def test_a_globe_cell_takes_the_median_revisit_and_the_worst_gap():
    children = [stats(10), stats(10, 40), stats(10, 40, 70)]  # τ̄ = 90, 45, 30
    s = aggregate_stats(children)
    assert s.revisit_days == 45
    assert s.longest_gap_days == 80
    assert s.share_unseen == 0


def test_the_globe_reads_one_cell_in_seven_but_all_of_a_small_area():
    import h3

    globe_cell = cell_at(-103.5, 32.0, 3)
    children = set(h3.cell_to_children(globe_cell, 7))
    sample = globe_sample(children)
    assert len(sample) == len(children) // 7 == 343
    middles = {h3.cell_to_center_child(c, 7) for c in h3.cell_to_children(globe_cell, 6)}
    assert sample == middles == {c for c in children if is_middle(c)}
    edges = set(h3.cell_to_children(h3.cell_to_parent(min(children), 6), 7)) - sample
    assert globe_sample(edges) == edges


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


def test_emit_is_likely_clear_below_50_percent():
    assert likely_clear(49.9, "EMIT") and not likely_clear(50.0, "EMIT")
    assert not likely_clear(49.9, "Sentinel-2") and not likely_clear(49.9)
    assert not likely_clear(49.9, "EMIT", dark=True) and not likely_clear(-1.0, "EMIT")


def test_looks_within_the_hour_count_once():
    a = T0
    times = [a + timedelta(minutes=m) for m in (59, 0, 30, 60, 300)]
    assert distinct_looks(times) == [a, a + timedelta(minutes=60), a + timedelta(minutes=300)]


def test_a_hole_in_the_searches_is_not_bridged():
    def day(k: int) -> date:
        return date(2026, 9, 1) + timedelta(days=k)

    september, december, touching = (day(0), day(29)), (day(91), day(105)), (day(80), day(90))
    everything = day(0), day(200)
    assert searched_run([september, december], *everything) == december
    assert searched_run([december, touching, september], *everything) == (day(80), day(105))
    # one search inside another, and the window cuts both ends
    assert searched_run([december, (day(0), day(200))], day(10), day(150)) == (day(10), day(150))
    # a window that ends before the later search reads the earlier one
    assert searched_run([september, december], day(5), day(60)) == (day(5), day(29))
    assert searched_run([september], day(40), day(60)) is None


def test_sensor_key_drops_the_agency():
    names = ("EMIT (NASA)", "Sentinel-2 (ESA)", "Tanager", "Sentinel-2 - ESA", "EnMAP-DLR")
    assert [sensor_key(n) for n in names] == [
        "EMIT",
        "Sentinel-2",
        "Tanager",
        "Sentinel-2",
        "EnMAP-DLR",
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


def test_the_sun_stands_where_the_almanac_puts_it():
    # Greenwich at the June solstice: noon and midnight are 90° ± the latitude from the pole
    noon = datetime(2026, 6, 21, 12, 2, tzinfo=UTC)
    assert sun_elevation(noon, 0.0, 51.4779) == pytest.approx(90 - 51.4779 + 23.436, abs=0.02)
    midnight = noon - timedelta(hours=12)
    assert sun_elevation(midnight, 0.0, 51.4779) == pytest.approx(51.4779 + 23.436 - 90, abs=0.02)
    # overhead on the equator at the March equinox (20 March 2026, 14:46 UTC), 7.4 min of the
    # equation of time past noon at 39.7° W
    assert sun_elevation(datetime(2026, 3, 20, 14, 46, tzinfo=UTC), -39.7, 0.0) > 89.8


def test_a_scene_taken_in_the_dark_is_never_likely_clear():
    # EMIT over the Permian on the evening of 8 December: its catalog gives 0 % cloud at night
    night, day = (datetime(2026, 12, 8, hour, tzinfo=UTC) for hour in (6, 18))
    assert in_the_dark(night, -103.5, 32.0) and not in_the_dark(day, -103.5, 32.0)
    assert likely_clear(0.0) and not likely_clear(0.0, dark=True)
