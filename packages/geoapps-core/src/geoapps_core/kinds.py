"""Event kinds (workstream L).

The core stores detections, events and labels without knowing what they
measure. Each phenomenon plugs in as an ``EventKind``: its marks schema, how
detections join into events, which entities it may be attributed to, and its
publication policy. Core tables and apps never branch on a kind's name.

Each kind is a package of its own under ``kinds/`` that registers itself
through the ``geoapps.kinds`` entry point; the registry loads every installed
kind the first time it is asked (docs/design/05-repository-layout.md). Science
(retrieval, detection, quantification) lives in the kind's steps, not here.
"""

from dataclasses import dataclass, field
from importlib.metadata import entry_points
from typing import Literal

from pydantic import BaseModel

Geometry = Literal["Point", "Polygon"]
Linker = Literal["same_source", "overlap", "overlap_drift", "contiguous", "tracker"]
Validation = Literal["per_snapshot", "per_event", "trusted_source"]


@dataclass(frozen=True)
class PublishPolicy:
    allowed: bool = False  # exports are off unless the instance enables them
    delay_hours: float = 0.0  # embargo before a validated event may be exported
    grid_deg: float | None = None  # coarsen exported coordinates to this grid, if set


@dataclass(frozen=True)
class EventKind:
    name: str  # "ch4_plume", "oil_spill", ...
    title: str
    geometry: Geometry  # one snapshot's geometry
    marks: type[BaseModel]  # validated before a detection is stored (gate L2)
    link: Linker  # detections → events
    entities: tuple[str, ...]  # node types it may be attributed to
    validation: Validation = "per_snapshot"
    publish: PublishPolicy = field(default_factory=PublishPolicy)
    # the mark a look's detection limit is expressed in (e.g. q_kg_h): a look with limit L
    # could have seen any snapshot whose limit_mark ≥ L, which is what persistence counts
    limit_mark: str | None = None

    def validate_marks(self, marks: dict) -> dict:
        """Raise pydantic.ValidationError if the marks do not fit this kind; drop unset fields."""
        return self.marks.model_validate(marks).model_dump(exclude_none=True)

    def accepts_geometry(self, geometry_type: str) -> bool:
        """A snapshot is stored as the kind's outline, or as a point when only its location is known."""
        allowed = (
            {"Point", "MultiPoint"} if self.geometry == "Point" else {"Polygon", "MultiPolygon"}
        )
        return geometry_type in allowed | {"Point"}


_REGISTRY: dict[str, EventKind] = {}
_DISCOVERED = False
ENTRY_POINT_GROUP = "geoapps.kinds"


def _discover() -> None:
    """Import every installed kind's module once; importing it calls ``register_kind``."""
    global _DISCOVERED
    if _DISCOVERED:
        return
    # set first: a kind module that asks the registry while it loads must not recurse
    _DISCOVERED = True
    for ep in entry_points(group=ENTRY_POINT_GROUP):
        ep.load()


def register_kind(kind: EventKind) -> EventKind:
    if kind.name in _REGISTRY and _REGISTRY[kind.name] is not kind:
        raise ValueError(f"event kind {kind.name!r} is already registered")
    _REGISTRY[kind.name] = kind
    return kind


def get_kind(name: str) -> EventKind:
    _discover()
    try:
        return _REGISTRY[name]
    except KeyError:
        raise KeyError(f"unknown event kind {name!r}; known: {sorted(_REGISTRY)}") from None


def kinds() -> list[EventKind]:
    _discover()
    return list(_REGISTRY.values())
