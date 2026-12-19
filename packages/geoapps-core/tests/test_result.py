"""The result contract (#83): one envelope for every kind, its candidates' marks bound per kind.

The toy kind below is not methane on purpose: a second kind hands its results over through the same
envelope with marks of its own, and marks that fail its model are refused at parse (gate L2).
"""

from datetime import UTC, datetime

import pydantic
import pytest
from pydantic import BaseModel, Field

from geoapps_core import EventKind, SceneResult, SnapshotRef


class SlickMarks(BaseModel):
    """A toy second kind's marks: an oil slick's area and the detector's probability."""

    area_km2: float = Field(gt=0)
    p: float = Field(ge=0, le=1)
    thickness_class: str | None = None


SLICK = EventKind(
    name="toy_slick",
    title="Toy slick",
    geometry="Polygon",
    marks=SlickMarks,
    link="overlap_drift",
    entities=("vessel",),
)


def envelope(marks: dict) -> dict:
    """One SAR scene over one watch area, with one candidate carrying ``marks``."""
    square = [[[1.0, 1.0], [1.1, 1.0], [1.1, 1.1], [1.0, 1.1], [1.0, 1.0]]]
    return {
        "scene_id": "S1A_IW_GRDH_TOY",
        "sensor": "Sentinel-1A",
        "observed_at": datetime(2026, 9, 1, 6, 12, tzinfo=UTC),
        "recipe": {"content_hash": "a" * 64, "params": {"threshold_db": -22.0}},
        "scene": {"repo": "memory://s1", "snapshot_id": "SNAP", "group": "TOY"},
        "looks": [{"location_id": 7, "valid_fraction": 0.8}],
        "candidates": [
            {
                "geometry": {"type": "Polygon", "coordinates": square},
                "marks": marks,
                "location_id": 7,
            }
        ],
    }


def test_a_second_kind_round_trips_with_its_own_marks():
    """A result bound to the toy kind's marks survives JSON and keeps them typed."""
    bound = SceneResult[SLICK.marks]
    result = bound.model_validate(envelope({"area_km2": 3.5, "p": 0.8}))
    (cand,) = result.candidates
    assert isinstance(cand.marks, SlickMarks)
    assert cand.marks.area_km2 == 3.5

    again = bound.model_validate_json(result.model_dump_json())
    assert again == result
    assert again.candidates[0].marks.model_dump(exclude_none=True) == SLICK.validate_marks(
        {"area_km2": 3.5, "p": 0.8}
    )


@pytest.mark.parametrize(
    "marks",
    [
        {"area_km2": -1.0, "p": 0.5},
        {"area_km2": 1.0, "p": 1.5},
        {"p": 0.5},
    ],
)
def test_l2_marks_that_fail_the_kind_are_refused_at_parse(marks):
    """L2: the envelope refuses a candidate whose marks fail its kind's model, before any row."""
    with pytest.raises(pydantic.ValidationError, match="marks"):
        SceneResult[SLICK.marks].model_validate(envelope(marks))


def test_the_bare_envelope_keeps_marks_as_given():
    """Unbound, the envelope checks everything but the marks, and leaves them as dicts."""
    result = SceneResult.model_validate(envelope({"anything": 1}))
    assert result.candidates[0].marks == {"anything": 1}
    with pytest.raises(pydantic.ValidationError, match="valid_fraction"):
        SceneResult.model_validate(
            {**envelope({}), "looks": [{"location_id": 1, "valid_fraction": 2}]}
        )


def test_snapshot_href_names_the_group():
    ref = SnapshotRef(repo="s3://bucket/scenes", snapshot_id="SNAP", group="G1")
    assert ref.href == "s3://bucket/scenes#G1"
