"""The kind-agnostic steps, then every installed kind's steps (the ``geoapps.steps`` entry point)."""

from importlib.metadata import entry_points

from geoapps_steps.steps import areas, coverage, importer, overdue, sources  # noqa: F401

for _ep in entry_points(group="geoapps.steps"):
    _ep.load()
