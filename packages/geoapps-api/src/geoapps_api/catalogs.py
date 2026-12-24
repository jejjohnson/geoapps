"""Reads other people's catalogs for the Satellites app: STAC APIs, NASA GIBS and WMS (#104).

Only metadata is read, never a scene. The source's kind says how to ask; its address and layers
are the instance's config (``[[sources]]``, ``[[satellites]]``).
"""

from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any
from urllib.parse import quote, urlencode
from xml.etree import ElementTree

import httpx

from geoapps_api.schemas import SceneOut
from geoapps_core import FrameSpan, cloud_percent, parse_spans
from geoapps_core.config import SatelliteConfig, SourceConfig

TIMEOUT_S = 30.0


class CatalogError(RuntimeError):
    """A catalog did not answer, or not with what its kind should."""


# ── scenes, from a STAC API ─────────────────────────────────────────────────
@lru_cache(maxsize=32)
def stac_client(url: str) -> Any:
    """An open STAC API, kept open for the next search."""
    from pystac_client import Client  # imported lazily: only the explorer needs it

    return Client.open(url, timeout=TIMEOUT_S)


def search_scenes(
    src: SourceConfig,
    sat: SatelliteConfig,
    bbox: tuple[float, float, float, float],
    start: datetime,
    end: datetime,
    *,
    limit: int,
) -> list[SceneOut]:
    """The satellite's scenes over a box in [start, end): the newest, where the API can sort."""
    try:
        client = stac_client(src.url)
        search = client.search(
            bbox=bbox,
            collections=[sat.layer],
            datetime=[start, end - timedelta(seconds=1)],
            query=sat.query or None,
            sortby="-properties.datetime" if client.conforms_to("SORT") else None,
            max_items=limit,
            limit=min(limit, 100),
        )
        return [_scene(item, sat) for item in search.items_as_dicts()]
    except Exception as exc:  # the remote catalog is outside our control
        raise CatalogError(f"catalog {src.name!r} failed: {exc}") from exc


def _scene(item: dict[str, Any], sat: SatelliteConfig) -> SceneOut:
    properties, assets = item["properties"], item.get("assets", {})
    t = datetime.fromisoformat(properties.get("datetime") or properties["start_datetime"])
    tilejson = assets.get("tilejson", {}).get("href")
    if sat.tilejson:
        tilejson = sat.tilejson.replace("{item}", quote(item["id"], safe=""))
    return SceneOut(
        id=item["id"],
        t=t if t.tzinfo else t.replace(tzinfo=UTC),
        cloud=cloud_percent(properties.get("eo:cloud_cover")),
        footprint=item.get("geometry"),
        tilejson=tilejson,
        preview=_preview(assets),
    )


def _preview(assets: dict[str, Any]) -> str | None:
    """The address of a picture a browser can show: by its role, the smallest first."""
    for role in ("thumbnail", "overview", "browse"):
        for key, asset in assets.items():
            named = key == role or role in (asset.get("roles") or [])
            picture = (asset.get("type") or "").split(";")[0] in ("image/png", "image/jpeg")
            if named and picture and asset["href"].startswith("https://"):
                return asset["href"]
    return None


# ── frames, from a tile service ─────────────────────────────────────────────
def frame_tiles(src: SourceConfig, sat: SatelliteConfig) -> str:
    """The XYZ template of a layer's frames, with ``{time}`` where the frame's time goes."""
    if src.kind == "gibs":
        grid = f"GoogleMapsCompatible_Level{sat.max_zoom}"
        layer = f"{src.url}/wmts/epsg3857/best/{sat.layer}/default"
        return f"{layer}/{{time}}/{grid}/{{z}}/{{y}}/{{x}}.{sat.format}"
    fixed = urlencode(
        {
            "service": "WMS",
            "version": "1.3.0",
            "request": "GetMap",
            "layers": sat.layer,
            "styles": "",
            "format": "image/png",
            "transparent": "true",
            "crs": "EPSG:3857",
            "width": 256,
            "height": 256,
        }
    )
    return f"{src.url}?{fixed}&time={{time}}&bbox={{bbox-epsg-3857}}"


def frame_spans(
    src: SourceConfig, sat: SatelliteConfig, start: datetime, end: datetime
) -> list[FrameSpan]:
    """The times a layer has frames for, at least those in [start, end)."""
    try:
        if src.kind == "gibs":
            return parse_spans(_gibs_domain(src, sat, start, end))
        return parse_spans(_wms_domain(src, sat))
    except (httpx.HTTPError, ElementTree.ParseError, ValueError) as exc:
        raise CatalogError(f"{src.name!r} failed for {sat.layer}: {exc}") from exc


def _gibs_domain(src: SourceConfig, sat: SatelliteConfig, start: datetime, end: datetime) -> str:
    grid = f"GoogleMapsCompatible_Level{sat.max_zoom}"
    times = "--".join(t.strftime("%Y-%m-%dT%H:%M:%SZ") for t in (start, end))
    xml = _get(f"{src.url}/wmts/epsg3857/best/1.0.0/{sat.layer}/default/{grid}/all/{times}.xml")
    for domain in xml.iter():
        if domain.tag.endswith("DimensionDomain"):
            return next(
                (e.text or "" for e in domain if e.tag == "Domain" or e.tag.endswith("}Domain")), ""
            )
    raise ValueError("its answer names no times")


def _wms_domain(src: SourceConfig, sat: SatelliteConfig) -> str:
    # a GeoServer answers for one layer at its own address, instead of for its thousands
    base = src.url.removesuffix("/ows").removesuffix("/wms")
    layer = quote(sat.layer.replace(":", "/"))
    xml = _get(f"{base}/{layer}/ows?service=WMS&version=1.3.0&request=GetCapabilities")
    for dimension in xml.iter():
        if dimension.tag.endswith("Dimension") and dimension.get("name") == "time":
            return dimension.text or ""
    raise ValueError("its capabilities name no times")


def _get(url: str) -> ElementTree.Element:
    answer = httpx.get(url, timeout=TIMEOUT_S, follow_redirects=True)
    answer.raise_for_status()
    return ElementTree.fromstring(answer.content)
