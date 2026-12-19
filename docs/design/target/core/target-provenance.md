# Target: provenance and history

Dec 19, 2026 · \@J. Emmanuel Johnson · target state, shared by every app; consolidates [03](../../03-data-model.md) §3 and §4, [the Explorer](../apps/target-explorer.md), [the Labeller](../apps/target-labeller.md), [Attribution](../apps/target-attribution.md) and [the team table](../apps/target-team-table.md)

Every app answers two questions about anything it shows: where did this come from, and was it true then? This page is the one answer all of them use.

## Every number says where it comes from

Each number an app shows carries one of three badges, and hovering it says what it rests on ([the Explorer](../apps/target-explorer.md), "Where every number comes from").

| Badge | Means | Examples |
|---|---|---|
| held | a fact from our database | scenes held, looks recorded, plumes labelled |
| catalog | a fact about what exists, from catalog metadata, before ingest | scenes over a source, their scene cloud cover, a provider's cloud mask read at the source |
| estimate | a guess about what pixels show or what will happen | a scene not held counted as likely clear, a revisit, overdue, a check the Labeller computes from a model |

When a fact replaces an estimate, the pair is kept, which is how estimates are tuned. The Explorer's coverage, the Labeller's checks and the Watchlist's alert numbers use the same three words.

## History is rows

- **Two clocks.** `valid` says when something was true in the world; `created_at` says when we learned it. "Who operated pad 7 on 14 September?" reads `valid`; "what did we believe on 1 October?" adds `created_at`.
- **A change is a new row.** It closes the old row's `valid` range and opens a new one. This holds for entity links, monitoring status, pipeline promotions ([target-pipelines](target-pipelines.md)) and the team table's cells, which keep the old value, the new one, who, when and why.
- **Nothing signed or predicted is deleted.** A prediction that led to a label is locked; a rejected one stays as a labelled false positive; a retracted verdict closes into the history; a superseded pipeline's records stay, marked superseded. Drafts are the one thing that may be discarded.
- **The database refuses contradictions** it can see (exclusion constraints: one confirmed facility per source at a time, one operator per asset at a time).

## Where a fact came from

- **Imported data** records its `core.dataset` (URL, licence, checksum) and an `xref` per provider record id.
- **An outside claim** is an `assertion` (an inventory, a registry, an analyst), and every entity link names its assertion. When two disagree, both are kept and one is **preferred**, by a person, with a reason ([Attribution](../apps/target-attribution.md), "Inventories that disagree").
- **A computed fact** names its run, and the run names its recipe (pipeline by content hash), model version and pinned data snapshots, so it can be rebuilt ([target-pipelines](target-pipelines.md)).
- **A proposal stores its inputs**: an attribution proposal keeps the wind product, the inventory snapshots and the scale, so a re-attribution is a rerun rather than an argument.
- **A label stores what was seen**: the imagery and views the analyst had open are recorded with the verdict.
- **A spreadsheet import** records the file each value came from.
