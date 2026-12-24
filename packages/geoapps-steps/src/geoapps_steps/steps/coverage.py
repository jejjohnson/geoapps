"""The coverage product (#97): overpasses per day, H3 cell and sensor, held or only listed.

Daily: search the configured catalogs over every area we watch, keep each scene's metadata
(``monitor.catalog_scene``), and count the days again (``monitor.coverage_day``). Counting merges
two sources. A catalog says a scene exists and how cloudy it was as a whole, so it is likely
clear or not; a look we hold says whether its place was clear. Where we have the look it
replaces the guess, over its own ground only: the cell of the source it looked at, a point's
buffer, or the part of the area under the scene.

Counts are clipped to the areas searched. Outside them a scene that happens to reach over the
edge is counted without the others that were never looked up.
"""

import math
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

from pydantic import BaseModel, Field

from geoapps_core import (
    REGION_RES,
    SAME_PASS,
    cell_at,
    cell_polygon,
    cells_in,
    cloud_percent,
    get_kind,
    group_passes,
    in_the_dark,
    kinds,
    likely_clear,
    sensor_key,
)
from geoapps_core.config import SourceConfig, load_config
from geoapps_db import repo
from geoapps_db.repo import CoverageArea, midnight
from geoapps_steps.registry import StepContext, etl

ONE_DAY = timedelta(days=1)


class CoverageParams(BaseModel):
    days: int = Field(
        default=30, ge=1, le=3700, description="Count the last N days again, catalogs included"
    )
    end: date | None = Field(default=None, description="The last day, UTC; today when left out")
    reference_areas: list[int] = Field(
        default_factory=list,
        description="Reference areas (ref.area ids) to count beside the locations we watch",
    )
    kind: str | None = Field(
        default=None,
        description="Event kind whose nominal detection limit stands for scenes we do not hold; "
        "the installed one when there is only one",
    )


@etl(
    name="coverage",
    params=CoverageParams,
    writes=(
        "monitor.catalog_scene",
        "monitor.coverage_extent",
        "monitor.coverage_day",
        "monitor.look_estimate",
    ),
    version="0.1.0",
    schedule="0 5 * * *",
)
def coverage(p: CoverageParams, ctx: StepContext) -> dict:
    """Count the overpasses and clear looks per day, cell and sensor over every area we watch."""
    s = ctx.session
    last = p.end or datetime.now(UTC).date()
    first = last - (p.days - 1) * ONE_DAY
    areas = repo.coverage_areas(s, ref_area_ids=p.reference_areas)
    # the collections of one sensor together: its days are searched once all of them were read
    collections: dict[str, list[tuple[SourceConfig, str]]] = {}
    for src in load_config().sources:
        for name in src.collections if src.kind in ("stac", "cmr") else ():
            collections.setdefault(src.sensors.get(name, name), []).append((src, name))
    start, stop, n_scenes, failed = first, last, 0, []
    if (late := repo.oldest_look_not_counted(s)) is not None:
        start = min(start, late)
    for sensor, listed_in in collections.items():
        try:
            # a savepoint: a catalog that fails halfway leaves no half-searched area behind
            with s.begin_nested():
                n, began, ended = _search_areas(s, sensor, listed_in, areas, first, last)
        except Exception as exc:  # a remote catalog is outside our control
            failed.append(sensor)
            ctx.info(f"{sensor}'s catalogs failed, its counts are as of the last run: {exc}")
            continue
        n_scenes += n
        start, stop = min(start, began), max(stop, ended)
    if collections and len(failed) == len(collections):
        raise RuntimeError(f"every catalog failed: {'; '.join(ctx.log)}")
    pairs = repo.record_look_estimates(s)
    rows = count_coverage(s, areas, start, stop, nominal_limits=_nominal_limits(s, p.kind))
    ctx.info(
        f"{len(areas)} areas, {start} to {stop}: {n_scenes} catalog scenes, {rows} cell-days, "
        f"{pairs} estimates paired with their look"
    )
    return {
        "areas": len(areas),
        "first": start.isoformat(),
        "last": stop.isoformat(),
        "scenes": n_scenes,
        "rows": rows,
        "pairs": pairs,
        "failed": failed,
    }


def _nominal_limits(session: Any, kind: str | None) -> dict[str, float]:
    """Each sensor's nominal detection limit for one kind, by the sensor's monitoring name."""
    if kind is None:
        installed = kinds()
        if len(installed) != 1:
            return {}
        kind = installed[0].name
    name = get_kind(kind).name
    return {
        sensor_key(sensor["name"]): sensor["detection_limits"][name]
        for sensor in repo.list_sensors(session)
        if name in (sensor["detection_limits"] or {})
    }


# ── searching the catalogs ──────────────────────────────────────────────────
def search_catalog(
    src: SourceConfig,
    collection: str,
    bbox: tuple[float, float, float, float],
    first: date,
    last: date,
) -> Iterable[Any]:
    """The scenes a catalog lists in a box over whole UTC days, through geocatalog's sources."""
    from geocatalog.sources import CMRSource, STACSource

    client = (
        STACSource(src.url, name=src.name) if src.kind == "stac" else CMRSource(endpoint=src.url)
    )
    end = midnight(last + ONE_DAY) - timedelta(seconds=1)
    return client.query(
        bbox, _interval(midnight(first), end), collection=collection, filters=src.query or None
    )


def _search_areas(
    session: Any,
    sensor: str,
    collections: Sequence[tuple[SourceConfig, str]],
    areas: Sequence[CoverageArea],
    first: date,
    last: date,
) -> tuple[int, date, date]:
    """Record one sensor's scenes over every area; returns how many, and the days read."""
    import shapely
    from geocatalog.utils import to_utc_ts
    from shapely.geometry import shape

    scenes: dict[str, dict[str, Any]] = {}
    first -= max((src.late_days for src, _ in collections), default=0) * ONE_DAY
    began, ended = first, last
    for area in areas:
        polygon = shape(area.area)
        # a run after a pause, or one over older days, reads the days in between too, so the
        # days searched never have a hole that would read as "nothing passed"
        known = repo.searched_days(session, area, sensor)
        lo = first if known is None else min(first, known[1] + ONE_DAY)
        hi = last if known is None else max(last, known[0] - ONE_DAY)
        began, ended = min(began, lo), max(ended, hi)
        for src, collection in collections:
            for row in search_catalog(src, collection, polygon.bounds, lo, hi):
                footprint = _polygonal(row.geometry)
                if footprint is None or not footprint.intersects(polygon):
                    continue
                scenes[row.id] = {
                    "catalog": src.name,
                    "collection": collection,
                    "sensor": sensor,
                    "scene_id": row.id,
                    "t_start": to_utc_ts(row.interval.left).to_pydatetime(),
                    "t_end": to_utc_ts(row.interval.right).to_pydatetime(),
                    "footprint": shapely.geometry.mapping(footprint),
                    "scene_cloud": cloud_percent(row.properties.get("eo:cloud_cover")),
                }
        repo.record_search(session, area, sensor, lo, hi)
    return repo.upsert_catalog_scenes(session, scenes.values()), began, ended


def _interval(start: datetime, end: datetime) -> Any:
    import pandas as pd

    return pd.Interval(pd.Timestamp(start), pd.Timestamp(end), closed="both")  # ty: ignore[invalid-argument-type]


# ── counting ────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class _Pass:
    """One overpass: every scene and look of a sensor within the hour of its first."""

    sensor: str
    t: datetime
    scenes: list[dict[str, Any]]
    looks: list[dict[str, Any]]


@dataclass(frozen=True)
class _State:
    """What we know of the ground in one part of an overpass."""

    sensor: str
    held: bool
    clear: bool  # known when held, likely otherwise
    limit: float | None


def count_coverage(
    session: Any,
    areas: Sequence[CoverageArea],
    first: date,
    last: date,
    *,
    nominal_limits: dict[str, float] | None = None,
) -> int:
    """Rebuild ``monitor.coverage_day`` over these areas' cells, first to last day; returns the rows."""
    # a cell in two areas is counted with the first, where both see the same scenes
    owner: dict[str, int] = {}
    for k, area in enumerate(areas):
        for cell in cells_in(area.area):
            owner.setdefault(cell, k)
    if not owner:
        return 0
    limits = nominal_limits or {}

    rows: list[tuple] = []
    # a week of overpasses at a time
    for k in range(0, (last - first).days + 1, 7):
        lo = first + k * ONE_DAY
        hi = min(lo + 6 * ONE_DAY, last)
        rows.extend(_count_days(session, areas, owner, lo, hi, limits))
    return repo.replace_coverage(session, owner, first, last, rows)


def _count_days(
    session: Any,
    areas: Sequence[CoverageArea],
    owner: dict[str, int],
    first: date,
    last: date,
    limits: dict[str, float],
) -> Iterator[tuple]:
    import shapely
    from geocatalog.coverage import counts
    from geocatalog.sources import SourceRow
    from shapely.geometry import shape

    # an hour more on both sides, so an overpass across midnight is whole and on its first day
    start, end = midnight(first), midnight(last + ONE_DAY)
    scenes = [
        s
        | {
            "ground": ground,
            "dark": in_the_dark(s["t_start"], point.x, point.y),
        }
        for s in repo.catalog_scenes_between(session, start - SAME_PASS, end + SAME_PASS)
        for ground in [shape(s["footprint"])]
        # inside it: a scene split at the antimeridian has its centroid on the other side of the world
        for point in [ground.representative_point()]
    ]
    looks = [
        lk | {"ground": _ground_of(lk["area"])}
        for lk in repo.looks_between(session, start - SAME_PASS, end + SAME_PASS)
    ]
    items = scenes + looks
    tree = shapely.STRtree([i["ground"] for i in items])
    states: list[tuple[int, _State]] = []
    pieces: list[SourceRow] = []
    for k in sorted(set(owner.values())):
        area = _ground_of(areas[k].area)
        # overpasses of this area alone: a scene elsewhere must not split them
        over = set(tree.query(area, predicate="intersects").tolist())
        passes = _passes(
            [s for i, s in enumerate(scenes) if i in over],
            [lk for i, lk in enumerate(looks, len(scenes)) if i in over],
        )
        painted = [
            (ps, state, ground)
            for ps in passes
            if start <= ps.t < end
            for state, ground in _paint(ps, limits.get(ps.sensor))
        ]
        for ps, state, ground in painted:
            polygon = _polygonal(ground.intersection(area))
            if polygon is None:
                continue
            # counts() adds up per "sensor", so each state is counted as one and folded below;
            # the pieces of a pass do not overlap, so it puts a cell in one of them
            pieces.append(
                SourceRow(
                    id=str(len(pieces)),
                    source="geoapps",
                    collection=str(len(states)),
                    geometry=polygon,
                    interval=_interval(ps.t, ps.t),
                )
            )
            states.append((k, state))

    table = counts(pieces, res=REGION_RES)
    total: dict[tuple[str, date, str], list] = {}
    for cell, day, piece, n in zip(
        *(table[c].to_pylist() for c in ("cell", "day", "sensor", "scenes")), strict=True
    ):
        k, state = states[int(piece)]
        if owner.get(cell) != k:
            continue
        row = total.setdefault((cell, day, state.sensor), [0, 0, 0, 0, None])
        row[0] += n
        row[1] += n * state.held
        row[2] += n * (state.held and state.clear)
        row[3] += n * (state.clear and not state.held)
        if state.clear and state.limit is not None:
            row[4] = state.limit if row[4] is None else min(row[4], state.limit)
    for key, row in total.items():
        yield (*key, *row)


def _passes(scenes: list[dict[str, Any]], looks: list[dict[str, Any]]) -> list[_Pass]:
    by_sensor: dict[str, list[tuple[datetime, str, dict[str, Any]]]] = {}
    for s in scenes:
        by_sensor.setdefault(s["sensor"], []).append((s["t_start"], "scene", s))
    for lk in looks:
        by_sensor.setdefault(lk["sensor"], []).append((lk["observed_at"], "look", lk))
    return [
        _Pass(
            sensor=sensor,
            t=group[0][0],
            scenes=[item for _, what, item in group if what == "scene"],
            looks=[item for _, what, item in group if what == "look"],
        )
        for sensor, items in by_sensor.items()
        for group in group_passes(items, time=lambda i: i[0])
    ]


def _paint(ps: _Pass, nominal: float | None) -> list[tuple[_State, Any]]:
    """The ground under an overpass, split by what we know of it, with no overlap.

    Painted from the least specific to the most, each coat over the last: the scenes' cloud
    cover, then looks at an area, at a point, and at a source's own cell. Within a coat, clear
    goes on last: one clear tile or look is enough, the one with the best detection limit.
    """
    import shapely
    from shapely.geometry import shape

    under = shapely.union_all([s["ground"] for s in ps.scenes])
    coats: list[tuple[int, _State, Any]] = [
        (
            0,
            _State(
                ps.sensor, False, likely_clear(s["scene_cloud"], ps.sensor, dark=s["dark"]), nominal
            ),
            s["ground"],
        )
        for s in ps.scenes
    ]
    for lk in ps.looks:
        limit = nominal if lk["detection_limit"] is None else lk["detection_limit"]
        state = _State(ps.sensor, True, lk["clear"], limit)
        if lk["at"] is not None and not lk["is_point"]:
            coats.append((3, state, shape(cell_polygon(cell_at(*lk["at"])))))
            continue
        # a look over a basin saw the part under its own scene; when no catalog lists that
        # scene, the part under the overpass; and the whole of it when none lists the overpass
        own = [s["ground"] for s in ps.scenes if s["scene_id"] == lk["scene_id"]]
        seen = lk["ground"].intersection(shapely.union_all(own) if own else under)
        if seen.is_empty:
            seen = lk["ground"]
        coats.append((2 if lk["is_point"] else 1, state, seen))
    painted: list[tuple[_State, Any]] = []
    for _, state, ground in sorted(coats, key=_coat_order):
        painted = [(st, g.difference(ground)) for st, g in painted]
        painted.append((state, ground))
    return [(st, g) for st, g in painted if not g.is_empty]


def _coat_order(coat: tuple[int, _State, Any]) -> tuple[int, bool, float]:
    specificity, state, _ = coat
    return specificity, state.clear, -math.inf if state.limit is None else -state.limit


def _ground_of(area: dict[str, Any]) -> Any:
    """An area's polygon; one within a single cell stands for that cell, whose centre may be outside."""
    from shapely.geometry import shape

    cells = cells_in(area)
    polygon = shape(area)
    return polygon if len(cells) > 1 else polygon.union(shape(cell_polygon(*cells)))


def _polygonal(geometry: Any) -> Any | None:
    """A geometry's polygons as one shape, or None when it has none."""
    import shapely

    polygons = [
        g
        for g in shapely.get_parts(geometry).tolist()
        if g.geom_type == "Polygon" and not g.is_empty
    ]
    if not polygons:
        return None
    return polygons[0] if len(polygons) == 1 else shapely.MultiPolygon(polygons)
