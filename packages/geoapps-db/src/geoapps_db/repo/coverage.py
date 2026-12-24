"""Coverage: catalog scenes, the counts per day and cell, and what they say of a window (#97).

Two readings, on purpose. A map reads ``coverage_day`` cell by cell (``area_coverage``); a
source never does: its overpasses come from its own point under each scene's footprint, beside
the looks we recorded at it (``source_passes``).
"""

import json
from collections import defaultdict
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
from typing import Any

from sqlalchemy import (
    Date,
    Float,
    Text,
    and_,
    any_,
    cast,
    delete,
    exists,
    func,
    not_,
    or_,
    select,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import ARRAY, BIT, distinct_on
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from geoapps_core import (
    AGENCY_SUFFIX,
    SAME_PASS,
    CoverageStats,
    cell_polygon,
    cells_in,
    day_stats,
    distinct_looks,
    get_kind,
    globe_sample,
    group_passes,
    in_the_dark,
    is_middle,
    likely_clear,
    overdue,
    searched_run,
    sensor_key,
    target_broken,
    window_stats,
)
from geoapps_db.models import (
    CatalogScene,
    CoverageDay,
    CoverageExtent,
    Detection,
    Location,
    LookEstimate,
    Observation,
    RefArea,
    Sensor,
    Source,
)
from geoapps_db.models.monitor import MIDDLE_CELL
from geoapps_db.repo._util import as_geojson, geom
from geoapps_db.repo.monitor import (
    _SAW,
    MIN_VALID_FRACTION,
    UNSEEN_AT_SOURCE,
    _contains_source,
)

MIN_REACH_PLUMES = 20  # fewer say little of a 10th percentile
UNKNOWN_SENSOR = "unknown"  # a look recorded without its sensor


def midnight(day: date) -> datetime:
    """The start of a UTC day."""
    return datetime.combine(day, time(), tzinfo=UTC)


# ── what the catalogs list ──────────────────────────────────────────────────
def upsert_catalog_scenes(session: Session, scenes: Iterable[dict[str, Any]]) -> int:
    """Record scenes a catalog lists, one row per sensor and scene id; a rerun updates them.

    Each scene is a dict of ``CatalogScene``'s columns, its ``footprint`` as GeoJSON. Catalogs
    reprocess, so a scene's cloud cover may change; an estimate already paired with its look
    (``LookEstimate``) keeps the one it was made from.
    """
    rows = {(s["sensor"], s["scene_id"]): s for s in scenes}
    for s in rows.values():
        stmt = pg_insert(CatalogScene).values({**s, "footprint": geom(s["footprint"])})
        updated = ("catalog", "collection", "t_start", "t_end", "footprint", "scene_cloud")
        session.execute(
            stmt.on_conflict_do_update(
                index_elements=[CatalogScene.sensor, CatalogScene.scene_id],
                set_={k: stmt.excluded[k] for k in updated},
            )
        )
    return len(rows)


def catalog_scenes_between(
    session: Session, start: datetime, end: datetime
) -> list[dict[str, Any]]:
    """The catalog scenes that start in [start, end), oldest first, footprints as GeoJSON."""
    rows = session.execute(
        select(
            CatalogScene.sensor,
            CatalogScene.scene_id,
            CatalogScene.t_start,
            CatalogScene.scene_cloud,
            as_geojson(CatalogScene.footprint).label("footprint"),
        )
        .where(CatalogScene.t_start >= start, CatalogScene.t_start < end)
        .order_by(CatalogScene.t_start, CatalogScene.id)
    )
    return [dict(r) for r in rows.mappings()]


def _is_clear(valid_fraction: float, invalid_reason: str | None) -> bool:
    # whether the ground was seen, plume or no plume: what review says of a plume changes nothing here
    return invalid_reason is None and valid_fraction >= MIN_VALID_FRACTION


def looks_between(session: Session, start: datetime, end: datetime) -> list[dict[str, Any]]:
    """Every look in [start, end) that says whether a place was clear, and which place.

    ``area`` is the location's polygon and ``at`` the (lon, lat) of the source looked at, None
    for a look at an area as a whole; ``is_point`` marks a point's look. Looks that never read
    the source (``UNSEEN_AT_SOURCE``) are left out, since they say nothing about it.
    """
    rows = session.execute(
        select(
            Observation.observed_at,
            Observation.valid_fraction,
            Observation.invalid_reason,
            Observation.detection_limit,
            Observation.scene_id,
            Sensor.name.label("sensor"),
            Location.source_id.is_not(None).label("is_point"),
            as_geojson(Location.area).label("area"),
            func.ST_X(Source.geom).label("lon"),
            func.ST_Y(Source.geom).label("lat"),
        )
        .join(Location, Location.id == Observation.location_id)
        .outerjoin(Sensor, Sensor.id == Observation.sensor_id)
        .outerjoin(Source, Source.id == Observation.source_id)
        .where(
            Observation.observed_at >= start,
            Observation.observed_at < end,
            Observation.invalid_reason.is_distinct_from(UNSEEN_AT_SOURCE),
        )
        .order_by(Observation.observed_at, Observation.id)
    )
    return [
        {
            "sensor": sensor_key(r.sensor or UNKNOWN_SENSOR),
            "observed_at": r.observed_at,
            "clear": _is_clear(r.valid_fraction, r.invalid_reason),
            "detection_limit": r.detection_limit,
            "scene_id": r.scene_id,
            "is_point": r.is_point,
            "area": r.area,
            "at": None if r.lon is None else (r.lon, r.lat),
        }
        for r in rows
    ]


def record_look_estimates(session: Session, observation_id: int | None = None) -> int:
    """Pair looks with what their catalog scene had us expect; returns the pairs written.

    One look, or every look not paired yet (a scene ingested before its catalog was searched).
    The scene is the look's by id, else the nearest in time by the same sensor over the same
    place within the hour. A scene with no cloud cover made no estimate, and a look that never
    read its source has no fact, so neither is paired.
    """
    place = func.coalesce(Source.geom, Location.area)
    stmt = (
        select(
            Observation.id,
            Observation.valid_fraction,
            Observation.invalid_reason,
            CatalogScene.id,
            CatalogScene.scene_cloud,
            CatalogScene.sensor,
            CatalogScene.t_start,
            func.ST_X(func.ST_PointOnSurface(place)),
            func.ST_Y(func.ST_PointOnSurface(place)),
        )
        .join(Location, Location.id == Observation.location_id)
        .join(Sensor, Sensor.id == Observation.sensor_id)
        .outerjoin(Source, Source.id == func.coalesce(Observation.source_id, Location.source_id))
        .join(
            CatalogScene,
            and_(
                CatalogScene.sensor == _sensor_key(Sensor.name),
                CatalogScene.t_start > Observation.observed_at - SAME_PASS,
                CatalogScene.t_start < Observation.observed_at + SAME_PASS,
                func.ST_Intersects(CatalogScene.footprint, place),
            ),
        )
        .outerjoin(LookEstimate, LookEstimate.observation_id == Observation.id)
        .where(
            LookEstimate.id.is_(None),
            CatalogScene.scene_cloud >= 0,
            Observation.invalid_reason.is_distinct_from(UNSEEN_AT_SOURCE),
        )
        .ext(distinct_on(Observation.id))
        .order_by(
            Observation.id,
            (CatalogScene.scene_id == func.coalesce(Observation.scene_id, "")).desc(),
            func.abs(func.extract("epoch", CatalogScene.t_start - Observation.observed_at)),
        )
    )
    if observation_id is not None:
        stmt = stmt.where(Observation.id == observation_id)
    pairs = [
        LookEstimate(
            observation_id=oid,
            catalog_scene_id=scene_id,
            scene_cloud=cloud,
            likely_clear=likely_clear(cloud, sensor, dark=in_the_dark(t, lon, lat)),
            clear=_is_clear(fraction, reason),
        )
        for oid, fraction, reason, scene_id, cloud, sensor, t, lon, lat in session.execute(stmt)
    ]
    session.add_all(pairs)
    session.flush()
    return len(pairs)


def _sensor_key(name: Any):
    # geoapps_core.sensor_key, in SQL
    return func.regexp_replace(name, AGENCY_SUFFIX, "")


# ── the product ─────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class CoverageArea:
    """An area to count or show: a location of ours, a reference area, or a drawn box (no id)."""

    name: str
    area: dict[str, Any]
    location_id: int | None = None
    ref_area_id: int | None = None

    @property
    def key(self) -> str:
        """How an address names it: ``location:1`` or ``ref:3``."""
        return (
            f"ref:{self.ref_area_id}"
            if self.location_id is None
            else f"location:{self.location_id}"
        )


def coverage_areas(
    session: Session,
    *,
    statuses: Sequence[str] = ("monitored", "paused"),
    ref_area_ids: Sequence[int] = (),
) -> list[CoverageArea]:
    """The areas to count coverage over: locations in these statuses and the named reference areas."""
    locations = session.execute(
        select(Location.name, as_geojson(Location.area), Location.id)
        .where(Location.status.in_(statuses))
        .order_by(Location.id)
    )
    refs = session.execute(
        select(RefArea.name, as_geojson(RefArea.area), RefArea.id)
        .where(RefArea.id.in_(ref_area_ids))
        .order_by(RefArea.id)
    ).all()
    if missing := set(ref_area_ids) - {r.id for r in refs}:
        raise LookupError(f"reference areas {sorted(missing)} not found")
    return [CoverageArea(n, area, location_id=i) for n, area, i in locations] + [
        CoverageArea(n, area, ref_area_id=i) for n, area, i in refs
    ]


def _of_area(area: CoverageArea):
    return and_(
        CoverageExtent.location_id.is_not_distinct_from(area.location_id),
        CoverageExtent.ref_area_id.is_not_distinct_from(area.ref_area_id),
    )


def searched_days(session: Session, area: CoverageArea, sensor: str) -> tuple[date, date] | None:
    """The first and last day this sensor's catalogs were searched over an area, if ever."""
    row = session.execute(
        select(CoverageExtent.first_day, CoverageExtent.last_day).where(
            _of_area(area), CoverageExtent.sensor == sensor
        )
    ).first()
    return None if row is None else (row.first_day, row.last_day)


def record_search(
    session: Session, area: CoverageArea, sensor: str, first: date, last: date
) -> None:
    """Extend the days searched over an area; the new days must touch or overlap the old ones."""
    known = searched_days(session, area, sensor)
    one_day = timedelta(days=1)
    if known is None:
        session.add(
            CoverageExtent(
                location_id=area.location_id,
                ref_area_id=area.ref_area_id,
                sensor=sensor,
                first_day=first,
                last_day=last,
            )
        )
    elif first > known[1] + one_day or last < known[0] - one_day:
        raise ValueError(
            f"{first} to {last} leaves a hole beside the days already searched, "
            f"{known[0]} to {known[1]}"
        )
    else:
        extent = session.scalars(
            select(CoverageExtent).where(_of_area(area), CoverageExtent.sensor == sensor)
        ).one()
        extent.first_day, extent.last_day = min(first, known[0]), max(last, known[1])
        extent.searched_at = func.now()
    session.flush()


def oldest_look_not_counted(session: Session) -> date | None:
    """The day to count again from: the oldest look recorded since the last search, if any.

    A look at an old scene (a backfill) changes the counts of a day no daily run comes back to.
    """
    # a day of margin: a look's transaction may have started before that run and ended after it
    last_run, first_day = session.execute(
        select(
            func.max(CoverageExtent.searched_at) - timedelta(days=1),
            func.min(CoverageExtent.first_day),
        )
    ).one()
    if last_run is None:
        return None
    oldest = session.scalar(
        select(func.min(Observation.observed_at)).where(
            Observation.created_at > last_run, Observation.observed_at >= midnight(first_day)
        )
    )
    if oldest is None:
        return None
    # its overpass may have started before midnight, and is counted on that day
    return max(first_day, (oldest - SAME_PASS).astimezone(UTC).date())


def _in_cells(cells: Collection[str]):
    # one array parameter: a basin has more cells than a statement takes parameters
    return CoverageDay.cell == any_(cast(list(cells), ARRAY(Text)))


def replace_coverage(
    session: Session,
    cells: Collection[str],
    first: date,
    last: date,
    rows: Iterable[tuple[str, date, str, int, int, int, int, float | None]],
) -> int:
    """Rewrite these cells' counts from ``first`` to ``last``; returns the rows written.

    The counts are derived, so rebuilding them is always safe. A row is (cell, day, sensor,
    scenes, held, clear, likely clear, detection limit).
    """
    session.execute(
        delete(CoverageDay).where(
            _in_cells(cells),
            CoverageDay.day.between(first, last),
        )
    )
    n = 0
    # COPY: a basin seen by Sentinel-2 is a million rows a quarter
    cursor = session.connection().connection.cursor()
    with cursor.copy(
        "COPY monitor.coverage_day"
        " (cell, day, sensor, scenes, held, clear, likely_clear, detection_limit) FROM STDIN"
    ) as copy:
        for row in rows:
            copy.write_row(row)
            n += 1
    return n


# ── a window over an area's cells ───────────────────────────────────────────
def area_coverage(
    session: Session,
    start: date,
    end: datetime,
    *,
    area: dict[str, Any] | None = None,
    sensors: Sequence[str] = (),
    sampled: bool = False,
) -> dict[str, CoverageStats]:
    """Statistics of every searched cell in [start, end), in ``area`` or everywhere.

    ``sampled`` keeps one cell in seven (``globe_sample``), enough for the globe's coarse cells.

    ``sensors`` pools their valid looks (none named: every sensor). A cell the search covered
    is there even when nothing saw it; a cell nobody searched is absent. The window of a cell
    is cut to its last unbroken run of days searched, so two weeks of coverage never read as a quarter's, nor a
    search that stopped as a place that went dark.
    The counts are per day, so looks of two sensors in the same hour count twice here; a
    source's own (``source_passes``) do not.
    """
    # many cells share their searches, so each distinct list of them is resolved once
    searches: dict[tuple[tuple[date, date], ...], list[str]] = {}
    searched_cells = _searched_cells(session, area, sensors)
    for cell in globe_sample(searched_cells) if sampled else searched_cells:
        searches.setdefault(searched_cells[cell], []).append(cell)
    windows: dict[tuple[date, date], list[str]] = {}
    for searched, cells in searches.items():
        if (run := searched_run(searched, start, _last_day(end))) is not None:
            windows.setdefault(run, []).extend(cells)
    out = {}
    for (first, last), cells in windows.items():
        begin, finish = midnight(first), min(end, midnight(last + timedelta(days=1)))
        counts: dict[str, Any] = {}
        for where in _day_rows(cells, first, last, sensors, sampled=sampled):
            counts |= _counts(session, first, last, where)
        for cell in cells:
            scenes, held, likely, valid, limit, seen = counts.get(cell, (0, 0, 0, 0, None, None))
            out[cell] = day_stats(
                seen or "",
                begin,
                finish,
                valid=valid,
                scenes=scenes,
                held=held,
                likely=likely,
                detection_limit=limit,
            )
    return out


def _day_rows(
    cells: Collection[str], first: date, last: date, sensors: Sequence[str], *, sampled: bool
) -> list[Any]:
    """Conditions that pick these cells' rows, disjoint; of a sample, the middle cells by their index."""
    where = CoverageDay.day.between(first, last)
    if sensors:
        where &= CoverageDay.sensor.in_(sensors)
    if not sampled:
        return [where & _in_cells(cells)]
    middle = [c for c in cells if is_middle(c)]
    parts = [(middle, where & text(MIDDLE_CELL)), (set(cells) - set(middle), where)]
    return [_in_cells(part) & rows for part, rows in parts if part]


def _counts(session: Session, first: date, last: date, where: Any) -> dict[str, Any]:
    """Per cell: scenes, held, likely clear and valid looks, best limit, and a "1" per day seen.

    The days come back as bits OR-ed together, not as a list: that needs no order, so Postgres
    reads a basin's millions of rows in one parallel pass instead of sorting them by cell.
    """
    # room to hash some 100,000 cells; with Postgres' default of 4 MB it sorts every row on disk.
    # Until the transaction ends, and a query takes only what it needs of it
    session.execute(select(func.set_config("work_mem", "128MB", True)))
    n_days = (last - first).days + 1
    n_valid = CoverageDay.clear + CoverageDay.likely_clear
    day_bit = func.set_bit(cast("0" * n_days, BIT(n_days)), CoverageDay.day - first, 1)
    stmt = (
        select(
            CoverageDay.cell,
            func.sum(CoverageDay.scenes),
            func.sum(CoverageDay.held),
            func.sum(CoverageDay.likely_clear),
            func.sum(n_valid),
            func.min(CoverageDay.detection_limit),
            func.bit_or(day_bit).filter(n_valid > 0),
        )
        .where(where)
        .group_by(CoverageDay.cell)
    )
    return {cell: row for cell, *row in session.execute(stmt)}


def weekly_looks(
    session: Session,
    start: datetime,
    end: datetime,
    *,
    area: dict[str, Any] | None = None,
    sensors: Sequence[str] = (),
) -> dict[date, tuple[float, bool]]:
    """Per week (its Monday), the valid looks a cell got on average, and whether any is a guess.

    A scene we do not hold is one, clear or not. Averaged over the cells searched in ``area``, or
    over the globe's sample of them everywhere. A week without a look is absent.
    """
    cells: Collection[str] = _searched_cells(session, area, sensors)
    if area is None:
        cells = globe_sample(cells)
    if not cells:
        return {}
    week = cast(func.date_trunc("week", CoverageDay.day), Date)
    looks: dict[date, int] = defaultdict(int)
    guesses: dict[date, int] = defaultdict(int)
    for where in _day_rows(cells, start.date(), _last_day(end), sensors, sampled=area is None):
        for w, valid, guessed in session.execute(
            select(
                week,
                func.sum(CoverageDay.clear + CoverageDay.likely_clear),
                func.sum(CoverageDay.likely_clear + CoverageDay.scenes - CoverageDay.held),
            )
            .where(where)
            .group_by(week)
        ):
            looks[w] += valid
            guesses[w] += guessed
    n = len(cells)
    return {w: (looks[w] / n, guesses[w] > 0) for w in sorted(looks) if looks[w]}


def _last_day(end: datetime) -> date:
    # the last day that starts before an exclusive end
    return (end - timedelta(microseconds=1)).astimezone(UTC).date()


def _searched_cells(
    session: Session, area: dict[str, Any] | None, sensors: Sequence[str]
) -> dict[str, tuple[tuple[date, date], ...]]:
    """The cells searched for any of these sensors, with the first and last day of each search."""
    polygon = func.coalesce(Location.area, RefArea.area)
    stmt = (
        select(
            as_geojson(polygon),
            func.array_agg(CoverageExtent.first_day),
            func.array_agg(CoverageExtent.last_day),
        )
        .outerjoin(Location, Location.id == CoverageExtent.location_id)
        .outerjoin(RefArea, RefArea.id == CoverageExtent.ref_area_id)
        .group_by(polygon)
    )
    if sensors:
        stmt = stmt.where(CoverageExtent.sensor.in_(sensors))
    if area is not None:
        # the part inside the area, so a view of half the world lists no cell nobody searched
        inside = func.ST_CollectionExtract(func.ST_Intersection(polygon, geom(area)), 3)
        stmt = stmt.add_columns(as_geojson(inside)).where(not_(func.ST_IsEmpty(inside)))
    days: dict[str, tuple[tuple[date, date], ...]] = {}
    for shape, firsts, lasts, *part in session.execute(stmt):
        searches = tuple(zip(firsts, lasts, strict=True))
        cells = _cells_of(json.dumps(shape))
        for shape_in_area in part:
            cells &= _cells_of(json.dumps(shape_in_area))
        for cell in cells:
            days[cell] = days.get(cell, ()) + searches
    return days


@lru_cache(maxsize=32)  # a large basin is a few MB
def _cells_of(shape: str) -> frozenset[str]:
    # every map asks again for the same areas, and a large basin takes a tenth of a second or more
    return frozenset(cells_in(json.loads(shape)))


# ── a window at a source ────────────────────────────────────────────────────
@dataclass(frozen=True)
class SourcePass:
    """One overpass of one sensor over one source: what we know of it, or expect."""

    t: datetime
    sensor: str
    held: bool
    clear: bool | None  # what our look or a plume showed; None when neither read the source
    likely: bool  # what the scene's cloud cover says, when a catalog lists it
    scene_cloud: float | None
    scene_id: str | None
    plume: str | None = None  # the review status of its plume
    strength: float | None = None  # the plume's, in its kind's limit mark (kg/h for methane)
    dark: bool = False  # a scene of a sensor that needs the sun, taken with it too low
    detection_limit: float | None = None

    @property
    def valid(self) -> bool:
        """Known clear, or likely clear when we cannot know yet."""
        return self.likely if self.clear is None else self.clear


def source_passes(
    session: Session,
    source_ids: Collection[int],
    start: datetime,
    end: datetime,
    *,
    sensors: Sequence[str] = (),
) -> dict[int, list[SourcePass]]:
    """Every overpass of each source in [start, end), oldest first, held or only listed.

    Scenes of one sensor within the hour are one overpass (neighbouring tiles, or a look and
    the scene it was read from), and a look we hold speaks for it. A validated plume of the source
    is a look too, whoever's: it proves the ground was seen, whatever the scene's cloud cover
    says, and it is all we know of a sensor with no catalog. An overpass is at the time of
    its first record, so one across the window's edge is in one window or the next, never both.
    """
    found: dict[int, list[SourcePass]] = {sid: [] for sid in source_ids}
    looked_at = func.coalesce(Observation.source_id, Location.source_id)
    looks = session.execute(
        select(
            looked_at.label("source_id"),
            Observation.observed_at,
            Observation.valid_fraction,
            Observation.invalid_reason,
            Observation.scene_id,
            Observation.detection_limit,
            Sensor.name.label("sensor"),
            Detection.kind,
            Detection.marks,
            Detection.status,
        )
        .join(Location, Location.id == Observation.location_id)
        .outerjoin(Sensor, Sensor.id == Observation.sensor_id)
        .outerjoin(Detection, Detection.id == Observation.detection_id)
        .where(
            looked_at.in_(source_ids),
            Observation.observed_at >= start - SAME_PASS,
            Observation.observed_at < end + SAME_PASS,
        )
    )
    for lk in looks:
        read = lk.invalid_reason != UNSEEN_AT_SOURCE
        found[lk.source_id].append(
            SourcePass(
                t=lk.observed_at,
                sensor=sensor_key(lk.sensor or UNKNOWN_SENSOR),
                held=True,
                clear=_is_clear(lk.valid_fraction, lk.invalid_reason) if read else None,
                likely=False,
                scene_cloud=None,
                scene_id=lk.scene_id,
                plume=lk.status,
                strength=None if lk.kind is None else _strength(lk.kind, lk.marks),
                detection_limit=lk.detection_limit,
            )
        )
    plumes = session.execute(
        select(
            Detection.source_id,
            Detection.observed_at,
            Detection.kind,
            Detection.marks,
            Detection.scene_id,
            Sensor.name.label("sensor"),
        )
        .outerjoin(Sensor, Sensor.id == Detection.sensor_id)
        .where(
            Detection.source_id.in_(source_ids),
            Detection.status == "validated",
            Detection.observed_at >= start - SAME_PASS,
            Detection.observed_at < end + SAME_PASS,
        )
    )
    for pl in plumes:
        found[pl.source_id].append(
            SourcePass(
                t=pl.observed_at,
                sensor=sensor_key(pl.sensor or UNKNOWN_SENSOR),
                held=False,
                clear=True,
                likely=False,
                scene_cloud=None,
                scene_id=pl.scene_id,
                plume="validated",
                strength=_strength(pl.kind, pl.marks),
            )
        )
    scenes = session.execute(
        select(
            Source.id.label("source_id"),
            CatalogScene.t_start,
            CatalogScene.sensor,
            CatalogScene.scene_cloud,
            CatalogScene.scene_id,
            func.ST_X(Source.geom).label("lon"),
            func.ST_Y(Source.geom).label("lat"),
        )
        .join(CatalogScene, func.ST_Covers(CatalogScene.footprint, Source.geom))
        .where(
            Source.id.in_(source_ids),
            *([CatalogScene.sensor.in_(sensors)] if sensors else []),
            CatalogScene.t_start >= start - SAME_PASS,
            CatalogScene.t_start < end + SAME_PASS,
        )
    )
    for sc in scenes:
        # a radar's scene has no cloud cover, and needs no sun
        dark = sc.scene_cloud is not None and in_the_dark(sc.t_start, sc.lon, sc.lat)
        found[sc.source_id].append(
            SourcePass(
                t=sc.t_start,
                sensor=sc.sensor,
                held=False,
                clear=None,
                likely=likely_clear(sc.scene_cloud, sc.sensor, dark=dark),
                dark=dark,
                scene_cloud=sc.scene_cloud,
                scene_id=sc.scene_id,
            )
        )
    return {
        sid: [
            p
            for p in _one_per_pass(passes)
            if start <= p.t < end and (not sensors or p.sensor in sensors)
        ]
        for sid, passes in found.items()
    }


def _strength(kind: str, marks: dict[str, Any]) -> float | None:
    mark = get_kind(kind).limit_mark
    # 0 is how some providers say that they could not tell
    return None if mark is None else marks.get(mark) or None


def _one_per_pass(passes: list[SourcePass]) -> list[SourcePass]:
    by_sensor: dict[str, list[SourcePass]] = defaultdict(list)
    for p in passes:
        by_sensor[p.sensor].append(p)
    merged = [
        _merge(group) for ps in by_sensor.values() for group in group_passes(ps, lambda p: p.t)
    ]
    return sorted(merged, key=lambda p: p.t)


def _merge(group: list[SourcePass]) -> SourcePass:
    """One overpass from its looks, plumes and scenes: our clearest look and the catalog's guess."""
    if len(group) == 1:
        return group[0]
    best = max(group, key=lambda p: (p.held, _SAW.get(p.plume, 0), p.clear is not None, p.valid))
    listed = [p for p in group if p.scene_cloud is not None]
    cloud = min((p.scene_cloud for p in listed if p.scene_cloud is not None), default=None)
    limits = [p.detection_limit for p in group if p.clear and p.detection_limit is not None]
    # a plume outweighs what a look says of the cloud, and of several the strongest stands
    plume = max(group, key=lambda p: (_SAW.get(p.plume, 0), p.strength or 0.0))
    clear = True if plume.plume == "validated" else best.clear
    likely = any(p.likely for p in group)
    return replace(
        best,
        t=group[0].t,
        clear=clear,
        likely=likely,
        scene_cloud=cloud,
        plume=plume.plume,
        strength=plume.strength,
        dark=not likely and any(p.dark for p in group),
        detection_limit=min(limits) if clear and limits else best.detection_limit,
    )


def source_stats(
    passes: Sequence[SourcePass],
    start: datetime,
    end: datetime,
    *,
    detection_limit: float | None = None,
) -> CoverageStats:
    """A source's statistics from its overpasses, valid looks of any sensor in one hour pooled."""
    valid = distinct_looks(p.t for p in passes if p.valid)
    known = distinct_looks(p.t for p in passes if p.clear)
    limits = [p.detection_limit for p in passes if p.valid and p.detection_limit is not None]
    return window_stats(
        valid,
        start,
        end,
        scenes=len(passes),
        held=sum(p.held for p in passes),
        likely=max(0, len(valid) - len(known)),
        detection_limit=min(limits, default=detection_limit),
    )


def source_searched_days(
    session: Session, source_ids: Collection[int]
) -> dict[int, dict[str, list[tuple[date, date]]]]:
    """Per source and sensor, the first and last day of each search of its catalogs, if any."""
    polygon = func.coalesce(Location.area, RefArea.area)
    rows = session.execute(
        select(
            Source.id,
            CoverageExtent.sensor,
            CoverageExtent.first_day,
            CoverageExtent.last_day,
        )
        .select_from(CoverageExtent)
        .outerjoin(Location, Location.id == CoverageExtent.location_id)
        .outerjoin(RefArea, RefArea.id == CoverageExtent.ref_area_id)
        .join(Source, or_(Location.source_id == Source.id, func.ST_Covers(polygon, Source.geom)))
        .where(Source.id.in_(source_ids))
        .order_by(CoverageExtent.id)
    )
    out: dict[int, dict[str, list[tuple[date, date]]]] = {sid: {} for sid in source_ids}
    for sid, sensor, first, last in rows:
        out[sid].setdefault(sensor, []).append((first, last))
    return out


def searched_from(session: Session) -> date | None:
    """The first day anybody searched a catalog for, anywhere."""
    return session.scalar(select(func.min(CoverageExtent.first_day)))


def coverage_sensors(session: Session) -> list[str]:
    """The sensors whose catalogs were searched over any area."""
    stmt = select(CoverageExtent.sensor).distinct().order_by(CoverageExtent.sensor)
    return list(session.scalars(stmt))


# ── what the plumes say of the sensors ──────────────────────────────────────
@dataclass(frozen=True)
class SensorReach:
    """How weak an event a sensor reports in practice: nine in ten of its plumes are stronger."""

    sensor: str
    strength: float  # the 10th percentile, in the kind's limit mark
    plumes: int  # in the area asked about
    anywhere: float  # the strength over all its plumes, the same whatever the area


def sensor_reach(
    session: Session, kind: str, *, area: dict[str, Any] | None = None
) -> list[SensorReach]:
    """Each sensor's reach from its validated plumes of one kind in ``area``, the finest first.

    It depends on the ground: Sentinel-2 sees weaker plumes over a bright desert than over
    fields. A sensor with fewer than ``MIN_REACH_PLUMES`` in the area takes its reach from all its
    plumes, and one with fewer than that anywhere is left out.
    """
    mark = get_kind(kind).limit_mark
    if mark is None:
        return []
    everywhere = _reach(session, kind, mark)
    if area is not None:
        inside = select(Source.id).where(func.ST_Covers(geom(area), Source.geom))
        here = _reach(session, kind, mark, Detection.source_id.in_(inside))
    else:
        here = everywhere
    out = []
    for sensor, (strength, n) in everywhere.items():
        if n < MIN_REACH_PLUMES:
            continue
        local, n_here = here.get(sensor, (strength, 0))
        out.append(
            SensorReach(sensor, local if n_here >= MIN_REACH_PLUMES else strength, n_here, strength)
        )
    return sorted(out, key=lambda r: r.strength)


def _reach(session: Session, kind: str, mark: str, *where: Any) -> dict[str, tuple[float, int]]:
    strength = cast(Detection.marks[mark].astext, Float)
    sensor = _sensor_key(Sensor.name)
    rows = session.execute(
        select(sensor, func.percentile_cont(0.1).within_group(strength), func.count())
        .join(Sensor, Sensor.id == Detection.sensor_id)
        .where(
            Detection.kind == kind,
            Detection.status == "validated",
            strength > 0,  # as in _strength
            *where,
        )
        .group_by(sensor)
    )
    return {name: (value, n) for name, value, n in rows}


def newest_plume(session: Session) -> datetime | None:
    """When the last validated plume was seen: a look after it may not have been reported on yet."""
    return session.scalar(
        select(func.max(Detection.observed_at)).where(Detection.status == "validated")
    )


def last_plume(session: Session, source_id: int, before: datetime) -> SourcePass | None:
    """The overpass that showed a source's last validated plume before a time."""
    t = session.scalar(
        select(func.max(Detection.observed_at)).where(
            Detection.source_id == source_id,
            Detection.status == "validated",
            Detection.observed_at < before,
        )
    )
    if t is None:
        return None
    around = source_passes(session, [source_id], t - SAME_PASS, before)[source_id]
    return next((p for p in reversed(around) if p.plume == "validated"), None)


@dataclass(frozen=True)
class LooksAfterPlume:
    """A source's last plume, and the later clear looks of the sensors that could see one as weak."""

    plume: SourcePass
    able: tuple[str, ...]
    reported: list[SourcePass]  # up to the newest plume of any source
    too_recent: list[SourcePass]  # after it, so a plume in one may not have been reported yet


def looks_after_plume(
    session: Session,
    source_id: int,
    kind: str,
    before: datetime,
    *,
    area: dict[str, Any] | None = None,
) -> LooksAfterPlume | None:
    """Whether a source may have gone quiet; ``area`` is where each sensor's reach is read."""
    plume = last_plume(session, source_id, before)
    if plume is None:
        return None
    able = {plume.sensor}
    if plume.strength is not None:
        reach = sensor_reach(session, kind, area=area)
        able |= {r.sensor for r in reach if r.strength <= plume.strength}
    passes = source_passes(session, [source_id], plume.t, before, sensors=sorted(able))
    after = [p for p in passes[source_id] if p.valid and p.t > plume.t]
    newest = newest_plume(session) or plume.t
    return LooksAfterPlume(
        plume=plume,
        able=tuple(sorted(able)),
        reported=[p for p in after if p.t <= newest],
        too_recent=[p for p in after if p.t > newest],
    )


# ── a region ────────────────────────────────────────────────────────────────
def find_region(
    session: Session, *, location_id: int | None = None, ref_area_id: int | None = None
) -> CoverageArea:
    """A location or a reference area as a region."""
    table, key = (RefArea, ref_area_id) if location_id is None else (Location, location_id)
    row = session.execute(select(table.name, as_geojson(table.area)).where(table.id == key)).first()
    if row is None:
        raise LookupError(
            f"{'location' if table is Location else 'reference area'} {key} not found"
        )
    return CoverageArea(row[0], row[1], location_id=location_id, ref_area_id=ref_area_id)


def _region_tables():
    return (
        (Location, and_(Location.source_id.is_(None), Location.status != "retired")),
        (RefArea, true()),
    )


def find_area(session: Session, area: dict[str, Any]) -> Location | None:
    """The area of ours with exactly this outline, if we have one that is not retired."""
    ours = (Location.source_id.is_(None), Location.status != "retired")
    same = func.ST_Equals(Location.area, geom(area))
    return session.scalars(select(Location).where(*ours, same).order_by(Location.id)).first()


def list_regions(session: Session) -> list[tuple[CoverageArea, list[float]]]:
    """Every region with a name, and its box: our areas not yet retired, then the reference areas.

    A point is not one: it is the close look at a source, which has a tab of its own.
    """
    out = []
    for table, where in _region_tables():
        rows = session.execute(
            select(
                table.id,
                table.name,
                as_geojson(table.area),
                func.ST_XMin(table.area),
                func.ST_YMin(table.area),
                func.ST_XMax(table.area),
                func.ST_YMax(table.area),
            )
            .where(where)
            .order_by(table.name, table.id)
        )
        for key, name, area, *bbox in rows:
            ids = {"location_id": key} if table is Location else {"ref_area_id": key}
            out.append((CoverageArea(name, area, **ids), [float(v) for v in bbox]))
    return out


def regions_over(session: Session, cells: Collection[str]) -> dict[str, list[str]]:
    """The key of each region a cell touches: our areas first, then the reference areas, smallest first."""
    out: dict[str, list[str]] = {cell: [] for cell in cells}
    shapes = [(c, shape) for c in cells for shape in _both_sides(cell_polygon(c))]
    outline = (
        func.unnest(
            cast([c for c, _ in shapes], ARRAY(Text)),
            cast([json.dumps(shape) for _, shape in shapes], ARRAY(Text)),
        )
        .table_valued("cell", "shape", name="outline")
        .render_derived()
    )
    shape = func.ST_SetSRID(func.ST_GeomFromGeoJSON(outline.c.shape), 4326)
    for table, where in _region_tables():
        rows = session.execute(
            select(outline.c.cell, table.id)
            .join(outline, func.ST_Intersects(table.area, shape))
            .where(where)
            .order_by(func.ST_Area(table.area), table.id)
        )
        for cell, number in rows:
            name = f"{'location' if table is Location else 'ref'}:{number}"
            if name not in out[cell]:
                out[cell].append(name)
    return out


def _both_sides(outline: dict[str, Any]) -> list[dict[str, Any]]:
    # an outline across the antimeridian runs past +180°, and areas are stored on either side
    (ring,) = outline["coordinates"]
    if max(lon for lon, _ in ring) <= 180.0:
        return [outline]
    return [
        outline,
        {"type": "Polygon", "coordinates": [[[lon - 360.0, lat] for lon, lat in ring]]},
    ]


def region_sources(session: Session, area: dict[str, Any]) -> list[dict[str, Any]]:
    """The sources inside a polygon, by id."""
    return _source_places(session, func.ST_Covers(geom(area), Source.geom))


def source_place(session: Session, source_id: int) -> dict[str, Any] | None:
    """One source as ``region_sources`` gives it."""
    return next(iter(_source_places(session, Source.id == source_id)), None)


def _source_places(session: Session, where: Any) -> list[dict[str, Any]]:
    rows = session.execute(
        select(
            Source.id,
            Source.name,
            Source.source_type,
            Source.event_kind,
            func.ST_X(Source.geom).label("lon"),
            func.ST_Y(Source.geom).label("lat"),
        )
        .where(where)
        .order_by(Source.id)
    )
    return [dict(r) for r in rows.mappings()]


# ── a region's overpasses ───────────────────────────────────────────────────
@dataclass(frozen=True)
class RegionPass:
    """One overpass of one sensor over a region, and what it showed at each source under it."""

    t: datetime
    sensor: str
    footprint: dict[str, Any] | None  # None for a look whose scene no catalog listed
    scene_cloud: float | None  # %, the mean of its scenes
    held: bool
    looks: dict[int, SourcePass]


@dataclass(frozen=True)
class _PassRecord:
    # one thing known of an overpass: a scene's outline and cloud, a look, or what a source saw
    t: datetime
    sensor: str
    held: bool = False
    scene: tuple[dict[str, Any], float | None] | None = None
    look: tuple[int, SourcePass] | None = None


def region_passes(
    session: Session,
    area: dict[str, Any],
    start: datetime,
    end: datetime,
    *,
    sensors: Sequence[str] = (),
) -> list[RegionPass]:
    """The overpasses over an area in [start, end), newest first, held or only listed."""
    shape = geom(area)
    begin, finish = start - SAME_PASS, end + SAME_PASS
    records = [
        _PassRecord(row.t_start, row.sensor, scene=(row.footprint, row.scene_cloud))
        for row in session.execute(
            select(
                CatalogScene.t_start,
                CatalogScene.sensor,
                CatalogScene.scene_cloud,
                as_geojson(CatalogScene.footprint).label("footprint"),
            ).where(
                func.ST_Intersects(CatalogScene.footprint, shape),
                CatalogScene.t_start >= begin,
                CatalogScene.t_start < finish,
            )
        )
    ]
    # a look is recorded for a whole area, so where a catalog lists its scene the scene's outline
    # says whether it passed over this region
    listed = select(CatalogScene.id).where(
        CatalogScene.sensor == _sensor_key(Sensor.name),
        CatalogScene.t_start > Observation.observed_at - SAME_PASS,
        CatalogScene.t_start < Observation.observed_at + SAME_PASS,
    )
    elsewhere = listed.where(func.ST_Intersects(CatalogScene.footprint, Location.area))
    here = listed.where(func.ST_Intersects(CatalogScene.footprint, shape))
    ours = session.execute(
        select(Observation.observed_at, Sensor.name)
        .join(Location, Location.id == Observation.location_id)
        .outerjoin(Sensor, Sensor.id == Observation.sensor_id)
        .where(
            func.ST_Intersects(Location.area, shape),
            or_(not_(exists(elsewhere)), exists(here)),
            Observation.observed_at >= begin,
            Observation.observed_at < finish,
        )
        .distinct()
    )
    records += [_PassRecord(t, sensor_key(name or UNKNOWN_SENSOR), held=True) for t, name in ours]
    inside = [s["id"] for s in region_sources(session, area)]
    for sid, passes in source_passes(session, inside, begin, finish).items():
        records += [_PassRecord(p.t, p.sensor, held=p.held, look=(sid, p)) for p in passes]

    by_sensor: dict[str, list[_PassRecord]] = defaultdict(list)
    for record in records:
        if not sensors or record.sensor in sensors:
            by_sensor[record.sensor].append(record)
    out = [
        _region_pass(group)
        for of_sensor in by_sensor.values()
        for group in group_passes(of_sensor, lambda record: record.t)
    ]
    return sorted((p for p in out if start <= p.t < end), key=lambda p: p.t, reverse=True)


def _region_pass(group: list[_PassRecord]) -> RegionPass:
    scenes = [r.scene for r in group if r.scene is not None]
    clouds = [cloud for _, cloud in scenes if cloud is not None]
    polygons = []
    for shape, _ in scenes:
        polygons += [shape["coordinates"]] if shape["type"] == "Polygon" else shape["coordinates"]
    return RegionPass(
        t=group[0].t,
        sensor=group[0].sensor,
        footprint={"type": "MultiPolygon", "coordinates": polygons} if scenes else None,
        scene_cloud=sum(clouds) / len(clouds) if clouds else None,
        held=any(r.held for r in group),
        looks=dict(r.look for r in group if r.look is not None),
    )


# ── now: does monitoring keep up ────────────────────────────────────────────
@dataclass(frozen=True)
class SourceState:
    """Where a source stands at the end of a window, by the sensors asked about."""

    sensors: tuple[str, ...]
    monitored_by: tuple[Location, ...]
    passes: list[SourcePass]
    has_plume: bool  # a validated one in the window, by any sensor
    stats: CoverageStats | None  # None when no catalog was searched here in the window
    searched_to: datetime  # the window's end, or where the last of its searches stopped before
    last_look: SourcePass | None  # the last valid one in the window
    overdue: float | None  # o; None without a valid look in the window
    free_revisit_days: float | None  # by the sensors monitoring it now, whichever were asked about
    target_days: float | None
    target_since: datetime | None  # what the target counts from
    target_broken: bool


def monitored_sources(session: Session) -> dict[int, list[Location]]:
    """The sources inside a monitored location, each with those locations."""
    rows = session.execute(
        select(Source.id, Location)
        .join(Location, _contains_source(Source.geom))
        .where(Location.status == "monitored")
        .order_by(Source.id, Location.id)
    )
    out: dict[int, list[Location]] = defaultdict(list)
    for sid, location in rows:
        out[sid].append(location)
    return dict(out)


def source_states(
    session: Session,
    source_ids: Collection[int],
    start: datetime,
    end: datetime,
    *,
    sensors: Sequence[str] = (),
) -> dict[int, SourceState]:
    """Each source's statistics over [start, end), how overdue it is, and its target.

    Counted over ``sensors``, or when none are named over the ones monitoring the source and any
    whose looks we hold, so switching a sensor off keeps what it saw (every sensor when nothing
    monitors it and we hold no look). The window ends where the first of the monitoring sensors stopped being
    searched, and overdue is read there, so a search that stopped never reads as a source that
    went dark. A target is a monitored location's ``revisit_days``, from the last valid look
    however old, or from the location's creation when there never was one; of several, the
    strictest that is broken, or else the strictest.
    """
    watched = monitored_sources(session)
    searched = source_searched_days(session, source_ids)
    found = source_passes(session, source_ids, start, end)
    with_target = [
        sid for sid in source_ids if any(loc.revisit_days for loc in watched.get(sid, []))
    ]
    history = source_passes(session, with_target, datetime(1970, 1, 1, tzinfo=UTC), end)
    out = {}
    for sid in source_ids:
        locations = watched.get(sid, [])
        monitoring = {s for loc in locations for s in loc.sensors or []}
        looks = history.get(sid, found[sid])
        held = {p.sensor for p in looks if p.held}
        chosen = set(sensors) or monitoring | held or {p.sensor for p in looks}
        passes = [p for p in found[sid] if p.sensor in chosen]
        relied_on = set(sensors) or monitoring or held or set(searched[sid])
        searches = [days for sensor, days in searched[sid].items() if sensor in relied_on]
        window = _searched_window(searches, start, end)
        until = _searched_until(searches, end)
        stats, o, free = None, None, None
        last_look = next((p for p in reversed(passes) if p.valid), None)
        if window is not None:
            begin, finish = window
            stats = source_stats([p for p in passes if begin <= p.t < finish], begin, finish)
            coming = [p for p in found[sid] if p.sensor in monitoring and begin <= p.t < finish]
            free = source_stats(coming, begin, finish).revisit_days
            # a search that stopped before the window leaves its end unknown
            if stats.revisit_days is not None and last_look is not None and until > start:
                o = max(0.0, overdue(last_look.t, stats.revisit_days, finish))
        targets = _targets(
            locations,
            _last_valid(p for p in looks if p.sensor in chosen),
            until,
        )
        kept, days, since = min(targets, default=(True, None, None))
        out[sid] = SourceState(
            sensors=tuple(sorted(chosen)),
            monitored_by=tuple(locations),
            passes=passes,
            has_plume=any(p.plume == "validated" for p in found[sid]),
            stats=stats,
            searched_to=_searched_until(searches, end, last=True),
            last_look=last_look,
            overdue=o,
            free_revisit_days=free,
            target_days=days,
            target_since=since,
            target_broken=not kept,
        )
    return out


def last_valid_before(
    session: Session,
    source_ids: Collection[int],
    t: datetime,
    *,
    sensors: Sequence[str] = (),
) -> dict[int, SourcePass]:
    """Each source's last valid look before ``t``, however old; one never seen is absent."""
    oldest = min(
        (
            first
            for first in session.execute(
                select(
                    select(func.min(CatalogScene.t_start)).scalar_subquery(),
                    select(func.min(Observation.observed_at)).scalar_subquery(),
                    select(func.min(Detection.observed_at)).scalar_subquery(),
                )
            ).one()
            if first is not None
        ),
        default=t,
    )
    out: dict[int, SourcePass] = {}
    # half a year at a time, since most were seen in the last one
    end = t
    while end > oldest and (left := [sid for sid in source_ids if sid not in out]):
        start = end - timedelta(days=182)
        for sid, passes in source_passes(session, left, start, end, sensors=sensors).items():
            if valid := [p for p in passes if p.valid]:
                out[sid] = valid[-1]
        end = start
    return out


def _last_valid(passes: Iterable[SourcePass]) -> datetime | None:
    return max((p.t for p in passes if p.valid), default=None)


def _searched_window(
    searches: list[list[tuple[date, date]]], start: datetime, end: datetime
) -> tuple[datetime, datetime] | None:
    """The part of [start, end) that every sensor searched in it was searched to the end of."""
    first, last = start.astimezone(UTC).date(), _last_day(end)
    runs = [run for days in searches if (run := searched_run(days, first, last)) is not None]
    if not runs:
        return None
    begin = max(start, midnight(min(a for a, _ in runs)))
    return begin, min(end, midnight(min(b for _, b in runs) + timedelta(days=1)))


def _searched_until(
    searches: list[list[tuple[date, date]]], end: datetime, *, last: bool = False
) -> datetime:
    """Where the first sensor's search stopped, or the ``last``'s, however long ago.

    It is ``end`` when none was searched, and never after it.
    """
    stops = [midnight(max(day for _, day in days) + timedelta(days=1)) for days in searches]
    if not stops:
        return end
    return min(end, max(stops) if last else min(stops))


def _targets(
    locations: list[Location], last_valid: datetime | None, t1: datetime
) -> list[tuple[bool, float, datetime]]:
    # (kept, days, since), so the least is the strictest broken one, or else the strictest
    return [
        (not target_broken(since, loc.revisit_days, t1), loc.revisit_days, since)
        for loc in locations
        if loc.revisit_days is not None
        for since in [last_valid or loc.created_at]
    ]
