# The Lab: pipelines you can draw, swap and compare

Dec 17, 2026 · \@J. Emmanuel Johnson · decided in review; the work is tracked in #82

> **Moved 19 Dec 2026** from `docs/design/07-workbench-and-lab.md` into the target state's app pages ([design index](../../design-index.md)). The design itself is unchanged; what it shares with the other apps is now in the [core](../core/target-principles.md), which wins where the two differ, and "Where this leaves the other documents" became "Adds to core".

## In short

- **A pipeline is a pipekit `Graph`.** Saving one is `dumps`, loading a saved one is `loads_sandboxed`, which builds nothing unless every class in it is on the allowlist, so people can wire pipelines together without running arbitrary code.
- **Two contracts frame every pipeline.** An ingest adapter turns a product into a contract the science can rely on, and a record adapter turns the result contract into database rows. In between, every block has a contract on each edge, at every zoom.
- **A contract is a level, a quantity and a shape.** The level says what information the data holds (L0 to L5, with L4 split into forecast, analysis and reanalysis), the quantity says what it measures and in which units, and the shape (scene, field or collection) decides its carrier and where its operators live.
- **Blocks nest, and graphs join.** A block can be a pipeline; the standard blocks are the steps between data levels, drawn as dashed barriers. A second product (a wind field) comes in on its own lane and joins where the flux is computed, through explicit alignment operators.
- **Every parameter and every edge can be looked at.** Each block lists its settings (default, set, locked, from input, fitted), and the inspector shows the data on any edge as a map, a histogram with its density, a spectrum, a scatter, a time series or a table.
- **One app, the Lab, does the whole loop.** Build draws and previews pipelines, Compare swaps any block (an interpolator, a detector, the sensor) and compares at the edge of the swap, and Promote makes a version the one production runs, recorded as a row with its evidence.

**The mockup.** [The interactive review page](https://jejjohnson.github.io/geoapps/mockups/07-workbench-and-lab-review.html) is the page these decisions were taken on, with its reasoning and open questions as they stood. [The mockup](https://jejjohnson.github.io/geoapps/mockups/07-workbench-and-lab-app.html) is the app alone, and it is embedded under "The mockup" below. Both are kept in `docs/design/mockups/` (`07-workbench-and-lab-review.html` and `07-workbench-and-lab-app.html`) and open in a browser with no build. Where either differs from this document, this document wins.

## The mockup

```{iframe} https://jejjohnson.github.io/geoapps/mockups/07-workbench-and-lab-app.html
:width: 100%
:title: The Lab mockup
```

[Open the mockup full screen](https://jejjohnson.github.io/geoapps/mockups/07-workbench-and-lab-app.html).

- **The Build tab.** On the left, the bank of blocks (products, preprocessing, retrieval, joins, saved pipelines). In the middle, the lane view: one block per row, the dashed barriers between them naming the data level and quantity on that edge, a "crosses L1 → L2" badge on each block that changes level and a "bridge" badge on each one that changes shape. The ingest adapter heads the lane and the record adapter ends it. The wind product comes in on its own lane and joins at `quantify` through `wind at sources`. A block's ⚙ opens its exposed parameters, each in one of the five states.
- **The inspector.** Clicking a block, or an edge (in or out), shows the contract card of that edge and the data on it in a viewer chosen by its contract (a map, a histogram with its density, a scatter, a spectrum), with the preview worker's cache line under it.
- **Compare.** A variant swaps one block (here the EMIT product for EnMAP's); the two results swipe over each other, and a table compares them at the result contract, with the blocks recomputed from the swap down.

## Why

Today a pipeline is code. The methane chain is `plumax.pipelines.EmitPlumes`, run by the `record_emit_scene` step, and trying anything different means editing it: interpolate another way, threshold differently, use a new detector, point it at another sensor. Each experiment is a branch or a notebook, its results land wherever that notebook wrote them, and comparing two of them is done by hand.

The pieces to do better exist. pipekit composes, serialises and caches operators; geoapps runs jobs, records lineage (`lineage.recipe`, `lineage.snapshot`), keeps runs per stream (`core.run.stream`, with the sandbox streams of J4) and serves rasters through titiler. `EmitPlumes` is already a chain of existing operators (`UnitAbsorptionTarget`, `MatchedFilter`, `PlumeMask`, `PlumeVetting`, `EffectiveWindSpeed`, `IMEEstimate`, …). What is missing is a surface that puts them together, and the conventions that make one person's block fit another's pipeline. The design plan's stage 8 (what if the wind product changes?) is the first question this surface answers.

## The shape of every pipeline

```mermaid
flowchart TB
    files["product files<br/>EMIT L1B, EnMAP, ERA5, a provider's plume list, …"]
    ingest["ingest adapter<br/>format, auth, calibration, geolocation"]
    entry["the product's contract<br/>at the level the provider ships"]
    science["science blocks<br/>[retrieval] → [detector] → [quantify], each a pipeline you can open"]
    result["result contract<br/>looks, candidates, recipe, evidence"]
    record["record adapter<br/>marks checked (L2), written through geoapps_db.repo"]
    rows["rows<br/>production, or a sandbox stream"]
    files --> ingest --> entry --> science --> result --> record --> rows
```

The adapters do only what is particular to a product (its format, its auth through geocloud's credentials, its calibration, attaching its geolocation) or to a kind (checking its marks, writing its rows). Anything scientific is a block, so it can be swapped and compared: bad-band masking, destriping, regridding, orthorectification. EMIT's reader shows why the line matters: it returns the swath with its GLT and does not orthorectify, the matched filter runs on the swath, and only the outputs go through the GLT. Orthorectification is therefore an ordinary block, early or late, and the Lab can compare the two choices.

Inputs stay where they live. A team's L1 scenes and model fields are already in its own stores, where its pipelines read and rebuild from them, so an ingest adapter reads them there and geoapps does not copy them; data-sharing policies usually allow sharing one's own products and not resharing raw data, which points the same way.

## Contracts

### Level, quantity and shape

A contract says three things about the data on an edge, and each answers a different question.

**The level** says what information the data holds ([geostack #486](https://github.com/jejjohnson/geostack/issues/486), decided 16 Dec 2026):

| Level | Name | Holds |
| --- | --- | --- |
| L0 | Unstructured observations | raw instrument output: counts, packets |
| L1 | Structured observations | calibrated, georeferenced measurements |
| L2 | Retrieved observations | a geophysical variable per measurement, on the sensor's geometry, gaps where retrieval fails |
| L3 | Gridded observations | L2 on a common grid or as objects, with no value where nothing was observed |
| L4 | Model-informed | any value a model or a prior supplied: a filled gap, an analysis, a reanalysis or forecast, a quantity that needs model input |
| L5 | Derived products | custom products built across scenes or time to answer a question |

Plume masks are L3 (segmented observations), a flux is L4 (it needs a model's wind), and persistence as we define it is L5. Filling a gap in a gridded product makes it L4 whatever the method, whereas repairing a dead pixel inside an L1 or L2 product does not change its level.

L4 has three stages, by which observations an estimate of the state $x_t$ at valid time $t$ uses: it estimates $p(x_t \mid y_{\le s})$ from the observations $y$ up to time $s$, and

| Stage | Condition | Examples |
| --- | --- | --- |
| forecast | $s < t$ | an NWP forecast; a hindcast started from a reanalysis |
| analysis | $s = t$ | a kriged map from the day's observations; DUACS near-real-time maps |
| reanalysis | $s > t$ | ERA5; DUACS delayed-time maps |

The stage is written as a word ("L4 · reanalysis") and inherited by what is built from it, so a flux computed with ERA5 wind is a reanalysis-stage product; a product that mixes stages takes the weakest.

**The quantity** is a CF-style variable with canonical units: a standard name where CF has one, our own where it does not (a methane enhancement). The contract fixes the unit, so adapters convert on the way in: plumax's chain works in mol m⁻², EMIT's L2B product ships ppm·m, and no science block should have to know.

**The shape** decides the carrier and where the operators live ([geostack #487](https://github.com/jejjohnson/geostack/issues/487)):

| Shape | What it is | Carrier | Operators |
| --- | --- | --- | --- |
| scene | one acquisition on its own geometry, with bands | `GeoArray`, `GeoSwath` | geotoolz |
| field | many acquisitions or a model run on a shared grid with named coordinates, usually time | xarray | xrtoolz |
| collection | discrete things: points, tracks, plumes, records | `GeoPoints`, tables | geocatalog, pandas |

Scenes sit at L0 to L3, fields at L3 to L5 and collections at any level, so the old rule of thumb (geotoolz below L3, xrtoolz from L3 up) holds everywhere except L3, where plume masks are scenes and binned daily grids are fields. An operator that changes shape (IME turns masks into one row per plume; the wind join reads a field at the plumes' origins) is a **bridge**; where bridges live in the stack is open on #487, with today's overlaps listed.

### Where contracts live

- **The mechanism** (typed ports, validation when wiring and when running, the description a contract card is drawn from) is pipekit's ([pipekit #449](https://github.com/jejjohnson/pipekit/issues/449)).
- **The contracts** live in a small package at the bottom of the geotoolz workspace, `geotoolz-contracts` (`geocontracts`), extracted rather than written ([geotoolz #926](https://github.com/jejjohnson/geotoolz/issues/926)): `xrproducts.types` moves into it (the CF `Variable` registry with its validators, `BBox`, `TimeRange`), with `xrops.cf`'s and `xrops.ocn`'s validators, and it adds the levels, the stages, the shapes and `Contract`. This also removes xrtoolz-ops' dependency on a reader package, which it has today only to import that registry.
- **The scene bundle** is geoarray's ([geotoolz #927](https://github.com/jejjohnson/geotoolz/issues/927)): a sensor-agnostic `Scene` holding one acquisition's data carrier (band description in its per-band attrs), a carrier of viewing geometry (solar and view zenith and azimuth) and its provenance (scene id, time, sensor, snapshot).
- **Every reader declares its contract** at whatever level its provider ships ([geotoolz #928](https://github.com/jejjohnson/geotoolz/issues/928)): EMIT L1B is an L1 radiance scene, EMIT L2B CH4ENH an L2 enhancement scene, a provider's plume list an L3 or L4 collection, ERA5 an L4 · reanalysis field. The reader places it by the level test and keeps the provider's own label as provenance.
- **Behaviour stays higher up.** radtrax builds its instrument from a `Scene` ([radtrax #368](https://github.com/jejjohnson/radtrax/issues/368)); plumax computes IME from validated masks.

A product's lane in the editor starts at the barrier its contract names. An EMIT L2B lane starts below the L2 barrier and skips retrieval, as walkthrough 01 already describes for kinds that read an L2 column, and a downloaded plume list enters at L3, where it can be compared with our own detector's output.

```python
# Shapes: band, row, col = the EMIT swath
# proposed (geocontracts, geotoolz #926)
L1_RADIANCE_SCENE = Contract(
    level="L1",
    variable=REGISTRY["toa_spectral_radiance"],
    shape="scene",
    requires=("wavelengths", "fwhm"),
)
# proposed (geoproducts, geotoolz #928)
# (band, row, col) GeoSwath, µW cm⁻² sr⁻¹ nm⁻¹
scene = emit.read_l1b(granule)
# proposed (geocontracts, geotoolz #926)
report = L1_RADIANCE_SCENE.check(scene)
```

### Contracts at every zoom

Every block declares the contract on each of its edges, and a block made of others takes its input contract from its first child and its output from its last, so the contract of a saved pipeline is never written by hand. The running example:

| Block | In | Out |
| --- | --- | --- |
| [EMIT product] | EMIT L1B granule | Scene · L1 · swath |
| [retrieval] | Scene · L1 · swath | Enhancement · L2 · scene |
| · [preprocess] | Scene · L1 · swath | Scene · L1 · grid |
| · · rescale, flip, bad-band mask | Scene · L1 · swath | Scene · L1 · swath |
| · · regrid | Scene · L1 · swath | Scene · L1 · grid |
| · interpolate | Scene · L1 · grid | Scene · L1 · grid |
| · matched filter | Scene · L1 · grid | Enhancement · L2 · scene |
| [detector] | Enhancement · L2 · scene | Plume masks · L3 · scene |
| [ERA5 wind] | ERA5 hourly files | Wind field · L4 · reanalysis · field |
| [wind at sources] | Wind field, Plume masks | Wind at the sources · L4 · reanalysis · collection |
| [quantify] | Plume masks, Wind at the sources | Plumes · L4 · reanalysis · collection (the result contract) |

A block that needs a grid refuses a swath when the wire is drawn, not when it runs. A block may also keep a type and tighten it: bad-band mask gives a Scene with fewer bands, and the band description it carries says which.

The result contract is `SceneResult` in geoapps-core (`geoapps_core.result`), made kind-agnostic in #83 (19 Dec 2026): the envelope (scene, recipe, looks, evidence, candidates) is the same for every kind, and each kind binds its candidates' marks to the model it already registers, `SceneResult[kind.marks]` (the methane kind's is `PlumeSceneResult`), so marks that do not fit are refused when the result is parsed, before a row exists (gate L2).

## Blocks, nesting and levels

A block is an operator or a pipeline, and a saved pipeline in the bank is a block like any other, so a pipeline can be read at whatever zoom suits the reader:

```text
level view      [EMIT product] → [retrieval] → [detector] → [quantify]
open [retrieval]
stage view      [preprocess] → interpolate → matched filter
open [preprocess]
operator view   rescale → flip → bad-band mask → regrid
```

The lazy way to build a pipeline is one block per standard level, and the careful way is to open those blocks and work inside them. Both are the same saved object. In the editor every level edge is a dashed barrier across the canvas, an operator that crosses a level (the matched filter, the threshold inside [detector]) carries a badge saying which, and a bridge carries its own.

A saved block is versioned by content. Its hash is computed from its own settings and the hashes of what it contains,

$$h_b = \mathrm{SHA256}(h_{\mathrm{op}} \Vert h(\kappa_b) \Vert h_{c_1} \Vert \dots \Vert h_{c_k})$$

where $h_{\mathrm{op}}$ identifies the operator class and its package version, $\kappa_b$ is the block's settings and $c_1, \dots, c_k$ are its children (or, in a graph, its inputs) in order. Intuitively, two blocks with the same hash compute the same thing, so the hash is at once the version, the cache key and the diff; `SceneResult`'s recipe hash is this rule for a three-block chain. Opening a block only shows its inside, and editing the inside makes a new version, so whatever used the old one still reproduces.

## Graphs with more than one input

Quantifying a plume needs the wind, and the wind comes from another product (ERA5's hourly reanalysis, GEOS-FP, a mesoscale run) on its own grid and clock. So a pipeline is a graph with as many sources as it needs: each has its own ingest adapter and lane, and the lanes meet at blocks with more than one input.

```mermaid
flowchart TB
    subgraph plume["plume lane"]
        p1["[EMIT product]"] --> p2["[retrieval]"] --> p3["[detector]<br/>Plume masks · L3 · scene"]
    end
    subgraph wind["wind lane"]
        w1["[ERA5 wind]<br/>Wind field · L4 · reanalysis · field"]
    end
    j["[wind at sources]<br/>select ± 1 h, interpolate to origins, mean and spread"]
    q["[quantify]<br/>U_eff, then Q = U_eff IME / L"]
    p3 --> j
    w1 --> j
    p3 --> q
    j --> q
```

On the running example the wind lane gives $U_{10}$ = 7.5 m s⁻¹ at the source (the mean of the three ERA5 hours around the overpass), so $U_{\mathrm{eff}}$ = 0.34 × 7.5 + 0.44 = 3.0 m s⁻¹ and, with IME = 439 kg and L = 657 m, Q = 2.0 kg s⁻¹ = 7.2 t h⁻¹. plumax's 10 m wind at a point and a time ([plumax #508](https://github.com/jejjohnson/plumax/issues/508)) is the operator inside the join.

**Alignment is explicit operators.** Two inputs can both meet their contracts and still not belong together (a wind field that ends an hour before the overpass), so the join does no implicit alignment: inside [wind at sources] it is `select ± 1 h` (time) and `interpolate to origins` (space, geoops' `InterpAt`), each visible, inspectable and swappable. Where alignment is generic (resampling onto another field's grid, the nearest time step) a generic operator from the bank does it. What is left to the join is a guard that refuses inputs that still do not line up, checked on the contracts' metadata as soon as a preview runs.

**Each lane caches on its own.** A block's key is its operator, its settings and the keys of its inputs, so changing the detector's threshold reruns the detector, the join (the origins moved) and the quantification, not the wind fetch; changing the wind product reruns its lane, the join and the quantification, not the retrieval. Fan-out works the same way, and a saved block with two inputs has two input ports.

## Parameters

Every operator shows its settings in a dropdown on its block. The form is generated, never written: pipekit's `ConfigMixin` derives an operator's config from its keyword-only constructor, and the type of each argument picks the control (a `Literal` becomes a choice, a number with a unit a number field). Each parameter is in one of five states:

| State | Means | Example |
| --- | --- | --- |
| default | left at the constructor's default; editable | `interpolate.method = linear` |
| set | changed in this pipeline; editable, and shown so a reader sees what differs | `threshold.alpha_thr`, once moved |
| locked | pinned by the block's author or by a contract; a change means a new version of the block | `calibrate.to_units`, the vetting model's registered version |
| from input | filled from the input's contract, so it follows the data | the matched filter's target, built from the scene's instrument |
| fitted | θ learned in training; changed by retraining and promoting | $\theta_a$ = 0.34, $\theta_b$ = 0.44 m s⁻¹ in $U_{\mathrm{eff}}$ |

Changing a parameter changes the block's hash, so the pipeline becomes an unsaved version and the preview reruns that block and what is downstream of it. A block made of others exposes the inner parameters its author chose at its edge, like a function's signature: [retrieval] offers the interpolation method and the number of clusters, [detector] the threshold. pipekit needs per-parameter metadata (choices, bounds, unit, a one-line description, whether it can be locked) and the exposure of inner parameters ([pipekit #450](https://github.com/jejjohnson/pipekit/issues/450)); geoops' parameter vocabulary, which its operator contract test already checks, is where it starts.

Operators that hold a live object (a forward model, a vetting table, a trained network) set `forbid_in_yaml` today and cannot be saved. A saved pipeline refers to them by a registered version instead ([pipekit #451](https://github.com/jejjohnson/pipekit/issues/451)), which is what lets `EmitPlumes` become a graph of its stages in the bank ([plumax #514](https://github.com/jejjohnson/plumax/issues/514)).

## The Lab

The Workbench and the Model lab are one app, the **Lab**, with three tabs, because edit, compare and promote are one loop and the permission split fits inside one app. geoapps keeps six apps.

### Build

The bank on the left lists every registered operator and every saved pipeline. The editor is a **lane view**: blocks stacked by level between the barriers, joins coming in from the side, blocks that open in place. It reads on a phone and needs no layout engine. A free **canvas view** (React Flow, laid out by elkjs) arrives when graphs need it (#92); to keep that switch cheap, the graph and every editing action (add, wire, swap, set a parameter) live in a model that neither view owns, so the canvas is a second renderer.

Live means two speeds. A **preview** runs the pipeline on a small window of one scene and shows any block's output when it is clicked; each block's output is cached under its hash and its input's hash, so nudging a threshold reruns only what is downstream ([pipekit #448](https://github.com/jejjohnson/pipekit/issues/448)). A **run** is the whole scene or archive, submitted as a job (`run_pipeline`, #85) into a sandbox stream (J4), its outputs written as COGs and shown through titiler. Previews cannot run in the API, which runs no JAX, so they need a warm worker that keeps the libraries loaded (#86); it is the one new service.

### Looking inside the pipeline

Clicking a block opens the inspector: the contract on each of its edges (fields, shapes, units) and the data crossing the chosen edge. Viewers belong to contract types, not to operators, so a new operator that outputs a known contract can be inspected the day it is added.

| Viewer | For | On the running example |
| --- | --- | --- |
| Map | any field, on a swath or a grid | the scene in false colour, α̂ with the plume, the masks; a swath drawn through its lat/lon, so a flip is obvious |
| Histogram and density | any field or band | α̂ with its kernel density and the threshold line |
| Spectral signature | any cube | a plume pixel against the background, masked bands shaded, and their ratio over the 2.3 µm window |
| Scatter | any two quantities per pixel | band against band (plume pixels sit below the background line); α̂ against albedo, where a bright surface leaking into α̂ stands apart |
| Time series | anything with a time axis | $U_{10}$ at the origin over the hours around the overpass, the ± 1 h window shaded |
| Table | any collection | components with their scores; plumes with IME, L and Q |
| Before and after | a block whose edges share a type | the two histograms overlaid, or the difference map |

Map, histogram and spectrum come with Build (#87); scatter, time series and before and after follow (#91).

### Compare

A **variant** is a base pipeline with one or more blocks swapped, at any zoom: the whole [retrieval], or the regrid inside its [preprocess], or the product. Base and variants share every block upstream of the swap, so the shared part is computed once, and the comparison happens at the edge of the swapped block, or at the first edge after it that both sides share:

| Swapped | Compared at | Measured |
| --- | --- | --- |
| regrid, interpolation | the edge of [preprocess] | the maps, pixel by pixel; then everything downstream |
| detector | the edge of [detector] | masks against a frozen label set: precision, recall, F1 |
| product (sensor) | the result contract | plumes and fluxes per source; flux error against truth |
| wind product | the result contract | Q per source, ERA5 against GEOS-FP; only the wind lane, the join and [quantify] rerun |

Three kinds of input feed a comparison: frozen label sets (`repo.freeze_label_set`) for whether real plumes were found, scene sets for how results change across the archive, and synthetic scenarios with known truth for whether the flux is right. geobench builds such scenarios, and radtrax's forward model renders a known plume through any instrument's band responses (#89).

The first real product swap is EMIT to EnMAP: the EnMAP reader ([geotoolz #880](https://github.com/jejjohnson/geotoolz/issues/880)) and its instrument ([radtrax #355](https://github.com/jejjohnson/radtrax/issues/355)) give a variant whose lane enters at the same L1 barrier. The pixels do not line up (30 m against 60 m), so the two are compared at the result contract, first on a synthetic plume rendered through both instruments and then on coincident overpasses where they exist.

### Promote

Promotion makes a pipeline version the one production runs on a stream. Production is what the scheduled jobs run on every new scene (today `record_emit_scene` on each EMIT granule), and only its records reach the review queue, the alerts, the events, the exports and the L5 products; anything run from Build or Compare writes to a sandbox stream that reaches none of them (gate J3). This extends J1 from models to pipelines (#90).

- **Who.** Only the users of the group a stream names may promote on it, and a promotion carries the comparison that justified it.
- **History is rows.** Each stream has a production row per version with a `valid` range; promoting v4 closes v3's range, opens v4's and records that v4 was promoted from v3, by whom and on what evidence (#84). Rolling back is promoting v3 again.
- **Nothing is deleted.** A superseded version's detections, labels and fluxes stay, marked superseded, and so do its L2 and L3 rasters, which are small (one float32 field over an EMIT scene is about 6 MB before compression). Anything else can be rebuilt from the team's own store, as every record names its pipeline by content hash and its input by a pinned snapshot.

Whether a promotion reprocesses the archive is decided by the comparison, in three classes:

| Class | When | Then |
| --- | --- | --- |
| identical | the same results | promote, no review |
| compatible | no validated plume gained or lost; matched outlines overlap by IoU ≥ 0.8; $\lvert \Delta Q \rvert \le 0.5\,\sigma_Q$ for 95 % of matched plumes (a starting point, tuned on the first real promotions) | promote, no backfill |
| breaking | anything else | shadow, backfill, review, switch |

A breaking change runs in four steps. v4 runs beside v3 on new scenes and, as a backfill into a shadow stream, over the span the active L5 products cover plus the full history of watched sites, newest first (the whole archive on request, older spans on demand). The group reviews the diff: plumes found and lost, fluxes that moved; labels carry over where shapes overlap (IoU ≥ 0.5, gate E1), the rest go to the queue, and plumes found only in the backfill never raise alerts. Then one promotion moves new scenes and the archive together, and the L5 products are rebuilt on v4 alone. The rule underneath is that an L5 product is built from one pipeline version and says which, so new scenes and the archive can move at different speeds without its series showing a step that the pipeline caused.

## What exists and what is needed

| Piece | Today | Needed | Where |
| --- | --- | --- | --- |
| Graph, save, safe load | `Graph` with several `Input`s, `dumps`, `loads_sandboxed` | stable node ids, replacing a node, a diff between graphs | [pipekit #447](https://github.com/jejjohnson/pipekit/issues/447), after [pipekit #222](https://github.com/jejjohnson/pipekit/issues/222) |
| Cache by content | `Cache`, `Memoize` | keys from block and input hashes, shared across runs | [pipekit #448](https://github.com/jejjohnson/pipekit/issues/448), beside [pipekit #441](https://github.com/jejjohnson/pipekit/issues/441) |
| Typed ports | `backends` per operator | ports that carry a contract, checked when wired and when run | [pipekit #449](https://github.com/jejjohnson/pipekit/issues/449) |
| Parameters | configs from keyword-only constructors; geoops' parameter vocabulary | per-parameter metadata; exposed inner parameters | [pipekit #450](https://github.com/jejjohnson/pipekit/issues/450) |
| Models in saved pipelines | live objects refuse serialisation | references to registered versions | [pipekit #451](https://github.com/jejjohnson/pipekit/issues/451) |
| Contracts | `xrproducts.types`, `xrops.cf`, `xrops.ocn` | `geotoolz-contracts`: levels, stages, shapes, `Variable`, `Contract` | [geotoolz #926](https://github.com/jejjohnson/geotoolz/issues/926) |
| Scene | `GeoArray`, `GeoSwath`, per-band attrs | a `Scene` bundle with geometry and provenance | [geotoolz #927](https://github.com/jejjohnson/geotoolz/issues/927) |
| Readers | each reader's own output | every reader declares its contract | [geotoolz #928](https://github.com/jejjohnson/geotoolz/issues/928) |
| Instruments | `emit_instrument` from an EMIT image | instruments from a `Scene` | [radtrax #368](https://github.com/jejjohnson/radtrax/issues/368) |
| The methane chain | `EmitPlumes`, one operator | a graph of its stages, models by reference | [plumax #514](https://github.com/jejjohnson/plumax/issues/514) |
| Result contract | `SceneResult` in geoapps-core, generic in the marks (done) | a kind-agnostic envelope, marks per kind | geoapps #83 |
| Versions and promotions | `lineage.recipe`, `core.run.stream` | production rows per stream, promoted from, evidence, superseded marks | geoapps #84 |
| Runs | steps run as jobs | `run_pipeline` into a stream | geoapps #85 |
| Preview | none | a warm worker, a window, a cache by hash | geoapps #86 |
| The Lab | the Model lab's label sets | Build, Compare, Promote, viewers, joins | geoapps #87 to #92 |
| EnMAP | none | reader and instrument | [geotoolz #880](https://github.com/jejjohnson/geotoolz/issues/880), [radtrax #355](https://github.com/jejjohnson/radtrax/issues/355) |
| Wind at a source | ERA5 and WRF on an analysis grid | $U_{10}$ at a point and a time | [plumax #508](https://github.com/jejjohnson/plumax/issues/508) |

## Phasing

1. **Contracts first.** `geotoolz-contracts`, the `Scene` bundle, readers declaring contracts, and the result contract made kind-agnostic; `record_emit_scene` reads the second. Nothing visual yet, and everything after depends on it.
2. **Build, in lanes.** One product, the bank, the lane view with barriers, parameter dropdowns, the inspector (contracts, map, histogram, spectrum), preview on a window, save, and run as a job into a sandbox stream.
3. **Nesting and joins.** Blocks that open, saved pipelines in the bank, exposed inner parameters, joins with the ERA5 wind lane, scatter, time series and before-and-after viewers.
4. **Compare and Promote.** Variants, comparison at an edge, the three change classes, shadow streams, backfill and the switch.
5. **EnMAP.** The first product swap, end to end.

The canvas view comes when a pipeline outgrows lanes.

## Decisions

| Decided | Instead of |
| --- | --- |
| A pipeline is a pipekit `Graph`, loaded only with `loads_sandboxed` | a geoapps-specific format, or user code |
| Ingest and record adapters around a pipeline; adapters do only what is particular to a product or a kind | each pipeline reading files and writing rows its own way |
| A contract is level × quantity × shape; the level says what the data holds, the shape picks carrier and operators | one switch from rasters to xarray at L2 \| L3 |
| Levels by the information held (geostack #486); L4 split into forecast, analysis, reanalysis, inherited downstream | the old L3 ("a gap-filled grid"); one undivided L4 |
| Contracts in `geotoolz-contracts`, extracted from `xrproducts.types`, `xrops.cf` and `xrops.ocn`; a `Scene` bundle in geoarray; every reader declares its contract | contracts per reader package, or in radtrax |
| Alignment in joins is explicit operators; the join only guards | joins that align their inputs implicitly |
| Every parameter shown with its state; an edit makes a new version | settings hidden in code |
| One app, the Lab, with Build, Compare and Promote | a seventh app, or a mode of Research |
| The lane view first; a canvas over the same graph model later | a node-editor library from day one |
| Promotion by a stream's group, recorded as rows; superseded results kept; inputs read from the team's stores, never copied | anyone promoting; deleting old predictions; copying raw inputs |
| Identical, compatible and breaking changes; a breaking one shadows, backfills, is reviewed and switches at once; an L5 product never mixes versions | always or never reprocessing the archive |

## Open questions

1. The tolerances that make a change compatible: the ones above are a starting point, to be tuned on the first real promotions.
2. Where bridges live (operators that change shape), with the use cases and contradictions in today's code (geostack #487).
3. Whether any level other than L4 earns sub-levels (geostack #486).
4. Whether geocatalog's `GeoSlice` duplicates `BBox` and `TimeRange` ([geotoolz #926](https://github.com/jejjohnson/geotoolz/issues/926)).
5. Where readers of collections live (geostack #487).
6. Whether the Lab should become an optional app, for instances that only label and monitor.

## Uses from core

- [principles](../core/target-principles.md)
- [pipelines, contracts and streams](../core/target-pipelines.md)
- [jobs, schedules and rules](../core/target-jobs-and-rules.md)
- [provenance and history](../core/target-provenance.md)
- [the shell](../core/target-shell.md)
- [who may do what](../core/target-access.md)

## Adds to core

What this design asks of the shared pages and the other apps. Each item moves into the core page it belongs to once this design is decided.

- **The design plan.** The Model lab of workstream J becomes the Lab; J1's promotion extends from models to pipelines, and J4's sandbox streams are where Build and Compare write. Stage 8 (a different wind product) is a variant of the wind lane.
- **The data levels.** geoapps names levels in its interface now, so its docs follow geostack #486 and say "gate L2" and "level L2" apart ([geoapps #81](https://github.com/jejjohnson/geoapps/issues/81)).
- **The apps' pages.** The Model lab page becomes the Lab page ([geoapps #73](https://github.com/jejjohnson/geoapps/issues/73)).
