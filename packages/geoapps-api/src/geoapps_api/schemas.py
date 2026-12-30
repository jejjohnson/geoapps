"""Request and response bodies. The OpenAPI schema generated from these is the
contract the TypeScript client is generated from (gate D1)."""

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Feature(BaseModel):
    type: Literal["Feature"] = "Feature"
    id: int | str | None = None
    geometry: dict[str, Any] | None
    properties: dict[str, Any] = Field(default_factory=dict)


class FeatureCollection(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[Feature]


NumKind = Literal["held", "catalog", "estimate"]


class Num(BaseModel):
    """A number with where it comes from (#98).

    ``held`` is a fact from our database, ``catalog`` a fact about what exists, from catalog
    metadata, and ``estimate`` a guess, which has to say what it rests on.
    """

    value: float | int
    kind: NumKind
    rests_on: str | None = None

    @model_validator(mode="after")
    def _an_estimate_says_what_it_rests_on(self) -> "Num":
        if self.kind == "estimate" and not self.rests_on:
            raise ValueError("an estimate must say what it rests on")
        return self


class VerdictIn(BaseModel):
    verdict: Literal["confirm", "redraw", "reject"]
    geometry: dict[str, Any] | None = Field(default=None, description="Required for a redraw")
    note: str | None = None


StatusName = Literal["predicted", "validated", "rejected"]
RungName = Literal["candidate", "labelled", "confirmed", "public"]


class VerdictOut(BaseModel):
    label_id: int
    status: StatusName
    rung: RungName
    self_confirmed: bool = Field(
        description="The verdict confirmed the analyst's own (solo instance)"
    )
    alerts_raised: int


class RetractIn(BaseModel):
    reason: str = Field(min_length=1)


class RetractOut(BaseModel):
    label_id: int
    rung: RungName


class DraftIn(BaseModel):
    geometry: dict[str, Any]
    note: str | None = None


class DraftOut(BaseModel):
    id: int


class WatchIn(BaseModel):
    # a misspelt minimum is refused: ignored, it would leave a watch that alerts on everything
    model_config = ConfigDict(extra="forbid")

    name: str
    geometry: dict[str, Any] = Field(description="Polygon in EPSG:4326")
    kind: str | None = None
    min_size: float | None = Field(
        default=None, ge=0, description="In the unit of the kind's size, so it needs a kind"
    )


class WatchOut(BaseModel):
    id: int


class AlertPatch(BaseModel):
    state: Literal["seen", "kept", "dismissed"]
    reason: str | None = Field(default=None, description='e.g. "not a plume", "wrong source"')


class AlertOut(BaseModel):
    id: int
    rule: Literal["detection", "overdue", "target"]
    state: str
    reason: str | None
    created_at: str
    watch: dict[str, Any]
    detection: dict[str, Any] | None = Field(description="the plume that raised it, if one did")
    source: dict[str, Any] | None = Field(description="the source it is about, for the other rules")
    since: str | None = Field(
        description="the last clear look an overdue or target alert counts from"
    )
    value: float | None = Field(description="o for overdue; the target's days for a target")


class EtlOut(BaseModel):
    name: str
    version: str
    description: str
    params_schema: dict[str, Any]
    writes: list[str]


class JobIn(BaseModel):
    params: dict[str, Any] = Field(default_factory=dict)


class JobOut(BaseModel):
    id: int
    etl: str
    params: dict[str, Any]
    state: Literal["queued", "running", "done", "failed"]
    result: dict[str, Any] | None = None
    error: str | None = None
    run_id: int | None = None
    flow_run_id: str | None = None
    submitted_by: str
    created_at: str | None = None
    finished_at: str | None = None


class SizeOut(BaseModel):
    """How to read an event's size: which mark it is, and its unit."""

    mark: str
    name: str = Field(description='What people call it, e.g. "Flux"')
    unit: str
    typical: float = Field(description="What the queue and the map weigh a size against")
    sigma_mark: str | None
    digits: int = Field(description="Decimals a size is shown with")


class KindOut(BaseModel):
    name: str
    title: str
    geometry: str
    validation: str
    entities: list[str]
    size: SizeOut | None = Field(description="None for a kind that has no size")
    marks_schema: dict[str, Any]


class CatalogSource(BaseModel):
    name: str
    kind: str
    url: str
    collections: list[str]
    mirror: str
    licence: str
    description: str


class ClientConfig(BaseModel):
    name: str
    titiler_url: str
    auth_enabled: bool
    sources: list[CatalogSource]


class SatelliteOut(BaseModel):
    """A satellite the Satellites app lists (#104)."""

    name: str
    group: str
    about: str
    kind: Literal["scenes", "frames"] = Field(
        description="scenes: a catalog lists each one; frames: an image of everything it sees, "
        "at regular times"
    )
    tiles: str | None = Field(description="Of frames: an XYZ template with {time} in it")
    whole_days: bool = Field(description="Of frames: whether {time} is a day, not an instant")
    max_zoom: int = Field(description="Of frames: past this zoom their tiles stretch")
    sensor: str = Field(description="What Explore calls it, in a source's passes")
    on_map: bool = Field(
        description="Whether its catalog is known to serve its pixels as map tiles"
    )
    credit: str


class SceneOut(BaseModel):
    id: str
    t: datetime
    cloud: float | None
    footprint: dict[str, Any] | None
    tilejson: str | None = Field(description="Where the catalog serves its pixels as map tiles")
    preview: str | None = Field(description="A small picture of it, not placed on the map")


class SatellitePassOut(BaseModel):
    """The scenes of one overpass."""

    t: datetime
    cloud: float | None = Field(description="The mean of its scenes' cloud cover, %")
    scenes: list[SceneOut]


class FrameSpanOut(BaseModel):
    """Frames from start to end, both included, one every ``every_s`` seconds."""

    start: datetime
    end: datetime
    every_s: int


class AvailableOut(BaseModel):
    """What a satellite has over a view in a window, from its catalog's metadata alone."""

    in_view: bool = Field(description="False where a geostationary satellite cannot see the view")
    passes: list[SatellitePassOut] = Field(description="Newest first")
    more: bool = Field(description="Older scenes were left out")
    spans: list[FrameSpanOut] = Field(description="Oldest first")


class Stats(BaseModel):
    predicted: int
    validated: int
    rejected: int
    sources: int
    alerts: int
    queued_jobs: int


class DatasetOut(BaseModel):
    id: int
    name: str
    url: str | None
    licence: str
    attribution: str | None
    sha256: str
    n_records: int | None
    n_detections: int
    n_areas: int
    fetched_at: str | None


class SensorOut(BaseModel):
    id: int
    name: str
    platform: str | None
    agency: str | None
    sensor_type: str | None
    gsd_m: float | None = Field(description="Nominal ground sampling distance, m")
    revisit_days: float | None
    overpass_local_time: str | None
    n_bands: int | None
    detection_limits: dict[str, float] = Field(
        description="Nominal limit per kind, in the unit of its size"
    )
    n_detections: int


class RelationOut(BaseModel):
    id: int
    relation: Literal["same_moment", "contains", "duplicate"]
    role: Literal["a", "b"] = Field(description='In "contains", a is the coarser detection')
    other_id: int
    method: str
    score: float | None
    decided_by: str | None


class EventOut(BaseModel):
    id: int
    status: Literal["open", "closed"]
    t_a: str | None = Field(description="Last clear look before the event, if observed")
    t_b: str = Field(description="First detection")
    t_c: str = Field(description="Last detection")
    t_d: str | None = Field(description="First clear look after the event, if observed")
    n_detections: int
    size_mean: float | None = Field(description="Mean size, in the unit of the kind's size")
    size_sigma: float | None
    source_id: int | None = None
    kind: str | None = None


class SourceDetection(BaseModel):
    id: int
    status: str
    observed_at: str
    size: float | None = Field(description="In the unit of the kind's size")
    size_sigma: float | None
    sensor_id: int | None
    event_id: int | None


class Xref(BaseModel):
    provider: str
    record_id: str
    match_score: float | None


class AttributionLink(BaseModel):
    id: int
    facility_id: int
    facility: str
    score: float | None
    method: str
    status: str
    valid_from: str | None
    valid_to: str | None
    decided_by: str | None


class Who(BaseModel):
    at: str
    facility: dict[str, Any]
    asset: dict[str, Any] | None
    operator: dict[str, Any] | None
    owners: list[dict[str, Any]]
    governments: list[dict[str, Any]]


class SourceDetail(BaseModel):
    id: int
    geometry: dict[str, Any]
    name: str
    source_type: str
    sector: str | None
    country: str | None
    status: str
    first_seen: str | None
    last_seen: str | None
    attrs: dict[str, Any]
    xrefs: list[Xref]
    detections: list[SourceDetection]
    events: list[EventOut]
    attributions: list[AttributionLink]
    who: Who | None


class Proposal(BaseModel):
    id: int
    facility_id: int
    score: float
    distance_m: float


class DecisionIn(BaseModel):
    confirm: bool
    valid_from: datetime | None = Field(
        default=None, description="When the link starts; open-ended"
    )


class FeedbackOut(BaseModel):
    id: int
    author: str
    about: str
    about_id: int
    kind: str
    body: str | None
    action: str | None
    created_at: str | None


# ── the Explorer ────────────────────────────────────────────────────────────
class LastLook(BaseModel):
    at: datetime
    sensor: str
    kind: NumKind = Field(description="held, or estimate for a scene we only expect to be clear")


class MonitoredBy(BaseModel):
    location_id: int
    name: str
    point: bool = Field(description="The close look at one source, rather than an area around it")
    sensors: list[str]


# a plume by any sensor, a clear look by the ones asked about, or neither
Seen = Literal["plume", "clear", "unseen", "not_searched"]
UnseenBecause = Literal["dark", "cloudy", "no_pass", "unknown"]


class SourceRow(BaseModel):
    """One source of a region over a window; ``None`` where the window has no clear look."""

    id: int
    name: str | None
    source_type: str | None
    lon: float
    lat: float
    scenes_held: Num
    clear: Num
    plumes: Num = Field(description="looks with a validated plume, ours or a provider's")
    not_held: Num
    likely_clear: Num
    valid: Num = Field(description="clear looks we hold and likely clear ones we do not")
    revisit_days: Num | None
    longest_gap_days: Num | None = Field(description="None when no catalog was searched here")
    last_look: LastLook | None
    days_since: Num | None
    cloudy_since: Num | None = Field(description="overpasses since the last clear look")
    overdue: Num | None = Field(description="o: days since the last clear look over the revisit")
    target_days: float | None = Field(description="a clear look at least this often, when asked")
    target_broken: bool
    monitored_by: list[MonitoredBy]
    is_overdue: bool = Field(description="o is 2 or more: 14 % by chance")
    no_free_look: Num | None = Field(
        description="The chance that no sensor monitoring it gets a clear look in the next 14 days"
    )
    priority: Num | None = Field(description="How much it needs a tasked look: o times that chance")
    seen: Seen
    unseen_because: UnseenBecause | None = Field(
        description="Why an unseen source went unseen: cloudy if any pass came by daylight, dark if "
        "none did, no_pass if no catalog lists one; unknown where they give no cloud cover"
    )
    last_clear: LastLook | None = Field(
        description="The last clear look, which may be from before the window"
    )
    since_clear: Num | None = Field(description="Days from it to ``searched_to``")
    searched_to: datetime = Field(
        description="The window's end, or where the last search of its sensors stopped before that"
    )
    too_recent: bool = Field(
        description="Every clear look came after the newest plume anywhere, so a plume in one may "
        "not have been reported yet"
    )


class RegionOut(BaseModel):
    area: str = Field(description="What the region routes take: location:<id> or ref:<id>")
    name: str
    monitored: bool = Field(description="An area of ours, rather than a reference area")
    bbox: tuple[float, float, float, float]


class ExplorerOptions(BaseModel):
    """What the Explorer can be opened on."""

    regions: list[RegionOut]
    sensors: list[str] = Field(description="The sensors whose catalogs were searched")
    searched_from: date | None = Field(description="The first day searched for, anywhere")


class CoverageCell(BaseModel):
    cell: str = Field(description="Its H3 index")
    geometry: dict[str, Any]
    value: float | None = Field(description="None for never: no clear look in the window")
    kind: NumKind
    regions: list[str] = Field(description="The areas it touches, as the region routes take them")


class CoverageMap(BaseModel):
    """One statistic on H3 cells; a cell nobody searched is absent."""

    stat: str
    cells: list[CoverageCell]
    rests_on: str = Field(description="What the cells marked estimate rest on")


class RegionCoverage(BaseModel):
    """A region over a window: the summary, the switches of an area of ours, and the map."""

    name: str
    location_id: int | None = Field(description="None for a reference area or a drawn box")
    status: str | None
    sensors: list[str] = Field(description="The sensors monitoring it, when it is ours")
    revisit_days: Num | None = Field(description="The median of its cells; None when most saw none")
    share_unseen: Num | None = Field(description="None when no catalog was searched here")
    map: CoverageMap


class RegionIn(BaseModel):
    area: str = Field(description="ref:<id> or west,south,east,north")
    name: str = Field(min_length=1, max_length=256)


class SensorSwitch(BaseModel):
    sensor: str = Field(min_length=1, max_length=128)
    on: bool


class LocationOut(BaseModel):
    id: int
    status: str
    sensors: list[str]


LookName = Literal[
    "plume", "undecided", "clear", "cloudy", "likely_clear", "likely_cloudy", "dark", "unknown"
]


class PassLook(BaseModel):
    source_id: int
    source: str | None
    look: LookName
    kind: NumKind


class SourcePassOut(BaseModel):
    """One overpass of one source."""

    t: datetime
    sensor: str
    look: LookName
    kind: NumKind
    scene_cloud: float | None = Field(description="%, a catalog fact")
    strength: float | None = Field(description="Its plume's, in the unit of the kind's size")


class LastPlume(BaseModel):
    """A source's last validated plume, and the clear looks since that could have shown another."""

    t: datetime
    sensor: str
    strength: float | None = Field(description="In the unit of the kind's size")
    able: list[str] = Field(description="The sensors that report plumes this weak, and its own")
    looks_after: Num = Field(description="Their clear looks since, up to the newest plume anywhere")
    looks_too_recent: Num = Field(description="Those after it, which may not be reported on yet")


class PassesSince(BaseModel):
    """The overpasses since the last clear look, however old, by why they showed nothing."""

    cloudy: int
    dark: int
    unknown: int = Field(description="No catalog gives their cloud cover")


class SourceLooks(BaseModel):
    """One source over a window: where it stands, and every overpass."""

    row: SourceRow
    event_kind: str
    passes: list[SourcePassOut] = Field(description="Of every sensor in the window, oldest first")
    since: PassesSince
    last_plume: LastPlume | None = Field(description="Before the window's end")


class SensorReachOut(BaseModel):
    """How weak a plume a sensor reports in practice."""

    sensor: str
    strength: float = Field(
        description="Nine in ten of its plumes are stronger, in the unit of the kind's size"
    )
    plumes: int = Field(description="Validated ones in the area")
    fine: bool = Field(description="Over the world, it sees what the event kind counts as small")


class Reach(BaseModel):
    event_kind: str | None = Field(description="Of most sources; None without any")
    sensors: list[SensorReachOut]
    newest_plume: datetime | None = Field(description="The newest validated plume anywhere")


class PassOut(BaseModel):
    """One overpass over a region."""

    t: datetime
    sensor: str
    footprint: dict[str, Any] | None = Field(description="None when no catalog listed its scene")
    scene_cloud: float | None = Field(description="%, a catalog fact")
    held: bool
    looks: list[PassLook]


class WeekOut(BaseModel):
    week: date = Field(description="Its Monday")
    looks: Num = Field(description="Valid looks: at the source, or per cell on average")
