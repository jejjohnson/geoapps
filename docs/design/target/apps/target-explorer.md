# The Explorer: where we look and what we take

Dec 17, 2026 · \@J. Emmanuel Johnson · decided in review; the work is tracked in #94

> **Moved 19 Dec 2026** from `docs/design/08-explorer.md` into the target state's app pages ([design index](../../design-index.md)). The design itself is unchanged; what it shares with the other apps is now in the [core](../core/target-principles.md), which wins where the two differ, and "Where this leaves the other documents" became "Adds to core".

## In short

- **The Explorer owns the first three links of the data model.** Monitoring locations, which sensors monitor each one, and which scenes we ingest for them. Retrieval, detection, review and attribution run downstream (pipelines, the Labeller, Attribution); the Explorer never decides a plume, it shows what those found.
- **A location is an area or a point, and sources sit inside.** An area (a basin) ingests every scene over it, so every source inside is covered, known or not; a point is the close look at one source. A source takes its monitoring from every location that contains it. Both are rows of `monitor.location`, which already exists.
- **Discover, then each source in time.** Discover proposes sources inside the areas we monitor and places outside them. Each source has a past (scenes held, scenes in the catalogs we do not hold, which a backfill takes), a present (what monitors it, its last clear look, how overdue that is) and its next two weeks (a free overpass, or a tasking request).
- **Every number says where it comes from.** *Held* is a fact from our database, *catalog* a fact about what exists, *estimate* a guess about what pixels show or what will happen, and an ingest replaces an estimate with the fact.
- **Three zooms in one app, over one time window.** The globe (coverage per mission across the world), a region (a basin on fine cells, its monitoring, its sources and candidates, as statistics or as the scenes themselves) and a source (its scenes, ours and theirs, by contract). H3 cells at resolution 3 and 7 carry the statistics.
- **Our plumes as a layer at every zoom** (added 17 Dec 2026, from the Labeller's review). Coverage says where we could see and the plumes say what we saw: a count per cell on the globe, each plume by its lifecycle state in a region, each look by its state on a source's time bar, counted from labelled by default. The list of the same plumes is the Labeller's; the maps are here.

**The mockup.** [The interactive review page](https://jejjohnson.github.io/geoapps/mockups/08-explorer-review.html) is the page these decisions were taken on, with its reasoning and open questions as they stood. [The mockup](https://jejjohnson.github.io/geoapps/mockups/08-explorer-app.html) is the app alone, and it is embedded under "The mockup" below. Both are kept in `docs/design/mockups/` (`08-explorer-review.html` and `08-explorer-app.html`) and open in a browser with no build. Where either differs from this document, this document wins.

## The mockup

```{iframe} https://jejjohnson.github.io/geoapps/mockups/08-explorer-app.html
:width: 100%
:title: The Explorer mockup
```

[Open the mockup full screen](https://jejjohnson.github.io/geoapps/mockups/08-explorer-app.html).

- **The time window,** above every tab: a start and an end on sliders over a histogram of looks per week, with presets. Every number on every tab recomputes when it moves.
- **Globe.** Statistic chips and mission chips (their valid looks pooled), the world on H3 resolution 3, and a cell's summary on click; the Permian cell opens its region.
- **Region, statistics view.** Statistic and sensor chips, the fine cells, the sources on the map. Below it: the area's monitoring switches; the sources table, one row per source, grouped as past (held, and not held with a Backfill button), now (what monitors it, through the area or its own point; its last clear look, badged held or estimate; how overdue), and the next 14 days (the chance of no free look, the priority, a box to tick for tasking); "Backfill the area"; and a tasking request drafted from the ticked rows. Every number carries a held, catalog or estimate badge that says what it rests on on hover.
- **Region, scenes view.** The overpasses in the window, newest first, stepped one by one or drawn all at once; each footprint solid if held and dashed if not, its cloud, and at each source under it what the look showed.
- **Region, Discover.** The candidates with their evidence (held or catalog), and "Add as a source", "Attribution" and "Dismiss".
- **Plumes layer,** on every tab: shown or hidden, the state it counts from (candidate, labelled or confirmed), a smallest flux; orange dots sized by count on the globe, each plume around its source with the Labeller's state markers in a region, each look by its state on the source's time bar; and a button that opens the same plumes in the Labeller's Plumes tab.
- **Source.** The results grouped as in staging, available and held, each with its contract and whether it is likely a new clear look; the footprints on the map; the time bar of looks (filled if held, hollow if not); and a detail with Preview, Inspect, Ingest to staging, Promote and Open in Lab.

## Why

The Explorer today is one panel of about 150 lines over one route (`/api/explore/search`). It searches the STAC catalogs configured as `[[sources]]` in `geoapps.toml` within the map view, by collection and dates, lists the items with their time and cloud cover, and previews a COG asset through titiler with a stretch typed by hand. It does not ingest, it knows nothing about what geoapps already holds, it reads STAC only (the route calls `pystac_client` directly, beside geocatalog's sources that already cover STAC, CMR, earthaccess and Earth Engine), and a result is a file listing rather than a product with a meaning.

Meanwhile the questions a campaign asks are about places and time: is each source we watch being seen, where are we blind, what exists that we have not taken, where should a satellite be tasked. The tables to answer them are mostly there (`monitor.location`, its status history, `monitor.observation` with its valid fraction, detection limit and conditions, `ref.source`, `ref.facility`), and the design plan's stage 6 and workstream H describe a search with a gain number, staging and a licence policy. This page rebuilds the Explorer around those questions, on the decisions of the Lab design (contracts, levels, the preview worker).

## The data model, and the links the Explorer owns

```mermaid
flowchart TB
    loc["1 · monitoring locations<br/>monitor.location: an area, or a point around a source"]
    mon["2 · monitoring<br/>location × sensor, on or off (monitor.location.sensors)"]
    scn["3 · scenes<br/>ingested for a location, by monitoring or a backfill"]
    ret["4 · retrieval and detection<br/>a look per source under the scene (monitor.observation)"]
    plu["5 · plumes<br/>born predicted, decided in the Labeller"]
    src["6 · sources<br/>attributed in Attribution (ref.source)"]
    loc --> mon --> scn --> ret --> plu --> src
```

The Explorer owns links 1 to 3 and reads the rest. A location's lifecycle is already rows (`monitor.location_status`: candidate, monitored, paused, retired, each with who and why), `attach_sources` already founds a source and a candidate location around it when a validated plume has no source nearby, and the daily EMIT flow (#8) already reads monitored locations and records a look for every location in a scene's footprint.

## Areas, points and sources

Locations and sources are different things, and we need both. An **area** location is the wide net: switch EMIT on for the Permian Basin and every EMIT scene over the basin is ingested, so every source inside it is covered, including the ones nobody knows about yet, which is how most of them are found. A **point** location is the close look at one source: a source outside every area we monitor, one we want watched with a sensor its area does not use (Sentinel-2 at one pad rather than over the basin), or one we want to backfill on its own.

Both are rows of `monitor.location`, whose geometry is already a polygon with an optional `source_id`. A point is a location linked to a source whose polygon is a buffer around it (5 km by default, which is also the crop for its scenes), recomputed when Attribution moves the source. A source sits inside any number of locations and takes the union of their sensors: pad 7 gets EMIT through the basin and Sentinel-2 through its own point. Ingest skips a scene it already holds, so overlapping locations never ingest twice.

It needs one change to the looks: a look today belongs to a location (`monitor.observation.location_id`), which is enough for a point but not for an area holding several sources, so a look gains a `source_id`; a scene over the basin then records a look at each source under it, and `source_looks` reads both.

## Where every number comes from

Before a scene is ingested we know only what its catalog says: that it exists, where its footprint lies, when it was taken and how cloudy the scene was as a whole. Whether the source itself was clear, and whether there was a plume, we know only after ingest, retrieval and detection. So every number the Explorer shows carries one of three badges, and hovering it says what the number rests on.

| Badge | Means | Examples |
| --- | --- | --- |
| held | a fact from our database | scenes held, looks recorded, plumes detected and reviewed |
| catalog | a fact about what exists, from catalog metadata, before any ingest | scenes covering a source, their times, their scene cloud cover; a provider's cloud mask read at the source |
| estimate | a guess about what pixels show or what will happen | a scene not held counted as likely clear, and what rests on it: valid looks, revisit, overdue, the chance of a free look, tasking priority |

Once a scene is ingested its estimate is replaced by the fact, and the pair is kept: a backfill that expected 27 likely clear scenes reports how many were clear over the source, which is how the estimate is tuned.

A scene we do not hold counts as likely clear when its scene cloud cover is under 30 %, or 50 % for EMIT (fitted to the MARS plumes on 24 Dec 2026). That threshold becomes one per sensor and region once enough estimate/fact pairs exist, and wherever a provider publishes its cloud mask as a COG (Sentinel-2's scene classification layer) a windowed read at the source replaces the guess with the provider's mask, badged catalog. A probability per look can come later.

## Three zooms

The **globe** is about missions: where each sensor or constellation looks, how often it gets a clear look, how small a leak it would see, where nobody looks, and how much of what exists we hold. It is the view for planning (which mission to task or to buy, where a new area would be blind).

A **region** is a source with everything around it, and any polygon can be one: an area location (with its monitoring switches), a reference area from the `ref` schema (basins, countries, concessions; read-only and not monitored) or a box drawn on the globe (kept only if saved). "Monitor this region" turns the last two into an area location, so starting to monitor is a deliberate step rather than a side effect of looking. Its map has two views: **statistics** on the fine cells, and **scenes**, each overpass in the window as its footprint over the region (solid if held, dashed if not), its scene cloud, and what it showed at each source under it, stepped through one date at a time or drawn all at once, where the overlap shows what the swaths keep missing. Below the map, the region's sources with their past, now and next two weeks, and Discover's candidates.

A **source** is one emitter, and the question there is about scenes: which exist over it, which we hold, which are worth taking. It links to the source's page in Attribution, and back.

The three are tabs of one app, with one time window, one set of filters and a breadcrumb (World › Permian Basin › pad 7), because the natural path is a drill-down: a blind area on the globe opens a region, the most overdue source in a region opens its tab, a source whose looks are sparse sends you back up to see which sensor would fill them. If the overpass planner and tasking grow large, the globe can move into an app of its own, as it reads only the coverage product.

## The time window

Every tab reads one window, a start $t_0$ and an end $t_1$ on a range slider over a histogram of looks per week, and every number is computed for it. Dragging it is how seasonality shows, and presets cover the usual cases (the last 90 days, the last 12 months, a season). The window, the zoom, the sensors and the statistic live in the page's address, so a view is sent as a link. Two filters sit beside the sensors: the **local time of the overpass** (EMIT's drifts with the station's orbit, and morning and afternoon passes see different winds and possibly different operations), and **useful for at least Q kg/h**, which keeps only the looks whose detection limit is at most Q (the held limit of a look we hold; for a look we do not, the sensor's usual limit at that place scaled by the ERA5 wind at the overpass, an estimate). The detection limit already carries the wind, so no separate wind setting is needed; a probability-of-detection filter, from the detection curves geobench measures, can replace the hard cut later.

A **compare mode**, off by default and built after the single window, adds a second window as a second band on the histogram; the maps show either window or the change between them, and the tables gain a change column ("revisit 18 → 9 d"). A window past today is the overpass planner, later.

## Coverage statistics

For a cell $c$, a sensor $s$ and a window of length $T$, let $\mathcal{L}_{c,s}$ be the scenes whose footprint covers the cell (a catalog fact) and $\mathcal{V}_{c,s} \subseteq \mathcal{L}_{c,s}$ the valid ones: known clear for the scenes we hold, likely clear for the rest. The clear revisit is

$$\bar{\tau}_{c,s} = T / \lvert \mathcal{V}_{c,s} \rvert$$

with the longest gap beside it, since a mean hides a three-month hole; for a set of sensors $S$ the valid looks are pooled (looks within the same hour counted once), and the chance of at least one valid look within $d$ days is

$$p_{c,S}(d) = 1 - \exp(-d / \bar{\tau}_{c,S})$$

where looks are treated as a Poisson process (a simplification: overpasses are periodic and clouds seasonal). At pad 7, the ten clear looks we hold and one likely clear scene we do not give eleven valid looks in ninety days, so $\bar{\tau}$ = 8.2 days and $p(7)$ = 0.57.

The globe shows clear revisit by default, with the longest gap, the share nobody sees and the detection limit as its main statistics, and the rest (unexplained plumes, missions that see it, our share held) a click away. The region shows **days since the last valid look** by default, a staleness map that shows at a glance which part of a basin has gone dark, with clear revisit, the longest gap and the detection limit as its main statistics, and a summary line above the map ("Permian Basin: median revisit 11 d · 2 of 5 sources overdue · 8 % of the basin with no clear look in the window"). With the Q filter on, the expected useful looks join them.

The cells are H3 at resolution 3 on the globe (about 12,400 km², the coarsest at which an EMIT swath still shows as a stripe) and 7 in a region (about 5 km²). The statistics are an L5 product (built across scenes to answer a question): a pipeline stores, per day, fine cell and sensor, the covering scenes, the likely clear looks and the detection limit, non-zero only, so a window is a sum over its days and dragging it is cheap; a globe cell takes the median revisit, the worst gap and the share nobody sees of its children. A source's looks never come from the grid: they come from intersecting its geometry with each scene's footprint, so the grid only draws maps and can be refined later by rerunning the pipeline.

## Plumes as a layer

*Added on 17 December 2026, from the Labeller's review (#119).*

Coverage says where we could see; our plumes say what we saw, and the two belong on the same map. So each zoom shows our plumes in the time window as a layer, drawn to stay readable at its scale. On the **globe** a cell carries a dot sized by how many plumes it holds, because single plumes are a field of dots at that scale. In a **region** each plume is drawn around its source (or on its own, if it has none) with the Labeller's marker for where it stands: a hollow violet ring for a candidate, a dashed amber ring for a draft, a teal dot once labelled, a ring around it once confirmed, dark once public. At a **source** the time bar already has every look, and each look that saw a plume is marked the same way.

The layer has a short set of filters, taken from the Labeller's plume catalogue: the state it counts from (candidate, labelled or confirmed; labelled by default, so a map never rests on a model's guess), a smallest flux, the mission chips the map already has, and the time window over all of it. The same plumes as a list are the Labeller's Plumes tab, one click away with the filters carried over. The Labeller has no map of its own, because the scales live here.

Until the Labeller's lifecycle lands, the layer reads today's statuses: `predicted` as a candidate, `validated` as labelled, and `rejected` left out.

## Discover

Discover proposes what we do not watch yet. The first inputs are our own validated plumes that no source explains (the candidate locations `attach_sources` founds today; a predicted plume is the Labeller's to decide first), our Sentinel-2 hotspots, Carbon Mapper's and MARS's public plumes (the latter through the existing `import_eye_on_methane` step, both as references with their licences), and the OGIM inventory, loaded into `ref.facility`. An inventory row is a place rather than evidence of emissions, so it ranks below plume evidence. Discovery inputs are an extension point, registered like steps, so a plug-in adds its own (the MARS team's internal lists come through geoapps-mars, not core).

On the globe candidates show as a count per cell; in a region they are listed with their evidence, which is always held or catalog, never an estimate. What a candidate becomes depends on where it is. Inside an area we monitor it becomes a source (Attribution confirms it, or links it to an asset and an operator), and its history only needs recording from scenes we hold. Outside every area it becomes a point location, or a reason to draw an area. Dismissing one moves its location to `retired` with a reason, kept and reversible, and new evidence proposes it again.

## Past: holdings and backfill

A source's past has two parts: the scenes we hold and the look each recorded (a fact), and the scenes the catalogs hold that we do not (a catalog fact, with the estimate of how many are likely clear). A backfill turns the second into the first, at either scale: a **source backfill** takes the scenes covering one source in the window, as a crop where the licence allows; an **area backfill** takes every scene over the area, covering every source inside at once.

The two halves of a backfill cost different things, so they start differently. Recording looks from scenes we already hold needs no download and starts on its own whenever a source is added. Ingesting scenes we do not hold runs every scene through retrieval and detection, so its cost is compute: a source backfill is proposed with defaults (the last 12 months, the products its monitoring uses, newest first, so a stopped job still leaves the recent history) and runs with one click while its estimate stays under a budget (100 scenes to start, to be set from the pipelines' time per scene); an area backfill, or anything over the budget, needs the monitoring group, after the Explorer shows the scenes, the likely clear looks and the expected processing time. The period can also be the window or the sensor's whole record (EMIT's since August 2022).

This is a backfill of data, not of results: rerunning a changed pipeline over the history is the Lab's backfill, which runs over the rows this one brings in. It is also apart from the detection backfill of #8, which attaches earlier detections to a newly founded source.

## Now: monitoring and overdue

Monitoring is link 2: a location is monitored by a sensor when every new scene of that sensor covering it is ingested (`monitor.location.sensors`, read by the monitoring flow of #8, generalised from EMIT to any sensor with a reader). The switches live on locations, the area's in the region tab and a point's on its source's row, and switching a sensor on asks whether to backfill the window too.

Whether monitoring keeps up is measured per source, against what is usual for its place. For a source $k$ with clear revisit $\bar{\tau}_k$ in the window and its last valid look at $t_k$, the source is overdue by

$$o_k = (t_1 - t_k) / \bar{\tau}_k$$

and under the Poisson simplification a gap that long happens by chance with probability $\exp(-o_k)$. The Explorer marks a source overdue from $o_k = 2$ (14 % by chance), and the Watchlist alerts at 3 (5 %). A ratio adapts to each place but never flags a place that is always badly covered, so a location can also carry a target ("a clear look every N days", the existing `revisit_days`), which alerts whenever it is broken. In the Permian, compressor station 12 is 52 days past its last clear look with a revisit of 18 days, so $o$ = 2.9, and its row says why: EMIT covered it five times since, all cloudy.

## Next two weeks: free looks and tasking

A source's next look comes free, from the sensors monitoring it on their own schedule, or tasked, from a request to a sensor that points where it is asked, which costs money. Tasking is worth it where a source is overdue and no free look is likely to come, so the priority is

$$\pi_k = w_k o_k \exp(-d_s / \bar{\tau}^{\mathrm{free}}_k)$$

where $\bar{\tau}^{\mathrm{free}}_k$ is the clear revisit from the sensors monitoring $k$ that we do not task (the exponential is 1 when none is on), $d_s$ the tasked sensor's usual time from request to overpass, and $w_k$ a weight per source: 1 by default, raised for a large source, or by a plug-in (the MARS team's raises it while a verification is due after a notification). In the Permian, compressor station 12 gets $\pi$ = 1.33 and pad 7 0.15, so the station goes first. Cost is a monthly budget per sensor rather than a term in $\pi$, so the ranking stays about need and the budget decides how far down it to go.

A request is rows (source, window, sensor, priority, status), fulfilled when a covering scene comes in through ingest; cloudy returns are counted too, so the hit rate of tasking per sensor and season becomes a number. Each provider has an adapter (its API where one exists, otherwise an export of the request for a person to send), registered as an extension point, so a team's own provider agreements live in its plug-in.

## At a source

A search goes through geocatalog's sources (`STACSource`, `CMRSource`, `EarthAccessSource`, `GEESource`), which normalise every catalog's answer to one `SourceRow`, and each row is matched to the reader that declares its contract ([geotoolz #928](https://github.com/jejjohnson/geotoolz/issues/928)), so a result reads as a product ("L2 · CH₄ enhancement · scene") rather than a file. Our holdings at the place (scenes, looks, plumes, model fields) share the map and the time bar with what the catalogs hold and we do not, read through `geoapps_db.repo` read functions; a result that matches a holding is marked, so nothing is ingested twice. Before ingest a result says only whether it is likely a new clear look (an estimate from its scene cloud); the gain in persistence waits until the scene is held and persistence is defined.

A COG previews in place through titiler, with the stretch chosen from its contract; anything else is read on the Lab's preview worker (#86), and "Inspect" opens one scene in the Lab's inspector (#87). Coincident scenes come from geocatalog's `matchup` and are offered as a pair, and "Open in Lab" starts a lane at the barrier the product's contract names.

Ingest runs the product's adapter as a registered job into **staging**, and a scene is promoted on its own when its checks pass: its reader read it with the expected contract, its footprint covers the location, it is not a duplicate, and its look was recorded. A failure waits for a person with the reason. A staged scene counts in nothing, staging expires after 14 days, and a scene that passed but was wrong is withdrawn (a row marked withdrawn, never deleted). What is kept follows a licence record per catalog in the instance config (`SourceConfig` already has `mirror` and `licence`): a reference by default, a crop for points and source backfills where the licence allows, a mirror only by an explicit setting. A reference is checked against its checksum when read, and a provider's raw data is never reshared.

## Who may do what

Actions split by what they cost. Anyone signed in does what is free or bounded: recording looks, adding a source inside a monitored area, dismissing a candidate, ingesting from the source tab, a source backfill under the budget, reviewing staging failures, drafting a tasking request. The **monitoring group** does what starts or spends compute: switching monitoring on, approving an area backfill or one over the budget, turning a candidate into a point location. The **tasking group** sends requests within each sensor's budget, and admins set licence policies and budgets. Both groups default to everyone, so a solo instance never asks, and every action is recorded with who did it.

## What exists and what is needed

| Piece | Today | Needed | Where |
| --- | --- | --- | --- |
| Locations | `monitor.location` (polygon, `source_id`, `sensors`, `revisit_days`), its status history, points founded by `attach_sources` | per-source looks (`observation.source_id`), points that follow their source, the union of sensors per source, reference areas in `ref` | #95 |
| Monitoring | the daily EMIT flow over monitored locations (#8) | every sensor with a reader, from `location.sensors` | #96 |
| Coverage statistics | none | per day, H3 cell and sensor, from catalog rows; likely clear; estimate/fact pairs | #97, [geotoolz #929](https://github.com/jejjohnson/geotoolz/issues/929) |
| Provenance | none | held, catalog or estimate on every number, with what it rests on | #98 |
| The app's frame | one panel | three tabs, the window in the address, the breadcrumb | #99 |
| Globe | none | the coverage map per mission | #100 |
| Plumes layer | the detections table | our plumes in the window at every zoom, by lifecycle state, with the Labeller's filters and a link to its Plumes tab | #119 |
| Region | none | statistics, staleness, the summary line, the sources table, monitoring switches | #101 |
| Overdue and targets | `revisit_days` | $o_k$, targets, the Watchlist's alert | #102 |
| Scenes view | footprints of one search | the region's overpasses, held or not, with the look at each source | #103 |
| Search | `pystac_client` in the route | geocatalog's sources, contracts on results, holdings beside them | #104, [geotoolz #928](https://github.com/jejjohnson/geotoolz/issues/928) |
| Source tab | the search panel | results by contract, preview, inspect, coincident pairs, Open in Lab | #105, #86, #87 |
| Backfill | detection backfill (#8) | recording looks, ingesting the archive newest first, budgets and approval | #106 |
| Staging | none | automatic checks, promotion, expiry, withdrawal | #107 |
| Licence policy | `SourceConfig.mirror` and `licence` | crops for points, checksums on read, never reshare | #108 |
| Discover | candidate locations from `attach_sources` | the extension point and the first inputs, add and dismiss | #109 |
| Tasking | none | requests as rows, adapters, priority, budgets | #110 |
| Who may do what | `AuthConfig` | three tiers, groups that default to everyone | #111 |
| Filters | none | useful looks (Q), local time, Sentinel-2's mask at the source | #112 |
| Compare mode | none | two windows, maps of the change | #113 |
| Overpass planner | none | predicted overpasses and tasking windows | #114 |

## Phasing

1. **Locations and monitoring.** Per-source looks, points, reference areas; monitoring from `location.sensors`.
2. **Coverage over a window.** The per-day, per-cell pipeline for EMIT and Sentinel-2, the frame of the app, the globe and the region's statistics, provenance badges from the start, and our plumes as a layer over them.
3. **Now.** Overdue and targets, the Watchlist's alert, the sources table.
4. **Search, holdings and the source tab.** geocatalog's sources, contracts, the scenes view.
5. **Ingest and backfill.** Staging with checks, the licence policy, recording looks and ingesting the archive.
6. **Discover.** The extension point and the first inputs.
7. **Tasking.** Requests, adapters, priority, budgets.
8. **Filters, compare, planner.** Useful looks and local time, two windows, the window past today.

## Decisions

| Decided | Instead of |
| --- | --- |
| One locations table: a polygon with an optional source; a point is a 5 km buffer around its source that moves with it; a source takes the union of its locations' sensors | two kinds of location; the most specific location deciding |
| Globe, Region and Source as tabs of one app, one window, one set of filters | the globe as a separate planning app |
| A region is any polygon: an area location, a reference area in `ref`, or a drawn box; monitoring starts by an explicit step | regions only as monitored areas; a regions table beside locations |
| Likely clear below 30 % scene cloud (50 % for EMIT since 24 Dec 2026), tuned per sensor and region from estimate/fact pairs; a provider's COG mask read at the source where there is one | one threshold forever; a probability from day one |
| Valid looks by default, a useful-looks filter at Q kg/h; probability of detection later | valid looks only; useful looks only |
| Globe defaults to clear revisit, the region to days since the last valid look, with a summary line | the same statistic everywhere |
| A compare mode, off by default; local time of overpass as a filter | one window only; local time shown but not filtered |
| Overdue as $o_k$, marked at 2, alerting at 3, plus an optional target per location | absolute days only |
| Discovery inputs as an extension point; inside a monitored area a candidate becomes a source, outside a point location; dismissals kept with a reason | discovery inputs hard-coded in core; every candidate a new location |
| Recording looks automatic; a source backfill one click under a budget; an area backfill or more by approval | everything proposed; everything automatic |
| Tasking requests as rows, an adapter per provider, $d$ per sensor, cost as a budget, a weight per source | tasking outside geoapps; one horizon; cost inside the priority |
| H3 at resolutions 3 and 7, stored per day, cell and sensor; sources from their own geometry | a latitude-longitude grid; sources from cells |
| Holdings and catalogs side by side, holdings read through `geoapps_db.repo` | an Explorer for new data only |
| Staging with automatic checks and withdrawal | staging by hand; no staging |
| A licence record per catalog set by admins: reference by default, crops for points, mirrors by explicit setting, checksums on read | the analyst choosing at ingest |
| Catalogs in this order: NASA CMR (EMIT), a STAC API (Sentinel-2), Copernicus CDS (ERA5), Carbon Mapper's and MARS's public plumes, OGIM | |
| Three tiers by cost, groups defaulting to everyone | anyone doing everything; a group per action |
| Our plumes as a layer at every zoom, counted from labelled by default, linked to the Labeller's Plumes tab (added 17 Dec 2026) | a map of plumes in the Labeller; plumes only as a statistic |
| What the public catalogs hold over any view, satellite by satellite with its imagery, as a tab of its own called Satellites (built 24 Dec 2026, a first part of #104); proposed, to be folded in here or kept once it has been used | one catalog and one collection at a time in the Source tab |

## Still open

1. Which sensors the team can task today, and through what; the design does not depend on the answer.
2. The numbers to measure rather than choose: the backfill budget, the likely-clear threshold per sensor and region, the tasking budgets.
3. Whether quantification needs its own minimum-wind filter, apart from coverage's.
4. The plume layer on the globe: a count per cell (as drawn), a total flux per cell, or the share of a cell's looks with a plume; and whether other providers' plumes (Carbon Mapper's, MARS's public list) are a second layer beside ours.

## Uses from core

- [principles](../core/target-principles.md)
- [objects and their lifecycle](../core/target-objects.md)
- [provenance and history](../core/target-provenance.md)
- [the shell](../core/target-shell.md)
- [who may do what](../core/target-access.md)
- [jobs, schedules and rules](../core/target-jobs-and-rules.md)
- [deployment](../core/target-deployment.md)

## Adds to core

What this design asks of the shared pages and the other apps. Each item moves into the core page it belongs to once this design is decided.

- **The design plan.** Stage 6 and workstream H are this page now: the gain of H5 becomes a count of likely new clear looks until persistence is defined, staging expires after 14 days rather than 30, and the public catalog list of the storage table is the licence record of the instance config.
- **The data model.** `monitor.observation` gains a `source_id`, `ref` gains reference areas, and new tables hold the coverage product, estimate/fact pairs and tasking requests; [the data model](../../03-data-model.md) takes them as they land.
- **The apps' pages.** The Explorer page (#71) describes what is built and points here for the rest.
