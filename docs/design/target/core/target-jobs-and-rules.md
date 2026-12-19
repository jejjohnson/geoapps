# Target: jobs, schedules and rules

Dec 19, 2026 · \@J. Emmanuel Johnson · target state, shared by every app; consolidates workstreams H and K of the design plan, [the Explorer](../apps/target-explorer.md), [the Labeller](../apps/target-labeller.md) and [the Watchlist](../apps/target-watchlist.md)

## Every piece of work is a step, every run is a job

A step is registered with `@etl` and a typed parameter model; a job is a `core.job` row and one Prefect flow run, whoever starts it (a schedule, a button in an app, a notebook, another step). This is already true ([current-pipeline](../../current/current-pipeline.md)); the target adds who may start what ([target-access](target-access.md)) and these kinds of work:

| Work | Triggered by | Writes to | App |
|---|---|---|---|
| monitoring: every sensor with a reader, over every monitored location | a schedule per sensor | production | Explorer sets it, every app reads it |
| backfill, newest first, within a budget | a person (approval above the budget) | production | Explorer |
| staging and promotion of ingested scenes, expiry after 14 days | ingest | `monitor` | Explorer |
| reprocessing after a promotion (shadow, backfill) | a promotion | shadow, then production | Lab |
| label carry-over (rematch after reprocessing) | a reprocessing | `review` | Labeller |
| attribution proposals, scored with the wind | a plume labelled | `attribution` | Attribution |
| persistence, end counters, overdue | after each monitoring run; daily | `monitor`, `notify` | Watchlist |
| preview (a warm worker, a window, a cache by hash) | the Lab, the Explorer | cache | Lab, Explorer |
| what-ifs and pipeline runs | a person | sandbox | Lab, Research |
| delivery: email at once, a daily digest | the outbox | outside | Watchlist |

## Rules: event rules and state rules

A rule that fires on something happening (a plume labelled, a source confirmed, an end, a return) is an **event rule**, evaluated inside the transaction that caused it, as alerts are today in `record_verdict`. A rule that holds over time (persistent, overdue) is a **state rule**, evaluated by a step after each monitoring run and once a day, because time alone can make it true. Rules are pure functions in `geoapps-core`; the steps and transactions only call them ([the Watchlist](../apps/target-watchlist.md), "Six rules").

## Delivery

Outbound messages go through `notify.outbox`, delivered exactly once by a worker. Outreach to operators and governments is a plug-in's action, open only on an alert that is ready to notify ([target-plug-ins](target-plug-ins.md)).
