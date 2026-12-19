# Target: principles

Dec 19, 2026 · \@J. Emmanuel Johnson · target state, shared by every app; consolidates the app documents 07 to 12 and the design plan's ownership rules

geoapps is six apps over one database, one per phase of the [methane campaign](https://jejjohnson.github.io/geoknowledge/campaign-methane), and a team table beside them. This page is what all of them obey; the other core pages say how, and each app page says only what is particular to it.

## Six apps, one decision each

Every app owns one kind of decision and only reads the others'. When it disagrees with another app's decision, it sends a request there ([target-requests](target-requests.md)); it never edits another app's rows.

| App | Phase | Decides | Never decides |
|---|---|---|---|
| Explorer | 0 · Explore | where we look: monitoring locations, which sensors, which scenes we take | whether a plume is real |
| Labeller | 1 · Reference | whether a plume is real and what its outline is | whose it is |
| Lab | 2 · Learn | which pipeline version production runs on a stream | any one plume |
| Watchlist | 3 · Monitor | who is told about what, and when | anything about a plume or a source |
| Attribution | 4 · Attribute | which source a plume came from, which facility a source sits on, which inventory to prefer | whether a plume is real |
| Research | 5 · Analyse | nothing downstream: scratch and sandbox streams only | anything production reads |
| Team table | | the cells of a sheet, under the rules the backend declares | the core facts it reads (plumes, sources, operators) |

The Lab's name is "the Lab" (the design plan's "Model lab" became it when it grew from models to pipelines, [07](../../07-workbench-and-lab.md)).

## The decision chain

A plume passes through the apps in one order, and each step reads only what the one before has decided.

```mermaid
flowchart LR
  E[Explorer: scenes we take] --> P[pipelines: candidates]
  P --> L[Labeller: labelled, confirmed]
  L --> A[Attribution: source, facility, operator on the day]
  A --> W[Watchlist: alerts, ready to notify]
  W --> O[outreach, a plug-in]
  L -. label sets .-> Lab[Lab: promote a version]
  Lab -. production .-> P
```

## Rules every app keeps

1. **One writer.** Only `geoapps_db.repo` writes; a plug-in writes only its own schema.
2. **Nothing predicted goes downstream.** Only a labelled plume reaches sources, events, alerts and totals; only a confirmed one reaches outreach and public exports ([target-objects](target-objects.md)).
3. **History is rows.** A fact that changes closes its `valid` range and opens a new row; nothing a person signed or a model predicted is deleted ([target-provenance](target-provenance.md)).
4. **Every number says where it comes from**: held, catalog or estimate ([target-provenance](target-provenance.md)).
5. **Ask, don't edit.** A disagreement with another app's decision is a request to that app ([target-requests](target-requests.md)).
6. **Production and sandbox stay apart.** Only a promoted pipeline's records reach the queue, alerts, events and exports ([target-pipelines](target-pipelines.md)).
7. **Kinds plug in.** Core code never branches on a kind's name ([target-kinds](target-kinds.md)).
8. **The API runs no JAX.** Heavy work is a step, run as a job ([target-jobs-and-rules](target-jobs-and-rules.md)).

## The running example

Every app page tells its part of one story, in the Permian Basin, so the pages can be read against each other: pad 7 (persistent, changed operator on 1 November, its plume 4102 labelled but not yet confirmed), pad 9 (whose plume of 22 November the old nearest-source rule put on the wrong pad), plume 4103 (labelled, explained by no known source, waiting at Attribution), gas plant 6 (confirmed, attributed, notified on 28 October, repair claimed on 6 November) and compressor station 12 (overdue). An app page that needs a new actor adds it here.
