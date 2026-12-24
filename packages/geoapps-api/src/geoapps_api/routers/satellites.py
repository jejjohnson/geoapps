"""Satellites: what each one has over the map's view, from its catalog's metadata (#104).

Nothing is downloaded or stored: the browser draws the tiles a catalog serves in place.
"""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from geoapps_api import catalogs
from geoapps_api import schemas as S
from geoapps_api.deps import Cfg, Window, parse_bbox
from geoapps_core import clip_spans, disk_sees, group_passes, split_view
from geoapps_core.config import SatelliteConfig, SourceConfig

router = APIRouter(tags=["satellites"])


@router.get("/api/satellites", response_model=list[S.SatelliteOut])
def list_satellites(cfg: Cfg):
    """The satellites ``geoapps.toml`` names, in its order."""
    return [_satellite(sat, cfg.source(sat.source)) for sat in cfg.satellites]


def _satellite(sat: SatelliteConfig, src: SourceConfig) -> S.SatelliteOut:
    return S.SatelliteOut(
        name=sat.name,
        group=sat.group,
        about=sat.about,
        kind="scenes" if src.kind == "stac" else "frames",
        tiles=None if src.kind == "stac" else catalogs.frame_tiles(src, sat),
        whole_days=sat.longitude is None,
        max_zoom=sat.max_zoom,
        sensor=sat.sensor or sat.name,
        on_map=src.kind != "stac" or sat.tilejson is not None,
        credit=f"{src.description or src.name} · {src.licence}",
    )


@router.get("/api/satellites/{name}/available", response_model=S.AvailableOut)
def available(
    cfg: Cfg,
    name: str,
    bbox: Annotated[str, Query(description="west,south,east,north")],
    window: Window,
    limit: Annotated[int, Query(ge=1, le=500, description="Of scenes, the newest")] = 200,
):
    """The overpasses of a satellite over a view, or the times it has a frame for."""
    try:
        sat = cfg.satellite(name)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from None
    box = parse_bbox(bbox)
    if box is None or not (box[0] < box[2] and -90 <= box[1] < box[3] <= 90):
        raise HTTPException(
            422, "bbox must be west,south,east,north, the latitudes within 90 degrees"
        )
    boxes = split_view(box)
    if sat.longitude is not None and not any(disk_sees(sat.longitude, b) for b in boxes):
        return S.AvailableOut(in_view=False, passes=[], more=False, spans=[])

    src = cfg.source(sat.source)
    try:
        if src.kind == "stac":
            return _scenes(src, sat, boxes, window, limit)
        spans = catalogs.frame_spans(src, sat, *window)
    except catalogs.CatalogError as exc:
        raise HTTPException(502, str(exc)) from None
    return S.AvailableOut(
        in_view=True,
        passes=[],
        more=False,
        spans=[
            S.FrameSpanOut(start=s.start, end=s.end, every_s=int(s.every.total_seconds()))
            for s in clip_spans(spans, *window)
        ],
    )


def _scenes(
    src: SourceConfig,
    sat: SatelliteConfig,
    boxes: list[tuple[float, float, float, float]],
    window: tuple[datetime, datetime],
    limit: int,
) -> S.AvailableOut:
    # a scene on the date line answers for both sides of it
    found = {
        scene.id: scene
        for box in boxes
        for scene in catalogs.search_scenes(src, sat, box, *window, limit=limit + 1)
    }
    scenes = sorted(found.values(), key=lambda s: s.t, reverse=True)[:limit]
    passes = []
    for group in reversed(group_passes(scenes, lambda s: s.t)):
        clouds = [s.cloud for s in group if s.cloud is not None]
        cloud = sum(clouds) / len(clouds) if clouds else None
        passes.append(S.SatellitePassOut(t=group[0].t, cloud=cloud, scenes=group))
    return S.AvailableOut(in_view=True, passes=passes, more=len(found) > limit, spans=[])
