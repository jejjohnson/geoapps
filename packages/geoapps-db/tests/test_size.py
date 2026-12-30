"""An event's size, in its kind's own unit: queue, watches, events and sources read no flux.

The kind here is made up and measured in km², so nothing in it can pass as methane.
"""

import math
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text

from geoapps_core import EventKind, Size, kinds
from geoapps_db import repo


class _PatchMarks(BaseModel):
    area_km2: float | None = Field(default=None, ge=0)
    area_sigma_km2: float | None = Field(default=None, ge=0)
    p: float = Field(ge=0, le=1)


PATCH = EventKind(
    name="test_patch",
    title="Patch",
    geometry="Polygon",
    marks=_PatchMarks,
    link="overlap",
    entities=(),
    size=Size(
        mark="area_km2",
        name="Area",
        unit="km²",
        typical=10.0,
        sigma_mark="area_sigma_km2",
        digits=2,
    ),
)
UNSIZED = EventKind(
    name="test_unsized",
    title="Unsized",
    geometry="Polygon",
    marks=_PatchMarks,
    link="overlap",
    entities=(),
)
NOW = datetime(2026, 12, 30, 12, tzinfo=UTC)


@pytest.fixture(autouse=True)
def made_up_kinds(monkeypatch):
    import sys

    kinds()  # the installed ones load first, so these two never hide them
    registry = sys.modules["geoapps_core.kinds"]._REGISTRY
    for kind in (PATCH, UNSIZED):
        monkeypatch.setitem(registry, kind.name, kind)


def box(lon: float, lat: float, half: float) -> dict:
    (w, s), (e, n) = (lon - half, lat - half), (lon + half, lat + half)
    return {"type": "Polygon", "coordinates": [[[w, s], [e, s], [e, n], [w, n], [w, s]]]}


def add(session, area: float | None, *, kind: str = "test_patch", hours: float = 1.0, **fields):
    return repo.add_detection(
        session,
        kind=kind,
        geometry=box(10, 45, 0.05),
        marks={"area_km2": area, "p": 1.0},
        observed_at=NOW - timedelta(hours=hours),
        now=NOW,
        **fields,
    )


def confirm(session, detection_id: int) -> int:
    repo.record_verdict(session, detection_id, verdict="confirm", analyst="eman")
    second = repo.record_verdict(session, detection_id, verdict="confirm", analyst="ana")
    return second.alerts_raised


def test_a_watch_in_km2_alerts_above_its_minimum(session):
    repo.create_watch(
        session, owner="eman", name="big", geometry=box(10, 45, 1), kind="test_patch", min_size=50
    )
    small, unmeasured, large = add(session, 49.0), add(session, None), add(session, 60.0)
    assert [confirm(session, d.id) for d in (small, unmeasured, large)] == [0, 0, 1]
    (alert,) = repo.list_alerts(session)
    assert (alert["detection"]["id"], alert["detection"]["size"]) == (large.id, 60.0)
    (watch,) = repo.watches_geojson(session)["features"]
    assert watch["properties"]["min_size"] == 50


def test_the_queue_puts_the_larger_patch_first(session):
    small, large, unmeasured = add(session, 1.0), add(session, 500.0), add(session, None)
    queue = repo.queue(session)["features"]
    assert [f["id"] for f in queue] == [large.id, unmeasured.id, small.id]
    # g(S) = log(1 + S / 10 km²), and one nobody measured is of the typical size
    assert large.priority == pytest.approx(math.log(51))
    assert unmeasured.priority == pytest.approx(math.log(2))
    assert [f["properties"]["size"] for f in queue] == [500.0, None, 1.0]


def test_a_minimum_needs_a_kind_that_has_a_size(session):
    area = {"owner": "eman", "name": "w", "geometry": box(10, 45, 1)}
    for kind, why in ((None, "needs an event kind"), ("test_unsized", "has no size")):
        with pytest.raises(ValueError, match=why):
            repo.create_watch(session, **area, kind=kind, min_size=5)
        repo.create_watch(session, **area, kind=kind)  # without a minimum it takes any
    assert add(session, 5.0, kind="test_unsized").priority == pytest.approx(2 * math.log(2))


def test_events_and_sources_carry_the_size_of_their_kind(session):
    source = repo.add_source(session, "S", 10, 45, event_kind="test_patch")
    for area, hours in ((0.12, 30), (0.2, 6)):
        confirm(session, add(session, area, hours=hours, source_id=source.id).id)
    detail = repo.source_detail(session, source.id)
    (event,) = detail["events"]
    # one decimal more than is shown, where one decimal would say 0.2
    assert (event["kind"], event["size_mean"], event["size_sigma"]) == ("test_patch", 0.16, None)
    assert [d["size"] for d in detail["detections"]] == [0.12, 0.2]
    (feature,) = repo.sources_geojson(session)["features"]
    assert feature["properties"]["size_max"] == 0.2


def test_detections_of_a_kind_no_longer_installed_are_still_listed(session, monkeypatch):
    import sys

    add(session, 5.0)
    monkeypatch.delitem(sys.modules["geoapps_core.kinds"]._REGISTRY, "test_patch")
    (feature,) = repo.detections_geojson(session)["features"]
    assert (feature["properties"]["area_km2"], feature["properties"]["size"]) == (5.0, None)


def test_the_migration_keeps_every_number(db_url):
    """A1 with data: a watch's minimum and an event's flux keep their value under the new names."""
    from alembic import command

    from geoapps_db.cli import alembic_config

    cfg = alembic_config(db_url)
    command.downgrade(cfg, "0006")
    engine = create_engine(db_url)
    shape = "ST_MakeEnvelope(0, 0, 1, 1, 4326)"
    with engine.begin() as conn:
        for name, kind, minimum in (("any", None, None), ("min", None, 500), ("own", "x", 7)):
            conn.execute(
                text(
                    "INSERT INTO notify.watch (owner, name, geom, kind, min_q_kg_h) "
                    f"VALUES ('eman', :n, {shape}, :k, :m)"
                ),
                {"n": name, "k": kind, "m": minimum},
            )
        conn.execute(
            text(
                "INSERT INTO monitor.event (kind, t_b, t_c, q_mean_kg_h, q_sigma_kg_h) "
                "VALUES ('ch4_plume', now(), now(), 1080.5, 90.1)"
            )
        )
    command.upgrade(cfg, "heads")
    with engine.connect() as conn:
        watches = conn.execute(text("SELECT name, kind, min_size FROM notify.watch ORDER BY id"))
        events = conn.execute(text("SELECT size_mean, size_sigma FROM monitor.event"))
        assert watches.all() == [("any", None, None), ("min", "ch4_plume", 500), ("own", "x", 7)]
        assert events.all() == [(1080.5, 90.1)]
    command.downgrade(cfg, "0006")
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT q_mean_kg_h FROM monitor.event")) == 1080.5
    engine.dispose()
