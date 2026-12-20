# Target: objects and their lifecycle

Dec 19, 2026 · \@J. Emmanuel Johnson · target state, shared by every app; consolidates [the Explorer](../apps/target-explorer.md), [the Labeller](../apps/target-labeller.md), [the Watchlist](../apps/target-watchlist.md) and [Attribution](../apps/target-attribution.md); the ladder and the two rounds for sources were decided on 19 Dec 2026

## The objects

| Object | What it is | Owned by | Table today |
|---|---|---|---|
| monitoring location | an area (a basin: every scene over it) or a point (a buffer around one source) where we ingest scenes, with its sensors and targets | Explorer | `monitor.location` |
| scene | one acquisition of one sensor | Explorer (taken), pipelines (processed) | by `scene_id` on looks and detections |
| look | one scene's view of one source: clear or not, its detection limit, its conditions | pipelines | `monitor.observation` (gains `source_id`) |
| detection (plume) | one snapshot of an event kind in one scene, with its outline and marks | pipelines make it, the Labeller decides it | `review.detection` |
| label | a person's verdict on a detection, anchored to the scene and a shape, not to the detection id | Labeller | `review.label` |
| source | a place that emits, founded by plumes | Attribution | `ref.source` |
| event | a source's run of plumes, with bounds on its start and end | derived from labelled plumes | `monitor.event` |
| facility, asset, organisation | the inventory chain behind a source: facility → asset → operator and governments, each link over time | Attribution (from inventories) | `ref.facility`, `attribution.*` |
| watch, alert | who is told about which sources, and one alert per source with its reasons | Watchlist | `notify.*` |
| pipeline version, stream | a pipeline by content hash, and which version production runs | Lab | `lineage.*`, `core.run.stream` |

A location is not a watch: a location says where we look, a watch says who is told ([the Watchlist](../apps/target-watchlist.md), "Watching is not monitoring").

## The plume's ladder

Every detection climbs one ladder, and its rung is shown with one marker wherever it appears (the queue, candidate mode, the plumes tab, a source's views, the Explorer's layer, an alert).

| Rung | Means | Set by | Reaches |
|---|---|---|---|
| candidate | the model's detection, as made | a pipeline | the queue only |
| draft | an analyst's outline, saved, not signed; theirs alone | one analyst | nothing |
| labelled | one analyst's verdict: as drawn, redrawn with a reason, or not a plume | `repo.record_verdict` | sources, events, totals, watches that count from labelled |
| confirmed | a second analyst agrees, outline within an IoU threshold (on a solo instance, the same person in a separate step, marked self-confirmed: [access](target-access.md)) | a second verdict | everything above, persistence counted for outreach, ready to notify |
| public | published under the kind's publish policy | the kind's policy | public exports |

Today's `predicted` is a candidate and today's `validated` and `rejected` are labelled ([current-data-model](../../current/current-data-model.md)). **The Watchlist counts from confirmed plumes** (decided 19 Dec 2026), so an alert and its persistence rest on plumes two people agreed on; whether a watch may opt in to counting from labelled, to hear earlier, is for the Watchlist's page.

A redraw never overwrites the candidate: both shapes stay, so the model is credited with finding the plume and marked down only on its outline. A retracted verdict closes its label (history kept) and steps the detection down: a confirmed plume whose confirming verdict is retracted is labelled again, and a plume with no verdict left standing is a candidate (#129). Drafts are the one thing that may be discarded.

## The source's ladder

**Sources are validated in two rounds, as plumes are** (decided 19 Dec 2026). A step may propose a source, so finding them stays automatic, but a proposed source reaches nothing downstream until people have decided it.

| Rung | Means | Set by |
|---|---|---|
| proposed | a step (`attach_sources`, Discover) or a person suggests a new source at a plume's origin | a step or anyone |
| accepted | one attributor decides it is a source of its own, or links it to a facility | Attribution |
| confirmed | a second attributor agrees | Attribution |

A plume whose source is only proposed counts in its area's totals but belongs to no source, so it fires no source rule and is not ready to notify. Which rung the Watchlist's new source rule fires on (accepted or confirmed) follows the plume's rule: confirmed. Attribution's page holds the details still open (who may accept, what "agrees" means for a point).

## The links over time

Plume → source is a decision about one plume; source → facility is a decision about one place; facility → asset → operator and governments is a matter of record. Each link carries a `valid` range, so "who operated pad 7 when plume 3920 was seen?" is answered as of the plume's date ([target-provenance](target-provenance.md)).
