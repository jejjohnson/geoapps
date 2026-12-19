"""Running GeoStack's EMIT chain on one scene and recording it (#8, steps 1 and 2).

``plumax.pipelines.EmitPlumes`` is the chain: it takes a gridded radiance scene, its viewing
geometry, the 10 m wind and the watch areas, and returns the plumes it keeps, a look at every
area and its recipe. This module only hands it the monitored locations and turns what it returns
into a ``PlumeSceneResult``, which ``record_scene`` writes; no science lives here.

What comes before the chain (finding new L1B granules over the locations, reading one onto a
map grid with its geometry, and the wind at the scene) waits on GeoStack, and the daily
``monitor_emit`` step joins when it lands.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from geoapps_ch4_plume import scene as plume_scene
from geoapps_ch4_plume.scene import PlumeSceneResult
from geoapps_ch4_plume.steps.monitor import record_scene
from geoapps_core.result import SnapshotRef
from geoapps_db import repo
from geoapps_steps.registry import StepContext

# TODO(jejjohnson/plumax#507): load an L1B granule into a PreparedScene (cube, geometry, model)
# TODO(jejjohnson/plumax#508): the 10 m wind at the scene
# then register monitor_emit (daily): geocatalog finds new granules over watched_locations, and
# run_chain runs and records each
# the chain's reason for an area the scene does not cover; such a look is not a look at all
OUTSIDE = "outside the scene"


@dataclass(frozen=True)
class PreparedScene:
    """One scene ready for the chain: the cube on a map grid in metres, and what it was."""

    scene_id: str
    observed_at: datetime
    cube: Any  # geoarray.GeoArray["band y x"], band centres in nm in attrs["wavelengths"]
    geometry: Any  # radtrax.atmosphere.ViewingGeometry, one for the scene
    wind_u_m_s: float  # u₁₀ at the scene, m s⁻¹
    wind_v_m_s: float  # v₁₀ at the scene, m s⁻¹
    scene: SnapshotRef  # the pinned input the cube was read from
    stac_item_id: str | None = None
    evidence: SnapshotRef | None = None


def scene_result(prepared: PreparedScene, result: Any) -> PlumeSceneResult:
    """The chain's ``EmitPlumesResult`` for this scene, as the ``PlumeSceneResult`` geoapps records.

    Areas the scene does not cover are dropped: every scene is checked against every watched
    location, and a location it misses was not looked at.
    """
    return PlumeSceneResult.model_validate(
        {
            "scene_id": prepared.scene_id,
            "sensor": plume_scene.EMIT_SENSOR,
            "observed_at": prepared.observed_at,
            "stac_item_id": prepared.stac_item_id,
            "recipe": result.recipe,
            "scene": prepared.scene,
            "evidence": prepared.evidence,
            "looks": [look for look in result.looks if look["invalid_reason"] != OUTSIDE],
            "candidates": result.candidates,
        }
    )


def run_chain(ctx: StepContext, chain: Any, prepared: PreparedScene) -> dict[str, Any]:
    """Run ``chain`` (an ``EmitPlumes``) on one scene over the watched locations, then record it.

    A scene this chain's recipe already recorded is skipped before anything runs.
    """
    recipe_hash = chain.hashes().h_chain
    s = ctx.session
    if repo.scene_recorded(s, scene_id=prepared.scene_id, recipe_hash=recipe_hash):
        ctx.info(f"{prepared.scene_id}: already recorded by this recipe")
        return {"scene_id": prepared.scene_id, "unchanged": True}
    # TODO(jejjohnson/plumax#509): per-area overrides of κ (monitor.location.params)
    areas = {loc["id"]: loc["area"] for loc in repo.watched_locations(s)}
    result = chain(
        prepared.cube,
        geometry=prepared.geometry,
        areas=areas,
        wind_u_m_s=prepared.wind_u_m_s,
        wind_v_m_s=prepared.wind_v_m_s,
    )
    return record_scene(ctx, scene_result(prepared, result))
