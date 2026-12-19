"""What one EMIT scene's chain hands to geoapps (#8): the result contract, bound to the plume marks.

The envelope (scene, recipe, looks, evidence, candidates) is geoapps-core's ``SceneResult``, the
same for every kind (#83); this kind binds its candidates' marks to ``PlumeMarks``, so a plume
whose marks do not fit is refused when the JSON is parsed, before a row exists (gate L2).

The chain itself (read L1B, matched filter, detector, threshold, components, vetting, IME) is
GeoStack's: ``plumax.pipelines.EmitPlumes`` (``steps.emit.run_chain`` runs it). geoapps only
records what it returns, so a chain run anywhere (a flow, a notebook, MARS's own infrastructure)
reaches the database through the same contract: a ``PlumeSceneResult`` as JSON.
"""

from geoapps_ch4_plume.kind import PlumeMarks
from geoapps_core.result import Candidate, Look, RecipeRef, SceneResult, SnapshotRef

# the envelope's parts stay importable from here, where they lived before #83
__all__ = [
    "EMIT_SENSOR",
    "Candidate",
    "Look",
    "PlumeSceneResult",
    "RecipeRef",
    "SceneResult",
    "SnapshotRef",
]

# the sensor a scene from the EMIT chain names, as ref.sensor stores it; a scene JSON without
# one was recorded as this before the envelope made the sensor required
EMIT_SENSOR = "EMIT (NASA)"


class PlumeSceneResult(SceneResult[PlumeMarks]):
    """One methane scene's result: the result contract with its candidates' marks as ``PlumeMarks``."""
