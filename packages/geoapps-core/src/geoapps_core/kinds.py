"""Event kinds (workstream L).

The core stores detections, events and labels without knowing what they
measure. Each phenomenon plugs in as an ``EventKind``: its marks schema, how
detections join into events, which entities it may be attributed to, and its
publication policy. Core tables and apps never branch on a kind's name.

Each kind is a package of its own under ``kinds/`` that registers itself
through the ``geoapps.kinds`` entry point; the registry loads every installed
kind the first time it is asked (docs/design/05-repository-layout.md). Science
(retrieval, detection, quantification) lives in the kind's steps, not here.

A plug-in may change the policies of a kind it does not own through the
``geoapps.kind_extensions`` entry point, loaded after every kind
(``extend_kind``; docs/design/06-plug-ins.md). Code that reads a kind's policies
asks ``get_kind`` rather than holding the module's constant.
"""

from dataclasses import dataclass, field, replace
from importlib.metadata import entry_points
from threading import RLock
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
    # a sensor whose events, taken over the world, reach below this, in limit_mark, is one that sees
    # small events;
    # None where the kind draws no such line
    fine_below: float | None = None
    # two analysts' outlines agree, so a second verdict confirms the first, when
    # IoU(a, b) ≥ agreement_iou (#129); 0.5 is the label carry-over threshold (E1)
    agreement_iou: float = 0.5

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
_DISCOVERING = RLock()
ENTRY_POINT_GROUP = "geoapps.kinds"
EXTENSION_ENTRY_POINT_GROUP = "geoapps.kind_extensions"

# what a plug-in may change on a kind it does not own; the other fields define the rows it writes
POLICY_FIELDS = frozenset({"title", "validation", "publish"})


def _discover() -> None:
    """Import every installed kind's module once, then every extension's.

    Importing a kind's module calls ``register_kind``; importing an extension's calls
    ``extend_kind``, so extensions load second, when the kinds they extend exist.
    """
    global _DISCOVERED
    # the API's first requests come in several threads: the others wait until every kind is there
    with _DISCOVERING:
        if _DISCOVERED:
            return
        # set first: a kind module that asks the registry while it loads must not recurse
        _DISCOVERED = True
        for ep in entry_points(group=ENTRY_POINT_GROUP):
            ep.load()
        for ep in entry_points(group=EXTENSION_ENTRY_POINT_GROUP):
            ep.load()


def register_kind(kind: EventKind) -> EventKind:
    if kind.name in _REGISTRY and _REGISTRY[kind.name] is not kind:
        raise ValueError(f"event kind {kind.name!r} is already registered")
    _REGISTRY[kind.name] = kind
    return kind


def extend_kind(name: str, **changes) -> EventKind:
    """Change the policies of a registered kind, for a plug-in that does not own it.

    Only ``POLICY_FIELDS`` may change. The marks, geometry, link rule, entities and
    limit mark define what the kind stores, so changing them from outside would make
    one kind name mean different rows on two instances.

    Raises:
        ValueError: a change names a field outside ``POLICY_FIELDS``.
        KeyError: no kind of that name is registered.
    """
    refused = set(changes) - POLICY_FIELDS
    if refused:
        raise ValueError(
            f"a kind extension may change only {sorted(POLICY_FIELDS)}, not {sorted(refused)}"
        )
    try:
        kind = _REGISTRY[name]
    except KeyError:
        raise KeyError(
            f"cannot extend unknown event kind {name!r}; known: {sorted(_REGISTRY)}"
        ) from None
    extended = replace(kind, **changes)
    _REGISTRY[name] = extended
    return extended


def get_kind(name: str) -> EventKind:
    _discover()
    try:
        return _REGISTRY[name]
    except KeyError:
        raise KeyError(f"unknown event kind {name!r}; known: {sorted(_REGISTRY)}") from None


def kinds() -> list[EventKind]:
    _discover()
    return list(_REGISTRY.values())
