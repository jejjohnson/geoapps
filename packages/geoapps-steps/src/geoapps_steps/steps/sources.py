"""Attaching confirmed detections to sources (#8, step 4), founding a source where none is near.

Kind-agnostic: the kind is a parameter. A validated detection within ``radius_m`` of a known
source of its kind joins the nearest one. Otherwise it founds a new source at its location, which
names it as its discovery detection (persistence conditions on it, data model §7), and gets a
candidate watch area so someone can decide to monitor it. Detections are taken oldest first, so
the first confirmed plume at a site founds it and later ones join.

Only validated detections are attached (E4): a plume seen at a new source before it was founded
joins it once review confirms it, on the next run of this step. Looks at the site from before it
was founded come from reprocessing old scenes, which is a flow, not this step. Events are rebuilt
for every source that changed.
"""

from pydantic import BaseModel, Field

from geoapps_core import get_kind
from geoapps_db import repo
from geoapps_steps.registry import StepContext, etl


class AttachParams(BaseModel):
    kind: str = Field(description="Event kind of the detections to attach, one of /api/kinds")
    radius_m: float = Field(
        default=500.0,
        gt=0,
        le=20_000,
        description="A detection within this distance of a source's point joins it, m",
    )
    watch_radius_m: float | None = Field(
        default=1_000.0,
        gt=0,
        description="Radius of the candidate watch area around a new source, m; null for none",
    )


@etl(
    name="attach_sources",
    params=AttachParams,
    writes=("ref.source", "review.detection", "monitor.location", "monitor.event"),
    version="0.1.0",
)
def attach_sources(p: AttachParams, ctx: StepContext) -> dict:
    """Attach validated detections of a kind to their sources, founding new sources where none is near."""
    kind = get_kind(p.kind)
    s = ctx.session
    attached, founded = 0, []
    touched: set[int] = set()
    for det in repo.unattached_detections(s, kind=kind.name):
        # an earlier detection of this pass may already have founded a source here
        source_id = repo.nearest_source(
            s, event_kind=kind.name, lon=det["lon"], lat=det["lat"], radius_m=p.radius_m
        )
        if source_id is None:
            src = repo.add_source(
                s,
                f"{kind.title} {det['lat']:.4f}, {det['lon']:.4f}",
                det["lon"],
                det["lat"],
                event_kind=kind.name,
                discovery_detection_id=det["id"],
            )
            source_id = src.id
            founded.append(source_id)
            if p.watch_radius_m is not None:
                area = repo.area_around(
                    s, lon=det["lon"], lat=det["lat"], radius_m=p.watch_radius_m
                )
                repo.add_location(
                    s, name=src.name, area=area, by="attach_sources", source_id=source_id
                )
        repo.attach_detection(s, det["id"], source_id)
        attached += 1
        touched.add(source_id)

    repo.refresh_source_seen(s, sorted(touched))
    for source_id in sorted(touched):
        repo.rechain_events(s, source_id)
    ctx.info(f"attached {attached} {kind.name} detections, founded {len(founded)} sources")
    return {"attached": attached, "founded": founded, "sources": sorted(touched)}
