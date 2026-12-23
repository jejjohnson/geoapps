"""Areas, points and per-source looks (#95; the Explorer's "Areas, points and sources")."""

import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from geoapps_db import repo
from geoapps_db.models import (
    Location,
    LocationStatus,
    Observation,
    RefArea,
    Source,
    SourceMove,
)

T0 = datetime(2026, 9, 1, tzinfo=UTC)
KIND = "ch4_plume"


def day(n: float) -> datetime:
    return T0 + timedelta(days=n)


def box(west: float, south: float, east: float, north: float) -> dict:
    ring = [[west, south], [east, south], [east, north], [west, north], [west, south]]
    return {"type": "Polygon", "coordinates": [ring]}


# a basin of about 20 km by 20 km, three pads inside it and one outside
BASIN = box(-103.6, 31.8, -103.4, 32.0)


def pads(session) -> list[int]:
    return [
        repo.add_source(session, f"pad {k}", -103.55 + 0.05 * k, 31.9, event_kind=KIND).id
        for k in range(3)
    ]


def plume_at(session, lon: float, lat: float, t: datetime) -> int:
    return repo.add_detection(
        session,
        kind=KIND,
        geometry={"type": "Point", "coordinates": [lon, lat]},
        marks={"q_kg_h": 900.0, "q_sigma_kg_h": 300.0, "p": 0.9},
        observed_at=t,
        now=day(400),
    ).id


def test_a_scene_over_an_area_looks_at_each_source(session):
    sources = pads(session)
    repo.add_source(session, "outside", -103.0, 31.9, event_kind=KIND)
    repo.add_source(session, "a flood gauge", -103.5, 31.9, event_kind="flood")
    basin = repo.add_location(session, name="basin", area=BASIN, by="eman")
    # one plume, 300 m from pad 1 and about 5 km from the other two
    plume = plume_at(session, -103.4968, 31.9, day(0))

    looks = repo.add_looks(
        session,
        location_id=basin.id,
        event_kind=KIND,
        observed_at=day(0),
        valid_fraction=0.9,
        detection_ids=[plume],
        scene_id="EMIT_1",
    )

    # the area keeps its own look, and each pad of the kind inside it gets one
    assert [ob.source_id for ob in looks] == [None, *sources]
    assert {ob.location_id for ob in looks} == {basin.id}
    # the plume is a detection in the area and at the pad it came from, not at its neighbours
    assert [ob.detection_id for ob in looks] == [plume, None, plume, None]
    # a tenth of the area went unseen, and either neighbour may sit in it: no clear look there
    assert [(ob.valid_fraction, ob.invalid_reason) for ob in looks] == [
        (0.9, None),
        (0.0, repo.UNSEEN_AT_SOURCE),
        (0.9, None),
        (0.0, repo.UNSEEN_AT_SOURCE),
    ]


def test_a_source_looks_as_the_scene_saw_it(session):
    """When the chain reads each source, its figures stand, and a source it left out was not
    seen; with no per-source reading, a wholly usable area vouches for every source in it."""
    pad, cloudy, missed = pads(session)
    basin = repo.add_location(session, name="basin", area=BASIN, by="eman")
    look = {"event_kind": KIND, "location_id": basin.id, "valid_fraction": 0.7}
    read = repo.add_looks(
        session,
        observed_at=day(0),
        at_sources={pad: (1.0, None), cloudy: (0.1, "cloud")},
        **look,
    )
    assert [(ob.source_id, ob.valid_fraction, ob.invalid_reason) for ob in read] == [
        (None, 0.7, None),
        (pad, 1.0, None),
        (cloudy, 0.1, "cloud"),
    ]
    whole = repo.add_looks(session, observed_at=day(1), **{**look, "valid_fraction": 1.0})
    assert [(ob.source_id, ob.valid_fraction) for ob in whole] == [
        (None, 1.0),
        (pad, 1.0),
        (cloudy, 1.0),
        (missed, 1.0),
    ]


def test_a_plume_far_from_every_source_is_the_area_own_look(session):
    """Farther than attach_sources' radius from every pad, a plume may found a new source: it
    is the area's detection, not one at the nearest pad."""
    sources = pads(session)
    basin = repo.add_location(session, name="basin", area=BASIN, by="eman")
    # 3 km south of pad 1
    plume = plume_at(session, -103.5, 31.873, day(0))
    looks = repo.add_looks(
        session,
        location_id=basin.id,
        event_kind=KIND,
        observed_at=day(0),
        valid_fraction=0.9,
        detection_ids=[plume],
        scene_id="EMIT_5",
    )
    assert [(ob.source_id, ob.detection_id) for ob in looks] == [
        (None, plume),
        *((sid, None) for sid in sources),
    ]
    assert repo.persistence(session, basin.id)["n_pending"] == 1


def test_an_area_with_no_source_keeps_its_own_look(session):
    empty = repo.add_location(session, name="empty", area=box(10, 10, 11, 11), by="eman")
    plume = plume_at(session, 10.5, 10.5, day(0))
    (look,) = repo.add_looks(
        session,
        location_id=empty.id,
        event_kind=KIND,
        observed_at=day(0),
        valid_fraction=0.9,
        detection_ids=[plume],
    )
    assert (look.source_id, look.detection_id) == (None, plume)


def test_source_looks_are_the_same_through_a_point_or_an_area(session):
    pad, neighbour, _ = pads(session)
    basin = repo.add_location(session, name="basin", area=BASIN, by="eman")
    point = repo.add_point(session, pad, by="eman")

    # a look recorded before looks named their source: through the point's source only
    legacy = repo.add_observation(
        session, location_id=point.id, observed_at=day(0), valid_fraction=0.9
    )
    through_point = repo.add_looks(
        session,
        location_id=point.id,
        event_kind=KIND,
        observed_at=day(1),
        valid_fraction=0.9,
        scene_id="S2_1",
    )
    through_area = repo.add_looks(
        session,
        location_id=basin.id,
        event_kind=KIND,
        observed_at=day(2),
        valid_fraction=0.9,
        scene_id="EMIT_2",
    )

    at_pad = [look["observation_id"] for look in repo.source_looks(session, pad)]
    area_look_at_pad = next(ob.id for ob in through_area if ob.source_id == pad)
    assert at_pad == [legacy.id, through_point[0].id, area_look_at_pad]
    # the point is the pad's close look, not its neighbour's
    at_neighbour = [look["observation_id"] for look in repo.source_looks(session, neighbour)]
    assert at_neighbour == [next(ob.id for ob in through_area if ob.source_id == neighbour)]


def test_one_scene_counts_once_for_a_source_seen_through_its_point_and_its_area(session):
    pad, *_ = pads(session)
    basin = repo.add_location(session, name="basin", area=BASIN, by="eman")
    point = repo.add_point(session, pad, by="eman")
    look = {"event_kind": KIND, "observed_at": day(0), "valid_fraction": 1.0}
    first = repo.add_looks(session, location_id=point.id, scene_id="EMIT_3", **look)
    second = repo.add_looks(session, location_id=basin.id, scene_id="EMIT_3", **look)

    # each location keeps its own look at the pad, and the pad counts the scene once
    assert [ob.source_id for ob in first] == [pad]
    assert pad in [ob.source_id for ob in second] and len(second) == 4
    assert len(repo.source_looks(session, pad)) == 1
    assert repo.persistence(session, point.id)["n_valid"] == 1
    assert repo.persistence(session, basin.id)["n_valid"] == 1


def test_a_cloudy_look_through_the_point_does_not_hide_a_clear_one_through_the_area(session):
    pad, *_ = pads(session)
    basin = repo.add_location(session, name="basin", area=BASIN, by="eman")
    point = repo.add_point(session, pad, by="eman")
    look = {"event_kind": KIND, "observed_at": day(0), "scene_id": "EMIT_6"}
    repo.add_looks(
        session, location_id=point.id, valid_fraction=0.2, invalid_reason="cloud", **look
    )
    repo.add_looks(session, location_id=basin.id, valid_fraction=1.0, **look)

    (at_pad,) = repo.source_looks(session, pad)
    assert at_pad["valid"] is True and at_pad["status"] is None


def test_a_plume_seen_through_the_area_counts_for_the_area_and_the_source(session):
    """The point's look is clear and the area's look at the same source has the plume."""
    pad, *_ = pads(session)
    basin = repo.add_location(session, name="basin", area=BASIN, by="eman")
    point = repo.add_point(session, pad, by="eman")
    plume = plume_at(session, -103.5495, 31.9, day(0))
    look = {"event_kind": KIND, "observed_at": day(0), "valid_fraction": 0.9}
    repo.add_looks(session, location_id=point.id, scene_id="EMIT_4", **look)
    repo.add_looks(session, location_id=basin.id, scene_id="EMIT_4", detection_ids=[plume], **look)
    repo.record_verdict(session, plume, verdict="confirm", analyst="eman", rechain=False)

    (at_pad,) = repo.source_looks(session, pad)
    assert at_pad["status"] == "validated"
    assert repo.persistence(session, basin.id)["n_det"] == 1
    # the clear look through the point does not bound the event the plume opens
    repo.attach_detection(session, plume, pad)
    repo.rechain_events(session, pad, now=day(1))
    (event,) = repo.events_for_source(session, pad)
    assert event["t_a"] is None and event["t_d"] is None


def test_an_area_counts_a_scene_once_in_its_persistence(session):
    pads(session)
    basin = repo.add_location(session, name="basin", area=BASIN, by="eman")
    for n, plume_lon in enumerate((-103.5495, None, None)):
        plumes = [plume_at(session, plume_lon, 31.9, day(n))] if plume_lon else []
        repo.add_looks(
            session,
            location_id=basin.id,
            event_kind=KIND,
            observed_at=day(n),
            valid_fraction=0.9,
            detection_ids=plumes,
            scene_id=f"EMIT_{n}",
        )
    pending = repo.persistence(session, basin.id)
    assert (pending["n_valid"], pending["n_det"], pending["n_pending"]) == (2, 0, 1)
    (det_id,) = set(
        session.scalars(
            select(Observation.detection_id).where(Observation.detection_id.is_not(None))
        )
    )
    repo.record_verdict(session, det_id, verdict="confirm", analyst="eman", rechain=False)
    confirmed = repo.persistence(session, basin.id)
    assert (confirmed["n_valid"], confirmed["n_det"]) == (3, 1)


def test_a_source_takes_the_sensors_of_every_location_containing_it(session):
    pad, neighbour, _ = pads(session)
    repo.add_location(
        session, name="basin", area=BASIN, by="eman", sensors=["EMIT"], status="monitored"
    )
    repo.add_point(session, pad, by="eman", sensors=["Sentinel-2"], status="monitored")
    repo.add_point(session, neighbour, by="eman", sensors=["PRISMA"])  # a candidate: not yet

    assert repo.source_sensors(session, pad) == {"EMIT", "Sentinel-2"}
    assert repo.source_sensors(session, neighbour) == {"EMIT"}
    assert repo.source_sensors(session, neighbour, statuses=("monitored", "candidate")) == {
        "EMIT",
        "PRISMA",
    }


def test_a_point_follows_its_source(session):
    (pad, *_) = pads(session)
    point = repo.add_point(session, pad, by="eman", radius_m=5_000)
    here = Location.id == point.id
    centre = select(func.ST_AsGeoJSON(func.ST_Centroid(Location.area))).where(here)
    # r = √(A / π): the buffer is a 32-gon, whose area is within 1 % of the circle's
    radius = select(func.sqrt(func.ST_Area(func.Geography(Location.area)) / func.pi())).where(here)
    assert session.scalar(radius) == pytest.approx(5_000, rel=0.01)

    moved = repo.move_source(session, pad, lon=-103.45, lat=31.95, by="eman", reason="re-sited")

    assert moved == [point.id]
    lon, lat = json.loads(session.scalar(centre))["coordinates"]
    assert (lon, lat) == pytest.approx((-103.45, 31.95), abs=1e-3)
    assert session.scalar(radius) == pytest.approx(5_000, rel=0.01)
    source_at = select(func.ST_X(Source.geom), func.ST_Y(Source.geom)).where(Source.id == pad)
    assert tuple(session.execute(source_at).one()) == pytest.approx((-103.45, 31.95))
    # the history records the move, with the point's status unchanged
    history = session.scalars(
        select(LocationStatus)
        .where(LocationStatus.location_id == point.id)
        .order_by(LocationStatus.id)
    ).all()
    assert [(h.status, h.by) for h in history] == [("candidate", "eman"), ("candidate", "eman")]
    assert history[-1].reason is not None and "re-sited" in history[-1].reason
    assert "from (-103.550000, 31.900000)" in history[-1].reason


def test_moving_a_source_leaves_areas_alone(session):
    (pad, *_) = pads(session)
    basin = repo.add_location(session, name="basin", area=BASIN, by="eman")
    assert repo.move_source(session, pad, lon=-103.45, lat=31.95, by="eman", reason="survey") == []
    assert repo.sources_in_location(session, basin.id, event_kind=KIND)[0] == pad
    # with no point to redraw, the move is still history: where it was, by whom and why
    (move,) = session.scalars(select(SourceMove).where(SourceMove.source_id == pad)).all()
    was = session.execute(
        select(func.ST_X(SourceMove.from_geom), func.ST_Y(SourceMove.from_geom))
    ).one()
    assert tuple(was) == pytest.approx((-103.55, 31.9))
    assert (move.by, move.reason) == ("eman", "survey")


def test_reference_areas_are_kept_apart_from_monitoring(session):
    dataset, _ = repo.register_dataset(
        session, name="basins", sha256="ef" * 32, url="https://example.org/basins.zip"
    )
    permian = repo.add_reference_area(
        session, name="Permian", kind="basin", area=BASIN, dataset_id=dataset.id, region="US"
    )
    row = session.get(RefArea, permian.id)
    assert row is not None and (row.kind, row.attrs) == ("basin", {"region": "US"})
    assert session.scalar(select(func.GeometryType(RefArea.area))) == "MULTIPOLYGON"
    with pytest.raises(IntegrityError, match="ck_area_kind"):
        repo.add_reference_area(
            session, name="pad 7", kind="facility", area=BASIN, dataset_id=dataset.id
        )


def test_a_source_is_in_the_smallest_basin_around_it(session):
    dataset, _ = repo.register_dataset(session, name="basins", sha256="ef" * 32)
    # the inner outline crosses itself, as some published ones do: a bow tie, repaired on the way in
    bow_tie = {
        "type": "Polygon",
        "coordinates": [
            [[-103.6, 31.8], [-103.4, 32.0], [-103.4, 31.8], [-103.6, 32.0], [-103.6, 31.8]]
        ],
    }
    for name, kind, area in (
        ("Permian", "basin", box(-104, 31, -103, 33)),
        ("Delaware", "basin", bow_tie),
        ("United States", "country", box(-103.6, 31.8, -103.4, 32.0)),
    ):
        repo.add_reference_area(session, name=name, kind=kind, area=area, dataset_id=dataset.id)
    for name, lon in (("inside both", -103.59), ("in one", -103.2), ("outside", -90.0)):
        repo.add_source(session, name, lon, 31.9, event_kind=KIND)
    basins = {
        f["properties"]["name"]: f["properties"]["basin"]
        for f in repo.sources_geojson(session)["features"]
    }
    assert basins == {"inside both": "Delaware", "in one": "Permian", "outside": None}


def test_looks_without_a_scene_id_still_count_once(session):
    pads(session)
    basin = repo.add_location(session, name="basin", area=BASIN, by="eman")
    plume = plume_at(session, -103.5495, 31.9, day(0))
    looks = repo.add_looks(
        session,
        location_id=basin.id,
        event_kind=KIND,
        observed_at=day(0),
        valid_fraction=1.0,
        detection_ids=[plume],
    )
    assert len(looks) == 4
    repo.record_verdict(session, plume, verdict="confirm", analyst="eman", rechain=False)
    counted = repo.persistence(session, basin.id)
    assert (counted["n_valid"], counted["n_det"]) == (1, 1)


def test_a_coarse_look_does_not_hide_a_fine_one_of_the_same_scene(session):
    """Two recipes over one scene: only the fine look can see a 200 kg/h plume."""
    empty = repo.add_location(session, name="empty", area=box(10, 10, 11, 11), by="eman")
    for limit in (1000.0, 100.0):
        repo.add_looks(
            session,
            location_id=empty.id,
            event_kind=KIND,
            observed_at=day(0),
            valid_fraction=1.0,
            detection_limit=limit,
            scene_id="EMIT_7",
        )
    assert repo.persistence(session, empty.id, threshold=200)["n_valid"] == 1


def test_a_clear_source_does_not_vouch_for_a_cloudy_area(session):
    pad, *_ = pads(session)
    basin = repo.add_location(session, name="basin", area=BASIN, by="eman")
    repo.add_looks(
        session,
        location_id=basin.id,
        event_kind=KIND,
        observed_at=day(0),
        valid_fraction=0.1,
        invalid_reason="cloud",
        at_sources={pad: (1.0, None)},
        scene_id="EMIT_8",
    )
    assert repo.persistence(session, basin.id)["n_valid"] == 0
    assert [look["valid"] for look in repo.source_looks(session, pad)] == [True]
