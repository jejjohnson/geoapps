"""Explorer: how often a place is seen (#94), and a search of public catalogs (H2).

Every number says whether it is held, from a catalog or an estimate (``schemas.Num``).
"""

from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query

from geoapps_api import schemas as S
from geoapps_api.deps import DB, Cfg, RegionArea, RegionOrWorld, Sensors, Window, parse_bbox
from geoapps_core import CLEAR_BELOW_PCT, CoverageStats, cell_polygon, globe_stats
from geoapps_db import repo
from geoapps_db.repo import SourcePass, SourceState

router = APIRouter(tags=["explore"])


@router.get("/api/explore/search", response_model=S.FeatureCollection)
def explore_search(
    cfg: Cfg,
    source: str,
    bbox: str,
    collection: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
):
    from pystac_client import Client  # imported lazily: only the explorer needs it

    try:
        src = cfg.source(source)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from None
    if src.kind != "stac":
        raise HTTPException(422, f"{source!r} is a {src.kind} catalog; the search reads STAC only")
    collections = [collection] if collection else src.collections or None
    dt = None
    if start or end:
        dt = f"{start.isoformat() if start else '..'}/{end.isoformat() if end else '..'}"
    try:
        search = Client.open(src.url).search(
            bbox=parse_bbox(bbox), collections=collections, datetime=dt, max_items=limit
        )
        items = list(search.items())
    except Exception as exc:  # the remote catalog is outside our control
        raise HTTPException(502, f"catalog {source!r} failed: {exc}") from None
    feats = []
    for it in items:
        cogs = {
            k: a.href
            for k, a in it.assets.items()
            if (a.media_type or "").startswith("image/tiff")
            or a.href.lower().endswith((".tif", ".tiff"))
        }
        feats.append(
            {
                "type": "Feature",
                "id": it.id,
                "geometry": it.geometry,
                "properties": {
                    "collection": it.collection_id,
                    "datetime": it.datetime.isoformat() if it.datetime else None,
                    "cloud_cover": it.properties.get("eo:cloud_cover"),
                    "cog_assets": cogs,
                    "source": src.name,
                    "licence": src.licence,
                },
            }
        )
    return {"type": "FeatureCollection", "features": feats}


# ── the frame: what can be opened, and looks per week ───────────────────────
@router.get("/api/explore/options", response_model=S.ExplorerOptions)
def explore_options(session: DB):
    regions = [
        S.RegionOut(
            area=r.key,
            name=r.name,
            monitored=r.location_id is not None,
            bbox=(bbox[0], bbox[1], bbox[2], bbox[3]),
        )
        for r, bbox in repo.list_regions(session)
    ]
    return S.ExplorerOptions(regions=regions, sensors=repo.coverage_sensors(session))


@router.get("/api/explore/weeks", response_model=list[S.WeekOut])
def explore_weeks(
    session: DB,
    region: RegionOrWorld,
    window: Window,
    sensors: Sensors,
    source: Annotated[int | None, Query(description="Looks at this source instead")] = None,
):
    """Valid looks per week: at one source, or per cell on average over a region or everywhere."""
    if source is None:
        area = None if region is None else region.area
        weeks = repo.weekly_looks(session, *window, area=area, sensors=sensors)
    else:
        weeks = _source_weeks(
            repo.source_passes(session, [source], *window, sensors=sensors)[source]
        )
    return [
        S.WeekOut(
            week=week,
            looks=S.Num(value=valid, kind="estimate", rests_on=LIKELY) if guessed else _held(valid),
        )
        for week, (valid, guessed) in weeks.items()
    ]


def _source_weeks(passes: list[SourcePass]) -> dict[date, tuple[float, bool]]:
    weeks: dict[date, tuple[float, bool]] = {}
    for p in passes:
        monday = p.t.date() - timedelta(days=p.t.weekday())
        valid, guessed = weeks.get(monday, (0, False))
        weeks[monday] = valid + p.valid, guessed or p.clear is None
    return {week: (valid, guessed) for week, (valid, guessed) in weeks.items() if valid}


# ── maps of a statistic ─────────────────────────────────────────────────────
STATS: dict[str, Callable[[CoverageStats], float | None]] = {
    "revisit": lambda s: s.revisit_days,
    "gap": lambda s: s.longest_gap_days,
    "unseen": lambda s: s.share_unseen,
    "limit": lambda s: s.detection_limit,
}


@router.get("/api/explore/coverage", response_model=S.CoverageMap)
def explore_coverage(
    session: DB,
    window: Window,
    sensors: Sensors,
    stat: Literal["revisit", "gap", "unseen", "limit"] = "revisit",
):
    """A statistic over the world, on H3 cells of about 12,400 km², from the finer cells searched."""
    cells = globe_stats(repo.area_coverage(session, window[0].date(), window[1], sensors=sensors))
    return _coverage_map(cells, STATS[stat], stat, repo.regions_over(session, cells))


def _coverage_map(
    cells: dict[str, CoverageStats],
    value: Callable[[CoverageStats], float | None],
    stat: str,
    regions: dict[str, list[str]],
) -> S.CoverageMap:
    return S.CoverageMap(
        cells=[
            S.CoverageCell(
                cell=cell,
                geometry=cell_polygon(cell),
                value=value(stats),
                kind=_cell_kind(stats, stat),
                regions=regions.get(cell, []),
            )
            for cell, stats in cells.items()
        ],
        rests_on=LIKELY,
    )


def _cell_kind(stats: CoverageStats, stat: str) -> S.NumKind:
    if stats.scenes == 0:
        return "catalog"  # we searched, and nothing passed over
    # only a look we hold has a detection limit
    return "held" if stat == "limit" or stats.scenes == stats.held else "estimate"


# ── a region's sources ──────────────────────────────────────────────────────
LIKELY = f"scenes we do not hold count as likely clear under {CLEAR_BELOW_PCT:.0f} % scene cloud"


@router.get("/api/explore/region/sources", response_model=list[S.SourceRow])
def explore_region_sources(session: DB, region: RegionArea, window: Window, sensors: Sensors):
    """The region's sources over the window: without a clear look first, then the most overdue."""
    sources = repo.region_sources(session, region.area)
    states = repo.source_states(session, [s["id"] for s in sources], *window, sensors=sensors)
    rows = [_source_row(s, states[s["id"]]) for s in sources]
    return sorted(rows, key=_by_overdue)


def _by_overdue(row: S.SourceRow) -> tuple[bool, float]:
    # nobody searched for looks of the last ones, so nothing says they went unseen
    not_searched = row.longest_gap_days is None
    if row.last_look is None:
        return not_searched, float("-inf")
    return not_searched, -row.overdue.value if row.overdue else 0.0


def _held(value: float) -> S.Num:
    return S.Num(value=value, kind="held")


def _source_row(source: dict[str, Any], state: SourceState) -> S.SourceRow:
    passes, stats = state.passes, state.stats
    held = [p for p in passes if p.held]
    not_held = [p for p in passes if not p.held]
    likely = sum(p.valid for p in not_held)
    # a scene we do not hold is a guess whether we take it for clear or for cloudy, and so is a
    # held look that never read the source
    guessed = any(p.clear is None for p in passes)

    def rests(value: float) -> S.Num:
        if guessed:
            return S.Num(value=value, kind="estimate", rests_on=LIKELY)
        return _held(value)

    last = max((p for p in passes if p.valid), key=lambda p: p.t, default=None)
    row = S.SourceRow(
        **source,
        scenes_held=_held(len(held)),
        clear=_held(sum(p.clear is True for p in held)),
        plumes=_held(sum(p.plume == "validated" for p in held)),
        not_held=S.Num(value=len(not_held), kind="catalog"),
        likely_clear=S.Num(value=likely, kind="estimate", rests_on=LIKELY),
        valid=rests(stats.valid if stats else sum(p.valid for p in passes)),
        revisit_days=None,
        longest_gap_days=None if stats is None else rests(stats.longest_gap_days),
        last_look=_last_look(last),
        days_since=None,
        cloudy_since=_since(passes, last),
        overdue=None,
        target_days=state.target_days,
        target_broken=state.target_broken,
    )
    if stats is not None and stats.revisit_days is not None and stats.days_since is not None:
        row.revisit_days = rests(stats.revisit_days)
        row.days_since = rests(stats.days_since)
    if state.overdue is not None:
        row.overdue = S.Num(
            value=state.overdue,
            kind="estimate",
            rests_on="days since the last clear look over the clear revisit, as if looks came at "
            f"random; {LIKELY}",
        )
    return row


def _last_look(p: SourcePass | None) -> S.LastLook | None:
    if p is None:
        return None
    return S.LastLook(at=p.t, sensor=p.sensor, kind="held" if p.clear else "estimate")


def _since(passes: list[SourcePass], last: SourcePass | None) -> S.Num | None:
    """The overpasses after the last valid one, so all cloudy: known where we hold the look."""
    if last is None:
        return None
    since = [p for p in passes if p.t > last.t]
    if all(p.clear is False for p in since):
        return _held(len(since))
    return S.Num(value=len(since), kind="estimate", rests_on=LIKELY)
