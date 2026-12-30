"""Explorer: how often a place is seen (#94), and a search of public catalogs (H2).

Every number says whether it is held, from a catalog or an estimate (``schemas.Num``).
"""

from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy.orm import Session

from geoapps_api import schemas as S
from geoapps_api.catalogs import stac_client
from geoapps_api.deps import (
    DB,
    Cfg,
    RegionArea,
    RegionOrWorld,
    Sensors,
    User,
    Window,
    explorer_region,
    parse_bbox,
)
from geoapps_core import (
    CLEAR_BELOW_PCT,
    CLEAR_BELOW_PCT_BY_SENSOR,
    NEXT_DAYS,
    OVERDUE_FROM,
    CoverageStats,
    aggregate_stats,
    cell_polygon,
    get_kind,
    globe_stats,
    no_free_look,
    tasking_priority,
)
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
        search = stac_client(src.url).search(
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
    return S.ExplorerOptions(
        regions=regions,
        sensors=repo.coverage_sensors(session),
        searched_from=repo.searched_from(session),
    )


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
    "staleness": lambda s: s.days_since,
}


@router.get("/api/explore/coverage", response_model=S.CoverageMap)
def explore_coverage(
    session: DB,
    window: Window,
    sensors: Sensors,
    stat: Literal["revisit", "gap", "unseen", "limit"] = "revisit",
):
    """A statistic over the world, on H3 cells of about 12,400 km², from one in seven of the finer
    cells searched."""
    cells = globe_stats(
        repo.area_coverage(session, window[0].date(), window[1], sensors=sensors, sampled=True)
    )
    return _coverage_map(cells, STATS[stat], stat, repo.regions_over(session, cells))


@router.get("/api/explore/region", response_model=S.RegionCoverage)
def explore_region(
    session: DB,
    region: RegionArea,
    window: Window,
    sensors: Sensors,
    stat: Literal["staleness", "revisit", "gap", "limit"] = "staleness",
):
    """A region on H3 cells of about 5 km², what they add up to, and what monitors it."""
    start, end = window
    cells = repo.area_coverage(session, start.date(), end, area=region.area, sensors=sensors)
    whole = aggregate_stats(cells.values()) if cells else None
    ours = None if region.location_id is None else repo.find_location(session, region.location_id)

    return S.RegionCoverage(
        name=region.name,
        location_id=region.location_id,
        status=ours.status if ours else None,
        sensors=ours.sensors if ours else [],
        revisit_days=_summary(whole, "revisit"),
        share_unseen=_summary(whole, "unseen"),
        map=_coverage_map(cells, STATS[stat], stat, {}),
    )


def _summary(stats: CoverageStats | None, stat: str) -> S.Num | None:
    if stats is None or (value := STATS[stat](stats)) is None:
        return None
    kind = _cell_kind(stats)
    return S.Num(value=value, kind=kind, rests_on=LIKELY if kind == "estimate" else None)


def _coverage_map(
    cells: dict[str, CoverageStats],
    value: Callable[[CoverageStats], float | None],
    stat: str,
    regions: dict[str, list[str]],
) -> S.CoverageMap:
    return S.CoverageMap(
        stat=stat,
        cells=[
            S.CoverageCell(
                cell=cell,
                geometry=cell_polygon(cell),
                value=value(stats),
                kind=_cell_kind(stats),
                regions=regions.get(cell, []),
            )
            for cell, stats in cells.items()
        ],
        rests_on=f"{LIKELY}, at their sensor's nominal limit" if stat == "limit" else LIKELY,
    )


def _cell_kind(stats: CoverageStats) -> S.NumKind:
    if stats.scenes == 0:
        return "catalog"  # we searched, and nothing passed over
    return "held" if stats.scenes == stats.held else "estimate"


# ── a region's sources ──────────────────────────────────────────────────────
_LIMITS = ", ".join(f"{pct:.0f} % for {name}" for name, pct in CLEAR_BELOW_PCT_BY_SENSOR.items())
LIKELY = (
    f"scenes we do not hold count as likely clear under {CLEAR_BELOW_PCT:.0f} % scene cloud"
    f" ({_LIMITS})"
)


@router.get("/api/explore/region/sources", response_model=list[S.SourceRow])
def explore_region_sources(session: DB, region: RegionArea, window: Window, sensors: Sensors):
    """The region's sources over the window: without a clear look first, then the most overdue."""
    sources = repo.region_sources(session, region.area)
    states = repo.source_states(session, [s["id"] for s in sources], *window, sensors=sensors)
    return sorted(_source_rows(session, sources, states, window[0]), key=_by_overdue)


def _source_rows(
    session: Session,
    sources: list[dict[str, Any]],
    states: dict[int, SourceState],
    start: datetime,
) -> list[S.SourceRow]:
    last = {sid: state.last_look for sid, state in states.items()}
    # the others may have had one before the window, by the same sensors
    unseen: dict[tuple[str, ...], list[int]] = defaultdict(list)
    for sid, state in states.items():
        if last[sid] is None:
            unseen[state.sensors].append(sid)
    for chosen, ids in unseen.items():
        last |= repo.last_valid_before(session, ids, start, sensors=chosen)
    newest = repo.newest_plume(session)
    return [_source_row(s, states[s["id"]], last.get(s["id"]), newest) for s in sources]


def _seen(state: SourceState) -> S.Seen:
    if state.has_plume:
        return "plume"
    if any(p.valid for p in state.passes):
        return "clear"
    return "not_searched" if state.stats is None else "unseen"


def _unseen_because(state: SourceState) -> S.UnseenBecause | None:
    if _seen(state) != "unseen":
        return None
    looks = {_look_name(p) for p in state.passes}
    if not looks:
        return "no_pass"
    if looks & {"cloudy", "likely_cloudy"}:
        return "cloudy"
    return "unknown" if "unknown" in looks else "dark"


def _by_overdue(row: S.SourceRow) -> tuple[bool, float]:
    # nobody searched for looks of the last ones, so nothing says they went unseen
    not_searched = row.longest_gap_days is None
    if row.last_look is None:
        return not_searched, float("-inf")
    return not_searched, -row.overdue.value if row.overdue else 0.0


def _held(value: float) -> S.Num:
    return S.Num(value=value, kind="held")


def _source_row(
    source: dict[str, Any],
    state: SourceState,
    last_clear: SourcePass | None,
    newest_plume: datetime | None,
) -> S.SourceRow:
    passes, stats = state.passes, state.stats
    held = [p for p in passes if p.held]
    not_held = [p for p in passes if not p.held]
    likely = sum(p.valid for p in not_held if p.clear is None)
    # a scene we do not hold is a guess whether we take it for clear or for cloudy, and so is a
    # held look that never read the source
    guessed = any(p.clear is None for p in passes)

    def rests(value: float) -> S.Num:
        if guessed:
            return S.Num(value=value, kind="estimate", rests_on=LIKELY)
        return _held(value)

    last = state.last_look
    row = S.SourceRow(
        **source,
        scenes_held=_held(len(held)),
        clear=_held(sum(p.clear is True for p in passes)),
        plumes=_held(sum(p.plume == "validated" for p in passes)),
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
        monitored_by=[
            S.MonitoredBy(
                location_id=loc.id,
                name=loc.name,
                point=loc.source_id is not None,
                sensors=loc.sensors,
            )
            for loc in state.monitored_by
        ],
        is_overdue=state.overdue is not None and state.overdue >= OVERDUE_FROM,
        no_free_look=None,
        priority=None,
        seen=_seen(state),
        unseen_because=_unseen_because(state),
        last_clear=_last_look(last_clear),
        since_clear=None,
        searched_to=state.searched_to,
        too_recent=newest_plume is not None
        and last is not None
        and all(p.t > newest_plume for p in passes if p.valid),
    )
    if last_clear is not None:
        days = max(0.0, (state.searched_to - last_clear.t) / timedelta(days=1))
        row.since_clear = (
            _held(days) if last_clear.clear else S.Num(value=days, kind="estimate", rests_on=LIKELY)
        )
    if stats is not None:
        row.no_free_look = S.Num(
            value=no_free_look(state.free_revisit_days),
            kind="estimate",
            rests_on="the clear revisit of the sensors monitoring it now, as if looks came at "
            f"random; {LIKELY}",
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
        row.priority = S.Num(
            value=tasking_priority(state.overdue, state.free_revisit_days),
            kind="estimate",
            rests_on=f"how overdue it is, times the chance of no free look in {NEXT_DAYS:.0f} days",
        )
    return row


@router.get("/api/explore/reach", response_model=S.Reach)
def explore_reach(session: DB, region: RegionArea):
    """How weak a plume each sensor reports in a region, of the kind most of its sources emit.

    Which sensors see small plumes is the same everywhere, so regions compare. A region without
    sources has no kind, so it lists no sensor.
    """
    kinds = Counter(s["event_kind"] for s in repo.region_sources(session, region.area))
    kind, sensors = None, []
    if kinds:
        kind = get_kind(kinds.most_common(1)[0][0])
        sensors = [
            S.SensorReachOut(
                sensor=r.sensor,
                strength=r.strength,
                plumes=r.plumes,
                fine=kind.fine_below is not None and r.anywhere < kind.fine_below,
            )
            for r in repo.sensor_reach(session, kind.name, area=region.area)
        ]
    return S.Reach(
        event_kind=None if kind is None else kind.name,
        sensors=sensors,
        newest_plume=repo.newest_plume(session),
    )


@router.get("/api/explore/source/{source_id}", response_model=S.SourceLooks)
def explore_source(
    session: DB, source_id: int, region: RegionOrWorld, window: Window, sensors: Sensors
):
    """One source: when it was last seen clearly, every overpass, and the looks since its plume.

    ``area`` is where to learn from how weak a plume each sensor reports; everywhere if left out.
    """
    source = repo.source_place(session, source_id)
    if source is None:
        raise HTTPException(404, f"no source {source_id}")
    start, end = window
    states = repo.source_states(session, [source_id], start, end, sensors=sensors)
    (row,) = _source_rows(session, [source], states, start)
    since = []
    if row.last_clear is not None:
        found = repo.source_passes(
            session, [source_id], row.last_clear.at, end, sensors=states[source_id].sensors
        )
        since = [_look_name(p) for p in found[source_id] if p.t > row.last_clear.at]
    after = repo.looks_after_plume(
        session,
        source_id,
        source["event_kind"],
        end,
        area=None if region is None else region.area,
    )
    return S.SourceLooks(
        row=row,
        event_kind=source["event_kind"],
        passes=[
            S.SourcePassOut(
                t=p.t,
                sensor=p.sensor,
                look=_look_name(p),
                kind="estimate" if p.clear is None else "held",
                scene_cloud=p.scene_cloud,
                strength=p.strength if p.plume == "validated" else None,
            )
            for p in repo.source_passes(session, [source_id], start, end)[source_id]
        ],
        since=S.PassesSince(
            cloudy=since.count("cloudy") + since.count("likely_cloudy"),
            dark=since.count("dark"),
            unknown=since.count("unknown"),
        ),
        last_plume=_last_plume(after),
    )


def _last_plume(after: repo.LooksAfterPlume | None) -> S.LastPlume | None:
    if after is None:
        return None

    def count(passes: list[SourcePass]) -> S.Num:
        if any(p.clear is None for p in passes):
            return S.Num(value=len(passes), kind="estimate", rests_on=LIKELY)
        return _held(len(passes))

    return S.LastPlume(
        t=after.plume.t,
        sensor=after.plume.sensor,
        strength=after.plume.strength,
        able=list(after.able),
        looks_after=count(after.reported),
        looks_too_recent=count(after.too_recent),
    )


@router.get("/api/explore/region/passes", response_model=list[S.PassOut])
def explore_region_passes(session: DB, region: RegionArea, window: Window, sensors: Sensors):
    """Each overpass of the window over the region, newest first, and what it showed where."""
    names = {s["id"]: s["name"] for s in repo.region_sources(session, region.area)}
    return [
        S.PassOut(
            t=p.t,
            sensor=p.sensor,
            footprint=p.footprint,
            scene_cloud=p.scene_cloud,
            held=p.held,
            looks=[
                S.PassLook(
                    source_id=sid,
                    source=names[sid],
                    look=_look_name(look),
                    kind="estimate" if look.clear is None else "held",
                )
                for sid, look in sorted(p.looks.items())
            ],
        )
        for p in repo.region_passes(session, region.area, *window, sensors=sensors)
    ]


def _look_name(p: SourcePass) -> S.LookName:
    if p.clear is None:
        if p.dark:
            return "dark"
        if p.scene_cloud is None:
            return "unknown"
        return "likely_clear" if p.likely else "likely_cloudy"
    if p.plume == "validated":
        return "plume"
    if p.plume == "predicted":
        return "undecided"
    return "clear" if p.clear else "cloudy"


# ── monitoring a region ─────────────────────────────────────────────────────
@router.post("/api/locations", response_model=S.LocationOut, status_code=201)
def monitor_region(body: S.RegionIn, session: DB, user: User, response: Response):
    """Make a reference area or a drawn box an area we monitor, with no sensor on yet.

    Asked again for the same outline, it answers with the area made the first time (200).
    """
    region = explorer_region(session, body.area)
    if region.location_id is not None:
        raise HTTPException(409, f"{region.name} is an area of ours already")
    area = region.area
    if area["type"] == "MultiPolygon":
        if len(area["coordinates"]) > 1:
            n = len(area["coordinates"])
            raise HTTPException(422, f"{region.name} is in {n} pieces; draw a box around one")
        area = {"type": "Polygon", "coordinates": area["coordinates"][0]}
    loc = repo.find_area(session, area)
    if loc is not None:
        response.status_code = 200
    else:
        loc = repo.add_location(session, name=body.name, area=area, by=user, status="monitored")
    return S.LocationOut(id=loc.id, status=loc.status, sensors=loc.sensors)


@router.post("/api/locations/{location_id}/sensors", response_model=S.LocationOut)
def switch_location_sensor(location_id: int, body: S.SensorSwitch, session: DB, user: User):
    """Switch monitoring by one sensor on or off; what it saw until now stays."""
    try:
        loc = repo.switch_sensor(session, location_id, body.sensor, on=body.on, by=user)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from None
    return S.LocationOut(id=loc.id, status=loc.status, sensors=loc.sensors)


def _last_look(p: SourcePass | None) -> S.LastLook | None:
    if p is None:
        return None
    return S.LastLook(at=p.t, sensor=p.sensor, kind="held" if p.clear else "estimate")


def _since(passes: list[SourcePass], last: SourcePass | None) -> S.Num | None:
    """The overpasses after the last valid one, none of them clear: known where we hold the look."""
    if last is None:
        return None
    since = [p for p in passes if p.t > last.t]
    if all(p.clear is False for p in since):
        return _held(len(since))
    return S.Num(value=len(since), kind="estimate", rests_on=LIKELY)
