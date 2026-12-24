"""Frames: the times a daily or geostationary product has an image for (the Satellites app, #104).

A polar orbiter's scenes are listed one by one in a catalog. A daily mosaic or a full disk is a
regular series instead, and tile services say which times they hold as ISO 8601 intervals,
``start/end/period``, separated by commas. Here those become spans, cut to a time window.
"""

import math
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

# how far from the point under it a geostationary satellite still sees usefully: its limb is at 81°
DISK_DEG = 75.0

Box = tuple[float, float, float, float]  # west, south, east, north, in degrees

_PERIOD = re.compile(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)(?:\.0+)?S)?)?")


@dataclass(frozen=True)
class FrameSpan:
    """Frames at ``start``, ``start + every``, … up to ``end``, with none missing between them."""

    start: datetime
    end: datetime
    every: timedelta


def parse_spans(domain: str) -> list[FrameSpan]:
    """The spans of a WMTS or WMS time domain, oldest first; a lone time is a span of one frame.

    Raises ``ValueError`` for a time or a period that cannot be read, such as a period in months.
    """
    spans = []
    for part in filter(None, (p.strip() for p in domain.split(","))):
        fields = part.split("/")
        if len(fields) == 1:
            spans.append(FrameSpan(_time(part), _time(part), timedelta(days=1)))
        elif len(fields) == 3:
            spans.append(FrameSpan(_time(fields[0]), _time(fields[1]), _period(fields[2])))
        else:
            raise ValueError(f"not a time or start/end/period: {part!r}")
    return sorted(spans, key=lambda s: s.start)


def clip_spans(spans: Iterable[FrameSpan], start: datetime, end: datetime) -> list[FrameSpan]:
    """The frames of ``spans`` in [start, end), each span still starting and ending on a frame."""
    clipped = []
    for s in spans:
        first = max(0, math.ceil((start - s.start) / s.every))
        last = math.floor((min(s.end, end) - s.start) / s.every)
        if s.start + last * s.every >= end:
            last -= 1
        if first <= last:
            clipped.append(FrameSpan(s.start + first * s.every, s.start + last * s.every, s.every))
    return clipped


def split_view(box: Box) -> list[Box]:
    """A map view as boxes with longitudes in [-180, 180]: two where it crosses the date line.

    A map shows the world more than once, so a view's longitudes can run past ±180.
    """
    west, south, east, north = box
    south, north = max(south, -90.0), min(north, 90.0)
    if east - west >= 360:
        return [(-180.0, south, 180.0, north)]
    turns = 360 * math.floor((west + 180) / 360)
    west, east = west - turns, east - turns
    if east <= 180:
        return [(west, south, east, north)]
    return [(west, south, 180.0, north), (-180.0, south, east - 360, north)]


def disk_sees(satellite_lon: float, box: Box) -> bool:
    """Whether a geostationary satellite over ``satellite_lon`` sees any of a box.

    The box is one of ``split_view``'s, so the nearest of it to the point under the satellite is at
    its latitude nearest the equator, and at the satellite's longitude or at an edge.
    """
    west, south, east, north = box
    lat = min(max(0.0, south), north)
    lons = [satellite_lon] if west <= satellite_lon <= east else [west, east]
    return any(_reaches(satellite_lon, lon, lat) for lon in lons)


def _reaches(satellite_lon: float, lon: float, lat: float) -> bool:
    cos_angle = math.cos(math.radians(lat)) * math.cos(math.radians(lon - satellite_lon))
    return cos_angle >= math.cos(math.radians(DISK_DEG))


def _time(text: str) -> datetime:
    t = datetime.fromisoformat(text)
    return t.replace(tzinfo=UTC) if t.tzinfo is None else t.astimezone(UTC)


def _period(text: str) -> timedelta:
    match = _PERIOD.fullmatch(text)
    days, hours, minutes, seconds = (int(g or 0) for g in match.groups()) if match else (0,) * 4
    period = timedelta(days=days, hours=hours, minutes=minutes, seconds=seconds)
    if not period:
        raise ValueError(f"not a period of days, hours, minutes or seconds: {text!r}")
    return period
