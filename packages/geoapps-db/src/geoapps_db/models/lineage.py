"""lineage: what produced a row — the recipe it ran, the snapshots it read, the products it wrote, the model.

Option A of jejjohnson/geoapps#1: a detection leads back through its run to a recipe hash
(h_chain = SHA-256(h_pre ‖ h_model ‖ h_post ‖ h(κ)), computed by the caller), the model's
registry hash and the snapshots the run pinned (gate S3). Tag bindings of a model are a fact
that changes over time, so they are rows with a valid range, never an update in place.
"""

from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from geoapps_db.models.base import Base, CreatedMixin, IdMixin, ValidMixin, _in

RUN_IO_ROLES = ("input", "output")


class ModelVersion(IdMixin, CreatedMixin, Base):
    """One trained model, by the content hash its registry stores it under."""

    __tablename__ = "model_version"
    __table_args__ = {"schema": "lineage"}

    kind: Mapped[str] = mapped_column(String(64), index=True)  # what it is: "detector", …
    registry_hash: Mapped[str] = mapped_column(String(64), unique=True)


class ModelTag(IdMixin, CreatedMixin, ValidMixin, Base):
    """A name bound to a model version while ``valid``: promotion, with its history (pipekit TagStore)."""

    __tablename__ = "model_tag"
    __table_args__ = (
        ExcludeConstraint(
            ("kind", "="),
            ("name", "="),
            ("valid", "&&"),
            using="gist",
            name="ex_model_tag_one_binding",
        ),
        {"schema": "lineage"},
    )

    kind: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(128))
    model_version_id: Mapped[int] = mapped_column(ForeignKey("lineage.model_version.id"))
    set_by: Mapped[str] = mapped_column(String(128), default="system", server_default="system")


class Recipe(IdMixin, CreatedMixin, Base):
    """A pinned chain: its content hash, what it is, its settings κ and the model inside it."""

    __tablename__ = "recipe"
    __table_args__ = {"schema": "lineage"}

    content_hash: Mapped[str] = mapped_column(String(64), unique=True)
    definition: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    params: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    model_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("lineage.model_version.id"), index=True
    )


class Snapshot(IdMixin, CreatedMixin, Base):
    """A pinned version of a data repository (an Icechunk snapshot) that a run read or wrote."""

    __tablename__ = "snapshot"
    __table_args__ = (UniqueConstraint("repo", "snapshot_id"), {"schema": "lineage"})

    repo: Mapped[str] = mapped_column(String(512))
    snapshot_id: Mapped[str] = mapped_column(String(128))
    run_id: Mapped[int | None] = mapped_column(ForeignKey("core.run.id"), index=True)


class Product(IdMixin, CreatedMixin, Base):
    """One array group a run read or wrote, by its address (``repo#group``) and STAC item, if any."""

    __tablename__ = "product"
    __table_args__ = {"schema": "lineage"}

    href: Mapped[str] = mapped_column(String(1024), unique=True)
    stac_item_id: Mapped[str | None] = mapped_column(String(256))


class RunIO(IdMixin, CreatedMixin, Base):
    """A run read (input) or wrote (output) a product."""

    __tablename__ = "run_io"
    __table_args__ = (
        CheckConstraint(_in("role", RUN_IO_ROLES), name="role"),
        UniqueConstraint("run_id", "product_id", "role"),
        {"schema": "lineage"},
    )

    run_id: Mapped[int] = mapped_column(ForeignKey("core.run.id", ondelete="CASCADE"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("lineage.product.id"), index=True)
    role: Mapped[str] = mapped_column(String(8))
