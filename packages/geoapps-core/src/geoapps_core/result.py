"""The result contract (#83): what any chain hands to geoapps for one scene, whatever the kind.

A pipeline ends at this envelope (the Lab's "Contracts at every zoom",
docs/design/target/apps/target-lab.md): the scene it read, the recipe that ran, the looks at the
watch areas, the evidence it wrote and the candidates it kept. Only the candidates' marks depend on
the kind, so the envelope is generic in them, and a kind binds it with the marks model it already
registers: ``SceneResult[kind.marks]``. Marks that do not fit are refused when the envelope is
parsed, before a row exists (gate L2). ``M``, the type parameter, is that marks model.

A bare ``SceneResult`` leaves the marks as the dicts it was given; a record adapter parses the
kind's binding, never the bare envelope.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

# explicit, because pydantic binds each parametrisation (SceneResult[PlumeMarks]) in this module
__all__ = ["Candidate", "Look", "RecipeRef", "SceneResult", "SnapshotRef", "SourceLook"]


class SnapshotRef(BaseModel):
    """A pinned version of a data repository: an Icechunk repository and one of its snapshots."""

    repo: str = Field(description="The repository URI, e.g. s3://bucket/emit-scenes")
    snapshot_id: str = Field(description="The snapshot the chain read or wrote")
    group: str = Field(description="The array group inside it, e.g. the granule id")

    @property
    def href(self) -> str:
        return f"{self.repo}#{self.group}"


class RecipeRef(BaseModel):
    """The chain that ran: h_chain = SHA-256(h_pre ‖ h_model ‖ h_post ‖ h(κ)), and its parts."""

    content_hash: str = Field(min_length=64, max_length=64, description="h_chain, hex")
    definition: dict[str, Any] = Field(
        default_factory=dict, description="The parts' hashes and names: h_pre, h_model, h_post"
    )
    params: dict[str, Any] = Field(default_factory=dict, description="κ, the chain's settings")
    model_kind: str | None = Field(default=None, description="The detector's kind in its registry")
    model_hash: str | None = Field(default=None, description="The detector's registry hash")


class SourceLook(BaseModel):
    """How well the scene saw one source inside an area: the area's figures, read at the source.

    A source in a 90 % usable area may sit in the other 10 %, so a look at it is only as good as
    its own pixels (#95).
    """

    source_id: int
    valid_fraction: float = Field(ge=0, le=1, description="Share of the source's pixels usable")
    invalid_reason: str | None = Field(
        default=None, description="Why the source's look is unusable (cloud, edge of swath, …)"
    )


class Look(BaseModel):
    """One watch area seen in the scene, with or without a candidate: what persistence counts."""

    location_id: int
    valid_fraction: float = Field(ge=0, le=1, description="Share of the area's pixels usable")
    invalid_reason: str | None = Field(
        default=None, description="Why the look is unusable (cloud, glint, edge of swath, …)"
    )
    detection_limit: float | None = Field(
        default=None,
        ge=0,
        description="Smallest size this look could see here, in the unit of the kind's size",
    )
    pixel_size_m: float | None = Field(default=None, gt=0)
    conditions: dict[str, Any] = Field(
        default_factory=dict, description="Wind u₁₀, v₁₀ (m s⁻¹), albedo and the like"
    )
    sources: list[SourceLook] | None = Field(
        default=None,
        description=(
            "For an area, how well each source inside it was seen; a source left out was not "
            "seen. None when the chain does not read sources (geoapps then trusts a clear look "
            "at a source only when the whole area was usable)"
        ),
    )


class Candidate[M](BaseModel):
    """One detection the chain kept: its outline, its origin and its marks, in the kind's model."""

    geometry: dict[str, Any] = Field(description="GeoJSON outline (lon, lat), or a Point")
    origin: dict[str, Any] | None = Field(default=None, description="GeoJSON Point of the source")
    marks: M = Field(description="The kind's marks, validated when the envelope is parsed (L2)")
    location_id: int | None = Field(default=None, description="The watch area it lies in, if any")
    pixel_size_m: float | None = Field(default=None, gt=0)
    attrs: dict[str, Any] = Field(default_factory=dict, description="Vetting scores and the like")


class SceneResult[M](BaseModel):
    """Everything one chain run over one scene produced that geoapps records."""

    scene_id: str = Field(description="The granule id, e.g. EMIT_L1B_RAD_001_20260901T170512_…")
    sensor: str = Field(description="The sensor's name, e.g. EMIT (NASA)")
    observed_at: datetime
    stac_item_id: str | None = None
    recipe: RecipeRef
    scene: SnapshotRef = Field(description="The pinned input the chain read")
    evidence: SnapshotRef | None = Field(
        default=None, description="Where the chain wrote its evidence arrays (enhancement, masks)"
    )
    looks: list[Look]
    candidates: list[Candidate[M]] = Field(default_factory=list)
