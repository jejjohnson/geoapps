"""The methane steps: the Eye on Methane import, the demos, and the EMIT monitoring steps.

Registered through the ``geoapps.steps`` entry point; needs the ``compute`` extra.

The daily EMIT flow (#8) is these steps around GeoStack's chain:

1. find new EMIT L1B scenes over the monitored locations and run ``plumax.pipelines.EmitPlumes``
   on each (``emit.run_chain``); the daily ``monitor_emit`` step waits on the scene loader
   (jejjohnson/plumax#507) and the scene wind (jejjohnson/plumax#508);
2. ``record_emit_scene``: every look, every plume as predicted, and the lineage, in one transaction;
3. after review, ``attach_sources`` (geoapps-steps, ``kind="ch4_plume"``): confirmed plumes join
   or found sources;
4. ``fit_ch4_persistence``, weekly: each source's π_on into ``monitor.persistence_estimate``.
"""

from geoapps_ch4_plume.steps import demo, emit, eye_on_methane, monitor, permian, persistence  # noqa: F401
