"""The methane plume kind: its marks (gate L2) and how the platform finds it."""

import pydantic
import pytest

from geoapps_ch4_plume import CH4_PLUME
from geoapps_core import get_kind, kinds


def test_l2_plume_marks_validated():
    """L2: marks that fail the plume schema are refused."""
    ok = CH4_PLUME.validate_marks({"q_kg_h": 850, "q_sigma_kg_h": 210, "p": 0.9})
    assert ok["viability"] == 1.0
    for bad in (
        {"q_kg_h": -1, "q_sigma_kg_h": 1, "p": 0.5},
        {"q_kg_h": 1, "q_sigma_kg_h": 1, "p": 1.5},
        {},
    ):
        with pytest.raises(pydantic.ValidationError):
            CH4_PLUME.validate_marks(bad)


def test_unquantified_plume_and_point_geometry_allowed():
    marks = CH4_PLUME.validate_marks({"p": 0.9})
    assert marks == {"p": 0.9, "viability": 1.0}
    assert CH4_PLUME.accepts_geometry("Point")
    assert CH4_PLUME.accepts_geometry("MultiPolygon")
    assert not CH4_PLUME.accepts_geometry("LineString")


def test_kind_names_its_limit_mark():
    assert CH4_PLUME.limit_mark == "q_kg_h"
    assert CH4_PLUME.limit_mark in CH4_PLUME.marks.model_fields


def test_found_through_its_entry_points():
    """The core and the workers find the kind and its steps without importing it by name."""
    from geoapps_steps.jobs import run_job  # noqa: F401  (loads every kind's steps)
    from geoapps_steps.registry import REGISTRY

    assert get_kind("ch4_plume") is CH4_PLUME
    assert CH4_PLUME in kinds()
    assert {"seed_demo", "import_eye_on_methane"} <= set(REGISTRY)


def test_l2_a_scene_result_refuses_plume_marks_that_fail():
    """L2: the methane binding of the result contract refuses bad plume marks at parse."""
    from geoapps_ch4_plume.kind import PlumeMarks
    from geoapps_ch4_plume.scene import PlumeSceneResult

    def result(marks: dict) -> dict:
        return {
            "scene_id": "EMIT_TOY",
            "sensor": "EMIT (NASA)",
            "observed_at": "2026-09-01T17:05:00Z",
            "recipe": {"content_hash": "c" * 64},
            "scene": {"repo": "memory://emit", "snapshot_id": "S", "group": "TOY"},
            "looks": [],
            "candidates": [{"geometry": {"type": "Point", "coordinates": [0, 0]}, "marks": marks}],
        }

    ok = PlumeSceneResult.model_validate(result({"q_kg_h": 900.0, "p": 0.92}))
    assert isinstance(ok.candidates[0].marks, PlumeMarks)
    with pytest.raises(pydantic.ValidationError, match="marks"):
        PlumeSceneResult.model_validate(result({"q_kg_h": 900.0, "p": 7.0}))
