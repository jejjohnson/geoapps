"""Recording one EMIT scene's chain run (#8, step 3): looks, plumes and lineage in one transaction.

Every look at a watch area becomes a ``monitor.observation`` at each source under it (#95), with
or without a plume and with why it was unusable, since persistence needs the looks that found
nothing. Every plume becomes a ``predicted`` detection (E4), and the run that recorded them names
the recipe, the model and the snapshots it came from (gate S3), through ``LineageTracker``. A
scene already recorded by the same recipe is skipped, so a retried flow run records nothing twice.

The chain that produces a ``PlumeSceneResult`` (geoapps-core's ``SceneResult`` with the plume
marks) is GeoStack's, not this module's: see ``scene``.
"""

import json
from pathlib import Path

from pydantic import BaseModel, Field

from geoapps_ch4_plume import scene as plume_scene
from geoapps_ch4_plume.kind import CH4_PLUME
from geoapps_ch4_plume.scene import PlumeSceneResult
from geoapps_db import repo
from geoapps_db.lineage import LineageTracker
from geoapps_steps.registry import StepContext, etl


class RecordSceneParams(BaseModel):
    path: str = Field(
        description="A PlumeSceneResult as JSON: what one chain run over one scene produced"
    )


def record_scene(ctx: StepContext, scene: PlumeSceneResult) -> dict:
    """Write a scene's looks, plumes and lineage under a child run of the step's run."""
    s = ctx.session
    recipe = scene.recipe
    if repo.scene_recorded(s, scene_id=scene.scene_id, recipe_hash=recipe.content_hash):
        ctx.info(f"{scene.scene_id}: already recorded by this recipe")
        return {"scene_id": scene.scene_id, "unchanged": True}

    tracker = LineageTracker(s)
    run = tracker.start_run(
        etl="emit_scene",
        parent_id=ctx.run_id,
        recipe_hash=recipe.content_hash,
        definition=recipe.definition,
        params=recipe.params,
        model_kind=recipe.model_kind,
        model_hash=recipe.model_hash,
        versions={"scene_id": scene.scene_id},
    )

    tracker.log_snapshot(run, repo_uri=scene.scene.repo, snapshot_id=scene.scene.snapshot_id)
    tracker.log_input(run, scene.scene.href, stac_item_id=scene.stac_item_id)
    if scene.evidence is not None:
        tracker.log_snapshot(
            run, repo_uri=scene.evidence.repo, snapshot_id=scene.evidence.snapshot_id
        )
        tracker.log_output(run, scene.evidence.href)

    sensor_id = repo.upsert_sensor(s, scene.sensor)
    plumes_at: dict[int, list[int]] = {}
    for cand in scene.candidates:
        det = repo.add_detection(
            s,
            kind=CH4_PLUME.name,
            geometry=cand.geometry,
            origin=cand.origin,
            marks=cand.marks.model_dump(exclude_none=True),
            attrs=cand.attrs,
            observed_at=scene.observed_at,
            scene_id=scene.scene_id,
            sensor_id=sensor_id,
            pixel_size_m=cand.pixel_size_m,
            run_id=run.id,
        )
        if cand.location_id is not None:
            plumes_at.setdefault(cand.location_id, []).append(det.id)

    n_looks = 0
    for look in scene.looks:
        # a look at an area is also a look at each source inside it, with the plume nearest it
        looks = repo.add_looks(
            s,
            location_id=look.location_id,
            event_kind=CH4_PLUME.name,
            observed_at=scene.observed_at,
            valid_fraction=look.valid_fraction,
            detection_limit=look.detection_limit,
            pixel_size_m=look.pixel_size_m,
            sensor_id=sensor_id,
            scene_id=scene.scene_id,
            detection_ids=plumes_at.get(look.location_id),
            at_sources=None
            if look.sources is None
            else {sl.source_id: (sl.valid_fraction, sl.invalid_reason) for sl in look.sources},
            run_id=run.id,
            invalid_reason=look.invalid_reason,
            conditions=look.conditions or None,
        )
        n_looks += len(looks)
    n_valid = sum(1 for look in scene.looks if look.invalid_reason is None)
    ctx.info(
        f"{scene.scene_id}: {len(scene.looks)} looks ({n_valid} usable), "
        f"{len(scene.candidates)} plumes, run {run.id}"
    )
    return {
        "scene_id": scene.scene_id,
        "run_id": run.id,
        "looks": len(scene.looks),
        "source_looks": n_looks,
        "usable_looks": n_valid,
        "detections": len(scene.candidates),
    }


@etl(
    name="record_emit_scene",
    params=RecordSceneParams,
    writes=(
        "core.run",
        "lineage.recipe",
        "lineage.model_version",
        "lineage.snapshot",
        "lineage.product",
        "lineage.run_io",
        "ref.sensor",
        "review.detection",
        "monitor.observation",
    ),
    version="0.1.0",
)
def record_emit_scene(p: RecordSceneParams, ctx: StepContext) -> dict:
    """Record one EMIT scene's chain output: every look, every plume as predicted, and its lineage."""
    data = json.loads(Path(p.path).expanduser().read_text())
    # an EMIT chain's JSON from before the sensor was required names no sensor
    data.setdefault("sensor", plume_scene.EMIT_SENSOR)
    return record_scene(ctx, PlumeSceneResult.model_validate(data))
