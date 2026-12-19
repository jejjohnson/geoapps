"""monitor: where we look, every look (with or without a plume), and the events they bound.

Persistence needs the looks that found nothing, so observations are first-class rows.
"""

from datetime import datetime
from typing import Any

from geoalchemy2 import Geometry
from sqlalchemy import CheckConstraint, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from geoapps_db.models.base import Base, CreatedMixin, IdMixin, Timestamp, _in

LOCATION_STATUSES = ("candidate", "monitored", "paused", "retired")
EVENT_STATUSES = ("open", "closed")


class Location(IdMixin, CreatedMixin, Base):
    """Where we monitor: an area (a basin, every source inside) or a point (one source).

    A point names its ``source_id`` and its polygon is a buffer of ``radius_m`` around the source,
    moved with it; an area names no source. Either way ``sensors`` says which sensors' scenes are
    ingested here.
    """

    __tablename__ = "location"
    __table_args__ = (
        CheckConstraint(_in("status", LOCATION_STATUSES), name="status"),
        {"schema": "monitor"},
    )

    name: Mapped[str] = mapped_column(String(256))
    area = mapped_column(Geometry("POLYGON", srid=4326, spatial_index=True), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="candidate", server_default="candidate")
    source_id: Mapped[int | None] = mapped_column(ForeignKey("ref.source.id"), index=True)
    facility_id: Mapped[int | None] = mapped_column(ForeignKey("ref.facility.id"), index=True)
    sensors: Mapped[list[str]] = mapped_column(
        ARRAY(String(128)), default=list, server_default="{}"
    )
    revisit_days: Mapped[float | None] = mapped_column(Float)
    # a point's buffer around its source, kept so the polygon can be redrawn when the source moves
    radius_m: Mapped[float | None] = mapped_column(Float)
    # overrides of the chain's settings here (threshold τ, minimum plume size); None = defaults
    params: Mapped[dict[str, Any] | None] = mapped_column(JSONB)


class LocationStatus(IdMixin, CreatedMixin, Base):
    """One row per lifecycle transition: candidate → monitored → paused → retired."""

    __tablename__ = "location_status"
    __table_args__ = (
        CheckConstraint(_in("status", LOCATION_STATUSES), name="status"),
        {"schema": "monitor"},
    )

    location_id: Mapped[int] = mapped_column(
        ForeignKey("monitor.location.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String(16))
    by: Mapped[str] = mapped_column(String(128))
    reason: Mapped[str | None] = mapped_column(Text)


class Observation(IdMixin, CreatedMixin, Base):
    """One look at one location: how much was valid, how fine it was, and the smallest snapshot it could see.

    ``detection_limit`` is in the kind's limit mark (kg/h for plumes), so persistence can count
    only the looks able to see a given size, whatever mix of sensors made them. ``source_id``
    names the source looked at, so a scene over an area holding several sources records a look
    at each; it is None for a look at an area with no known source inside.
    """

    __tablename__ = "observation"
    __table_args__ = (
        CheckConstraint("valid_fraction >= 0 AND valid_fraction <= 1", name="valid_fraction"),
        {"schema": "monitor"},
    )

    location_id: Mapped[int] = mapped_column(
        ForeignKey("monitor.location.id", ondelete="CASCADE"), index=True
    )
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref.source.id", ondelete="CASCADE"), index=True
    )
    sensor_id: Mapped[int | None] = mapped_column(ForeignKey("ref.sensor.id"))
    scene_id: Mapped[str | None] = mapped_column(String(256))
    observed_at: Mapped[datetime] = mapped_column(Timestamp, index=True)
    valid_fraction: Mapped[float] = mapped_column(Float)
    detection_limit: Mapped[float | None] = mapped_column(Float)
    pixel_size_m: Mapped[float | None] = mapped_column(Float)
    detection_id: Mapped[int | None] = mapped_column(ForeignKey("review.detection.id"))
    run_id: Mapped[int | None] = mapped_column(ForeignKey("core.run.id"))
    # why an unusable look was unusable (cloud, glint, too little valid area); None when usable
    invalid_reason: Mapped[str | None] = mapped_column(Text)
    # what the scene was like (wind u₁₀, v₁₀, albedo, …): read with the look, so kept on it
    conditions: Mapped[dict[str, Any] | None] = mapped_column(JSONB)


class Event(IdMixin, CreatedMixin, Base):
    """One episode at one source; start in [t_a, t_b], end in [t_c, t_d] (data model §6)."""

    __tablename__ = "event"
    __table_args__ = (
        CheckConstraint(_in("status", EVENT_STATUSES), name="status"),
        CheckConstraint("t_b <= t_c", name="order"),
        {"schema": "monitor"},
    )

    kind: Mapped[str] = mapped_column(String(64), index=True)
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref.source.id", ondelete="CASCADE"), index=True
    )
    location_id: Mapped[int | None] = mapped_column(ForeignKey("monitor.location.id"))
    t_a: Mapped[datetime | None] = mapped_column(Timestamp)  # last clear look before
    t_b: Mapped[datetime] = mapped_column(Timestamp)  # first detection
    t_c: Mapped[datetime] = mapped_column(Timestamp)  # last detection
    t_d: Mapped[datetime | None] = mapped_column(Timestamp)  # first clear look after
    status: Mapped[str] = mapped_column(String(8), default="open", server_default="open")
    n_detections: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    q_mean_kg_h: Mapped[float | None] = mapped_column(Float)  # rate when emitting, Q̄
    q_sigma_kg_h: Mapped[float | None] = mapped_column(Float)
    run_id: Mapped[int | None] = mapped_column(ForeignKey("core.run.id"))


class PersistenceEstimate(IdMixin, CreatedMixin, Base):
    """How often a source emits: π_on fitted from its valid looks in a period, by one model version.

    Kept per model version so estimates from different fits stay comparable; a refit is a new row.
    """

    __tablename__ = "persistence_estimate"
    __table_args__ = (
        UniqueConstraint("source_id", "period_start", "period_end", "model_version_id"),
        CheckConstraint("period_start < period_end", name="period"),
        CheckConstraint("n_valid <= n_looks", name="looks"),
        {"schema": "monitor"},
    )

    source_id: Mapped[int] = mapped_column(
        ForeignKey("ref.source.id", ondelete="CASCADE"), index=True
    )
    period_start: Mapped[datetime] = mapped_column(Timestamp)
    period_end: Mapped[datetime] = mapped_column(Timestamp)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("lineage.model_version.id"))
    run_id: Mapped[int | None] = mapped_column(ForeignKey("core.run.id"))
    pi_on: Mapped[float] = mapped_column(Float)  # π_on, the stationary fraction of time on
    pi_on_lo: Mapped[float | None] = mapped_column(Float)
    pi_on_hi: Mapped[float | None] = mapped_column(Float)  # interval level in params["level"]
    n_looks: Mapped[int] = mapped_column(Integer)
    n_valid: Mapped[int] = mapped_column(Integer)
    params: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
