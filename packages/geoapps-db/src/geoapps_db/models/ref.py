"""ref: things in the world we observe or that registries list."""

from datetime import datetime
from typing import Any

from geoalchemy2 import Geometry
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from geoapps_db.models.base import Base, CreatedMixin, IdMixin, Timestamp, ValidMixin, _in

SOURCE_STATUSES = ("candidate", "active", "inactive", "retired")
AREA_KINDS = ("basin", "country", "concession")
ENTITIES = ("source", "facility", "asset", "org", "detection", "sensor", "location")


class Sensor(IdMixin, CreatedMixin, Base):
    """A satellite instrument; detection limits and priorities vary by sensor."""

    __tablename__ = "sensor"
    __table_args__ = {"schema": "ref"}

    name: Mapped[str] = mapped_column(String(128), unique=True)  # as the provider names it
    platform: Mapped[str | None] = mapped_column(String(128))
    agency: Mapped[str | None] = mapped_column(String(128))
    sensor_type: Mapped[str | None] = mapped_column(
        String(64)
    )  # hyperspectral, multispectral, sar, ...
    # scale: what one look can resolve, how often it comes back, and what it can see
    gsd_m: Mapped[float | None] = mapped_column(Float)  # nominal ground sampling distance
    revisit_days: Mapped[float | None] = mapped_column(Float)  # nominal; None when irregular (ISS)
    overpass_local_time: Mapped[str | None] = mapped_column(
        String(5)
    )  # "13:30"; None when not sun-synchronous
    n_bands: Mapped[int | None] = mapped_column(Integer)
    # nominal detection limit per event kind, in that kind's limit mark: {"ch4_plume": 1000.0}
    detection_limits: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default="{}"
    )


class Source(IdMixin, CreatedMixin, Base):
    """One emission point: it exists because detections came from there (framework p. 4)."""

    __tablename__ = "source"
    __table_args__ = (
        CheckConstraint(_in("status", SOURCE_STATUSES), name="status"),
        {"schema": "ref"},
    )

    name: Mapped[str] = mapped_column(String(256))
    # no default: a source belongs to the kind that found it (rule 15)
    event_kind: Mapped[str] = mapped_column(String(64), index=True)
    source_type: Mapped[str] = mapped_column(
        String(64), default="unknown", server_default="unknown"
    )  # vent, flare, landfill
    sector: Mapped[str | None] = mapped_column(String(128), index=True)
    country: Mapped[str | None] = mapped_column(String(128), index=True)
    geom = mapped_column(Geometry("POINT", srid=4326, spatial_index=True), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="active", server_default="active")
    first_seen: Mapped[datetime | None] = mapped_column(Timestamp)
    last_seen: Mapped[datetime | None] = mapped_column(Timestamp)
    attrs: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    # the detection that revealed the source; None for sources imported from a registry.
    # review.detection points back at ref.source, so the key is added after both tables
    discovery_detection_id: Mapped[int | None] = mapped_column(
        ForeignKey("review.detection.id", use_alter=True)
    )


class SourceMove(IdMixin, CreatedMixin, Base):
    """One move of a source's point, from where to where, by whom and why: its position's history.

    ``ref.source.geom`` holds where the source is now; these rows say where it was, so a move
    loses nothing (#95).
    """

    __tablename__ = "source_move"
    __table_args__ = {"schema": "ref"}

    source_id: Mapped[int] = mapped_column(
        ForeignKey("ref.source.id", ondelete="CASCADE"), index=True
    )
    from_geom = mapped_column(Geometry("POINT", srid=4326, spatial_index=False), nullable=False)
    to_geom = mapped_column(Geometry("POINT", srid=4326, spatial_index=False), nullable=False)
    by: Mapped[str] = mapped_column(String(128))
    reason: Mapped[str | None] = mapped_column(Text)


class Facility(IdMixin, CreatedMixin, ValidMixin, Base):
    """A site that a registry or an analyst says exists; it groups the sources on it."""

    __tablename__ = "facility"
    __table_args__ = {"schema": "ref"}

    name: Mapped[str] = mapped_column(String(256))
    facility_type: Mapped[str | None] = mapped_column(
        String(64)
    )  # well pad, compressor, landfill, mine
    sector: Mapped[str | None] = mapped_column(String(128))
    country: Mapped[str | None] = mapped_column(String(128))
    geom = mapped_column(Geometry("GEOMETRY", srid=4326, spatial_index=True), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="active", server_default="active")
    attrs: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")


class Xref(IdMixin, CreatedMixin, Base):
    """A provider's record id mapped onto our entity, so three registries can name one facility."""

    __tablename__ = "xref"
    __table_args__ = (
        UniqueConstraint("provider", "entity", "record_id"),
        CheckConstraint(_in("entity", ENTITIES), name="entity"),
        Index(None, "entity", "entity_id"),
        {"schema": "ref"},
    )

    entity: Mapped[str] = mapped_column(String(16))
    entity_id: Mapped[int] = mapped_column(BigInteger)
    provider: Mapped[str] = mapped_column(String(128))
    record_id: Mapped[str] = mapped_column(String(256))
    match_score: Mapped[float | None] = mapped_column(Float)
    note: Mapped[str | None] = mapped_column(Text)


class RefArea(IdMixin, CreatedMixin, Base):
    """A reference area a registry draws (a basin, a country, a concession): read, never monitored.

    The Explorer's region can be one of these; "monitor this region" copies its outline into a
    ``monitor.location``, so starting to monitor stays a deliberate step.
    """

    __tablename__ = "area"
    __table_args__ = (
        CheckConstraint(_in("kind", AREA_KINDS), name="kind"),
        UniqueConstraint("kind", "name", "dataset_id"),
        {"schema": "ref"},
    )

    name: Mapped[str] = mapped_column(String(256))
    kind: Mapped[str] = mapped_column(String(16), index=True)
    area = mapped_column(Geometry("MULTIPOLYGON", srid=4326, spatial_index=True), nullable=False)
    # where the outline came from (URL, licence, checksum); every reference area is imported
    dataset_id: Mapped[int] = mapped_column(ForeignKey("core.dataset.id"), index=True)
    attrs: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
