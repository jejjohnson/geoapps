"""The methane steps: the Eye on Methane import, the demo plumes, and the EMIT monitoring steps.

Registered through the ``geoapps.steps`` entry point; needs the ``compute`` extra.

The daily EMIT flow (#8) is these steps around GeoStack's chain:

1. find new EMIT L1B scenes over the monitored locations (``geocatalog`` sources) and run the
   chain on each: waits on ``plumax.pipelines.emit_plumes`` (jejjohnson/plumax#503);
2. ``record_emit_scene``: every look, every plume as predicted, and the lineage, in one transaction;
3. after review, ``attach_sources`` (geoapps-steps, ``kind="ch4_plume"``): confirmed plumes join
   or found sources;
4. weekly, each source's persistence fit into ``monitor.persistence_estimate``: waits on a
   persistence estimator in plumax (jejjohnson/plumax#504).
"""

from geoapps_ch4_plume.steps import demo, mars, monitor  # noqa: F401

# TODO(jejjohnson/plumax#503): register monitor_emit (discover scenes, run emit_plumes, record)
# TODO(jejjohnson/plumax#504): register fit_ch4_persistence (weekly, into monitor.persistence_estimate)
