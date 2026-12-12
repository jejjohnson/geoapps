"""What every router depends on: a session per request, the instance config, the user."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from geoapps_core.config import InstanceConfig, load_config
from geoapps_db import session_scope


def get_session() -> Iterator[Session]:
    with session_scope() as session:
        yield session


def get_config() -> InstanceConfig:
    return load_config()


def current_user(x_geoapps_user: Annotated[str | None, Header()] = None) -> str:
    return (x_geoapps_user or "local").strip()[:128] or "local"


DB = Annotated[Session, Depends(get_session)]
Cfg = Annotated[InstanceConfig, Depends(get_config)]
User = Annotated[str, Depends(current_user)]


def parse_bbox(bbox: str | None) -> tuple[float, float, float, float] | None:
    if not bbox:
        return None
    try:
        west, south, east, north = (float(v) for v in bbox.split(","))
    except ValueError:
        raise HTTPException(422, "bbox must be west,south,east,north") from None
    return west, south, east, north
