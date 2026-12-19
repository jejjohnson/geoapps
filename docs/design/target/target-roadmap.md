# Target: roadmap

Dec 19, 2026 · \@J. Emmanuel Johnson · collects the phasing and open questions of the app pages; each app page is the source, and wins where they differ

Each app page phases its own work. This page puts them side by side, says which phases wait on another app's, and counts what is still open, so the order of the whole can be read in one place.

## Where each app stands

| App | Phase | Status | Tracked in | Phases | Open questions |
|---|---|---|---|---|---|
| [Explorer](apps/target-explorer.md) | 0 · Explore | decided in review | #94 | 8: locations, coverage, now, search, ingest, Discover, tasking, filters and planner | 4 ("Still open") |
| [Labeller](apps/target-labeller.md) | 1 · Reference | draft in review | no issues yet | 8: lifecycle, evidence, candidate mode, verdicts, inbox, catalogue, quality, carry-over | 18 (question 4 in part decided) |
| [Lab](apps/target-lab.md) | 2 · Learn | decided in review | #82 | 5: contracts, Build, nesting and joins, Compare and Promote, EnMAP | 6 |
| [Watchlist](apps/target-watchlist.md) | 3 · Monitor | draft in review | no issues yet | 7: alerts that say why, targets, state rules, ended, Sites, delivery, ready to notify | 16 (question 1 decided) |
| [Attribution](apps/target-attribution.md) | 4 · Attribute | draft in review | no issues yet | 6: proposals that wait, requests, a source over time, inventories, organisations, coarse plumes | 15 (question 2 decided) |
| [Research](apps/target-research.md) | 5 · Analyse | not designed | | | |
| [Team table](apps/target-team-table.md) | | draft in review | no issues yet | 5: read-only sheets, editing, suggestions, import, the MARS sheets | 12 |

## What waits on what

The phases below wait on a phase of another app; everything else can move on its own. This order is proposed from the app pages' own dependencies, not decided.

```mermaid
flowchart LR
  LAB1[Lab 1: contracts] --> LAB2[Lab 2: Build]
  LAB1 --> EXP2[Explorer 2: coverage]
  EXP1[Explorer 1: looks per source] --> W3[Watchlist 3: state rules]
  EXP3[Explorer 3: overdue] --> W3
  L1[Labeller 1: the ladder] --> W1[Watchlist 1: alerts that say why]
  L1 --> A1[Attribution 1: proposals that wait]
  L4[Labeller 4: second opinions] --> W1
  A1 --> W1
  A2[Attribution 2: requests] --> W1
  A3[Attribution 3: a source over time] --> W7[Watchlist 7: ready to notify]
  W7 --> T5[Team table 5: the MARS sheets]
  L8[Labeller 8: carry-over] --> LAB4[Lab 4: Compare and Promote]
```

The first three to start, since most of the rest waits on them, are the Lab's contracts, the Labeller's ladder (decided 19 Dec 2026) and the Explorer's looks per source.

## Open across apps

- How many plug-in contributions there are ([plug-ins](core/target-plug-ins.md)).
- Whether a dismissed alert is a request to the owning app, as recommended ([requests](core/target-requests.md)).
- What a one-person instance does with the two-person rules ([access](core/target-access.md)).
- One source page or three ([Watchlist](apps/target-watchlist.md), open question 14).
