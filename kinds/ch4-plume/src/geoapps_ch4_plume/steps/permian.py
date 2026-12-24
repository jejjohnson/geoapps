"""The toy Permian: five made-up sources, 90 days of EMIT overpasses, and what each one showed.

The Explorer's design (docs/design/target/apps/target-explorer.md) and its gate G-COVER are told
on this basin, so the same numbers can be tested and opened in the app: pad 7 has eleven valid
looks, ten we hold and one likely clear scene we do not, and compressor station 12 went dark 52
days ago. Nothing here is an observation; scene ids start with ``synthetic-``.
"""

from datetime import UTC, date, datetime, timedelta

from pydantic import BaseModel, Field

from geoapps_ch4_plume.kind import CH4_PLUME
from geoapps_ch4_plume.scene import EMIT_SENSOR
from geoapps_ch4_plume.steps.demo import plume_polygon
from geoapps_db import repo
from geoapps_steps.registry import StepContext, etl
from geoapps_steps.steps.coverage import count_coverage

AREA = "Permian Basin (toy)"
WEST, SOUTH, EAST, NORTH = -104.0, 31.6, -103.0, 32.3
DAYS = 90
DETECTION_LIMIT_KG_H = 260.0

# (name, type, lon, lat, looks we hold): the looks as days before the end of the window, and
# c for clear, p for clear with a plume, x for cloudy
SOURCES = [
    ("pad 3", "well_pad", -103.85, 32.10, "83c 65p 56x 48c 41x 35c 24p 12c"),
    ("tank battery 9", "tank_battery", -103.75, 31.85, "88c 75p 66x 56c 45p 33c 20p 6x"),
    (
        "pad 7",
        "well_pad",
        -103.60,
        32.00,
        "86p 79c 73p 67x 61x 56x 50c 45p 39c 33c 30x 27p 21c 18p",
    ),
    ("gas plant 2", "gas_plant", -103.40, 31.90, "85c 73c 64c 50c 39c 31c 22x 13x"),
    (
        "compressor station 12",
        "compressor",
        -103.30,
        31.95,
        "87c 81c 70p 61c 52c 44x 36x 28x 19x 10x",
    ),
]
# the scene the catalog lists over pad 7 and we do not hold: seven days back, 4 % cloud
NOT_HELD_DAYS, NOT_HELD_CLOUD = 7, 4.0


class PermianParams(BaseModel):
    end: date | None = Field(
        default=None, description="The day the 90-day window ends (excluded), UTC; today by default"
    )


@etl(
    name="seed_permian",
    params=PermianParams,
    writes=(
        "ref.sensor",
        "ref.source",
        "review.detection",
        "review.label",
        "monitor.location",
        "monitor.observation",
        "monitor.catalog_scene",
        "monitor.coverage_extent",
        "monitor.coverage_day",
        "monitor.look_estimate",
    ),
)
def seed_permian(p: PermianParams, ctx: StepContext) -> dict:
    """Create the Explorer's toy Permian: an area, five sources and 90 days of synthetic EMIT looks."""
    s = ctx.session
    if any(a.name == AREA for a in repo.coverage_areas(s)):
        ctx.info(f"{AREA} is already there")
        return {"unchanged": True}
    end = repo.midnight(p.end or datetime.now(UTC).date())
    sensor_id = repo.upsert_sensor(
        s, EMIT_SENSOR, detection_limits={CH4_PLUME.name: DETECTION_LIMIT_KG_H}
    )
    area = repo.add_location(
        s,
        name=AREA,
        area=_box(WEST, SOUTH, EAST, NORTH),
        by="seed_permian",
        sensors=["EMIT"],
        status="monitored",
    )
    ids, at, looks = {}, {}, {}
    for name, source_type, lon, lat, held in SOURCES:
        ids[name] = repo.add_source(
            s,
            name,
            lon,
            lat,
            event_kind=CH4_PLUME.name,
            source_type=source_type,
            synthetic=True,
        ).id
        at[name] = (lon, lat)
        for look in held.split():
            looks.setdefault(int(look[:-1]), {})[name] = look[-1]

    scenes = [_scene(end, NOT_HELD_DAYS, [at["pad 7"]], NOT_HELD_CLOUD)]
    for days_ago, showed in looks.items():
        west, east = _swath([at[n] for n in showed])
        # the other sources under the swath were cloudy in that scene
        showed |= {n: "x" for n, (lon, _) in at.items() if west < lon < east and n not in showed}
        clear = any(look != "x" for look in showed.values())
        scenes.append(_scene(end, days_ago, [at[n] for n in showed], 20.0 if clear else 70.0))
    repo.upsert_catalog_scenes(s, scenes)

    n_plumes = 0
    for days_ago, showed in sorted(looks.items(), reverse=True):
        t = _time_of(end, days_ago)
        plumes = []
        for name in (n for n, look in showed.items() if look == "p"):
            det = repo.add_detection(
                s,
                kind=CH4_PLUME.name,
                geometry=plume_polygon(*at[name], wind_to_deg=60.0, length_m=900.0),
                origin={"type": "Point", "coordinates": list(at[name])},
                marks={"q_kg_h": 600.0, "q_sigma_kg_h": 180.0, "p": 0.9},
                observed_at=t,
                scene_id=_scene_id(end, days_ago),
                sensor_id=sensor_id,
                source_id=ids[name],
                run_id=ctx.run_id,
            )
            repo.record_verdict(s, det.id, verdict="confirm", analyst="seed_permian")
            plumes.append(det.id)
        n_plumes += len(plumes)
        clear = any(look != "x" for look in showed.values())
        repo.add_looks(
            s,
            location_id=area.id,
            event_kind=CH4_PLUME.name,
            observed_at=t,
            valid_fraction=0.8 if clear else 0.1,
            invalid_reason=None if clear else "cloud",
            detection_limit=DETECTION_LIMIT_KG_H,
            sensor_id=sensor_id,
            scene_id=_scene_id(end, days_ago),
            detection_ids=plumes,
            at_sources={
                ids[n]: (0.0, "cloud") if look == "x" else (1.0, None) for n, look in showed.items()
            },
            run_id=ctx.run_id,
        )

    first, last = (end - timedelta(days=DAYS)).date(), (end - timedelta(days=1)).date()
    (covered,) = (a for a in repo.coverage_areas(s) if a.location_id == area.id)
    repo.record_search(s, covered, "EMIT", first, last)
    rows = count_coverage(s, [covered], first, last)
    ctx.info(f"{len(ids)} sources, {len(scenes)} overpasses, {n_plumes} plumes, {rows} cell-days")
    return {"location": area.id, "sources": ids, "scenes": len(scenes), "rows": rows}


def _box(west: float, south: float, east: float, north: float) -> dict:
    ring = [[west, south], [east, south], [east, north], [west, north], [west, south]]
    return {"type": "Polygon", "coordinates": [ring]}


def _swath(points: list[tuple[float, float]]) -> tuple[float, float]:
    lons = [lon for lon, _ in points]
    return min(lons) - 0.04, max(lons) + 0.04


def _time_of(end: datetime, days_ago: int) -> datetime:
    # an hour before midnight UTC the sun is still up over the Permian, in winter too
    return end - timedelta(days=days_ago, hours=1)


def _scene_id(end: datetime, days_ago: int) -> str:
    return f"synthetic-EMIT-{_time_of(end, days_ago):%Y%m%d}"


def _scene(end: datetime, days_ago: int, points: list[tuple[float, float]], cloud: float) -> dict:
    t = _time_of(end, days_ago)
    west, east = _swath(points)
    return {
        "catalog": "seed_permian",
        "collection": "synthetic",
        "sensor": "EMIT",
        "scene_id": _scene_id(end, days_ago),
        "t_start": t,
        "t_end": t + timedelta(seconds=12),
        "footprint": _box(west, SOUTH - 0.1, east, NORTH + 0.1),
        "scene_cloud": cloud,
    }
