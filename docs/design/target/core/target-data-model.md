# Target: data model

Dec 19, 2026 · \@J. Emmanuel Johnson · target state, shared by every app; collects what each app document adds to the tables of [current-data-model](../../current/current-data-model.md); [03](../../03-data-model.md) keeps the reasoning

The schemas stay as they are today (`core`, `ref`, `review`, `attribution`, `monitor`, `notify`, `lineage`), with `analysis` added; a plug-in adds its own. This page lists what each schema gains, and which app asks for it, so that two apps never add the same thing twice. Each line becomes a revision when its app's design is decided; until then it is a proposal.

## The shape of the target

The tables that exist today ([current-data-model](../../current/current-data-model.md), with every column and key) and, beside them, what the app documents propose. Names of proposed tables are placeholders until their revision is written; read the diagram for which object hangs off which.

```mermaid
erDiagram
    ref_sensor |o--o{ review_detection : "sensor_id"
    ref_source |o--o{ review_detection : "source_id"
    review_detection |o--o{ review_label : "detection_id"
    review_detection ||--o{ review_draft_PROPOSED : "detection_id"
    ref_source ||--o{ ref_source_verdict_PROPOSED : "source_id"
    review_detection ||--o| attribution_proposal_PROPOSED : "detection_id"
    attribution_proposal_PROPOSED ||--o{ attribution_candidate_PROPOSED : "proposal_id"
    ref_source |o--o{ attribution_candidate_PROPOSED : "source_id"
    ref_facility |o--o{ attribution_candidate_PROPOSED : "facility_id"
    ref_source ||--o{ attribution_source_facility : "source_id"
    ref_facility ||--o{ attribution_source_facility : "facility_id"
    monitor_location ||--o{ monitor_observation : "location_id"
    ref_source |o--o{ monitor_observation : "source_id (new)"
    ref_source ||--o{ monitor_end_counter_PROPOSED : "source_id"
    ref_sensor ||--o{ monitor_coverage_PROPOSED : "sensor_id"
    ref_source |o--o{ monitor_tasking_request_PROPOSED : "source_id"
    notify_watch ||--o{ notify_watch_rule_PROPOSED : "watch_id"
    monitor_location |o--o{ notify_watch : "target (new)"
    ref_source ||--o{ notify_alert : "source_id (new, one alert per source)"
    notify_alert ||--o{ notify_alert_match_PROPOSED : "alert_id"
    notify_watch_rule_PROPOSED ||--o{ notify_alert_match_PROPOSED : "rule_id"
    notify_alert |o--o{ notify_feedback : "requests"
    lineage_recipe ||--o{ core_production_PROPOSED : "recipe_id"
    ref_source ||--o{ analysis_total_PROPOSED : "source_id"
```

## core

| Adds | For | From |
|---|---|---|
| production rows per stream: version, `valid`, promoted from, by whom, the evidence; superseded marks | promotion | [Lab](../apps/target-lab.md) (#84) |
| a kind-agnostic result envelope, marks per kind (done 19 Dec 2026: `geoapps_core.result.SceneResult`, which the methane kind binds as `PlumeSceneResult`; no table changes) | recording any pipeline's output | Lab (#83) |

## ref

| Adds | For | From |
|---|---|---|
| reference areas (basins, countries, concessions), read-only | regions to look at | Explorer (#95) |
| a source's ladder (proposed, accepted, confirmed) and who decided each rung | sources validated in two rounds | [target-objects](target-objects.md) |

## review

| Adds | For | From |
|---|---|---|
| the ladder on detections and labels (candidate, draft, labelled, confirmed, public) | one lifecycle everywhere | [Labeller](../apps/target-labeller.md) |
| drafts: an analyst's unsigned outline | candidate mode | Labeller |
| redraw reasons; the imagery seen, recorded with a label | credit, provenance | Labeller |
| locked predictions: a label references its prediction and refuses its delete; no delete on predictions | nothing deleted | Labeller |
| sampled patches with no detection, with a reason | finding misses | Labeller |

## attribution

| Adds | For | From |
|---|---|---|
| a plume's proposal: its candidates, their terms and probabilities, the unknown share, its pinned inputs | scoring with the wind, reruns | [Attribution](../apps/target-attribution.md) |
| a preferred flag with a reason on inventory links | inventories that disagree | Attribution |

## monitor

| Adds | For | From |
|---|---|---|
| `observation.source_id` | a look per source under an area | Explorer (#95) |
| points that follow their source; the union of sensors per source | areas and points | Explorer |
| the coverage product: per day, H3 cell and sensor, from catalog rows | coverage statistics | Explorer (#97) |
| estimate/fact pairs | tuning estimates | Explorer (#98) |
| tasking requests, with budgets | the next two weeks | Explorer (#110) |
| staging: checks, promotion, expiry | ingest | Explorer (#107) |
| an end counter on a source, opened by its last plume or a claimed repair | ended and back on | [Watchlist](../apps/target-watchlist.md) |

## notify

| Adds | For | From |
|---|---|---|
| a watch's target (location, drawn area, sources, facility, kind, later an operator), several rules with thresholds, delivery, subscribers | six rules | Watchlist |
| one alert per source, with the watches it matched and their numbers; conditions that hold and resolve | one alert per source | Watchlist |
| per-person seen and mute | the inbox | Watchlist |
| requests with their answers (on `feedback`) | [target-requests](target-requests.md) | Watchlist, Attribution, Labeller |
| an outbox worker's delivery state (exactly once) | email and digests | Watchlist |

## analysis (new)

Totals over a window from a source's events, roll-ups over any set of sources, with their Monte Carlo samples ([03](../../03-data-model.md) §11). Read by Research and the Explorer's statistics.

## Sheets

The team table's history per cell and its suggestions live with each sheet: a core sheet's in a core schema once core sheets become editable, a plug-in's sheets in the plug-in's schema ([the team table](../apps/target-team-table.md)).
