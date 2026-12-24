"""What every router depends on: a session per request, the instance config, the user."""

import math
from collections.abc import Iterator
from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session

from geoapps_core.config import InstanceConfig, load_config
from geoapps_db import repo, session_scope


def get_session() -> Iterator[Session]:
    with session_scope() as session:
        yield session


def get_config() -> InstanceConfig:
    return load_config()


def current_user(x_geoapps_user: Annotated[str | None, Header()] = None) -> str:
    return (x_geoapps_user or "local").strip()[:128] or "local"


DB = Annotated[Session, Depends(get_session)]
Cfg = Annotated[InstanceConfig, Depends(get_config)]
User = Annotated[str, Depends(current_user)]


def parse_bbox(bbox: str | None) -> tuple[float, float, float, float] | None:
    if not bbox:
        return None
    try:
        west, south, east, north = (float(v) for v in bbox.split(","))
    except ValueError:
        raise HTTPException(422, "bbox must be west,south,east,north") from None
    return west, south, east, north


def on_the_globe(bbox: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    """A map view as longitudes in [-180, 180]: a map shows the world more than once."""
    west, south, east, north = bbox
    turns = 360 * math.floor(((west + east) / 2 + 180) / 360)
    return max(west - turns, -180), max(south, -90), min(east - turns, 180), min(north, 90)


# ── the Explorer's window, sensors and region ───────────────────────────────
def explorer_window(
    t0: Annotated[date, Query(description="First day of the window, UTC")],
    t1: Annotated[date, Query(description="The day it ends, not counted, UTC")],
) -> tuple[datetime, datetime]:
    """The window [t0, t1), cut at the present: a day still to come has no look."""
    start, end = repo.midnight(t0), min(repo.midnight(t1), datetime.now(UTC))
    if start >= end:
        raise HTTPException(422, "the window must start before it ends, and before now")
    return start, end


def explorer_sensors(
    sensors: Annotated[
        str | None,
        Query(
            description="Comma-separated. Left out: every sensor, or at a monitored source the "
            "ones monitoring it"
        ),
    ] = None,
) -> list[str]:
    return [s.strip() for s in (sensors or "").split(",") if s.strip()]


_AREA = Query(description="location:<id>, ref:<id>, or west,south,east,north")


def explorer_region(session: DB, area: Annotated[str, _AREA]) -> repo.CoverageArea:
    what, _, number = area.partition(":")
    if what in ("location", "ref") and number.isdigit():
        key = "location_id" if what == "location" else "ref_area_id"
        try:
            return repo.find_region(session, **{key: int(number)})
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from None
    bbox = parse_bbox(area)
    if bbox is None or not (bbox[0] < bbox[2] and bbox[1] < bbox[3]):
        raise HTTPException(422, "area must be location:<id>, ref:<id> or west,south,east,north")
    west, south, east, north = on_the_globe(bbox)
    ring = [[west, south], [east, south], [east, north], [west, north], [west, south]]
    return repo.CoverageArea(name="Drawn box", area={"type": "Polygon", "coordinates": [ring]})


def explorer_region_or_world(
    session: DB, area: Annotated[str | None, _AREA] = None
) -> repo.CoverageArea | None:
    return None if area is None else explorer_region(session, area)


Window = Annotated[tuple[datetime, datetime], Depends(explorer_window)]
Sensors = Annotated[list[str], Depends(explorer_sensors)]
RegionArea = Annotated[repo.CoverageArea, Depends(explorer_region)]
RegionOrWorld = Annotated[repo.CoverageArea | None, Depends(explorer_region_or_world)]
