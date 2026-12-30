"""What every app reads: health, counts, the instance's config, the event kinds, sensors and datasets (for map credits)."""

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter
from sqlalchemy import text

from geoapps_api import schemas as S
from geoapps_api.deps import DB, Cfg
from geoapps_core import kinds as all_kinds
from geoapps_db import repo

router = APIRouter(tags=["shell"])


@router.get("/api/health")
def health(session: DB) -> dict[str, Any]:
    session.execute(text("select 1"))
    return {"status": "ok"}


@router.get("/api/stats", response_model=S.Stats)
def stats(session: DB):
    return repo.counts(session)


@router.get("/api/config", response_model=S.ClientConfig)
def client_config(cfg: Cfg):
    return S.ClientConfig(
        name=cfg.name,
        titiler_url=cfg.titiler_url,
        auth_enabled=cfg.auth.enabled,
        sources=[S.CatalogSource(**s.model_dump()) for s in cfg.sources],
    )


@router.get("/api/kinds", response_model=list[S.KindOut])
def list_kinds():
    return [
        S.KindOut(
            name=k.name,
            title=k.title,
            geometry=k.geometry,
            validation=k.validation,
            entities=list(k.entities),
            size=None if k.size is None else S.SizeOut(**asdict(k.size)),
            marks_schema=k.marks.model_json_schema(),
        )
        for k in all_kinds()
    ]


@router.get("/api/sensors", response_model=list[S.SensorOut])
def sensors(session: DB):
    return repo.list_sensors(session)


@router.get("/api/datasets", response_model=list[S.DatasetOut])
def datasets(session: DB):
    return repo.list_datasets(session)
