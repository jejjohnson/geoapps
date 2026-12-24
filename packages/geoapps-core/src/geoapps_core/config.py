"""Instance configuration (workstream M, ownership rule 16).

One TOML file says which data sources, storage and executors an instance
uses. Code never hard-codes a bucket, a cloud or a sensor's licence. The file
path comes from ``GEOAPPS_CONFIG`` (default ``geoapps.toml``); a missing file
means "no external sources", which is fine for a first run.
"""

import os
import tomllib
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class SourceConfig(BaseModel):
    name: str
    # gibs (NASA's daily and 10-minute imagery) and wms list no scenes: a [[satellites]] entry
    # names one of their layers
    kind: Literal["stac", "cmr", "folder", "gibs", "wms"] = "stac"
    url: str
    collections: list[str] = Field(default_factory=list)
    # which sensor a collection is, by the name monitoring uses ({"EMITL2BCH4ENH": "EMIT"});
    # coverage is counted per sensor, and a collection left out is its own
    sensors: dict[str, str] = Field(default_factory=dict)
    # stac only: a query the coverage step adds to every search, for a collection that holds several
    # instruments
    query: dict[str, dict[str, Any]] = Field(default_factory=dict)
    # how many days after its pass a scene may still be added: each coverage run reads that much
    # further back
    late_days: int = Field(default=0, ge=0)
    mirror: Literal["full", "crop", "reference"] = "reference"
    licence: str = "unspecified"
    description: str = ""


class SatelliteConfig(BaseModel):
    """A satellite the Satellites app lists, and where its scenes or frames come from (#104)."""

    name: str
    group: str = "Satellites"
    about: str = ""
    # the [[sources]] entry to ask, and its STAC collection, or its GIBS or WMS layer
    source: str
    layer: str
    # the sensor its passes are counted under in Explore, where that is not its name
    sensor: str | None = None
    # a STAC query that keeps this satellite's items in a shared collection
    query: dict[str, dict[str, Any]] = Field(default_factory=dict)
    # stac only: where one scene's TileJSON is, with {item} for its id, if the catalog serves tiles
    # and its items do not say so themselves in a tilejson asset
    tilejson: str | None = None
    # gibs and wms: the last zoom its tiles are served at (past it they stretch), and for gibs
    # part of the layer's address, as its image format is
    max_zoom: int = Field(default=9, ge=0, le=24)
    format: Literal["png", "jpg", "jpeg"] = "png"
    # a geostationary satellite's longitude, so a place its disk does not reach is said to be so
    longitude: float | None = Field(default=None, ge=-180, le=180)


class StorageConfig(BaseModel):
    root: str = "file:///data/geoapps"


class ExecutorConfig(BaseModel):
    default: Literal["local", "docker", "batch"] = "local"


class AuthConfig(BaseModel):
    enabled: bool = False


class InstanceConfig(BaseModel):
    name: str = "geoapps"
    titiler_url: str = "http://localhost:8001"
    storage: StorageConfig = Field(default_factory=StorageConfig)
    sources: list[SourceConfig] = Field(default_factory=list)
    satellites: list[SatelliteConfig] = Field(default_factory=list)
    executors: ExecutorConfig = Field(default_factory=ExecutorConfig)
    auth: AuthConfig = Field(default_factory=AuthConfig)
    # one person runs the instance, so they may confirm their own verdicts in a separate step,
    # marked self-confirmed; a team instance needs a second analyst (target-access.md, #129)
    solo: bool = False

    @model_validator(mode="after")
    def _satellites_name_a_source(self) -> "InstanceConfig":
        for sat in self.satellites:
            if (src := next((s for s in self.sources if s.name == sat.source), None)) is None:
                raise ValueError(f"satellite {sat.name!r}: no source named {sat.source!r}")
            if src.kind not in ("stac", "gibs", "wms"):
                raise ValueError(f"satellite {sat.name!r}: a {src.kind} source has no viewer")
        names = [sat.name for sat in self.satellites]
        if len(set(names)) < len(names):
            raise ValueError("two satellites share a name")
        return self

    def source(self, name: str) -> SourceConfig:
        for s in self.sources:
            if s.name == name:
                return s
        raise KeyError(f"no source named {name!r}; configured: {[s.name for s in self.sources]}")

    def satellite(self, name: str) -> SatelliteConfig:
        for sat in self.satellites:
            if sat.name == name:
                return sat
        raise KeyError(f"no satellite named {name!r}")


def load_config(path: str | os.PathLike | None = None) -> InstanceConfig:
    p = Path(path or os.environ.get("GEOAPPS_CONFIG", "geoapps.toml"))
    data = tomllib.loads(p.read_text()) if p.is_file() else {}
    cfg = InstanceConfig.model_validate(data)
    # environment wins for the one value that differs between host and container
    if url := os.environ.get("GEOAPPS_TITILER_URL"):
        cfg.titiler_url = url
    return cfg
