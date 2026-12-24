"""What an overpass says of a source: likely clear, in the dark, or proven by a plume."""

from datetime import UTC, datetime, timedelta

from geoapps_db import repo

KIND = "ch4_plume"
LON, LAT = -103.5, 32.0
END = datetime(2026, 12, 16, tzinfo=UTC)
START = END - timedelta(days=30)
RING = [[-105, 31], [-102, 31], [-102, 33], [-105, 33], [-105, 31]]


def at(days_ago: float, hour: int = 18) -> datetime:
    return END - timedelta(days=days_ago) + timedelta(hours=hour)


def pad(session, name: str = "pad", lon: float = LON) -> int:
    return repo.add_source(session, name, lon, LAT, event_kind=KIND).id


def scene(session, sensor: str, t: datetime, cloud: float | None) -> None:
    footprint = {"type": "Polygon", "coordinates": [RING]}
    row = {
        "catalog": "test",
        "collection": sensor,
        "sensor": sensor,
        "scene_id": f"{sensor} {t}",
        "t_start": t,
        "t_end": t,
        "footprint": footprint,
        "scene_cloud": cloud,
    }
    repo.upsert_catalog_scenes(session, [row])


def plume(session, source: int, sensor: str, t: datetime, q: float, status="validated") -> None:
    det = repo.add_detection(
        session,
        kind=KIND,
        geometry={"type": "Point", "coordinates": [LON, LAT]},
        marks={"q_kg_h": q, "p": 0.9},
        observed_at=t,
        sensor_id=repo.upsert_sensor(session, sensor, detection_limits={}),
        source_id=source,
        now=END,
    )
    det.status = status
    session.flush()


def passes(session, source: int, **kw) -> list[repo.SourcePass]:
    return repo.source_passes(session, [source], START, END, **kw)[source]


def test_a_scene_in_the_dark_is_no_clear_look_and_a_radar_needs_no_sun(session):
    source = pad(session)
    scene(session, "EMIT", at(5, hour=6), 0.0)  # how EMIT's catalog lists a night scene
    scene(session, "EMIT", at(4), 0.0)
    scene(session, "Sentinel-1", at(3, hour=6), None)
    assert [(p.sensor, p.dark, p.likely) for p in passes(session, source)] == [
        ("EMIT", True, False),
        ("EMIT", False, True),
        ("Sentinel-1", False, False),
    ]


def test_a_validated_plume_proves_a_clear_look(session):
    source = pad(session)
    scene(session, "EMIT", at(5), 80.0)
    plume(session, source, "EMIT (NASA)", at(5) + timedelta(seconds=20), 900.0)
    # of one overpass's plumes the strongest stands
    plume(session, source, "EMIT (NASA)", at(5) + timedelta(seconds=25), 1500.0)
    # no catalog lists PRISMA's scenes
    plume(session, source, "PRISMA", at(4), 700.0)
    # nobody has confirmed this one
    plume(session, source, "EnMAP", at(3), 700.0, status="predicted")
    found = passes(session, source)
    assert [(p.sensor, p.clear, p.valid, p.held, p.scene_cloud, p.strength) for p in found] == [
        ("EMIT", True, True, False, 80.0, 1500.0),
        ("PRISMA", True, True, False, None, 700.0),
    ]


def test_a_plume_outweighs_a_look_of_ours_called_cloudy(session):
    source = pad(session)
    area = {"type": "Polygon", "coordinates": [RING]}
    basin = repo.add_location(session, name="basin", area=area, by="t")
    repo.add_observation(
        session,
        location_id=basin.id,
        source_id=source,
        observed_at=at(5),
        valid_fraction=0.0,
        invalid_reason="cloud",
        sensor_id=repo.upsert_sensor(session, "EMIT (NASA)", detection_limits={}),
    )
    plume(session, source, "EMIT (NASA)", at(5), 900.0)
    ((look,), state) = (
        passes(session, source),
        repo.source_states(session, [source], START, END)[source],
    )
    assert (look.held, look.clear, look.plume) == (True, True, "validated")
    assert state.has_plume


def test_the_last_clear_look_may_be_years_before_the_window(session):
    old, recent, never = pad(session), pad(session, "far", -103.4), pad(session, "never", -110.0)
    plume(session, old, "PRISMA", at(900), 700.0)
    scene(session, "EMIT", at(1000), 5.0)  # over both
    scene(session, "EMIT", at(40), 90.0)
    ids = [old, recent, never]
    last = repo.last_valid_before(session, ids, START)
    assert {sid: (p.sensor, p.t) for sid, p in last.items()} == {
        old: ("PRISMA", at(900)),
        recent: ("EMIT", at(1000)),
    }
    assert repo.last_valid_before(session, ids, START, sensors=["EMIT"])[old].t == at(1000)


def test_a_sensors_reach_is_read_where_it_has_plumes_enough(session):
    here, elsewhere = pad(session), pad(session, "desert", 5.0)
    for k in range(21):
        plume(session, here, "EMIT (NASA)", at(k + 1), 600.0 + 10 * k)
        plume(session, elsewhere, "Sentinel-2A (ESA)", at(k + 1), 1000.0 + 100 * k)
        plume(session, elsewhere, "EMIT (NASA)", at(k + 1), 100.0)
    plume(session, here, "Sentinel-2A - ESA", at(2), 5000.0)  # one sensor, named another way
    plume(session, here, "EMIT (NASA)", at(2), 0.0)  # a flux its provider could not tell
    plume(session, here, "PRISMA", at(2), 10.0)  # one plume says little
    area = {"type": "Polygon", "coordinates": [RING]}
    reach = repo.sensor_reach(session, KIND, area=area)
    # the 10th percentile of 21 evenly spaced ones is the third; Sentinel-2's, of all its 22, lies
    # a tenth of the way past that
    assert [(r.sensor, r.strength, r.plumes, r.anywhere) for r in reach] == [
        ("EMIT", 620.0, 21, 100.0),
        ("Sentinel-2A", 1210.0, 1, 1210.0),
    ]
    assert repo.sensor_reach(session, KIND)[0].strength == 100.0


def test_the_last_plume_is_a_validated_one_before_the_time(session):
    source = pad(session)
    assert repo.last_plume(session, source, END) is None
    plume(session, source, "EMIT (NASA)", at(9), 800.0)
    plume(session, source, "PRISMA", at(7), 700.0)
    plume(session, source, "EnMAP", at(5), 600.0, status="rejected")
    last = repo.last_plume(session, source, END)
    assert (last.sensor, last.strength) == ("PRISMA", 700.0)
    assert repo.last_plume(session, source, at(8)).sensor == "EMIT"
    assert repo.newest_plume(session) == at(7)
