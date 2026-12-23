"""Reference areas from a registry's file: the basins, countries or concessions a source can be in.

Kind-agnostic: a basin holds sources of any event kind. The file is a GeoJSON FeatureCollection
in longitude and latitude, one Polygon or MultiPolygon per feature with its name in a property;
features that share a name are one area, and a name in capitals ("PERMIAN") is written "Permian".
The Explorer opens the areas as regions, and the Sources app groups the sources by basin. A changed
file adds its areas beside those of the earlier one, which stay.
"""

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field

from geoapps_db import repo
from geoapps_steps.registry import StepContext, etl


class ReferenceAreasParams(BaseModel):
    source: str = Field(description="Path or http(s) URL of a GeoJSON FeatureCollection")
    kind: Literal["basin", "country", "concession"] = Field(description="What every area is")
    dataset: str = Field(description="Name the file is recorded under, such as ogim-basins")
    licence: str = Field(description="Licence of the file, such as CC BY 4.0")
    attribution: str | None = Field(default=None, description="Credit line of the file")
    name_property: str = Field(default="name", description="The property that holds an area's name")


def _read(source: str) -> bytes:
    if source.startswith(("http://", "https://")):
        resp = httpx.get(source, timeout=300, follow_redirects=True)
        resp.raise_for_status()
        return resp.content
    return Path(source).expanduser().read_bytes()


def _in_words(name: str) -> str:
    return (
        re.sub(r"\w+('\w+)?", lambda word: word[0].capitalize(), name) if name.isupper() else name
    )


def areas_by_name(
    features: list[dict[str, Any]], name_property: str
) -> tuple[dict[str, dict[str, Any]], Counter[str]]:
    """One MultiPolygon per name, and why the other features were left out."""
    polygons: dict[str, list] = defaultdict(list)
    skipped: Counter[str] = Counter()
    for feature in features:
        name = _in_words(str((feature.get("properties") or {}).get(name_property) or "").strip())
        geometry = feature.get("geometry") or {}
        if not name:
            skipped["no name"] += 1
        elif geometry.get("type") == "Polygon":
            polygons[name].append(geometry["coordinates"])
        elif geometry.get("type") == "MultiPolygon":
            polygons[name].extend(geometry["coordinates"])
        else:
            skipped["not a polygon"] += 1
    areas = {n: {"type": "MultiPolygon", "coordinates": c} for n, c in polygons.items()}
    return areas, skipped


@etl(
    name="import_reference_areas",
    params=ReferenceAreasParams,
    writes=("core.dataset", "ref.area"),
    version="0.1.0",
)
def import_reference_areas(p: ReferenceAreasParams, ctx: StepContext) -> dict:
    """Import basins, countries or concessions from a GeoJSON file as reference areas."""
    blob = _read(p.source)
    features = json.loads(blob).get("features", [])
    areas, skipped = areas_by_name(features, p.name_property)
    if not areas:
        raise ValueError(
            f"{p.source}: no polygon with a name in {p.name_property!r}, of {len(features)} features"
        )
    dataset, new_file = repo.register_dataset(
        ctx.session,
        name=p.dataset,
        sha256=hashlib.sha256(blob).hexdigest(),
        url=p.source if p.source.startswith(("http://", "https://")) else None,
        licence=p.licence,
        attribution=p.attribution,
        n_records=len(areas),
        run_id=ctx.run_id,
    )
    if not new_file:
        ctx.info(f"unchanged: dataset {dataset.id} has the same checksum")
        return {"dataset_id": dataset.id, "unchanged_file": True, "areas": len(areas)}
    for name, area in areas.items():
        repo.add_reference_area(
            ctx.session, name=name, kind=p.kind, area=area, dataset_id=dataset.id
        )
    ctx.info(f"imported {len(areas)} areas of kind {p.kind}, skipped {skipped.total()} features")
    return {"dataset_id": dataset.id, "areas": len(areas), "skipped": dict(skipped)}
