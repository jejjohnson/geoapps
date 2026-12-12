"""Lineage and monitoring records (#2 to #6): recipes, runs, snapshots, products, model tags,
discovery detections, looks with their reasons, and persistence estimates; gates S2 and S3."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import exc, select

from geoapps_db import repo
from geoapps_db.models import ModelTag, PersistenceEstimate, Recipe, Run, Source

T0 = datetime(2026, 12, 1, 9, tzinfo=UTC)
AREA = {
    "type": "Polygon",
    "coordinates": [
        [[-103.5, 31.8], [-103.4, 31.8], [-103.4, 31.9], [-103.5, 31.9], [-103.5, 31.8]]
    ],
}


def plume(session, source_id=None, run_id=None, t=T0):
    return repo.add_detection(
        session,
        kind="ch4_plume",
        geometry={"type": "Point", "coordinates": [-103.45, 31.85]},
        marks={"q_kg_h": 900.0, "q_sigma_kg_h": 250.0, "p": 0.9},
        observed_at=t,
        source_id=source_id,
        run_id=run_id,
    )


def test_recipe_is_found_by_its_hash(session):
    first = repo.get_or_create_recipe(session, content_hash="a" * 64, params={"tau": 3.0})
    again = repo.get_or_create_recipe(session, content_hash="a" * 64, params={"tau": 9.0})
    assert again.id == first.id and again.params == {"tau": 3.0}
    session.add(Recipe(content_hash="a" * 64))
    with pytest.raises(exc.IntegrityError):
        session.flush()


def test_run_names_its_parent_and_recipe(session):
    recipe = repo.get_or_create_recipe(session, content_hash="b" * 64)
    parent = repo.start_run(session, etl="emit_daily", versions={})
    child = repo.start_run(
        session, etl="emit_scene", versions={}, parent_id=parent.id, recipe_id=recipe.id
    )
    children = session.scalars(select(Run).where(Run.parent_id == parent.id)).all()
    assert [c.id for c in children] == [child.id]
    # one join from a run to the hash of the chain it executed
    joined = session.scalar(
        select(Recipe.content_hash).join(Run, Run.recipe_id == Recipe.id).where(Run.id == child.id)
    )
    assert joined == "b" * 64
    session.delete(parent)
    with pytest.raises(exc.IntegrityError):  # a parent with children is never deleted
        session.flush()


def test_run_io_reads_back_inputs_and_outputs(session):
    run = repo.start_run(session, etl="emit_scene", versions={})
    scene = repo.get_or_create_product(session, href="s3://emit#EMIT_L1B_001", stac_item_id="I1")
    evidence = repo.get_or_create_product(session, href="s3://evidence#scene-1")
    repo.link_run_product(session, run_id=run.id, product_id=scene.id, role="input")
    repo.link_run_product(session, run_id=run.id, product_id=evidence.id, role="output")
    repo.link_run_product(session, run_id=run.id, product_id=evidence.id, role="output")
    assert repo.run_products(session, run.id) == {
        "input": ["s3://emit#EMIT_L1B_001"],
        "output": ["s3://evidence#scene-1"],
    }
    with pytest.raises(ValueError, match="role"):
        repo.link_run_product(session, run_id=run.id, product_id=scene.id, role="read")


def test_model_tag_moves_with_history(session):
    v1 = repo.get_or_create_model_version(session, kind="detector", registry_hash="1" * 64)
    v2 = repo.get_or_create_model_version(session, kind="detector", registry_hash="2" * 64)
    assert (
        repo.get_or_create_model_version(session, kind="detector", registry_hash="1" * 64).id
        == v1.id
    )
    with pytest.raises(ValueError, match="detector"):
        repo.get_or_create_model_version(session, kind="emulator", registry_hash="1" * 64)

    repo.bind_model_tag(session, kind="detector", name="production", model_version_id=v1.id)
    repo.bind_model_tag(session, kind="detector", name="production", model_version_id=v2.id)
    assert (
        repo.current_model_tag(session, kind="detector", name="production").model_version_id
        == v2.id
    )
    assert repo.model_tag_names(session, kind="detector") == ["production"]
    rows = session.scalars(select(ModelTag).order_by(ModelTag.id)).all()
    assert len(rows) == 2 and rows[0].valid.upper is not None  # the old binding is closed, kept
    # the database refuses two bindings of one name at once
    session.add(ModelTag(kind="detector", name="production", model_version_id=v1.id))
    with pytest.raises(exc.IntegrityError):
        session.flush()


def test_source_names_its_discovery_detection(session):
    discovery = plume(session)
    found = repo.add_source(
        session,
        "S-new",
        -103.45,
        31.85,
        event_kind="ch4_plume",
        discovery_detection_id=discovery.id,
    )
    imported = repo.add_source(session, "S-registry", -103.3, 31.8, event_kind="ch4_plume")
    session.expire_all()
    assert session.get(Source, found.id).discovery_detection_id == discovery.id
    assert session.get(Source, imported.id).discovery_detection_id is None


def test_s2_daily_run_records_every_look(session):
    """S2 part: three looks, two valid and one not, with why and under what conditions."""
    tuned = repo.add_location(
        session, name="pad A", area=AREA, by="eman", params={"tau": 4.0, "min_pixels": 6}
    )
    default = repo.add_location(session, name="pad B", area=AREA, by="eman")
    run = repo.start_run(session, etl="emit_scene", versions={})
    det = plume(session, run_id=run.id)
    wind = {"u10_m_s": 2.1, "v10_m_s": -0.4, "albedo": 0.31}
    repo.add_observation(
        session, location_id=tuned.id, observed_at=T0, valid_fraction=0.9,
        detection_id=det.id, run_id=run.id, conditions=wind,
    )  # fmt: skip
    repo.add_observation(
        session, location_id=tuned.id, observed_at=T0 + timedelta(days=3), valid_fraction=0.8,
        run_id=run.id, conditions=wind,
    )  # fmt: skip
    cloudy = repo.add_observation(
        session, location_id=tuned.id, observed_at=T0 + timedelta(days=6), valid_fraction=0.1,
        run_id=run.id, invalid_reason="cloud", conditions={"cloud_fraction": 0.9},
    )  # fmt: skip
    session.expire_all()
    assert (cloudy.invalid_reason, cloudy.conditions) == ("cloud", {"cloud_fraction": 0.9})
    pending = repo.persistence(session, tuned.id)  # the plume is not reviewed yet (E4)
    assert (pending["n_valid"], pending["n_pending"]) == (1, 1)
    repo.record_verdict(session, det.id, verdict="confirm", analyst="eman")
    confirmed = repo.persistence(session, tuned.id)
    assert (confirmed["n_valid"], confirmed["n_det"]) == (2, 1)
    assert tuned.params == {"tau": 4.0, "min_pixels": 6} and default.params is None


def test_s3_detection_leads_to_recipe_model_and_snapshot(session):
    """S3: from a detection id, one query gives its recipe hash, model hash and snapshot."""
    model = repo.get_or_create_model_version(session, kind="detector", registry_hash="m" * 64)
    recipe = repo.get_or_create_recipe(
        session, content_hash="c" * 64, model_version_id=model.id, definition={"post": "ime"}
    )
    daily = repo.start_run(session, etl="emit_daily", versions={})
    repo.record_snapshot(session, repo="s3://emit-scenes", snapshot_id="SNAP1", run_id=daily.id)
    scene = repo.start_run(
        session, etl="emit_scene", versions={}, parent_id=daily.id, recipe_id=recipe.id
    )
    repo.record_snapshot(session, repo="s3://evidence", snapshot_id="SNAP2", run_id=scene.id)
    det = plume(session, run_id=scene.id)
    assert repo.detection_lineage(session, det.id) == {
        "detection_id": det.id,
        "run_id": scene.id,
        "recipe_hash": "c" * 64,
        "registry_hash": "m" * 64,
        "snapshots": ["SNAP1", "SNAP2"],
    }
    orphan = plume(session)
    assert repo.detection_lineage(session, orphan.id)["recipe_hash"] is None
    assert repo.detection_lineage(session, orphan.id + 1) is None


def test_persistence_estimate_once_per_source_period_and_model(session):
    src = repo.add_source(session, "S-1", -103.45, 31.85, event_kind="ch4_plume")
    v1 = repo.get_or_create_model_version(session, kind="persistence", registry_hash="p" * 64)
    v2 = repo.get_or_create_model_version(session, kind="persistence", registry_hash="q" * 64)
    window = {"period_start": T0, "period_end": T0 + timedelta(days=60)}
    fit = {"pi_on": 0.1, "pi_on_lo": 0.04, "pi_on_hi": 0.2, "n_looks": 24, "n_valid": 15}
    repo.add_persistence_estimate(
        session, source_id=src.id, model_version_id=v1.id, params={"level": 0.9}, **window, **fit
    )
    repo.add_persistence_estimate(
        session, source_id=src.id, model_version_id=v2.id, **window, **fit
    )
    assert [e["model_version_id"] for e in repo.persistence_estimates(session, src.id)] == [
        v2.id,
        v1.id,
    ]
    session.add(PersistenceEstimate(source_id=src.id, model_version_id=v1.id, **window, **fit))
    with pytest.raises(exc.IntegrityError):
        session.flush()
