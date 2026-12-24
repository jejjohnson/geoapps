"""Coverage: how often a place gets a clear look, over a time window (the Explorer, #97).

A look is valid when it was clear: known for a scene we hold, likely for one we only know from a
catalog. For a window of T days with N valid looks:

    clear revisit   τ̄ = T / N
    chance of at least one valid look within d days   p(d) = 1 − exp(−d / τ̄)

where looks are a Poisson process, a simplification: overpasses are periodic and clouds
seasonal. The cells are H3's, at resolution 7 in a region and 3 on the globe.
"""

import math
import re
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from itertools import pairwise
from statistics import median
from typing import Any

import h3

# scene cloud cover (%) below which a scene we do not hold counts as likely clear, until pairs of
# an estimate and its fact say what it should be for a sensor and region
CLEAR_BELOW_PCT = 30.0
# the sensors with a limit of their own. EMIT's comes from the MARS plumes to November 2026: under
# 50 % cloud a source reported plumes at half its cloud-free rate or more, so it was seen more often
# than not, and as many passes count as clear as were
CLEAR_BELOW_PCT_BY_SENSOR = {"EMIT": 50.0}
REGION_RES = 7  # about 5 km² a cell
GLOBE_RES = 3  # about 12,400 km², the coarsest at which an EMIT swath still shows as a stripe
# scenes of one sensor this close in time are one overpass (tiles or granules along the track), and
# valid looks of any sensors this close are one look; a geostationary sensor would need another rule
SAME_PASS = timedelta(hours=1)

# the sun's elevation below which a pass counts as in the dark: over the Permian, EMIT's passes
# without a reflectance product had it at 1° or lower, and those with one at 29° or higher
SUNLIT_FROM_DEG = 5.0
_J2000 = datetime(2000, 1, 1, 12, tzinfo=UTC)

# "EMIT (NASA)", or "EMIT - NASA" as MARS has it since December 2026; read by Postgres too, so it
# stays in the syntax both share
AGENCY_SUFFIX = r"(\s*\([^()]*\)|\s+-\s+[^-]+)$"


@dataclass(frozen=True)
class CoverageStats:
    """What a window says about one place, or (``aggregate_stats``) about many.

    ``None`` stands for never: no valid look in the window, so no revisit and no last look.
    """

    window_days: float  # T
    scenes: int
    held: int
    valid: int  # N, the likely clear ones included
    likely: int  # of those, the ones a catalog's scene cloud cover says, not a look we hold
    revisit_days: float | None  # τ̄
    longest_gap_days: float
    days_since: float | None
    detection_limit: float | None
    share_unseen: float  # 0 or 1 for one place


def likely_clear(
    scene_cloud: float | None,
    sensor: str | None = None,
    region: str | None = None,
    *,
    dark: bool = False,
) -> bool:
    """Whether a scene we do not hold probably saw the ground, from its catalog's cloud cover (%).

    The threshold is the ``sensor``'s own where it has one (``CLEAR_BELOW_PCT_BY_SENSOR``), the
    same in every ``region`` until it is fitted from estimate/fact pairs. An unknown cloud cover
    (none given, or a catalog's fill value such as −1) is never likely clear, and neither is a
    scene taken in the ``dark``: a cloud cover read there says nothing (EMIT's catalog gives 0 %
    at night).
    """
    limit = CLEAR_BELOW_PCT_BY_SENSOR.get(sensor or "", CLEAR_BELOW_PCT)
    return not dark and scene_cloud is not None and 0.0 <= scene_cloud < limit


def sun_elevation(t: datetime, lon: float, lat: float) -> float:
    """How high the sun stands over a place, in degrees, negative below the horizon.

    The Astronomical Almanac's low-precision formula, within about 0.01° until 2050 (refraction
    left out):

        λ = q + 1.915° sin g + 0.020° sin 2g      the sun's ecliptic longitude
        sin h = sin φ sin δ + cos φ cos δ cos H    its elevation, H the hour angle
    """
    days = (t - _J2000) / timedelta(days=1)
    g = math.radians(357.529 + 0.98560028 * days)
    longitude = math.radians(
        280.459 + 0.98564736 * days + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g)
    )
    tilt = math.radians(23.439 - 0.00000036 * days)
    right_ascension = math.atan2(math.cos(tilt) * math.sin(longitude), math.cos(longitude))
    declination = math.asin(math.sin(tilt) * math.sin(longitude))
    sidereal = math.radians(280.46061837 + 360.98564736629 * days + lon)
    phi = math.radians(lat)
    sin_h = math.sin(phi) * math.sin(declination) + math.cos(phi) * math.cos(
        declination
    ) * math.cos(sidereal - right_ascension)
    return math.degrees(math.asin(min(1.0, max(-1.0, sin_h))))


def in_the_dark(t: datetime, lon: float, lat: float) -> bool:
    """Whether the sun was too low for a sensor that reads its reflected light."""
    return sun_elevation(t, lon, lat) < SUNLIT_FROM_DEG


def sensor_key(name: str) -> str:
    """The name a location's ``sensors`` uses, from a provider's: "EMIT (NASA)" is EMIT."""
    return re.sub(AGENCY_SUFFIX, "", name).strip()


def chance_of_look(days: float, revisit_days: float | None) -> float:
    """p(d) = 1 − exp(−d / τ̄), the chance of at least one valid look within ``days``."""
    return 0.0 if revisit_days is None else -math.expm1(-days / revisit_days)


def distinct_looks(times: Iterable[datetime]) -> list[datetime]:
    """Looks within the same hour counted once, oldest first: the sensors of a set are pooled."""
    return [group[0] for group in group_passes(times, time=lambda t: t)]


def cloud_percent(value: Any) -> float | None:
    """A catalog's scene cloud cover in %, or None where it gives none that makes sense."""
    try:
        cloud = float(value)
    except (TypeError, ValueError):
        return None
    # a catalog's fill value (Landsat's -1) or a NaN is no cloud cover
    return cloud if 0.0 <= cloud <= 100.0 else None


def group_passes[T](items: Iterable[T], time: Callable[[T], datetime]) -> list[list[T]]:
    """Items within ``SAME_PASS`` of the first of their group, together; oldest first."""
    groups: list[list[T]] = []
    for item in sorted(items, key=time):
        if groups and time(item) - time(groups[-1][0]) < SAME_PASS:
            groups[-1].append(item)
        else:
            groups.append([item])
    return groups


def window_stats(
    valid: Sequence[datetime],
    start: datetime,
    end: datetime,
    *,
    scenes: int,
    held: int,
    likely: int = 0,
    detection_limit: float | None = None,
) -> CoverageStats:
    """One place's statistics over [start, end), from the times of its valid looks.

    The longest gap counts the window's two ends, so a place that went dark a month ago has a
    gap of at least a month.
    """
    if end <= start:
        raise ValueError(f"the window must end after it starts, got {start} to {end}")
    window_days = (end - start) / timedelta(days=1)
    times = sorted(valid)
    if times and not start <= times[0] <= times[-1] < end:
        raise ValueError(f"looks from {times[0]} to {times[-1]} leave the window {start} to {end}")
    edges = [start, *times, end]
    gaps = [(b - a) / timedelta(days=1) for a, b in pairwise(edges)]
    return _one_place(
        window_days,
        gaps,
        len(times),
        scenes=scenes,
        held=held,
        likely=likely,
        limit=detection_limit,
    )


def day_stats(
    seen: str,
    start: datetime,
    end: datetime,
    *,
    valid: int,
    scenes: int,
    held: int,
    likely: int = 0,
    detection_limit: float | None = None,
) -> CoverageStats:
    """``window_stats`` from one character a day, for a map of many thousand cells.

    ``seen`` starts on ``start``'s day and has a "1" on each day with a valid look, which counts
    as at midnight; ``valid`` is the number of looks, more than the "1"s where a day had several.
    """
    if end <= start:
        raise ValueError(f"the window must end after it starts, got {start} to {end}")
    window = end - start
    if (last := seen.rfind("1")) * timedelta(days=1) >= window:
        raise ValueError(f"a look on day {last} leaves the window {start} to {end}")
    if (valid > 0) != (last >= 0):
        raise ValueError(f"{valid} valid looks do not fit the days {seen!r}")
    window_days = window / timedelta(days=1)
    if last < 0:
        gaps = [window_days]
    else:
        before, *between = map(len, seen[: last + 1].split("1")[:-1])
        gaps = [
            float(before),
            1.0 + max(between, default=-1),  # n empty days lie between looks n + 1 days apart
            (window - last * timedelta(days=1)) / timedelta(days=1),
        ]
    return _one_place(
        window_days, gaps, valid, scenes=scenes, held=held, likely=likely, limit=detection_limit
    )


def _one_place(
    window_days: float,
    gaps: Sequence[float],
    valid: int,
    *,
    scenes: int,
    held: int,
    likely: int,
    limit: float | None,
) -> CoverageStats:
    # the last gap runs to the window's end
    return CoverageStats(
        window_days=window_days,
        scenes=scenes,
        held=held,
        valid=valid,
        likely=likely,
        revisit_days=window_days / valid if valid else None,  # τ̄ = T / N
        longest_gap_days=max(gaps),
        days_since=gaps[-1] if valid else None,
        detection_limit=limit,
        share_unseen=0.0 if valid else 1.0,
    )


def aggregate_stats(children: Iterable[CoverageStats]) -> CoverageStats:
    """A coarse cell from its fine ones: median revisit, worst gap, the share nobody sees.

    A cell never seen has an endless revisit, so the median is ``None`` once most are unseen.
    The counts are sums over the cells: one scene over 40 of them adds 40, so only their ratios
    (the share held) mean something.
    """
    cells = list(children)
    if not cells:
        raise ValueError("no cells to aggregate")
    limits = [c.detection_limit for c in cells if c.detection_limit is not None]
    return CoverageStats(
        window_days=max(c.window_days for c in cells),
        scenes=sum(c.scenes for c in cells),
        held=sum(c.held for c in cells),
        valid=sum(c.valid for c in cells),
        likely=sum(c.likely for c in cells),
        revisit_days=_median_or_never([c.revisit_days for c in cells]),
        longest_gap_days=max(c.longest_gap_days for c in cells),
        days_since=_median_or_never([c.days_since for c in cells]),
        detection_limit=median(limits) if limits else None,
        share_unseen=sum(c.share_unseen for c in cells) / len(cells),
    )


def globe_stats(cells: Mapping[str, CoverageStats]) -> dict[str, CoverageStats]:
    """The globe's cells, each from the region cells inside it that were searched."""
    children: dict[str, list[CoverageStats]] = defaultdict(list)
    for cell, stats in cells.items():
        children[cell_parent(cell)].append(stats)
    return {cell: aggregate_stats(inside) for cell, inside in children.items()}


def is_middle(cell: str) -> bool:
    """Whether a region cell is the middle one of the seven in its parent: a regular one in seven."""
    # its last digit is 0; at resolution 7 that is the low three bits of the ninth hex character
    return cell[8] in "08"


def globe_sample(cells: Iterable[str]) -> set[str]:
    """The region cells a globe cell is read from: the middle ones, or all where it has none.

    Middle cells are about 3 km apart, and passes and cloud covers change over a scene's width
    (tens of km), so one cell in seven says what all of them do. An area too small for a middle
    cell, such as a pad, keeps every cell.
    """
    inside: dict[str, list[str]] = defaultdict(list)
    for cell in cells:
        inside[cell_parent(cell)].append(cell)
    return {
        cell
        for children in inside.values()
        for cell in ([c for c in children if is_middle(c)] or children)
    }


def _median_or_never(values: list[float | None]) -> float | None:
    mid = median(math.inf if v is None else v for v in values)
    return mid if math.isfinite(mid) else None


def searched_run(
    searched: Iterable[tuple[date, date]], first: date, last: date
) -> tuple[date, date] | None:
    """The last unbroken run of searched days within ``first`` to ``last``, if there is one.

    ``searched`` holds first and last days, in any order and overlapping or not. Days before a
    hole are left out rather than bridged: nobody looked in the hole, so it is no gap in the looks.
    """
    run: tuple[date, date] | None = None
    for a, b in sorted(searched, key=lambda days: days[1], reverse=True):
        a, b = max(a, first), min(b, last)
        if a > b:
            continue
        if run is None:
            run = a, b
        elif b >= run[0] - timedelta(days=1):
            run = min(a, run[0]), run[1]
    return run


# ── cells ───────────────────────────────────────────────────────────────────
def cells_in(area: dict[str, Any], res: int = REGION_RES) -> set[str]:
    """The H3 cells whose centre is in a GeoJSON (Multi)Polygon; at least the one at its middle."""
    cells = set(h3.geo_to_cells(area, res))
    if not cells:
        ring = area["coordinates"][0] if area["type"] == "Polygon" else area["coordinates"][0][0]
        corners = ring[:-1]  # the last repeats the first
        lon, lat = (sum(p[k] for p in corners) / len(corners) for k in (0, 1))
        cells = {cell_at(lon, lat, res)}
    return cells


def cell_at(lon: float, lat: float, res: int = REGION_RES) -> str:
    """The H3 cell a point is in."""
    return h3.latlng_to_cell(lat, lon, res)


def cell_parent(cell: str, res: int = GLOBE_RES) -> str:
    """The coarser cell of resolution ``res`` a cell belongs to."""
    return h3.cell_to_parent(cell, res)


def cell_polygon(cell: str) -> dict[str, Any]:
    """A cell's outline as a GeoJSON Polygon; one across the antimeridian runs past ±180°."""
    # six decimals are 10 cm
    ring = [[round(lon, 6), round(lat, 6)] for lat, lon in h3.cell_to_boundary(cell)]
    if max(p[0] for p in ring) - min(p[0] for p in ring) > 180.0:
        ring = [[lon + 360.0 if lon < 0 else lon, lat] for lon, lat in ring]
    return {"type": "Polygon", "coordinates": [[*ring, ring[0]]]}
