"""monitor: where we look, every look (with or without a plume), and the events they bound.

What the catalogs say exists over those places, and the coverage counted from both, are here
too (#97). Persistence needs the looks that found nothing, so observations are first-class rows.
"""

from datetime import date, datetime
from typing import Any

from geoalchemy2 import Geometry
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from geoapps_db.models.base import Base, CreatedMixin, IdMixin, Timestamp, _in

LOCATION_STATUSES = ("candidate", "monitored", "paused", "retired")
EVENT_STATUSES = ("open", "closed")
# geoapps_core.is_middle for a cell of resolution 7, in SQL: the last of its three-bit digits is 0
MIDDLE_CELL = "cell ~ '[08]f{6}$'"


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

    ``detection_limit`` is in the unit of the kind's size (kg/h for plumes), so persistence can count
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
    # mean size of its detections, S̄, in the kind's unit: for a plume, its rate when emitting
    size_mean: Mapped[float | None] = mapped_column(Float)
    size_sigma: Mapped[float | None] = mapped_column(Float)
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


class CatalogScene(IdMixin, CreatedMixin, Base):
    """A scene a catalog lists over a place we watch, held or not: its metadata, never its pixels.

    ``sensor`` is the name ``location.sensors`` uses (EMIT). Whether we hold the scene is not
    stored: a look by the same sensor within the hour says so.
    """

    __tablename__ = "catalog_scene"
    __table_args__ = (
        UniqueConstraint("sensor", "scene_id"),
        CheckConstraint("t_start <= t_end", name="interval"),
        {"schema": "monitor"},
    )

    catalog: Mapped[str] = mapped_column(String(128))  # the instance config's source
    collection: Mapped[str] = mapped_column(String(256))
    sensor: Mapped[str] = mapped_column(String(128))
    scene_id: Mapped[str] = mapped_column(String(256))
    t_start: Mapped[datetime] = mapped_column(Timestamp, index=True)
    t_end: Mapped[datetime] = mapped_column(Timestamp)
    footprint = mapped_column(Geometry("GEOMETRY", srid=4326, spatial_index=True), nullable=False)
    scene_cloud: Mapped[float | None] = mapped_column(Float)  # %, of the whole scene


class LookEstimate(IdMixin, CreatedMixin, Base):
    """What the catalog had us expect of a look, beside what the look showed (#97).

    Kept once the scene is ingested, so the likely-clear threshold can be fitted per sensor and
    region instead of guessed.
    """

    __tablename__ = "look_estimate"
    __table_args__ = {"schema": "monitor"}

    observation_id: Mapped[int] = mapped_column(
        ForeignKey("monitor.observation.id", ondelete="CASCADE"), unique=True
    )
    catalog_scene_id: Mapped[int] = mapped_column(
        ForeignKey("monitor.catalog_scene.id"), index=True
    )
    scene_cloud: Mapped[float] = mapped_column(Float)
    likely_clear: Mapped[bool] = mapped_column(Boolean)  # the estimate
    clear: Mapped[bool] = mapped_column(Boolean)  # the fact


class CoverageExtent(IdMixin, CreatedMixin, Base):
    """The days a sensor's catalogs were searched over one area, first to last with no hole.

    ``coverage_day`` stores what was found, so without this "nothing passed" and "nobody
    looked it up" are the same empty answer.
    """

    __tablename__ = "coverage_extent"
    __table_args__ = (
        Index(
            None,
            "location_id",
            "ref_area_id",
            "sensor",
            unique=True,
            postgresql_nulls_not_distinct=True,
        ),
        CheckConstraint("num_nonnulls(location_id, ref_area_id) = 1", name="one_area"),
        CheckConstraint("first_day <= last_day", name="days"),
        {"schema": "monitor"},
    )

    location_id: Mapped[int | None] = mapped_column(
        ForeignKey("monitor.location.id", ondelete="CASCADE")
    )
    ref_area_id: Mapped[int | None] = mapped_column(
        ForeignKey("ref.area.id", ondelete="CASCADE"), index=True
    )
    sensor: Mapped[str] = mapped_column(String(128))
    first_day: Mapped[date] = mapped_column(Date)
    last_day: Mapped[date] = mapped_column(Date)
    # the last search; a look recorded since may not be in the counts
    searched_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())


class CoverageDay(Base):
    """The coverage product: one UTC day, H3 cell (resolution 7) and sensor with an overpass (L5).

    Derived rows, rebuilt from ``catalog_scene`` and ``observation``; a cell no scene covered
    has none. Scenes of one overpass count once, so ``scenes`` is a number of overpasses.
    """

    __tablename__ = "coverage_day"
    __table_args__ = (
        CheckConstraint("clear <= held AND held + likely_clear <= scenes", name="counts"),
        # the globe reads one cell in seven, and only from here
        Index(
            "ix_coverage_day_middle",
            "day",
            postgresql_include=[
                "cell",
                "sensor",
                "scenes",
                "held",
                "clear",
                "likely_clear",
                "detection_limit",
            ],
            postgresql_where=text(MIDDLE_CELL),
        ),
        {"schema": "monitor"},
    )

    cell: Mapped[str] = mapped_column(String(16), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    sensor: Mapped[str] = mapped_column(String(128), primary_key=True)
    scenes: Mapped[int] = mapped_column(Integer)  # covering the cell
    held: Mapped[int] = mapped_column(Integer)  # of those, with a look of ours here
    clear: Mapped[int] = mapped_column(Integer)  # held, and the look was clear
    likely_clear: Mapped[int] = mapped_column(Integer)  # not held, little scene cloud
    # the best limit among the valid looks: a held look's own, else the sensor's nominal one
    detection_limit: Mapped[float | None] = mapped_column(Float)
