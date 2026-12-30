"""The methane plume kind: what a plume detection measures and how plumes join (workstream L).

Registered through the ``geoapps.kinds`` entry point, so the core, the database
layer and the API learn it without importing it by name.
"""

from pydantic import BaseModel, Field

from geoapps_core import EventKind, Size, register_kind


class PlumeMarks(BaseModel):
    """What one trace-gas plume detection measures.

    A plume can be detected before it is quantified, so the flux is optional;
    an unquantified plume ranks as one of the typical flux in the queue.
    """

    q_kg_h: float | None = Field(default=None, ge=0, description="Flux estimate Q̂, kg h⁻¹")
    q_sigma_kg_h: float | None = Field(
        default=None, ge=0, description="Flux uncertainty σ_Q, kg h⁻¹"
    )
    p: float = Field(ge=0, le=1, description="Calibrated probability the plume is real")
    viability: float = Field(default=1.0, ge=0, le=1, description="Scene viability v_d")
    wind_u_m_s: float | None = Field(default=None, description="Eastward wind u₁₀, m s⁻¹")
    wind_v_m_s: float | None = Field(default=None, description="Northward wind v₁₀, m s⁻¹")
    wind_speed_m_s: float | None = Field(default=None, ge=0, description="Wind speed |u₁₀|, m s⁻¹")
    total_emission_t: float | None = Field(
        default=None, ge=0, description="Total mass of a transient event, t"
    )
    total_emission_sigma_t: float | None = Field(
        default=None, ge=0, description="Its uncertainty, t"
    )


CH4_PLUME = register_kind(
    EventKind(
        name="ch4_plume",
        title="Methane plume",
        geometry="Polygon",
        marks=PlumeMarks,
        link="same_source",
        entities=("source", "facility", "asset", "operator", "government"),
        size=Size(
            mark="q_kg_h", name="Flux", unit="kg/h", typical=100.0, sigma_mark="q_sigma_kg_h"
        ),
        # in the gap between the imaging spectrometers and Sentinel-2 and Landsat: over the MARS
        # plumes of December 2026, EMIT reaches 586 kg/h and Sentinel-2 982
        fine_below=750.0,
    )
)
