"""geoapps-ch4-plume: the methane plume event kind (workstream L).

``kind`` registers the kind and needs only geoapps-core, so the API can load it;
``steps`` registers the kind's steps and needs the ``compute`` extra.
"""

from geoapps_ch4_plume.kind import CH4_PLUME, PlumeMarks

__all__ = ["CH4_PLUME", "PlumeMarks"]
