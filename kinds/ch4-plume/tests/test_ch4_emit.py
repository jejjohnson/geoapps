"""GeoStack's chain recorded (#8): ``EmitPlumes`` on a toy scene into looks, plumes and lineage,
and the weekly persistence fit into ``monitor.persistence_estimate``.

The scene is hand-built (illustrative, not an EMIT granule): 9 bands across methane's 2.3 µm band
on a 10 m UTM grid, radiance from radtrax's forward model on synthetic opacity tables, and a plume
implanted through the unit absorption target (ln L = ln L₀ + t ΔX). The database tests need
GEOAPPS_TEST_DATABASE_URL.
"""

import functools
import os
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from geoapps_ch4_plume.scene import SnapshotRef
from geoapps_ch4_plume.steps.persistence import FitPersistenceParams, model_hash, overpass_record
from geoapps_db.testing import reset_database

URL = os.environ.get("GEOAPPS_TEST_DATABASE_URL")
T0 = datetime(2026, 9, 1, 17, 5, tzinfo=UTC)
CRS = "EPSG:32629"
TRANSFORM = (10.0, 0.0, 500_000.0, 0.0, -10.0, 4_000_000.0)  # a, b, c, d, e, f
SIZE = 48
CENTERS_NM = np.arange(2296.0, 2357.0, 7.5)  # (9,)
WIND = {"form": "linear", "slope": 0.33, "intercept": 0.45, "source": "test"}


@pytest.fixture()
def db(monkeypatch):
    if not URL:
        pytest.skip("set GEOAPPS_TEST_DATABASE_URL to run database tests")
    reset_database(URL)
    monkeypatch.setenv("GEOAPPS_DATABASE_URL", URL)
    from geoapps_db.session import get_engine

    get_engine.cache_clear()
    yield URL
    get_engine.cache_clear()


# ── the toy scene ───────────────────────────────────────────────────────────
@functools.cache
def _model_and_state():
    import jax

    jax.config.update("jax_enable_x64", True)  # radtrax's spectroscopy runs in float64
    import radtrax
    from radtrax.atmosphere import afgl_us_standard
    from radtrax.instrument import GaussianInstrument
    from radtrax.solvers import BeerLambert
    from radtrax.spectroscopy import TableOpacity
    from radtrax.spectroscopy.synthetic import NU_CM, synthetic_table

    opacity = TableOpacity.from_datasets(
        {"CH4": synthetic_table(seed=0), "H2O": synthetic_table(seed=1)}
    )
    instrument = GaussianInstrument(NU_CM, CENTERS_NM, np.full(CENTERS_NM.size, 8.5))
    model = radtrax.ForwardModel(opacity, BeerLambert(), instrument)
    return model, afgl_us_standard(z_top_km=20.0, gases=["CH4", "H2O"])


def _box(row0: int, row1: int, col0: int, col1: int) -> dict:
    """A GeoJSON box (lon, lat) over pixel rows and columns of the toy grid."""
    import pyproj

    a, b, c, d, e, f = TRANSFORM
    to_lonlat = pyproj.Transformer.from_crs(CRS, "EPSG:4326", always_xy=True)
    corners = [(row0, col0), (row0, col1), (row1, col1), (row1, col0), (row0, col0)]
    ring = [list(to_lonlat.transform(a * cc + b * r + c, d * cc + e * r + f)) for r, cc in corners]
    return {"type": "Polygon", "coordinates": [ring]}


def prepared_scene():
    import radtrax
    import rasterio
    from geoarray import GeoArray
    from radtrax.atmosphere import ViewingGeometry
    from radtrax.surface import Lambertian

    from geoapps_ch4_plume.steps.emit import PreparedScene

    model, state = _model_and_state()
    geometry = ViewingGeometry.from_angles(35.0, 10.0)
    y0 = np.asarray(model(state, Lambertian(1.0), geometry))  # (9,)
    t = np.asarray(radtrax.unit_absorption_target(model, state, Lambertian(1.0), geometry))  # (9,)
    rng = np.random.default_rng(0)
    ii, jj = np.mgrid[:SIZE, :SIZE]
    sigma = 1.5 + 0.2 * np.clip(jj - 12, 0, None)
    delta_x = np.where(
        jj >= 12, 0.3 * np.exp(-((ii - 24) ** 2) / (2 * sigma**2)) * 1.5 / sigma, 0.0
    )
    albedo = 0.25 + 0.05 * rng.standard_normal((SIZE, SIZE))
    log_radiance = np.log(albedo[None] * y0[:, None, None]) + t[:, None, None] * delta_x[None]
    radiance = np.exp(log_radiance) * (1 + rng.standard_normal(log_radiance.shape) / 300)
    cube = GeoArray(
        radiance,
        transform=rasterio.Affine(*TRANSFORM),
        crs=CRS,
        fill_value=None,
        attrs={"wavelengths": CENTERS_NM.tolist()},
        dims=("band", "y", "x"),
    )
    return PreparedScene(
        scene_id="EMIT_L1B_RAD_001_20260901T170512_TOY",
        observed_at=T0,
        cube=cube,
        geometry=geometry,
        wind_u_m_s=3.0,
        wind_v_m_s=0.0,
        scene=SnapshotRef(repo="memory://emit-scenes", snapshot_id="SNAP-L1B", group="TOY"),
    )


def chain():
    from plumax.pipelines import EmitPlumes

    model, state = _model_and_state()
    return EmitPlumes(model=model, atmosphere=state, wind_calibration=WIND)


# ── the chain, recorded ─────────────────────────────────────────────────────
def test_s2_chain_output_is_recorded_as_looks_and_predicted_plumes(db):
    """The plume lands as predicted in its area; a clear area is a clear look; an area the
    scene misses is not a look; a rerun of the same recipe records nothing twice."""
    from geoapps_ch4_plume.steps.emit import run_chain
    from geoapps_db import repo, session_scope
    from geoapps_db.models import Detection, Observation
    from geoapps_steps.registry import StepContext

    with session_scope() as s:
        plume, clear, away = (
            repo.add_location(s, name=name, area=area, by="eman", status="monitored").id
            for name, area in (
                ("pad A", _box(16, 32, 8, 30)),
                ("pad B", _box(2, 12, 2, 12)),
                ("pad C", _box(400, 410, 400, 410)),
            )
        )
    prepared, emit = prepared_scene(), chain()
    with session_scope() as s:
        run = repo.start_run(s, etl="test", versions={})
        result = run_chain(StepContext(session=s, run_id=run.id), emit, prepared)
    assert result["detections"] == 1
    with session_scope() as s:
        dets = s.query(Detection).all()
        assert [d.status for d in dets] == ["predicted"]
        assert dets[0].marks["q_kg_h"] > 0
        looks = {o.location_id: o for o in s.query(Observation).all()}
        assert set(looks) == {plume, clear}  # pad C is outside the scene
        assert looks[plume].detection_id == dets[0].id
        assert looks[clear].detection_id is None and looks[clear].invalid_reason is None
        assert away not in looks
        lineage = repo.detection_lineage(s, dets[0].id)
        assert lineage["recipe_hash"] == emit.hashes().h_chain
    with session_scope() as s:
        run = repo.start_run(s, etl="test", versions={})
        again = run_chain(StepContext(session=s, run_id=run.id), emit, prepared)
    assert again["unchanged"] is True


# ── the persistence fit ─────────────────────────────────────────────────────
def _look(day: float, status: str | None, *, valid: bool = True, q: float | None = 900.0) -> dict:
    return {
        "observed_at": T0 + timedelta(days=day),
        "valid": valid,
        "status": status,
        "marks": {"q_kg_h": q} if status else None,
    }


def test_overpass_record_follows_review():
    """Pending plumes are left out (E4), rejected ones are clear looks, the discovery is the
    first confirmed one, and a confirmed plume without Q̂ cannot be fitted."""
    record = overpass_record(
        [_look(0, None), _look(16, "rejected"), _look(32, "predicted"), _look(48, "validated")]
    )
    assert record["times"] == [0.0, 16.0, 48.0]
    assert record["detected"] == [False, False, True]
    assert record["discovery_index"] == 2
    assert record["rate_kg_h"][2] == 900.0 and np.isnan(record["rate_kg_h"][0])
    assert overpass_record([_look(0, None), _look(5, "predicted")]) is None
    assert overpass_record([_look(0, "validated", q=None)]) is None


def test_model_version_moves_with_the_observation_model_not_the_period():
    base = FitPersistenceParams()
    assert model_hash(base) == model_hash(FitPersistenceParams(period_days=30))
    assert model_hash(base) != model_hash(FitPersistenceParams(pod_beta_0=-8.0))


def test_fit_ch4_persistence_stores_one_estimate_per_source(db):
    """A source seen on and off over a year gets π_on with its interval under one model version;
    a source whose only plume is still predicted gets none."""
    from geoapps_db import repo, session_scope
    from geoapps_steps.jobs import run_job, submit

    with session_scope() as s:
        sensor = repo.upsert_sensor(s, "EMIT (NASA)")
        on_off = repo.add_source(s, "pad A", -103.6, 31.9, event_kind="ch4_plume").id
        pending = repo.add_source(s, "pad B", -103.4, 31.9, event_kind="ch4_plume").id
        for source_id, lon, statuses in (
            (on_off, -103.6, ["validated", None, "validated", None, None, "rejected", None]),
            (pending, -103.4, ["predicted", None, None]),
        ):
            area = _square(lon, 31.9)
            loc = repo.add_location(
                s,
                name=f"s{source_id}",
                area=area,
                by="eman",
                status="monitored",
                source_id=source_id,
            )
            for k, status in enumerate(statuses):
                when = T0 + timedelta(days=16 * k)
                det_id = None
                if status:
                    det = repo.add_detection(
                        s,
                        kind="ch4_plume",
                        geometry=area,
                        marks={"q_kg_h": 900.0, "p": 0.9},
                        observed_at=when,
                        sensor_id=sensor,
                        scene_id=f"S{k}",
                        source_id=source_id,
                    )
                    det_id = det.id
                    if status != "predicted":
                        verdict = "confirm" if status == "validated" else "reject"
                        repo.record_verdict(s, det.id, verdict=verdict, analyst="eman")
                repo.add_observation(
                    s,
                    location_id=loc.id,
                    observed_at=when,
                    valid_fraction=0.9,
                    sensor_id=sensor,
                    detection_id=det_id,
                )
    end = T0 + timedelta(days=200)
    job = run_job(
        submit(
            "fit_ch4_persistence",
            {"end": end.isoformat(), "num_warmup": 100, "num_samples": 100},
        )
    )
    assert job["state"] == "done", job["error"]
    assert job["result"]["fitted"] == 1
    with session_scope() as s:
        [estimate] = repo.persistence_estimates(s, on_off)
        assert 0 < estimate["pi_on_lo"] <= estimate["pi_on"] <= estimate["pi_on_hi"] < 1
        assert estimate["n_looks"] == 7 and estimate["n_valid"] == 7
        assert repo.persistence_estimates(s, pending) == []


def _square(lon: float, lat: float, half: float = 0.01) -> dict:
    ring = [
        [lon - half, lat - half],
        [lon + half, lat - half],
        [lon + half, lat + half],
        [lon - half, lat + half],
        [lon - half, lat - half],
    ]
    return {"type": "Polygon", "coordinates": [ring]}
