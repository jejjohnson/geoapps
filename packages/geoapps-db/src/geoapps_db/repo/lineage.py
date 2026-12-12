"""Lineage: recipes, model versions and their tags, snapshots, products and what each run read and wrote.

Option A of jejjohnson/geoapps#1. Recipes, model versions, snapshots and products are found
by their content address and created on first sight, so recording the same thing twice is one
row. A model tag is moved by closing its binding and opening a new one (history as rows).
"""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.orm import Session

from geoapps_db.models import (
    RUN_IO_ROLES,
    Detection,
    ModelTag,
    ModelVersion,
    Product,
    Recipe,
    Run,
    RunIO,
    Snapshot,
)


def get_or_create_model_version(session: Session, *, kind: str, registry_hash: str) -> ModelVersion:
    """The model stored under ``registry_hash``; a hash seen under another kind is refused."""
    found = session.scalar(select(ModelVersion).where(ModelVersion.registry_hash == registry_hash))
    if found is not None:
        if found.kind != kind:
            raise ValueError(f"model {registry_hash} is a {found.kind!r}, not a {kind!r}")
        return found
    model = ModelVersion(kind=kind, registry_hash=registry_hash)
    session.add(model)
    session.flush()
    return model


def get_or_create_recipe(
    session: Session,
    *,
    content_hash: str,
    definition: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
    model_version_id: int | None = None,
) -> Recipe:
    """The recipe with ``content_hash``, created on first sight; the hash names it, so the rest is kept as first written."""
    found = session.scalar(select(Recipe).where(Recipe.content_hash == content_hash))
    if found is not None:
        return found
    recipe = Recipe(
        content_hash=content_hash,
        definition=definition or {},
        params=params or {},
        model_version_id=model_version_id,
    )
    session.add(recipe)
    session.flush()
    return recipe


def model_version_hash(session: Session, model_version_id: int) -> str:
    """The registry hash of a model version."""
    model = session.get(ModelVersion, model_version_id)
    if model is None:
        raise LookupError(f"model version {model_version_id} not found")
    return model.registry_hash


def current_model_tag(session: Session, *, kind: str, name: str) -> ModelTag | None:
    """The open binding of tag ``name`` (the one with no end), if any."""
    return session.scalar(
        select(ModelTag).where(
            ModelTag.kind == kind,
            ModelTag.name == name,
            # open-ended, not "contains now()": now() is the transaction's start, which a
            # binding made earlier in the same transaction may postdate
            func.upper_inf(ModelTag.valid),
        )
    )


def bind_model_tag(
    session: Session, *, kind: str, name: str, model_version_id: int, set_by: str = "system"
) -> ModelTag:
    """Point tag ``name`` at a model version from now on, closing the binding it replaces.

    Rebinding a tag to the version it already names changes nothing.
    """
    now = datetime.now(UTC)
    current = current_model_tag(session, kind=kind, name=name)
    if current is not None:
        if current.model_version_id == model_version_id:
            return current
        current.valid = Range(current.valid.lower, now, bounds="[)")
        session.flush()
    tag = ModelTag(
        kind=kind,
        name=name,
        model_version_id=model_version_id,
        set_by=set_by,
        valid=Range(now, None, bounds="[)"),
    )
    session.add(tag)
    session.flush()
    return tag


def model_tag_names(session: Session, *, kind: str) -> list[str]:
    """The tag names of ``kind`` with an open binding, sorted."""
    stmt = select(ModelTag.name).where(ModelTag.kind == kind, func.upper_inf(ModelTag.valid))
    return sorted(session.scalars(stmt))


def record_snapshot(session: Session, *, repo: str, snapshot_id: str, run_id: int) -> Snapshot:
    """A data repository's snapshot that run ``run_id`` pinned; the first run to pin it keeps it."""
    found = session.scalar(
        select(Snapshot).where(Snapshot.repo == repo, Snapshot.snapshot_id == snapshot_id)
    )
    if found is not None:
        return found
    snapshot = Snapshot(repo=repo, snapshot_id=snapshot_id, run_id=run_id)
    session.add(snapshot)
    session.flush()
    return snapshot


def get_or_create_product(
    session: Session, *, href: str, stac_item_id: str | None = None
) -> Product:
    """The product at ``href`` (``repo#group``), created on first sight."""
    found = session.scalar(select(Product).where(Product.href == href))
    if found is not None:
        return found
    product = Product(href=href, stac_item_id=stac_item_id)
    session.add(product)
    session.flush()
    return product


def link_run_product(session: Session, *, run_id: int, product_id: int, role: str) -> RunIO:
    """Record that a run read (``input``) or wrote (``output``) a product; linking twice is one row."""
    if role not in RUN_IO_ROLES:
        raise ValueError(f"role must be one of {RUN_IO_ROLES}, not {role!r}")
    found = session.scalar(
        select(RunIO).where(
            RunIO.run_id == run_id, RunIO.product_id == product_id, RunIO.role == role
        )
    )
    if found is not None:
        return found
    link = RunIO(run_id=run_id, product_id=product_id, role=role)
    session.add(link)
    session.flush()
    return link


def run_products(session: Session, run_id: int) -> dict[str, list[str]]:
    """The hrefs a run read and wrote: ``{"input": [...], "output": [...]}``."""
    rows = session.execute(
        select(RunIO.role, Product.href)
        .join(Product, Product.id == RunIO.product_id)
        .where(RunIO.run_id == run_id)
        .order_by(Product.href)
    ).all()
    out: dict[str, list[str]] = {role: [] for role in RUN_IO_ROLES}
    for role, href in rows:
        out[role].append(href)
    return out


def detection_lineage(session: Session, detection_id: int) -> dict[str, Any] | None:
    """What produced a detection, in one query: its run, recipe hash, model hash and snapshots (gate S3).

    The snapshots are those pinned by the detection's run or by the runs above it, since a
    daily flow pins a scene in the parent run and records detections in a child run per scene.
    """
    runs = (
        select(Run.id, Run.parent_id)
        .join(Detection, Detection.run_id == Run.id)
        .where(Detection.id == detection_id)
        .cte("runs", recursive=True)
    )
    parent = select(Run.id, Run.parent_id).join(runs, Run.id == runs.c.parent_id)
    runs = runs.union_all(parent)
    row = session.execute(
        select(
            Detection.run_id,
            Recipe.content_hash,
            ModelVersion.registry_hash,
            func.array_remove(func.array_agg(func.distinct(Snapshot.snapshot_id)), None),
        )
        .select_from(Detection)
        .outerjoin(Run, Run.id == Detection.run_id)
        .outerjoin(Recipe, Recipe.id == Run.recipe_id)
        .outerjoin(ModelVersion, ModelVersion.id == Recipe.model_version_id)
        .outerjoin(Snapshot, Snapshot.run_id.in_(select(runs.c.id)))
        .where(Detection.id == detection_id)
        .group_by(Detection.run_id, Recipe.content_hash, ModelVersion.registry_hash)
    ).one_or_none()
    if row is None:
        return None
    run_id, recipe_hash, registry_hash, snapshots = row
    return {
        "detection_id": detection_id,
        "run_id": run_id,
        "recipe_hash": recipe_hash,
        "registry_hash": registry_hash,
        "snapshots": sorted(snapshots or []),
    }
