# Infrastructure: what is built where, how it connects, and what moves through it

Dec 21, 2026 · \@J. Emmanuel Johnson · draft for comments: written from a conversation of 21 Dec 2026, not reviewed yet; its open questions are not decided and no issues are filed

## In short

- **A context layer the other apps stand on.** Plumes are events; infrastructure is what the events come from. Today geoapps knows facilities only from inventories (OGIM, registries), which are patchy outside the United States and silent on what was built last year. This app maps the oil and gas system from the image itself, from wells to the terminal, so that a plume next to nothing in the inventories is no longer "unknown".
- **Three tiers, from easy to ambitious.** Tier 1 detects facilities (well pads, tank batteries, compressor stations, flares, gas plants, refineries, terminals) as objects in a scene, and places each in the facility tree. Tier 2 connects them into a network, treating pipelines as edges to infer from rights-of-way and terrain, a graph completion problem. Tier 3 estimates what moves through the network from proxies (production reports, flaring, tank storage, vessels), a data assimilation problem on a graph.
- **The same ladder as plumes.** A detected facility is a candidate until a person labels it, and a second confirms it; a proposed edge likewise. Nothing predicted goes downstream: Attribution scores only confirmed facilities, and a flow estimate uses only confirmed edges.
- **It hands Attribution its candidates.** A confirmed detection becomes a facility (with its provenance: detected in which scenes, by which model, decided by whom), and Attribution's scoring then has something to give probability to. In the running example, a new well pad found here moves plume 4120's unknown share from 0.45 to 0.05.
- **Inventories are evidence, not truth.** Each detected facility is matched to the inventories: the same thing, something new, or an inventory record with nothing on the ground. All three are kept, and a person decides.
- **Source, facility, asset: three levels, never mixed.** A source is a point that emits (Attribution's); a facility is a physical thing, in a tree (a well pad holds its wells, tank battery and flare); an asset is the reporting unit a facility belongs to (a lease, a licence, a permit), a matter of record. This app decides facilities and their tree, and never an asset.
- **Movement is a product of the network, not of one scene.** Tier 3 reports flows and loss rates (methane emitted per unit of gas moved) per gathering system, with their uncertainty, and keeps them in a sandbox stream until the Lab promotes the method.

**The mockup.** [The interactive review page](https://jejjohnson.github.io/geoapps/mockups/13-infrastructure-review.html) is this design as a page, with the mockup inside it. [The mockup](https://jejjohnson.github.io/geoapps/mockups/13-infrastructure-app.html) is the app alone, and it is embedded under "The mockup" below. Both are kept in `docs/design/mockups/` (`13-infrastructure-review.html` and `13-infrastructure-app.html`) and open in a browser with no build. Where either differs from this document, this document wins.

## The mockup

```{iframe} https://jejjohnson.github.io/geoapps/mockups/13-infrastructure-app.html
:width: 100%
:title: The Infrastructure mockup
```

[Open the mockup full screen](https://jejjohnson.github.io/geoapps/mockups/13-infrastructure-app.html).

- **Facilities** (tier 1). The queue of what the facility detector found in the latest scenes, one row per detection with its type, its score and how it matched the inventories (new, matches a record, or a record with nothing seen). Opening one shows the chip with the footprint, the looks that bound when it was built, the inventory record beside it if any, four answers, and what the answer changes (for pad 21, plume 4120's candidates before and after, by Attribution's formula).
- **Network** (tier 2). A map of the sub-basin with the facilities as symbols and the edges by state: from an inventory, confirmed, proposed from a right-of-way, or only a least-cost guess. Layer toggles for each. Clicking an edge shows its evidence (the mean right-of-way score along the path, the path's length against the straight line), its probability by the formula below, and Confirm or Reject.
- **Flows** (tier 3). The gathering system behind gas plant 2 as a tree, each node with its reported production, its time-averaged methane loss from the Watchlist's persistence and the plumes' fluxes, and its loss rate. The gap the confirmed edges leave at the plant's inlet is set against a prior for pad 21's production taken from registered pads of its size and age, which is the evidence for pad 21's edge. A toggle adds the edge as a what-if, which infers pad 21's production from the budget and so closes it by construction.

The facilities, edges, volumes and plumes in the mockup are illustrative; the attribution probabilities follow Attribution's formula and the edge probabilities follow the one below.

## Why

Attribution answers "whose plume" by scoring the facilities near its origin ([Attribution](target-attribution.md)). That only works if the facilities are there. Today they come from inventories: OGIM's global database, national and state registries, Global Energy Monitor's trackers, OpenStreetMap. In the Permian they are good; in much of the world they are a country-level list, a few years old, with locations good to a kilometre. A plume there keeps most of its probability for "an unknown source", and the Watchlist cannot tell anyone.

The image already holds the answer for most of it. A well pad is a bright rectangle of caliche with a road to it; a tank battery is a row of circles; a flare is a hot spot at night; a compressor station has a characteristic layout and a gas plant a much larger one. These are object detection problems of a well known shape, and the hard part is labels outside the places inventories already cover. Pipelines are harder (buried, a few metres wide), but their right-of-way leaves a straight scar across the landscape for years, and they run between things we can see. And once the network is known, what moves through it can be constrained by what we can observe at its ends.

## Where it sits

Infrastructure is not a phase of the plume's chain: no plume passes through it. It sits beside the chain, as a context layer, and three apps read it.

```mermaid
flowchart LR
  subgraph I[Infrastructure]
    T1[1 · facilities] --> T2[2 · network]
    T2 --> T3[3 · movement]
  end
  E[Explorer] -- "scenes, looks" --> T1
  T1 -- "confirmed facilities" --> A[Attribution]
  T1 -- "new places to watch" --> E
  W[Watchlist] -- "persistence, flux" --> T3
  T3 -- "loss rates, as estimates" --> R[Research]
  A -- "is there a facility here?" --> T1
  Lab[Lab] -- "promoted detector, edge model" --> T1
```

| App | Decides | Never decides |
| --- | --- | --- |
| Infrastructure | whether a facility is there, what type it is, where it sits in the facility tree, when it was built and retired; whether two facilities are connected and by what; which flow estimate production reports | which asset a facility reports under and who operates it (Attribution's record), which source a plume came from (Attribution), whether a plume is real (the Labeller) |

The split with Attribution is the one Attribution already draws between its links: which facility a source sits on is a judgement, and who operated the facility is a matter of record. Infrastructure owns a third kind of fact, a physical one: that the facility exists, where its outline is, and what it is connected to. Attribution keeps the chain from facility to asset, operator and governments.

## Source, facility, asset

Three levels hold "where a plume came from", and this app touches only the middle one. They are easy to blur, since in speech a "pad" can be any of the three.

```mermaid
flowchart LR
  P["plume"] -->|"a judgement<br/>(Attribution)"| S["source<br/>a point that emits"]
  S -->|"sits on<br/>a judgement (Attribution)"| F2["facility<br/>tank battery"]
  subgraph T["the facility tree (Infrastructure)"]
    F1["well pad 7<br/>(site)"] --> F2
    F1 --> F3["wells 7-1, 7-2"]
    F1 --> F4["flare"]
  end
  F1 -->|"reports under<br/>a record (Attribution)"| A["asset<br/>lease L-2231"]
  A --> O["operator, governments"]
```

| Level | What it is | Decided by | Example |
| --- | --- | --- | --- |
| source | a point that emits, founded by plumes; what we saw | Attribution, from plumes | pad 7's source, at the tank battery |
| facility | a physical thing on the ground; what is there. Facilities form a tree: a site (a well pad, a compressor station, a gas plant) holds its components (wells, tanks, separators, flares, compressors) | Infrastructure, from images and inventories | well pad 7, and under it its tank battery, two wells and a flare |
| asset | the reporting unit a facility belongs to: a lease, a licence, a concession, a permit; what a government counts and an operator answers for | Attribution, from registries (a record, not an image) | lease L-2231 |

Three rules keep them apart:

- **A source sits on the most specific facility it can be placed on.** At 60 m pixels that is often the site; with a sharper sensor or a site visit, a component (pad 7's tank battery rather than pad 7). Moving a source down the tree is a refinement, not a new attribution.
- **A site reports under one asset at a time; its components inherit it.** The `facility_asset` link (`valid tstzrange`, one asset at a time) is drawn from the top of a tree, so a tank battery is never under a different lease from its pad.
- **The tree changes over time, as rows.** A tank battery added to W-311's site in August is a new child with a `valid` range from its first look; a component removed closes its range. History is new rows, as for every link ([provenance](../core/target-provenance.md)).

Network edges (tier 2) join sites, not components: a gathering line runs from pad 21 to compressor station CS-3, whatever is on each.

## The running example

29 November at 09:00, in the Delaware sub-basin, the same morning as the other apps. The facility detector ran on the Sentinel-2 scene of 27 November and found 14 things; 11 match an OGIM record and need nothing. Three are in the queue:

- **Pad 21,** a new well pad 260 m upwind of plume 4120's origin. No inventory has it. The looks say it was bare ground on 3 August and a pad with tanks on 9 September.
- **A tank battery** at well W-311's site, which OGIM lists as a well only.
- **Well W-288,** an OGIM record with nothing visible at its location in any look since 15 September: plugged and reclaimed, or a wrong coordinate.

And one request: Attribution asked on 28 November whether there is a facility near plume 4120 (310 ± 120 kg/h, EMIT, 27 November, labelled by AR), whose only candidate is pad 14, 1.1 km away and 35° off the wind.

## Tier 1: facilities

### What the step does

A step (`detect_facilities`, behind a kind's `compute` extra, as every GeoStack step) runs the promoted facility detector over each new scene of a monitoring location, and writes one detection per facility it sees: its outline, its type and its score, through `repo`. A detection is a snapshot, like a plume's; the facility is the thing that persists across snapshots, like a source.

That suggests the shape the core already has. A **facility kind** registers facility detections the way `CH4_PLUME` registers plumes: the geometry is a polygon, the marks are the facility type and its score, the link rule joins snapshots whose outlines overlap (IoU at least 0.5, the same as the Labeller's carry-over), and the entity is a facility. "When was it built" is then the start bound of the facility's event, from the last look without it and the first look with it, which is exactly what the Watchlist's event bounds already compute for a source. Whether a facility kind is a kind like any other, or the app gets its own schema, is open question 1.

### Matching the inventories

Each detection is matched to the inventories within a radius scaled to their location error (100 m for a registry with surveyed coordinates, 1 km for a country list). There are four outcomes, and only three need a person:

| Outcome | Example | What happens |
| --- | --- | --- |
| matches a record | 11 of the 14 on 27 November | the detection joins the facility through `ref.xref`, the facility gains an outline; nothing to decide |
| new | pad 21 | the queue: a person decides whether it is a facility, and a new facility is founded with "detected" provenance |
| adds to its record | a tank battery on W-311's site, where OGIM has the well only | the queue: the tank battery is added as a child of the site in the facility tree, and OGIM's record is kept as it is |
| a record with nothing seen | W-288 | the queue, after enough clear looks (as drawn, three): retired, wrong location, or can't tell |

### Deciding a facility

The decision page shows the chip (the latest clear look, with the footprint), a strip of the looks before it (so the construction date can be read), the inventory record if any, and four answers: **a facility of this type, here in the tree** (with the type and its parent, which may be changed), **the same as an inventory record**, **not infrastructure** (a quarry, a solar farm, a feedlot: the usual confusions), and **can't tell**. As with plumes, one person's answer makes the detection labelled and a second person's confirmed ([objects](../core/target-objects.md)); only a confirmed detection becomes a facility that Attribution scores.

Before you confirm, the page says what the answer changes. For pad 21, Attribution's formula with $\ell = 500$ m, $\kappa = 4$ and $w_0 = 0.05$ ([Attribution](target-attribution.md), "Scoring the candidates") gives plume 4120 these probabilities:

| Candidate | Distance | Off the wind | Without pad 21 | With pad 21 |
| --- | ---: | ---: | ---: | ---: |
| pad 21 | 260 m | 10° | | 0.88 |
| pad 14 | 1.1 km | 35° | 0.55 | 0.06 |
| an unknown source | | | 0.45 | 0.05 |

Without pad 21, nothing takes 0.8, so plume 4120 waits at Attribution with nearly half its probability on "unknown". With it, pad 21 takes 0.88; since pad 21 has no source yet, the plume goes to Attribution's queue as "a new source at this facility", for a person there to decide. Infrastructure answers Attribution's request; it never attaches the plume itself.

## Tier 2: the network

### Edges to infer

Gathering lines take gas from pads to a compressor station, and trunk lines from compressor stations and gas plants to the long-distance system. Inventories hold some trunk lines (in the United States, EIA's layers) and almost no gathering lines. We treat the network as a graph whose nodes are the confirmed facilities and whose edges are to be inferred: a graph completion problem.

It is close to extracting a river network from a DEM. There, flow follows the steepest descent and the network is what drains to the outlet; here, a pipeline follows the cheapest path to build (gentle slopes, no crossing of rivers or roads without need, along existing rights-of-way), and the network is what connects each producing node to a hub. Two kinds of evidence go into each candidate edge between facilities $i$ and $j$:

- **The scar.** A segmentation model marks right-of-way pixels (a straight cleared strip, often with a parallel road); $\bar{r}_{ij} \in [0, 1]$ is its mean probability along the edge's path.
- **The cost.** The least-cost path between $i$ and $j$ over a cost raster (slope, land cover, crossings), of length $L_{ij}$ against the straight distance $d_{ij}$. A pipeline rarely takes a path much longer than it must.

As drawn, the probability of an edge is a logistic in the two:

$$
p_{ij} = \sigma\left(\beta_0 + \beta_r \bar{r}_{ij} - \beta_L \left(\frac{L_{ij}}{d_{ij}} - 1\right)\right)
$$

with $\sigma$ the logistic function and $\beta_0 = -2$, $\beta_r = 6$, $\beta_L = 4$ (illustrative; fitted to confirmed edges in practice, by the Lab). Pad 21 to compressor station CS-3 has a clear scar ($\bar{r} = 0.82$) and a path of 3.1 km against 2.9 km straight, so $p = 0.93$; well W-288 to compressor station CS-1 has a fainter scar ($\bar{r} = 0.55$, 1.9 km against 1.8 km), $p = 0.75$, which is worth a look, since W-288 is the record with nothing seen (an old line to a retired well leaves its scar for years). Candidate edges are only those the cost allows (each producing node to its nearest hubs within a radius, as drawn 8 km), so the graph never has to consider every pair.

### The edge's ladder

An edge climbs the same ladder as a facility: proposed by the step (with its evidence and the inputs pinned, so a rerun is reproducible), labelled by one person, confirmed by a second. An inventory edge starts confirmed, with its inventory as provenance. A person may also draw an edge by hand (a pipeline seen on VHR imagery or in a permit), which enters labelled.

## Tier 3: movement

### What can be seen

What flows through a pipeline is not observable from orbit. What can be seen are its ends and its losses:

| Proxy | What it constrains | Where |
| --- | --- | --- |
| reported production (registries, monthly, per lease) | what enters at each well node | producing nodes |
| VIIRS Nightfire radiant heat | gas flared, so not moved | flares, gas plants |
| floating-roof tank shadows (VHR, SAR) | storage change at a tank farm | tank batteries, terminals |
| SAR ship detections with AIS | volumes leaving a terminal by sea | terminals |
| plumes, with the Watchlist's persistence | methane lost along the way | any node with a source |

### A budget on the graph

On a network with nodes $\mathcal{V}$ and edges $\mathcal{E}_\text{net}$, the flows on the edges form the state $\mathbf{x} \in \mathbb{R}^{N_\text{edge}}$, with $N_\text{edge} = \vert \mathcal{E}_\text{net} \vert$. The incidence matrix $\mathbf{B} \in \mathbb{R}^{N_\text{node} \times N_\text{edge}}$ (one row per node, $+1$ where an edge leaves it and $-1$ where it enters) turns flows into each node's net outflow, which must equal what the node produces less what it flares, stores and loses:

$$
\mathbf{B} \mathbf{x} = \mathbf{q}_\text{prod} - \mathbf{q}_\text{flare} - \mathbf{q}_\text{store} - \mathbf{q}_\text{loss} - \mathbf{q}_\text{out}
$$

with every $\mathbf{q} \in \mathbb{R}^{N_\text{node}}$. The last term is what leaves the network at its boundary: the gas sent on from a plant's outlet into a trunk line we do not map, a terminal's exports, a refinery's deliveries. It is zero except at those boundary nodes, and it is needed, since every column of $\mathbf{B}$ sums to zero, so the node terms must too: without a sink, a network that only produces has no solution. The proxies observe some of these terms and some edges (a terminal's exports), $\mathbf{y} = \mathbf{H} \mathbf{x} + \boldsymbol{\varepsilon}$ with $\mathbf{y} \in \mathbb{R}^{D_y}$ and $\boldsymbol{\varepsilon} \sim \mathcal{N}(\mathbf{0}, \boldsymbol{\Sigma}_\varepsilon)$, and the estimate is the usual variational one, minimised subject to the budget and with flows that never run backwards:

$$
\mathbf{x}^\star = \mathrm{argmin}_{\mathbf{x} \ge \mathbf{0}} \ \Vert \mathbf{y} - \mathbf{H} \mathbf{x} \Vert^2_{\boldsymbol{\Sigma}_\varepsilon^{-1}} + \Vert \mathbf{x} - \boldsymbol{\mu}_x \Vert^2_{\boldsymbol{\Sigma}_x^{-1}}
$$

It is the same problem as estimating transports through a set of straits from a few moorings and a mass budget: sparse observations, a conservation law on a graph, and a prior that fills the gaps. On a gathering system, which is a tree, the budget alone fixes every flow once the node terms are known; the observations matter where a node's production is not reported (a new pad) or where storage and flaring are large.

### What it is for

The number the campaign wants is the **loss rate** of a gathering system: methane emitted, from the plumes and their persistence, over methane moved. For the system behind gas plant 2 in the mockup, the registered pads report 1,330 thousand m³ of gas a day and lose about 14 of it through their plumes (time-averaged with the Watchlist's persistence), and the plant reports 1,432 at its inlet. The gap of about 116 is pad 21 (about 120 produced, 4 lost), which no registry has yet. Its edge to CS-3 is proposed, not confirmed, so the budget leaves it out and does not close. The gap is evidence for the edge only against something the budget did not produce: a prior for pad 21's production from registered pads of its size and age (as drawn, 120 ± 40), which the gap of 116 plus its 4 lost matches. Adding the edge as a what-if then infers pad 21's production from the same budget, so the budget closing at that point proves nothing on its own; the Flows tab says so. With pad 21 the system's loss rate is 1.3 %, and pad 7's alone 2.3 %. Loss rates are estimates with uncertainty, not facts about a facility, so they live in a sandbox stream and are reported by Research until the Lab promotes the method ([pipelines](../core/target-pipelines.md)).

## Requests, in and out

| From | To | Request | Example |
| --- | --- | --- | --- |
| Attribution | Infrastructure | is there a facility here? (when a plume's unknown share is large) | plume 4120, unknown 0.45 |
| Infrastructure | Attribution | a new facility near plumes with an unknown share: re-score them | pad 21 confirmed |
| Infrastructure | Explorer | a new facility outside every monitoring location: propose one | pad 21 is inside the Delaware area, so nothing |
| Infrastructure | Lab | facilities the detector missed or invented, as a label set | the three in the queue |

## Sources

| Facility or quantity | Imagery | Labels and inventories |
| --- | --- | --- |
| well pads, tank batteries, compressor stations | Sentinel-2 (10 m), PlanetScope (3 m), NAIP (1 m, United States) | OGIM, state registries, OpenStreetMap |
| flares | VIIRS Nightfire, Sentinel-2 SWIR, Landsat thermal | VIIRS flare catalogues |
| gas plants, refineries, terminals | Sentinel-2, VHR where held | Global Energy Monitor trackers, OGIM |
| pipelines and their rights-of-way | Sentinel-2, NAIP, a DEM for the cost | EIA layers (United States), Global Energy Monitor, permits |
| tank storage | VHR optical, SAR | none open |
| ships at terminals | Sentinel-1, AIS | AIS providers (licences differ) |

Licences differ by source, and a few are commercial; each import records its `core.dataset` with its licence, and the publish policy follows the most restrictive one ([provenance](../core/target-provenance.md)).

## What exists and what is needed

| Piece | Today | Needed | Where |
| --- | --- | --- | --- |
| Facilities | `ref.facility` from inventory imports, points only, flat | an outline, "detected" provenance (scenes, model, deciders), construction and retirement bounds, and a parent over time (the facility tree) | db |
| Facility detections | none | a facility kind (or a schema of its own, question 1), its marks, the ladder | kinds, db |
| Facility detector | none | a step behind `compute`, a model promoted by the Lab | kinds, Lab |
| Inventory matching | `ref.xref` for provider ids | matching by location error, the four outcomes, a preferred record with a reason | core, steps, db |
| The network | none | `network.edge` with its ladder, evidence and provenance; the candidate edges by least cost; a right-of-way model | db, steps |
| Movement | none | proxies as observations, the budget, flow estimates per window in a sandbox stream | steps, db |
| The app | none | Facilities, Network and Flows tabs; an Infrastructure tab on the source page | api, web |
| Requests | none | the four above | db, api |

## Phasing

1. **Facilities that wait.** The facility kind, the facility tree, the step with an off-the-shelf detector, matching to OGIM, the queue and the decision page; confirmed detections become facilities Attribution scores.
2. **Requests with Attribution.** "Is there a facility here?" in, "re-score these plumes" out.
3. **When it was built.** Construction and retirement bounds from the looks, and records with nothing seen.
4. **The network.** Candidate edges by least cost, the right-of-way model, the edge's ladder, the Network tab.
5. **Movement, in a sandbox.** Proxies as observations, the budget on gathering trees, loss rates reported to Research.
6. **Beyond gathering.** Trunk lines, terminals, ships, tank storage; refineries and delivery.

## Open questions

1. **A facility kind, or a schema of its own.** Facility detections as a kind on the core (as drawn), so they reuse the ladder, the link rule and the event bounds; or an `infra` schema owned by this app, since a facility is not an intermittent event?
2. **Core or plug-in.** Infrastructure as a core app (as drawn), since Attribution needs it for every kind with sources; or a plug-in, since only oil and gas needs it today?
3. **Two rounds for facilities.** One person for a facility that matches a record and two for a new one (as drawn), or two for everything?
4. **Which types.** Well pads, tank batteries, compressor stations, flares and gas plants first (as drawn); refineries, terminals and LNG later? Coal mines and landfills, the other methane sources, here or in their own apps?
5. **Records with nothing seen.** How many clear looks before W-288 goes to the queue (as drawn, three), and is "retired" a decision here or a record Attribution imports?
6. **The edge model.** A logistic in the scar and the detour (as drawn), or a learned graph model (a graph neural network over the candidate edges), and who labels edges?
7. **Hand-drawn edges.** May a person draw an edge from VHR or a permit (as drawn, entering labelled), and does it need a second person?
8. **Movement as production.** Do loss rates ever leave the sandbox, or are they always Research's estimates?
9. **What is public.** Detected infrastructure is often more complete than any public inventory: which layers does the public export carry, and in which countries is a pipeline map sensitive (the kind's publish policy)?
10. **How deep the tree goes.** Site and component (as drawn), or deeper (a well's equipment), and may a source sit on a component when the plume cannot resolve it?
11. **Labels outside the United States.** Where inventories are thin, who labels the first few hundred facilities, and is the Labeller's candidate mode the place to do it?

## Uses from core

- [principles](../core/target-principles.md)
- [objects and their lifecycle](../core/target-objects.md)
- [provenance and history](../core/target-provenance.md)
- [requests between apps](../core/target-requests.md)
- [pipelines, contracts and streams](../core/target-pipelines.md)
- [event kinds](../core/target-kinds.md)
- [who may do what](../core/target-access.md)

## Adds to core

What this design asks of the shared pages and the other apps. Each item moves into the core page it belongs to once this design is decided.

- **Principles.** A seventh app beside the chain, with the decision it owns (a facility is there, where it sits in the tree, two facilities are connected) and the ones it never makes.
- **Objects.** A facility detection and an edge as objects with the ladder; a facility gains an outline, detected provenance and a parent; source, facility and asset kept as three levels.
- **The data model.** A facility kind's detections in `review`, an outline and construction bounds on `ref.facility`, `ref.facility_parent` for the tree, and a `network` schema (edges with their evidence, proxies as observations, flow estimates per window and stream).
- **Attribution.** Its candidates include confirmed detected facilities; it sends "is there a facility here?" and receives "re-score these plumes" ([Attribution](target-attribution.md)).
- **The Explorer.** A confirmed facility outside every location proposes one ([Explorer](target-explorer.md)).
- **The Lab.** The facility detector and the edge model are pipelines it compares and promotes ([Lab](target-lab.md)).
- **The shell.** The source page gains an Infrastructure tab: the facility's outline, when it was built, and what it connects to ([the shell](../core/target-shell.md)).
