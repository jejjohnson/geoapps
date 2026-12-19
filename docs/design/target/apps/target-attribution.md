# Attribution: whose plume, and who was responsible on the day

Dec 18, 2026 · \@J. Emmanuel Johnson · draft in review: the design below has been shaped in review, but its open questions are not decided yet and no issues are filed

> **Moved 19 Dec 2026** from `docs/design/11-attribution.md` into the target state's app pages ([design index](../../design-index.md)). The design itself is unchanged; what it shares with the other apps is now in the [core](../core/target-principles.md), which wins where the two differ, and "Where this leaves the other documents" became "Adds to core".

## In short

- **Three links, three questions.** Which source did this plume come from; which facility does that source sit on; and who operated that facility, and which governments answer for it, on the day of the plume. The first is a decision about one plume, the second about one place, and the third is a matter of record, each link true over a time range.
- **Attribution comes between the Labeller and the Watchlist.** A plume reaches it once it is labelled; the Watchlist reads what it decides. A new source is founded here, by a person, not by a step, and that decision is what fires the Watchlist's new source rule.
- **The step proposes, and attaches only what is clear.** Each labelled plume gets its candidates scored by distance and wind. When one known source takes most of the probability (0.8, as drawn) the plume joins it; everything else waits in the queue. Today's step joins the nearest source within 500 m, which put pad 9's plume of 22 November on pad 9 when the wind says pad 7.
- **One queue, ordered by what it holds up.** Plumes no source explains, requests from the Watchlist ("not this source"), and inventories that disagree about an operator, with what each one blocks (an alert, outreach) shown beside it.
- **A decision page with the map and the numbers.** The plume's origin, the wind at the overpass, every candidate source and facility within the search radius, each with its distance, its angle off the wind and its probability, and the share left to an unknown source; and before you confirm, what the decision will change downstream.
- **A source over time.** Its chain from facility to asset, operator and governments, with an "as of" date, so a plume of October answers to the operator of October. Pad 7 changed hands on 1 November, and its record reads differently on either side.
- **Inventories disagree, and both are kept.** Every link carries its provenance (an inventory, a registry, an analyst); when two disagree, both stay and one is preferred, by a person, with a reason.

**The mockup.** [The interactive review page](https://jejjohnson.github.io/geoapps/mockups/11-attribution-review.html) is the page this design was shaped on, with its reasoning and open questions as they stood. [The mockup](https://jejjohnson.github.io/geoapps/mockups/11-attribution-app.html) is the app alone, and it is embedded under "The mockup" below. Both are kept in `docs/design/mockups/` (`11-attribution-review.html` and `11-attribution-app.html`) and open in a browser with no build. Where either differs from this document, this document wins.

## The mockup

```{iframe} https://jejjohnson.github.io/geoapps/mockups/11-attribution-app.html
:width: 100%
:title: The Attribution mockup
```

[Open the mockup full screen](https://jejjohnson.github.io/geoapps/mockups/11-attribution-app.html).

- **Queue.** One card per item, marked by its kind (no source explains it, review requested, inventories disagree), with its evidence, the most likely candidate and its probability, and what it holds up; Open goes to the decision page. Under the cards, what was decided this morning, and a fold listing the plumes the step attached on its own.
- **Decide,** a page with no tab of its own. For a plume: a map of its surroundings zoomed to its candidates (the outline downwind of its origin, the wind at the overpass, squares for inventory facilities with no source, circles for known sources, each joined to the origin), the request that brought it here if there is one, the candidates as rows (distance, angle off the wind, the two terms of the weight, the probability as a bar) with the unknown share last, four answers, a reason when the answer needs one, what the answer would change, Confirm, and "The origin looks wrong: ask the Labeller". For a disagreement: the two inventories side by side, Prefer (the registry, OGIM, or neither, to record by hand), a reason and what it would change.
- **Source.** A source picker; counting from labelled or confirmed; an "as of" slider; the chain as cards (source, facility, asset, operator with every inventory's claim and which is preferred, governments) beside a timeline of the same links as bars with the plumes on top, coloured by the operator on their day; the record per operator (plumes in clear looks, persistence, the time-averaged flux); the inventories' note; links to the same source in the Labeller, the Watchlist and the Explorer.
- **Organisations.** Operators and governments as chips; for one, the sources it answered for, as what, from and to when, with provenance, and the plumes that answered to it on their day; beside it, "Record a change of operator" (the facility, the new operator, the date, a source and reason), which says what range it closes before it records.

The facilities, organisations, inventories and plumes in the mockup are illustrative; the probabilities follow the formula below, and the persistence follows the Watchlist's.

## Why

Attribution today is one panel of about 200 lines (`web/packages/shell/src/apps/attribute/SourcePanel.tsx`) over two routes of its own (`geoapps_api/routers/attribute.py`) and the shared reference routes. It shows a source's history (its detections' fluxes over time and its events), proposes the facilities within a radius, scored by distance and by the wind of the source's latest detection (`repo.propose_source_facilities`, on `geoapps_core.attribution`, tested as F1), and records Confirm or Reject with a date the link is valid from. Who answers for a source on a date is a query (`repo.who_for_source`, from facility to asset, operator, owners and governments, tested as A2 and A3), and organisations and assets are imported, not edited.

The first link, from a plume to its source, has no app at all. The step `attach_sources` joins each validated plume to the nearest known source within 500 m, and when there is none it founds a new source at the plume and proposes a watch area around it. Nobody looks at either choice, the wind plays no part in it, and the founding happens before any person has said whose the plume is.

## Where it sits

Attribution is phase 4 of the methane campaign, and in the order of decisions it sits between the Labeller and the Watchlist. The Labeller decides that a plume is real; Attribution decides whose it is; the Watchlist tells people and follows the source; and outreach, a plug-in's, takes it outside once the evidence has been checked twice. The Watchlist's draft ([`target-watchlist.md`](target-watchlist.md)) already leans on this: a plume no source explains waits here, the new source rule fires on a decision made here, "not this source" is a request made to here, and "source attributed" is one of the checks before an alert is ready to notify.

It answers three questions, and they are different kinds of question. **Which source did this plume come from?** is a judgement about one plume, made from its origin, the wind and the places nearby. **Which facility does this source sit on?** is a judgement about one place, made once and revisited rarely. **Who operated that facility on the day, and which governments answer for it?** is a matter of record, taken from inventories and registries, true over a time range and changed by new rows rather than edits.

```mermaid
flowchart LR
  P["plume<br/>(labelled)"] -->|"1 · which source?<br/>a judgement"| S["source"]
  S -->|"2 · which facility?<br/>a judgement"| F["facility"]
  F -->|"3 · on the day<br/>a record"| A["asset"]
  A --> O["operator, owners"]
  A --> G["governments"]
  F -.-> G
```

## The running example

The same morning, at 09:00 on 29 November, after the Watchlist. Three things are in the queue. Plume 4103 (650 ± 260 kg/h, EMIT, 28 November, labelled by AR) has no known source within 500 m; the nearest facility with a history is pad 14, 1.4 km away. Plume 3920 (240 ± 90 kg/h, 22 November) was joined to pad 9 by the step, and AR asked from the Watchlist for it to be reviewed, because it lines up with pad 7's flare stack upwind. And gas plant 2's operator is in dispute: the OGIM inventory, from a June snapshot, says Operator C, while the state registry says Operator D since 1 October.

## Scoring the candidates

For a plume with origin $o$, seen at time $t$ with the wind at the overpass blowing toward the bearing $\varphi$, each candidate $j$ (a known source, or a facility with no source yet) within the search radius sits at a distance $d_j$ from $o$, with $\theta_j$ the bearing from it to $o$. A good candidate is close and upwind, so its weight is

$$
w_j = \exp\left(-\frac{d_j^2}{2 \ell^2}\right) \left(\frac{1 + \cos(\theta_j - \varphi)}{2}\right)^{\kappa}
$$

and its probability is

$$
p(j \mid \mathrm{plume}) = \frac{w_j}{w_0 + \sum_k w_k}
$$

where $\ell$ is a length scale in metres, $\kappa$ sets how sharply a candidate off the wind is penalised, and $w_0$ is the weight of an unknown source, so $1 - \sum_j p_j$ is the chance that the plume came from somewhere we have no record of. Intuitively, the probability goes to what is near and upwind, and a plume with nothing near keeps most of it for "unknown". These are the design plan's weights (stage 3), already in `geoapps_core.attribution`, with $\ell$ and the radius scaled to the sensor's pixels (for EMIT's 60 m pixels, $\ell = 500$ m and a radius of 2 km, with $\kappa = 4$ and $w_0 = 0.05$).

For plume 4103 the candidates are pad 14, 1.4 km away and 28° off the wind, and well W-311, a facility in the OGIM inventory with no plume history, 320 m away and 8° off the wind. The well takes 0.92, pad 14 takes 0.02, and an unknown source 0.06. For plume 3920 the step's rule (the nearest source within 500 m) chose pad 9, 380 m from the origin; but pad 9 is 70° off the wind, and pad 7, 600 m away, is 5° off it, so the wind gives pad 7 0.71, pad 9 0.22 and an unknown source 0.07. The nearest source is not always the one upwind, which is why the first link needs the wind as much as the second.

## What the step decides, and what waits

The step keeps its job of proposing, and loses the job of deciding anything that needs a person. For every labelled plume it scores the candidates as above and stores the proposal with its inputs (the wind product, the inventory snapshots, the scale), so a later re-attribution is a rerun rather than an argument (F2). It attaches the plume to a known source only when that source takes at least 0.8 of the probability (as drawn); everything else goes to the queue, and nothing is founded. A plume that waits is still labelled and still counts in totals for its area, but it belongs to no source, so it fires no source rule and is not ready to notify.

## Deciding a plume

A plume in the queue opens on a decision page. On the left is a map of the plume's surroundings (its outline and origin, an arrow for the wind at the overpass, and every candidate within the search radius, each with a line to the origin); on the right the candidates as rows, with their distance, their angle off the wind, the two terms of their weight and their probability, and the unknown share at the bottom. There are four answers:

- **This source:** the plume joins a known source.
- **A new source at this facility:** a source is founded at the plume's origin, linked to a facility that had none (well W-311 for plume 4103). Its founding plume does not count for its persistence ([data model](../../03-data-model.md), §7).
- **A new source, facility not known:** founded with no facility, which leaves it unable to be notified until one is linked.
- **Can't tell:** the plume stays without a source, with a reason (two candidates too close to call, an origin too uncertain), and can be asked about again.

Before you confirm, the page says what the decision will change: the source a plume joins and how its persistence moves, the alerts that move with it in the Watchlist, a new point location the Explorer will propose, the operator and governments the plume will answer to. Moving plume 3920 to pad 7 makes pad 7 7 plumes in 11 clear looks ($\Pr(P > 0.4)$ from 0.90 to 0.94) and pad 9 none in 6 (the same scene saw pad 9 with nothing coming from it), and moves the Watchlist's alert of 22 November with it. When the origin itself looks wrong (an outline cut short puts it in the wrong place), the page asks the Labeller to redraw rather than attributing a bad origin.

## A source over time

A source's page holds the chain from the source up, each link as a bar over time: the facility it sits on, the asset (the government's reporting unit, a lease or a licence) the facility belongs to, the operator and owners of that asset, and the governments that answer for it, directly or through the asset. Its plumes sit on the same time axis, so the question "who was responsible for this plume?" is answered by reading straight up from the plume. An "as of" control moves the whole chain to a date.

Pad 7 changed hands. The state registry has Operator A until 31 October and Operator B from 1 November, so its plumes of 21 September and 4 October answer to A and the four since 1 November to B (4102 included). The record reads differently on either side: counting labelled plumes, 2 plumes in 5 clear looks under A and 4 in 5 under B. Nothing about the source changed, but outreach about 4102 goes to B, and a team that told A in October would want to know that the pad has a new operator before writing again.

## Inventories that disagree

The facts in the third link come from outside: OGIM's global inventory, national and state registries, a company's own list, an analyst's note. They disagree, and they go stale at different speeds. Every link keeps its provenance (the inventory and its snapshot, or the analyst and the date), and when two inventories disagree both links are kept and one is marked preferred, by a person, with a reason, as the design plan asks (F3). For pad 7 the registry is preferred over OGIM's June snapshot, which still names Operator A. Gas plant 2 is in the queue because nobody has chosen yet: OGIM says Operator C, the registry says Operator D since 1 October, and until someone prefers one, the gas plant has no operator to notify.

## Requests, in and out

Attribution answers requests and makes them. From the Watchlist comes "not this source" (pad 9's plume, asked by AR), which reopens the plume's link here with the request beside it; the answer goes back as feedback, and the Watchlist's alert follows it. To the Labeller goes "the origin looks wrong", since a plume's origin comes from its outline. Neither app edits the other's rows: each asks, and the app that owns the decision answers.

## What it hands on

To the Watchlist, Attribution hands a source for every plume it decides, the founding of new sources (the new source rule), and the "source attributed" check: a confirmed link from source to facility, and an operator and governments on the day of the plume. To outreach it hands the organisations, as of the date; their contacts, and the threads with them, are the plug-in's own (geoapps-mars keeps them in its schema), so core geoapps knows who operated a facility but not whom to email.

One kind of plume needs more than this page: a TROPOMI plume at 7 km. Its search radius takes in dozens of facilities and several operators, and no single source will take most of the probability. The weights still say which operators share it and how much, so a coarse plume can be attributed to an area and a set of operators rather than one source; whether that is a decision a person makes here, or a number the Lab or Research reports, is an open question.

## What exists and what is needed

| Piece | Today | Needed | Where |
| --- | --- | --- | --- |
| Plume to source | `attach_sources`: the nearest source within 500 m, or a new source founded at once | candidates scored with the wind; attached only when one known source takes 0.8 of the probability; the rest queued; nothing founded without a person | core, steps, db |
| Pinned inputs | `run_id` on a proposal | the wind product, the inventory snapshots and the scale stored with each proposal, so re-attribution is a rerun (F2) | db, steps |
| The decision page | Confirm or Reject per proposed facility, on a source | a plume's candidates (known sources and facilities with no source) on a local map with the wind, their terms and probabilities, four answers, and what each would change downstream | api, web |
| Source to facility | `propose_source_facilities`, `decide_proposal` | part of the same decision when a source is founded; revisited from the source page | db, api, web |
| The chain over time | `who_for_source` (A2, A3) | the chain as bars over time on a source's page, an "as of" date, the plumes on the same axis, the record per operator | api, web |
| Inventories | `assertion_id` on links; organisations and assets imported | provenance shown on every link; two inventories kept when they disagree, one preferred by a person with a reason; disagreements found and queued (F3) | db, steps, web |
| Requests | none | "not this source" in from the Watchlist, "check the origin" out to the Labeller, answered as feedback | db, api, web |
| The queue | none | plumes no source explains, requests, disagreements, ordered by what each holds up | api, web |
| Recording a change | `set_asset_role` closes the previous operator | a form with the date, a reason and a source, previewing the range it closes | api, web |
| Organisations | imported, not browsable | an organisation's assets, facilities and sources over time, and the plumes it answered for | api, web |
| Coarse plumes | `attribution_scale` widens the search | an answer for a plume that no single source can take (open question 11) | core |

## Phasing

1. **Proposals that wait.** The step scores with the wind and stops founding sources; the queue and the decision page for plumes.
2. **Requests.** "Not this source" from the Watchlist, "check the origin" to the Labeller.
3. **A source over time.** The chain, the "as of" date, the record per operator.
4. **Inventories.** Provenance on every link, a preferred link with its reason, disagreements in the queue.
5. **Organisations, and recording changes.**
6. **Coarse plumes,** once the open question is answered.

## Settled so far

The review of 18 December 2026 took this draft as drawn; its open questions below are not settled. Two decisions came earlier, from the Watchlist's review ([`target-watchlist.md`](target-watchlist.md)), and this design is built on them:

| Settled | Instead of |
| --- | --- |
| A plume that no source explains waits at Attribution, and a source is founded by a person here; the Watchlist's new source rule fires on that decision | `attach_sources` founding a source as soon as the plume is validated |
| The Watchlist asks rather than decides: "not this source" is a request to Attribution, and the alert follows the answer | a dismissal in the Watchlist acting as an attribution verdict |

## Open questions

> **Decided 19 Dec 2026** (question 2). A step may propose a source, but a source is validated in two rounds, as a plume is: one attributor accepts it and a second confirms it ([objects and their lifecycle](../core/target-objects.md)). That the new source rule and "source attributed" then wait for the confirmed rung (question 3) is proposed there, not yet decided.

> **Decided 19 Dec 2026** (question 14). One source page with a tab per app, drawn by the shell; Attribution's chain is its tab, in place of a page of its own ([the shell](../core/target-shell.md)).

1. **Attaching on its own.** When one known source takes 0.8 of the probability (as drawn)? Should it also need a margin over the second candidate, or the plume's own axis to agree with the wind?
2. **Founding a source.** Any attributor (as drawn), or a second one too, since a new source fires the Watchlist's new source rule and proposes a monitoring location?
3. **A second check before outreach.** Is one attributor's decision enough for the Watchlist's "source attributed" (as drawn), or does outreach need a second attributor, as it needs a confirmed label?
4. **The scoring.** $\ell$, $\kappa$ and $w_0$ from the sensor's pixels (as drawn), or per kind; the wind product (ERA5 at the overpass, from the Lab's wind lane, #88) and its uncertainty; should the plume's axis from its outline enter the weight?
5. **Candidates.** Known sources and inventory facilities with no source (as drawn): which inventories (OGIM, national and state registries, a plug-in's company lists), and who keeps them current?
6. **Preferring an inventory.** A person per facility (as drawn), or rules (the registry over OGIM when newer) with a person only for what the rules cannot settle?
7. **Can't tell.** How long does such a plume wait, does it come back when an inventory adds a facility nearby (as drawn), and does it count in its area's totals (as drawn)?
8. **Assets and governments.** Which reporting units per country (lease, licence, concession, permit), and is a government reached through the asset, directly, or both (as drawn)?
9. **Owners.** The operator only (as drawn), or owners too, with their shares, for outreach or for reporting?
10. **The record per operator.** Persistence and the time-averaged flux on either side of a change of operator, on the source page (as drawn)? Do totals per operator belong here or in Research?
11. **Coarse plumes.** A TROPOMI plume shares its probability among many facilities: attributed here to an area and a set of operators, or reported as shares by the Lab or Research?
12. **Recording by hand.** May an attributor record a change of operator from the app (as drawn, with a date, a reason and a source), or only through an inventory import?
13. **Re-attribution.** When a new inventory snapshot or a reprocessing moves a probability, rerun and queue only what changed (as drawn), or only on request?
14. **One source page or three.** Attribution's (who answered for it), the Watchlist's (its looks and persistence) and the Labeller's (its plumes and labels): three pages that link to each other (as drawn), or one page with a tab per app? (The Watchlist's open question 14 asks the same.)
15. **What is public.** An operator's name next to a plume is sensitive until outreach has happened: which links does the public export carry, and when (the kind's publish policy)?

## Uses from core

- [principles](../core/target-principles.md)
- [objects and their lifecycle](../core/target-objects.md)
- [provenance and history](../core/target-provenance.md)
- [requests between apps](../core/target-requests.md)
- [who may do what](../core/target-access.md)

## Adds to core

What this design asks of the shared pages and the other apps. Each item moves into the core page it belongs to once this design is decided.

- **The design plan.** Stage 3 and workstream F are placed here; F1's scoring now also decides the first link (plume to source), F2's pinned inputs are stored with every proposal, and F3's conflicting inventories become queue items with a preferred link.
- **The data model.** A plume's proposal with its candidates and inputs, requests, and a preferred flag with a reason on inventory links are new to `attribution`; `attach_sources` stops founding sources. [`03-data-model.md`](../../03-data-model.md) gains them when this design is decided.
- **The Labeller.** It receives "check the origin" requests; its lifecycle decides which plumes reach Attribution ([`target-labeller.md`](target-labeller.md)).
- **The Watchlist.** Its new source rule, its "not this source" requests and its "source attributed" check are answered here ([`target-watchlist.md`](target-watchlist.md)).
- **The Explorer.** A source founded here gets a point location proposed there; a candidate in its Discover that becomes a source goes through this decision ([`target-explorer.md`](target-explorer.md)).
- **The plug-ins.** Outreach reads the organisations as of a date; contacts stay in the plug-in's schema ([`06-plug-ins.md`](../../06-plug-ins.md)).
