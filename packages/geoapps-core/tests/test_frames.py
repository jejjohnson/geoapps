"""The times a tile service has frames for (#104)."""

from datetime import UTC, datetime, timedelta

import pytest

from geoapps_core import FrameSpan, clip_spans, disk_sees, parse_spans, split_view

DAY = timedelta(days=1)
TEN = timedelta(minutes=10)


def at(*args: int) -> datetime:
    return datetime(*args, tzinfo=UTC)


def test_a_time_domain_is_read_into_spans_oldest_first():
    domain = "2026-12-10T00:00:00Z/2026-12-10T06:20:00Z/PT10M, 2026-12-01/2026-12-05/P1D,2026-12-08"
    assert parse_spans(domain) == [
        FrameSpan(at(2026, 12, 1), at(2026, 12, 5), DAY),
        FrameSpan(at(2026, 12, 8), at(2026, 12, 8), DAY),
        FrameSpan(at(2026, 12, 10), at(2026, 12, 10, 6, 20), TEN),
    ]
    assert parse_spans("") == []


@pytest.mark.parametrize("domain", ["2026-01-01/2026-12-01/P1M", "2026-01-01/2026-12-01", "now"])
def test_a_domain_that_cannot_be_stepped_is_refused(domain):
    with pytest.raises(ValueError):
        parse_spans(domain)


def test_a_window_keeps_whole_frames_and_leaves_out_its_end():
    disk = FrameSpan(at(2026, 12, 1, 0, 5), at(2026, 12, 3), TEN)
    [cut] = clip_spans([disk], at(2026, 12, 2), at(2026, 12, 2, 1, 5))
    assert (cut.start, cut.end) == (at(2026, 12, 2, 0, 5), at(2026, 12, 2, 0, 55))
    days = FrameSpan(at(2026, 12, 1), at(2026, 12, 20), DAY)
    [cut] = clip_spans([days], at(2026, 11, 1), at(2026, 12, 4))
    assert (cut.start, cut.end) == (at(2026, 12, 1), at(2026, 12, 3))
    assert clip_spans([days], at(2026, 12, 21), at(2026, 12, 30)) == []


def test_a_view_is_split_at_the_date_line_and_brought_back_from_other_copies_of_the_world():
    permian = (-104, 31, -102, 33)
    assert split_view((256, 31, 258, 33)) == split_view((-464, 31, -462, 33)) == [permian]
    assert split_view((176, -20, 184, -14)) == [(176, -20, 180, -14), (-180, -20, -176, -14)]
    assert split_view((-184, -20, -176, -14)) == split_view((176, -20, 184, -14))
    assert split_view((-250, -95, 250, 95)) == [(-180, -90, 180, 90)]


def test_a_disk_reaches_75_degrees_and_any_of_a_box_will_do():
    goes_east, himawari = -75.2, 140.7
    assert disk_sees(goes_east, (-104, 31, -102, 33))  # the Permian
    assert not disk_sees(goes_east, (50, 35, 60, 42))  # Turkmenistan
    assert disk_sees(himawari, (-171, -1, -169, 1))  # across the date line
    assert not disk_sees(himawari, (139, 79, 141, 81))
    assert disk_sees(goes_east, (-170, -60, 180, 75))  # most of the world
