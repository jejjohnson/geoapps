"""Fitting how often each methane source emits (#8, step 4): π_on from its looks, weekly.

For every source with a validated plume in the period, its looks become one overpass record
(times, valid, detected, Q̂) and ``plumax.population.fit_persistence`` fits π_on with its interval
from all records at once, conditioned on each record's discovery. Only review decides what a look
saw (E4): a look whose plume is still predicted is left out, and a rejected plume is a clear look.
The observation model (POD, false-positive rate, retrieval spread) and the levels are the step's
parameters, so they are part of the model version the estimates are stored under.
"""

import math
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
from pydantic import BaseModel, Field

from geoapps_ch4_plume.kind import CH4_PLUME
from geoapps_db import repo
from geoapps_steps.registry import StepContext, etl

MODEL_KIND = "persistence"


class FitPersistenceParams(BaseModel):
    period_days: float = Field(default=365.0, gt=0, description="The period fitted, ending at end")
    end: datetime | None = Field(default=None, description="End of the period; now when unset")
    levels_kg_h: list[float] = Field(
        default=[100.0, 300.0, 1000.0, 3000.0],
        min_length=1,
        description="The on levels Q_s the rate may take, kg h⁻¹",
    )
    # The observation model. The defaults are plumax's documented example values, not a
    # calibration for EMIT: set them from a POD fit before reading the estimates as final.
    pod_beta_0: float = Field(default=-9.7, description="logit P_d = β₀ + β₁ ln Q")
    pod_beta_1: float = Field(default=1.6, gt=0)
    false_positive_rate: float = Field(default=0.01, gt=0, lt=1)
    retrieval_log_sd: float = Field(default=0.55, gt=0, description="σ_r of ln Q̂ around ln Q")
    false_positive_rate_median_kg_h: float = Field(
        default=800.0, gt=0, description="Median of the rate a false positive reports"
    )
    false_positive_rate_log_sd: float = Field(default=1.2, gt=0)
    min_valid_fraction: float = Field(default=0.5, ge=0, le=1)
    level: float = Field(default=0.9, gt=0, lt=1, description="Probability of the interval")
    num_warmup: int = Field(default=400, ge=1)
    num_samples: int = Field(default=400, ge=1)
    seed: int = 0


def model_hash(params: FitPersistenceParams) -> str:
    """The model version: the fit, plumax's version and every setting that changes the estimate."""
    import plumax
    from pipekit_ops.saving import sha256_hex, stable_json

    settings = params.model_dump(mode="json", exclude={"end", "period_days"})
    return sha256_hex(
        stable_json(
            {
                "fit": "plumax.population.fit_persistence",
                "plumax": plumax.__version__,
                "settings": settings,
            }
        )
    )


def overpass_record(looks: list[dict[str, Any]]) -> dict[str, Any] | None:
    """One source's looks as an overpass record, or None when it cannot be fitted.

    Pending looks are dropped (E4); a validated plume is a detection whatever its look's
    valid fraction, since it saw a plume; the discovery is the first detection.
    """
    looks = [lk for lk in looks if lk["status"] != "predicted"]
    detected = [lk["status"] == "validated" for lk in looks]
    if not any(detected):
        return None
    reported = [(lk["marks"] or {}).get("q_kg_h") for lk in looks]
    if any(hit and q is None for q, hit in zip(reported, detected, strict=True)):
        return None  # a detection without Q̂ has no retrieval term
    rate = [
        float(q) if hit and q is not None else math.nan
        for q, hit in zip(reported, detected, strict=True)
    ]
    t0 = looks[0]["observed_at"]
    return {
        "times": [(lk["observed_at"] - t0).total_seconds() / 86400.0 for lk in looks],
        "valid": [lk["valid"] or hit for lk, hit in zip(looks, detected, strict=True)],
        "detected": detected,
        "rate_kg_h": rate,
        "discovery_index": detected.index(True),
    }


@etl(
    name="fit_ch4_persistence",
    params=FitPersistenceParams,
    writes=("monitor.persistence_estimate", "lineage.model_version"),
    schedule="17 3 * * 1",  # weekly, Monday 03:17 UTC
)
def fit_ch4_persistence(p: FitPersistenceParams, ctx: StepContext) -> dict:
    """Fit π_on of every methane source with a validated plume in the period."""
    import jax
    import jax.numpy as jnp
    from plumax.population import fit_persistence
    from plumax.population.marks import LognormalMark
    from plumax.population.observation import OverpassObservation
    from plumax.population.pod import LogLogisticPOD

    s = ctx.session
    end = p.end or datetime.now(UTC)
    start = end - timedelta(days=p.period_days)
    sources = repo.sources_with_validated(s, kind=CH4_PLUME.name, start=start, end=end)
    records: dict[int, dict[str, Any]] = {}
    skipped: list[int] = []
    for source_id in sources:
        looks = repo.source_looks(
            s, source_id, start=start, end=end, min_valid_fraction=p.min_valid_fraction
        )
        record = overpass_record(looks)
        if record is None:
            skipped.append(source_id)
        else:
            records[source_id] = record
    if not records:
        return {"fitted": 0, "skipped": skipped}

    mark = LognormalMark()
    log_median = math.log(p.false_positive_rate_median_kg_h)

    def rate_density(q):  # g(Q̂), the density of the rate a false positive reports
        return jnp.exp(mark.log_prob(q, mu=log_median, sigma=p.false_positive_rate_log_sd))

    sensor = OverpassObservation(
        pod=LogLogisticPOD(beta_0=p.pod_beta_0, beta_1=p.pod_beta_1),
        false_positive_rate=p.false_positive_rate,
        retrieval_log_sd=p.retrieval_log_sd,
        false_positive_rate_density=rate_density,
    )
    levels = np.asarray(p.levels_kg_h, dtype=float)  # (S,)
    n_max = max(len(r["times"]) for r in records.values())
    n_records = len(records)
    times = np.zeros((n_records, n_max))  # (R, N), days since the record's first look
    obs_probs = np.ones((n_records, n_max, levels.size + 1))  # (R, N, S+1); ones = no look
    mask = np.zeros((n_records, n_max), dtype=bool)
    detected = np.zeros((n_records, n_max), dtype=bool)
    discovery = np.zeros(n_records, dtype=int)
    for i, record in enumerate(records.values()):
        n = len(record["times"])
        times[i, :n] = record["times"]
        times[i, n:] = record["times"][-1]  # padding repeats the last time, so times stay sorted
        obs_probs[i, :n] = np.asarray(
            sensor.obs_probs(levels, record["valid"], record["detected"], record["rate_kg_h"])
        )
        mask[i, :n] = True
        detected[i, :n] = record["detected"]
        discovery[i] = record["discovery_index"]

    fit = fit_persistence(
        times,
        obs_probs,
        mask,
        detected,
        discovery,
        levels_kg_h=levels,
        level=p.level,
        num_warmup=p.num_warmup,
        num_samples=p.num_samples,
        key=jax.random.key(p.seed),
    )
    version = repo.get_or_create_model_version(s, kind=MODEL_KIND, registry_hash=model_hash(p))
    for i, source_id in enumerate(records):
        repo.add_persistence_estimate(
            s,
            source_id=source_id,
            period_start=start,
            period_end=end,
            model_version_id=version.id,
            pi_on=float(fit.pi_on[i]),
            pi_on_lo=float(fit.pi_on_lo[i]),
            pi_on_hi=float(fit.pi_on_hi[i]),
            n_looks=int(fit.n_looks[i]),
            n_valid=int(fit.n_valid[i]),
            run_id=ctx.run_id,
            params={
                "level": fit.level,
                "n_detected": int(fit.n_detected[i]),
                "switch_on_rate_per_day": float(fit.switch_on_rate[i]),
                "switch_off_rate_per_day": float(fit.switch_off_rate[i]),
            },
        )
    ctx.info(f"fitted π_on for {len(records)} sources, skipped {len(skipped)}")
    return {"fitted": len(records), "skipped": skipped, "model_version_id": version.id}
