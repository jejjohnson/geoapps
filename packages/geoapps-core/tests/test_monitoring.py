"""Overdue and targets (#102; the Explorer's "Now: monitoring and overdue")."""

from datetime import UTC, datetime, timedelta

import pytest

from geoapps_core import no_free_look, overdue, target_broken, tasking_priority

T1 = datetime(2026, 12, 16, tzinfo=UTC)


def ago(days: float) -> datetime:
    return T1 - timedelta(days=days)


def test_overdue_is_days_since_over_the_revisit():
    # compressor station 12 and pad 7 of the design's toy Permian
    assert overdue(ago(52), 18, T1) == pytest.approx(52 / 18)  # 2.9
    assert overdue(ago(7), 90 / 11, T1) == pytest.approx(0.856, abs=1e-3)  # 0.9
    assert overdue(T1, 18, T1) == 0


def test_a_target_is_broken_once_more_than_its_days_have_passed():
    assert not target_broken(ago(30), 30, T1)
    assert target_broken(ago(30.01), 30, T1)


def test_tasking_goes_first_where_no_free_look_is_coming():
    # compressor station 12 and pad 7 of the design's Permian
    assert round(tasking_priority(52 / 18, 18.0), 2) == 1.33
    assert round(tasking_priority(7 / (90 / 11), 90 / 11), 2) == 0.15
    # nothing monitors it: the priority is how overdue it is
    assert no_free_look(None) == 1 and tasking_priority(2.9, None) == 2.9
