"""Geometry and serialization helpers shared by the repository modules."""

import json
from datetime import UTC, datetime
from typing import Any

from geoalchemy2 import Geography
from geoalchemy2 import functions as gf
from sqlalchemy import cast, func
from sqlalchemy.dialects.postgresql import JSON

from geoapps_core import get_kind


def geom(geojson: dict[str, Any]):
    """GeoJSON dict (EPSG:4326) → a PostGIS geometry expression."""
    return gf.ST_SetSRID(gf.ST_GeomFromGeoJSON(json.dumps(geojson)), 4326)


def as_geojson(column):
    # ST_AsGeoJSON returns text; cast to json so the driver hands back a dict.
    return func.ST_AsGeoJSON(column, 6).cast(JSON)


def point(lon: float, lat: float) -> dict[str, Any]:
    return {"type": "Point", "coordinates": [float(lon), float(lat)]}


def geography_at(lon: float, lat: float):
    """(lon, lat) as a PostGIS geography, for distances and buffers in metres."""
    return cast(geom(point(lon, lat)), Geography)


def iso(t: datetime | None) -> str | None:
    # always UTC on the wire, whatever the database session's time zone is
    return t.astimezone(UTC).isoformat() if t else None


def collection(features) -> dict[str, Any]:
    return {"type": "FeatureCollection", "features": list(features)}


def sized(kind: str, marks: dict[str, Any] | None) -> dict[str, float | None]:
    """A detection's size and its uncertainty under names every kind shares, for the wire."""
    try:
        found = get_kind(kind)
    except KeyError:  # rows of a kind that is no longer installed are still listed
        return {"size": None, "size_sigma": None}
    return {"size": found.size_of(marks or {}), "size_sigma": found.size_sigma_of(marks or {})}
