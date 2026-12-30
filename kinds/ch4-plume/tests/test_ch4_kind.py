"""The methane plume kind: its marks (gate L2) and how the platform finds it."""

import math

import pydantic
import pytest

from geoapps_ch4_plume import CH4_PLUME
from geoapps_core import get_kind, kinds
from geoapps_db import repo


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


def test_a_plume_is_sized_by_its_flux():
    marks = CH4_PLUME.validate_marks({"q_kg_h": 850.0, "q_sigma_kg_h": 210.0, "p": 0.9})
    assert (CH4_PLUME.size_of(marks), CH4_PLUME.size_sigma_of(marks)) == (850.0, 210.0)
    assert CH4_PLUME.size.unit == "kg/h"


def test_the_queue_weighs_a_plume_against_100_kg_h():
    """π = p · v · log(1 + Q / 100) · (1 + n) for a fresh plume; one without a flux is as 100 kg/h."""
    marks = {"p": 0.9, "viability": 0.8, "q_kg_h": 850.0}
    pi = 0.9 * 0.8 * math.log(1 + 8.5)
    assert repo.queue_priority(CH4_PLUME, marks, 0.0, False) == pytest.approx(pi)
    assert repo.queue_priority(CH4_PLUME, marks, 0.0, True) == pytest.approx(2 * pi)
    unquantified = {"p": 0.9, "viability": 0.8}
    assert repo.queue_priority(CH4_PLUME, unquantified, 0.0, False) == pytest.approx(
        0.72 * math.log(2)
    )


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
