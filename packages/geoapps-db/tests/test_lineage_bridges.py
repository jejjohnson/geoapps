"""LineageTracker and PostgresTagStore (#7): a run recorded through the tracker answers S3, and a
pipekit model registry keeps its tags in lineage.model_tag."""

from datetime import UTC, datetime

import pytest
from pipekit_experiment import LocalModelRegistry, TagStore
from pipekit_ops import Const
from sqlalchemy import select

from geoapps_db import repo
from geoapps_db.lineage import LineageTracker, PostgresTagStore
from geoapps_db.models import ModelTag


def test_s3_run_recorded_through_the_tracker(session):
    tracker = LineageTracker(session)
    daily = tracker.start_run(etl="emit_daily")
    tracker.log_snapshot(daily, repo_uri="s3://emit-scenes", snapshot_id="SNAP1")
    scene = tracker.start_run(
        etl="emit_scene",
        parent_id=daily.id,
        recipe_hash="c" * 64,
        definition={"pre": "matched_filter", "post": "ime"},
        params={"tau": 3.0},
        model_kind="detector",
        model_hash="m" * 64,
    )
    tracker.log_input(scene, "s3://emit-scenes#EMIT_L1B_001", stac_item_id="EMIT_L1B_001")
    tracker.log_output(scene, "s3://evidence#EMIT_L1B_001")
    det = repo.add_detection(
        session,
        kind="ch4_plume",
        geometry={"type": "Point", "coordinates": [-103.45, 31.85]},
        marks={"p": 0.9},
        observed_at=datetime(2026, 12, 1, tzinfo=UTC),
        run_id=scene.id,
    )
    assert (scene.parent_id, scene.recipe_id is not None) == (daily.id, True)
    assert repo.run_products(session, scene.id) == {
        "input": ["s3://emit-scenes#EMIT_L1B_001"],
        "output": ["s3://evidence#EMIT_L1B_001"],
    }
    lineage = repo.detection_lineage(session, det.id)
    assert (lineage["recipe_hash"], lineage["registry_hash"], lineage["snapshots"]) == (
        "c" * 64,
        "m" * 64,
        ["SNAP1"],
    )


def test_tracker_refuses_a_model_without_its_recipe_or_kind(session):
    tracker = LineageTracker(session)
    with pytest.raises(ValueError, match="recipe_hash"):
        tracker.start_run(etl="x", model_kind="detector", model_hash="m" * 64)
    with pytest.raises(ValueError, match="model_kind"):
        tracker.start_run(etl="x", recipe_hash="c" * 64, model_hash="m" * 64)


def test_tag_store_behind_a_pipekit_registry(db_url, tmp_path):
    """The registry keeps the bytes; promotion and its history live in lineage.model_tag."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    store = PostgresTagStore("detector", set_by="eman", url=db_url)
    assert isinstance(store, TagStore)
    registry = LocalModelRegistry(tmp_path / "models", tags=store)
    h1 = registry.store(Const(1), name="production")
    h2 = registry.store(Const(2))
    with pytest.raises(FileExistsError):
        registry.tag(h2, "production")
    registry.tag(h2, "production", force=True)
    assert registry.resolve_tag("production") == h2
    assert registry.load("production")() == 2
    assert store.names() == ["production"]
    assert not (tmp_path / "models" / "_tags").exists()  # no tag file beside the models
    with pytest.raises(KeyError):
        store.get("staging")
    # PostgresTagStore("emulator") sees none of the detector's tags
    assert PostgresTagStore("emulator", url=db_url).names() == []

    engine = create_engine(db_url)
    with Session(engine) as s:
        rows = s.scalars(select(ModelTag).order_by(ModelTag.id)).all()
        hashes = [repo.model_version_hash(s, r.model_version_id) for r in rows]
        assert hashes == [h1, h2] and [r.set_by for r in rows] == ["eman", "eman"]
        assert rows[0].valid.upper is not None and rows[1].valid.upper is None
    engine.dispose()
