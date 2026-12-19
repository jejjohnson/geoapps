# The Labeller: a person's verdict on every predicted plume

Dec 17, 2026 · \@J. Emmanuel Johnson · draft in review: the design below has been shaped in review, but its open questions are not decided yet and no issues are filed

> **Moved 19 Dec 2026** from `docs/design/09-labeller.md` into the target state's app pages ([design index](../../design-index.md)). The design itself is unchanged; what it shares with the other apps is now in the [core](../core/target-principles.md), which wins where the two differ, and "Where this leaves the other documents" became "Adds to core".

## In short

- **One question per detection, with the evidence beside it.** Is this a methane plume, from where it seems, and is its outline right? The enhancement, the mask, the wind and the infrastructure sit on one map over a free basemap, a few checks sit beside it (each marked held or estimate), and other views of the same pixels (the spectrum, histograms, a scatter against the surface's brightness, the vetting statistics) are one click away.
- **Candidates, drafts and labels.** What the model produces is a candidate; an analyst's outline in progress is a draft (theirs alone, nothing downstream); a signed verdict is a label; a second analyst's agreement makes it confirmed, and a confirmed label can be public. Every detection shows where it stands on that ladder, wherever it appears.
- **Candidate mode.** Correcting an outline is its own page, reached from a detection or a sampled patch: a threshold, a polygon and a brush, with undo, clear and reset, and a panel that compares the outline with the candidate (or an earlier draft) as it changes.
- **The model gets credit, and nothing it predicted is deleted.** A redraw keeps the model's mask beside the analyst's and asks why, so the model is credited with finding the plume and marked down only on its outline. A prediction that led to a label is locked as a training example; a rejected one stays as a labelled false positive. What an analyst can undo is their own verdict.
- **Four tabs.** The queue (what to look at next, with an inbox of what is urgent), the plumes (every detection in any state, filtered as the analyst chooses), the scene (looked at whole, found by its name, then entered one detection or one sampled patch at a time) and the source (its plumes, its time series of four outcomes per look, and the quality of its labels).
- **Labels outlive the model.** A label belongs to a scene and a shape, so it carries over to a reprocessed detection when they overlap enough, and the ones that do not become a list of disagreements.

**The mockup.** [The interactive review page](https://jejjohnson.github.io/geoapps/mockups/09-labeller-review.html) is the page this design was shaped on, with its reasoning and open questions as they stood. [The mockup](https://jejjohnson.github.io/geoapps/mockups/09-labeller-app.html) is the app alone, and it is embedded under "The mockup" below. Both are kept in `docs/design/mockups/` (`09-labeller-review.html` and `09-labeller-app.html`) and open in a browser with no build. Where either differs from this document, this document wins.

## The mockup

```{iframe} https://jejjohnson.github.io/geoapps/mockups/09-labeller-app.html
:width: 100%
:title: The Labeller mockup
```

[Open the mockup full screen](https://jejjohnson.github.io/geoapps/mockups/09-labeller-app.html).

- **Queue.** An inbox strip above the list (high priority, a window closing), one line per detection with its place and priority, and the map. Above the map, Map, Spectrum, Histogram, Scatter and Vetting switch between views of the same pixels; on the map, Layers opens the basemaps, the scene's own layers and the enhancement's opacity. Under the map: the detection's ladder, its flux, probability and whether it would notify, and Confirm, Edit outline, Reject (with a reason) and Unsure, on the keys c, d, r and u (j and k move). The checks and the priority's terms are folded away; the checks open on their own when one fails. A decided detection says what is kept, offers a second analyst's Agree or Disagree, Publish once confirmed, and Retract my verdict.
- **Candidate mode,** a page with no tab of its own. The candidate's ladder, the map with Threshold, Polygon, Paint and Erase, then Undo, Clear outline and Reset to the candidate; beside the map, the candidate against yours with their difference (IoU, pixels, mean enhancement, signal to noise, absorption shape, brightness correlation, a rough flux) and the two histograms and spectral ratios drawn over each other; Compare with (the candidate or a draft), the reasons when the outline differs, Submit as a label, Save draft, Discard my drafts and Back. Every shape has one colour on the map and in every chart (the candidate violet, yours teal, a draft amber), named in a key.
- **Plumes.** Filters on the left (a search, state, sensor, location, source, dates, flux with or without detections below their limit, the model's probability, the analyst, redrawn only), each active one as a chip that removes it; the results as a table of ten or a grid of six a page, sorted by date, flux, probability or state; a detection opens with its ladder and links to candidate mode, the queue, its source and its scene.
- **Scene.** A search box that takes a scene's name or any part of it (an EMIT granule, a Sentinel-2 tile, a Landsat path and row, a date); the scene whole, with its detections (solid boxes) and sampled patches (dashed); a detection opens in the queue, a patch on its own, where it is answered "nothing here", "a surface that looks like one", or outlined in candidate mode.
- **Source.** Count detections from labelled or confirmed, then three views: Plumes (every detection and rejected candidate on one scale, with its state and who gave each verdict), Time series (the four outcomes of each look against the band of detection limits, each detection marked by its state) and Label quality (how the model did, the reasons for redrawing and for rejection, agreement on the sample reviewed twice and calibration, at the source, its location or everywhere).

The scenes, basemaps, plumes and numbers in the mockup are illustrative; the priority follows the formula below.

## Why

The Labeller today is one panel of about 140 lines over four routes. It lists the predicted detections in order of their priority (computed when they are imported), shows a card with the flux, sensor, time, probability, viability, priority, age and scene, takes a note, and records confirm or reject on two keys. A verdict is one transaction (`repo.record_verdict`): a label anchored to the scene and the shape, the detection's new status, the source's events rechained and the watch alerts raised, and a second analyst who reaches the same detection gets a conflict, not a second verdict. Redraw exists in the API but not on the map, label sets can be frozen (`repo.freeze_label_set`) but not from the app, and the overlap rule that carries a label to a reprocessed detection (`geoapps_core.masks.label_carries_over`) is a function no job calls yet.

What it lacks is mostly what a person needs to decide well: the imagery itself (the card shows numbers, the map shows the outline), the checks that separate a plume from a bright roof or a cloud edge, a way to say why a detection is rejected or redrawn, a way to add a plume the model missed, and any view of whether the labels agree with each other. Workstream E of the design plan asks for most of it (labels that survive reprocessing, sampled negatives, the window-closing alerts); this document puts it in one app.

## The running example

The EMIT scene of 28 November over the Permian. The segmenter found a plume next to pad 7, about 410 ± 150 kg/h, with a probability of 0.81, and it lands at the top of the queue. Three questions follow, in this order.

1. **Is it real, and is the outline right?** The enhancement lines up with the wind, starts at the pad, has methane's absorption shape and sits on a plain surface; the mask cuts the tail short, so the analyst opens it in candidate mode, redraws it and submits the label with a reason.
2. **What did the model miss?** A few patches of the same scene where the model found nothing are sampled for review; one has a faint plume at tank battery 9, which the analyst opens on its own and outlines.
3. **Is the source's record consistent?** Pad 7's plumes sit side by side with their labels, and its time series shows each look's outcome, so the next verdict agrees with the earlier ones and the persistence Attribution reads is right.

## The evidence for a verdict

A verdict is only as good as what the analyst sees, so the map of a detection carries the layers a person uses to tell a plume from everything that looks like one: the enhancement (the L2 product the detection came from, on a fixed scale so two plumes compare, with an opacity), the mask, the scene's own true colour (a roof, a road, a cloud edge or water at the overpass), the wind at the overpass, the infrastructure nearby (`ref.facility`, the source's assets) and the source's earlier plumes. These are the Lab's inspector viewers on one detection (#91), so a viewer added for a contract appears in both apps.

Under the layers sits a **basemap**, chosen from the free ones the instance offers: aerial photography (NAIP, 0.6 m, in the United States), satellite imagery (Esri World Imagery), Sentinel-2 cloudless, a terrain hillshade (from the Copernicus DEM) and streets (OpenStreetMap). They are usually sharper than the scene, so they are the quickest way to see that an enhancement sits on a ridge, a caliche pad, a road or a roof rather than downwind of a wellhead. A basemap is not the scene, though: it was taken on another day, so the scene's own true colour stays a layer. Their licences differ (NAIP is public domain, the others ask for attribution and some restrict use), so the instance config lists them like the Explorer's catalogs, and the map always shows the attribution.

The map is the shell's MapLibre map, so it pans and zooms: from the whole scene (about zoom 10 for EMIT) to where one product pixel is some 30 to 40 screen pixels (about zoom 16 to 17), opening on the candidate's outline with a margin. The range follows each sensor's pixel size.

Beside the map, a few **checks** summarise what the layers show, each marked held (a fact from our data) or estimate (a model's number): the absorption shape (radtrax's test that the plume absorbs like methane rather than like a surface, `radtrax.retrieval.absorption.d_norm`, which plumax runs in its vetting), the wind alignment (the angle between the plume's axis and the wind), the origin (the distance to the nearest facility), the surface (whether the mask overlaps a known false-positive surface) and the history (the source's earlier verdicts). The checks inform, they never decide, as the model's probability does not either: no score skips a verdict (E4).

### Other views of the same plume

Whether an enhancement is methane is often clearer in other views of the same pixels, so above the map sit four more, all computed through the detection's mask, or through the analyst's outline while they redraw, so they change as the outline does.

- **Spectrum.** The mean radiance of the plume's pixels against the background's, and below it their ratio beside methane's absorption shape fitted to it. A plume shows methane's dips near 2.3 µm; a bright roof shows a ratio above one with no dips. This is radtrax's absorption test, drawn.
- **Histogram.** The enhancement of the plume's pixels against the background's, with the model's threshold marked: whether the plume stands out of the noise or is the tail of it.
- **Scatter.** Each pixel's enhancement against its surface brightness at 2.2 µm. Inside a real plume the two are unrelated, whereas a retrieval artefact follows the surface (a correlation above 0.5 is flagged).
- **Vetting.** The numbers behind the checks, each with its test and marked held or estimate, in three groups: from the image on this outline (the absorption shape, the size, the peak, the signal to noise, the brightness correlation), from the model (its probability, and how many members of the ensemble agree) and from context (the wind alignment, the distance to a facility). plumax's vetting computes them when the plume is recorded; the image rows recompute while the analyst redraws.

## The verdicts

Every verdict is signed. A **confirm** labels the detection as the candidate drew it; a **redraw** labels it with a corrected outline and a reason; a **reject** marks it not a plume, with a reason from a short list (bright surface, cloud or cloud edge, water, sensor artefact, not methane by its absorption, other with a note), because the reasons are what the next model learns from. An **add** labels a plume the model did not produce, outlined from a sampled patch, with the analyst as its origin. **Unsure** is not a verdict: the detection stays a candidate and moves to a second analyst's list with the first one's note.

Each verdict stores who decided, when, and the imagery they saw (the basemap, the layers and the zoom), as the design plan asks (E4), so a notification built on a label can always cite the person and what they looked at.

## Candidates, drafts and labels

What the model produces is a candidate: a proposal, not a fact. What an analyst signs is a label. Between the two there is work in progress that is neither, an outline being corrected, which today has nowhere to live; so every detection climbs a short ladder, shown wherever it appears (in the queue, candidate mode, the plumes tab and the source's views, and as a layer in the Explorer):

1. **Candidate.** The model's detection, its mask and its numbers, as the model made them. A sampled patch starts with no candidate.
2. **Draft.** An analyst's outline, saved but not signed. It belongs to its author, goes nowhere downstream (no alert, no event, no attribution), and can be continued later or discarded.
3. **Labelled.** One analyst's verdict: the candidate as drawn, a redrawn outline with its reason, or "not a plume" with its reason. This is today's `validated` (or `rejected`) status.
4. **Confirmed.** A second analyst agrees, with an outline close enough to the first (an IoU threshold).
5. **Public.** Published under the kind's publish policy, which may ask for a confirmed label.

Each state has one marker everywhere: a hollow violet ring for a candidate, a dashed amber ring for a draft, a teal dot once labelled, a ring around it once confirmed, dark once public.

## Candidate mode

Correcting an outline is its own task, so it has its own page, reached only from a detection (Edit outline in the queue, a candidate in the plumes tab or in the source's history) or from a sampled patch (where there is no candidate). It holds one candidate and the analyst's drafts of it.

The map has the outline editor. A **threshold** on the enhancement, connected to the plume's origin, is how most outlines are fixed. Then by hand: a **polygon**, drawn vertex by vertex and closed on its first vertex, then stretched by a vertex or moved whole; or a **brush** that paints product pixels into the outline or erases them, for what no threshold fixes (two plumes merged, a bright patch touching the tail). Every edit can be undone one step at a time, the outline can be cleared to start from nothing, and where there is a candidate it can be reset to it. The brush paints product pixels and the numbers cover the whole outline, whatever the zoom.

Beside the map, a panel compares the outline with the candidate as it changes: the IoU, the pixels, the mean enhancement, the signal to noise, the absorption shape, the brightness correlation and a rough flux (the IME on this outline), in a candidate column, a yours column and their difference, with each value's test passed or failed, and the two histograms and the two spectral ratios drawn over each other. The comparison can be switched to an earlier draft, so a second attempt is judged against the first. Stretching a polygon into background shows the mean enhancement and the signal to noise fall as it goes, which is often the quickest way to find where a plume ends. Computing these numbers within a fraction of a second at each step is cheap for the pixel statistics on a crop; the spectral test is the preview worker's.

The page ends in three choices. **Save draft** keeps the outline as the next draft version and leaves the detection at draft. **Submit as a label** signs it: the candidate as drawn, or a redrawn outline, which asks why from a short list (the tail cut short, too large because it took in background, two plumes merged, part of the plume missed, the origin in the wrong place, or other). **Back** leaves without changing anything. The candidate itself is never edited here.

## Credit, and what is never deleted

A redraw is not a miss. The model found the plume and needed help with its boundary, so it should be scored that way: credited with the detection, and marked down only on its outline. That needs both shapes, so a redraw never overwrites the model's mask: the candidate stays as its own row, the analyst's outline is a label beside it, and the two together (with the reason) say exactly what the model got wrong. Scoring then separates two questions. Did the model find the plume? Confirmed and redrawn both count as found, a rejection is a false positive, and a plume added from a sampled patch is a miss. How good was its outline? That is the IoU between the two shapes, 1 for a confirm.

The same rule covers deleting. Nothing the model predicted is ever deleted, because every prediction with a verdict is a training example for the next model. A prediction that led to a label (confirmed or redrawn) is **locked**: it is kept with the verdict, and with the analyst's outline if there is one. A rejected prediction stays too, as a labelled false positive with its reason, which is exactly what the next model has to learn to avoid. What an analyst can undo is their own verdict: retracting it closes the label's validity and returns the detection to candidate (or to the analyst's draft), and the retracted label stays in the history, as new rows never an update in place. In the database this is a reference from each label to its prediction that refuses a delete, and no delete on predictions at all. Drafts are the one thing an analyst may discard, because they were never signed.

## The queue

The queue orders candidates by the design plan's priority,

$$
\pi_d = p_d v_d g(\hat{Q}_d) (1 + \beta n_d) u(a_d)
$$

where $p_d$ is the model's probability that detection $d$ is a plume, $v_d$ the viability of its scene, $g(\hat{Q}_d) = \log(1 + \hat{Q}_d / Q_{\mathrm{ref}})$ grows with the flux, $n_d$ is 1 when labelling $d$ would fire a watch, and $u(a_d)$ is 1 inside the notification window $\tau$ (72 hours) and decays with $\lambda$ (48 hours) after it. Intuitively, the top of the queue is the plume that is most likely real, large and urgent. The design plan asks for the terms to show beside each item (E5), so the panel under the map has a "why it is here" fold that draws them as bars, closed by default so it never crowds the decision: pad 7's plume has $\pi = 2.51$ because its probability and viability are high, its flux is four times the reference, and labelling it would fire a watch, which doubles it.

Two kinds of alert point at the queue (E5): a high priority, and a window closing (a plume that would fire a notification with less than a day of its window left). They land in an inbox, a strip above the queue that is empty when nothing is urgent. A detection past its window stays in the queue at lower priority, flagged, because it still counts for persistence and for training.

## The plumes, the scene and the source

The **plumes** tab is the plain catalogue beside the queue. The queue decides what to look at next; here the analyst decides, so it lists every detection in any state (candidates, drafts, labels, confirmed and public plumes, and rejected candidates) and shows every filter there is. The results are a table (ten to a page) or a grid of thumbnails on one scale (six to a page), and the filtered set can be exported. There is no map here on purpose: a map of plumes needs its own scales (the globe, a basin, a region, a source), which the Explorer already has, so plumes are a layer there with these same filters ([the Explorer](target-explorer.md), "Plumes as a layer", #119).

The **scene** is for looking, not deciding. It shows one scene whole, with its detections and a few patches sampled where the model found nothing, which is how missed plumes are found and how recall can be estimated rather than guessed (E3). A detection opens in the queue; a patch opens on its own, at the same zoom and with the same layers as a detection. A plume is never added from the whole scene, because at that zoom nobody can draw it well. A scene is found by its name: analysts often know the granule they want, so a search box takes the name or any part of it (an EMIT orbit and scene number, a Sentinel-2 tile such as T13SGR, a Landsat path and row) or a date, and every detection links to its scene.

The **source** has three views, and a switch above them that sets the state detections are counted from (labelled or confirmed): what is below it waits, faded, in neither the count nor the clear looks, so the persistence never rests on a candidate. *Plumes* sets every detection side by side on one scale and crop, with its state and who gave each verdict, so the same shape is not confirmed one week and rejected the next. *Time series* keeps apart the four outcomes a look can have:

- a **detection**, a plume above that look's detection limit, with its flux;
- a **detection below its limit**, a plume seen and labelled but too faint to measure, drawn inside the shaded band of detection limits;
- a **non-detection**, a clear look with no plume above its limit, which says only that the flux was below it (a candidate rejected as not a plume is one too, marked with a cross);
- **no valid look**, cloud, which says nothing either way.

Persistence counts detections of both kinds over the clear looks; the mean flux uses only the measurable ones; and the time-averaged flux takes non-detections as zero and detections below their limit at their estimate. For pad 7, counting from labelled, that is 5 detections (one below its limit) and 4 non-detections in 9 clear looks: a persistence of 0.56, a mean flux of 413 kg/h and a time average of about 193 kg/h. These are the numbers Attribution and the Watchlist read, from the same rows.

## Label quality, where it happens

Freezing a set of verdicts for training and evaluation answers a question about models, and the Lab is where those are asked (its Compare and Promote read frozen sets, #89 and #90), so it lives there. The statistics of the labels themselves stay here, in the source's *Label quality* view: how the model did (found as drawn, found and redrawn with the mean IoU, false positives, misses found in sampled patches, precision), the reasons for redrawing and for rejection, the agreement between analysts on a sample reviewed twice, and how well the model's probability matches the verdicts. They take a scope as the Explorer's zooms do (the source, its monitoring location, or everywhere) because the problems are local: a basin full of bright caliche pads has more bright-surface rejections and a model that is overconfident there. Pad 7 alone has six verdicts, too few for a calibration or a κ, so the view says so and shows the counts; at the basin's 431 the numbers mean something.

## Labels that survive reprocessing

A label belongs to a scene and a shape, never to a detection id, so when a scene is reprocessed (a new retrieval, a new segmenter) each label is matched to the new detections by overlap and carries over when $\mathrm{IoU} \ge 0.5$ (E1). A new detection never overwrites a labelled one; it is stored beside it and flagged "the algorithm disagrees", and the labels that match nothing become the reprocessing's quality report. Both land in a disagreements list in the queue, where an analyst settles them like any other item.

## What exists and what is needed

| Piece | Today | Needed | Where |
| --- | --- | --- | --- |
| Queue and priority | `repo.queue`, $\pi_d$ at import (`geoapps_core.priority`) | the terms behind a "why it is here" fold; queue modes | api, web |
| Verdicts | confirm, reject and redraw in `repo.record_verdict`, one transaction, conflicts refused | reasons, add, unsure to a second analyst, the imagery seen recorded with the label | core, db, api |
| Lifecycle | `predicted`, `validated`, `rejected` | candidate, draft, labelled, confirmed, public; one marker per state | core, db, api, web |
| Candidate mode | none | its own page: the editor (threshold, polygon, brush, undo, clear, reset), the comparison with the candidate or a draft, drafts saved | web, api, db |
| Nothing deleted | `supersedes_id` on detections | labels reference their prediction and refuse its delete; no delete on predictions; a retracted verdict closes into the history | db |
| Model credit | none | found as drawn, found and redrawn (with the IoU), false positives and misses, per source, location and everywhere | core, api, web; the Lab reads it |
| Basemaps | the shell's offline basemap | free imagery and terrain basemaps chosen per instance, with their licences and attribution | config, web |
| Evidence layers and views | the outline on the map | enhancement with an opacity, true colour, wind, infrastructure, earlier plumes; spectrum, histogram, scatter, vetting, recomputed on a redraw | web, radtrax, plumax vetting, #91 |
| Checks | none in the app | absorption shape, wind alignment, origin, surface, history, each held or estimate | steps, radtrax, plumax vetting |
| Alerts | `alert_mask` in core, not called | high priority and window closing, in the inbox | core, db, web |
| Plume catalogue | none | every detection in any state with its filters, a table and a grid a page at a time, export | db, api, web |
| Scene search | none | a scene we hold by its granule name or part of it, opened with its detections and patches | db, api, web |
| Sampled patches | none | patches with no detection sampled per scene, with a reason, each answered on its own | steps, db, web |
| Source over time | the detections table | its plumes with their states, and its time series of four outcomes against the detection limits | api, web |
| Label quality | none | agreement on a sample reviewed twice, reasons, calibration, at a source, its location or everywhere | core, api, web |
| Carry-over | `label_carries_over` in core, no job | a rematch job after reprocessing; disagreements as a queue mode | steps |
| Label sets | `repo.freeze_label_set` | freezing from the Lab | the Lab, #89, #90 |

## Phasing

1. **The lifecycle and what is never deleted.** The states, drafts, locked predictions, retraction as history.
2. **Evidence.** Basemaps, the layers, the checks, the other views, the imagery recorded with each verdict.
3. **Candidate mode.** The editor, the comparison, drafts, the reasons for a redraw.
4. **Verdicts that teach.** Reject reasons, add, unsure, second opinions and confirmed labels.
5. **The inbox and the queue's terms.** The alerts, "why it is here", queue modes.
6. **The catalogue, the scene and the source.** The plumes tab, scene search and sampled patches, the source's views.
7. **Label quality and credit.** The sample reviewed twice, agreement, reasons, calibration, how the model did.
8. **Carry-over.** The rematch job and the disagreements list.

## Settled in review so far

These came out of the review of the draft on 17 December 2026; the open questions below are not settled.

| Settled | Instead of |
| --- | --- |
| A ladder of five states (candidate, draft, labelled, confirmed, public), one marker each, shown wherever a detection appears | predicted and validated only |
| Candidate mode as a page of its own, reached from a detection or a patch, comparing the outline with the candidate or a draft as it changes | redrawing inside the queue |
| A drawn outline (polygon and brush, with undo, clear and reset), not only a threshold | a threshold slider alone |
| A redraw keeps the model's mask and asks why; the model is credited with the detection and scored on its outline | the analyst's outline replacing the model's |
| Nothing the model predicted is deleted; an analyst retracts only their own verdict | deleting a wrong prediction |
| Free basemaps under the scene's layers, and other views of the same pixels (spectrum, histogram, scatter, vetting) | the scene's layers only |
| Four tabs: queue, plumes, scene, source; the label sets' freezing in the Lab, their statistics with the source at three scopes | a fourth tab for label sets |
| The scene for looking (found by its name), a patch opened on its own to be answered | adding a plume from the whole scene |
| Four outcomes per look on a source's time series, against the band of detection limits | clear looks and plumes only |
| No map in the Labeller; plumes as a layer in the Explorer (#119) | a map of plumes in the Labeller |

## Open questions

> **Decided 19 Dec 2026** (question 4, in part). The ladder above is the lifecycle every app uses, and a watch counts from confirmed plumes, so a source's persistence for alerts and outreach counts confirmed plumes too ([objects and their lifecycle](../core/target-objects.md)). Whether every label needs a second analyst, and whether drafts are visible to others, stay open.

1. **The unit of review.** A detection at a time (as now), a scene at a time, or an event at a time? Kinds already declare a validation policy (`per_snapshot`, `per_event`, `trusted_source`) that nothing reads yet.
2. **The verdicts.** Confirm, redraw, reject with a reason, add, and unsure as a hand-off: is that the set, and is the list of reasons for rejection right (bright surface, cloud or cloud edge, water, sensor artefact, not methane by its absorption, other)?
3. **Redraw.** Threshold, polygon and brush (as drawn): are they enough at 60 m pixels? Is the list of reasons for a redraw right? May a redraw change the flux shown, or does the flux wait for the pipeline to rerun on the new outline? And is the zoom range right (the whole scene out, 30 to 40 screen pixels per product pixel in)?
4. **The lifecycle.** Which state fires a watch: labelled (as E4 does today with validated) or confirmed? The same choice decides which detections a source's persistence counts. Must a second analyst confirm every label, or only those that would notify or be published? Are drafts visible to other analysts, or only to their author?
5. **Scoring a redraw.** Found for detection and the IoU for the outline (as drawn), or should a redraw below some IoU (say 0.3) count as a miss and a new plume, since the model's outline was barely the same plume?
6. **Basemaps.** Which do we offer, and which is the default: aerial (NAIP, United States only), satellite (Esri World Imagery), Sentinel-2 cloudless, terrain (a Copernicus DEM hillshade), streets (OpenStreetMap)? Should the instance config choose them, as it chooses catalogs?
7. **Second opinions.** Should some detections always need two verdicts (those that would fire a notification), and how large a sample is reviewed twice for agreement?
8. **Other views.** Which others (a second sensor's view, per-band images, the model's per-pixel probability), and are the image statistics stored when the plume is recorded (plumax's vetting) or computed on demand by the preview worker, which a redraw needs anyway?
9. **The checks.** Which do we trust and want by default, which are missing (a second sensor's view at the same time, the spectrum of the plume's core), and should any of them feed the priority?
10. **Trusted detections.** Do a provider's plumes (Carbon Mapper's, MARS's public ones) need our verdict, or does a kind's `trusted_source` policy label them on import, with a sample checked?
11. **The plume catalogue.** Are these the filters, and which are missing (the reason, the scene, the wind, a drawn area)? Should a set of filters be saved and shared as a link, and exported as CSV, GeoJSON or both? A per-page choice for the table?
12. **A map of plumes.** In the Explorer as a layer with the catalogue's filters (as recorded in #119), or a map tab of its own, in the Labeller or in Attribution?
13. **Queue modes.** By priority (default), by source, disagreements, second opinions: which, and one queue with modes or separate lists?
14. **Batches.** The design plan allows batching obvious candidates for quick review (E4); a grid confirmed together is fast but invites rubber-stamping. Keep, limit (only for sources with a long consistent history), or drop?
15. **Sampled patches.** How many per scene, sampled how (at known sources first, at random, where the model was nearly sure), and who answers them?
16. **The source's time series.** Does a detection below its limit count for persistence (as drawn), and at what flux in the time average (its estimate, as drawn; half its limit; or left out)? Do the averages belong here at all, or only in Attribution?
17. **Label quality.** Scoped to the source, its location and everywhere (as drawn); should it also split by sensor and by analyst, and from how many verdicts is a number worth showing (30 is drawn)?
18. **Who may decide.** Any analyst for every verdict, or a group for verdicts that would fire a notification or be published?

## Uses from core

- [principles](../core/target-principles.md)
- [objects and their lifecycle](../core/target-objects.md)
- [provenance and history](../core/target-provenance.md)
- [requests between apps](../core/target-requests.md)
- [the shell](../core/target-shell.md)
- [who may do what](../core/target-access.md)

## Adds to core

What this design asks of the shared pages and the other apps. Each item moves into the core page it belongs to once this design is decided.

- **The design plan.** Workstream E's labels, sampled negatives and alerts are placed here; its `validated` status becomes "labelled" on the ladder, and E4's rule (only a label goes downstream) holds, with open question 4 asking whether it should be "confirmed".
- **The data model.** The ladder, drafts, locked predictions and redraw reasons are new to `review`; [`03-data-model.md`](../../03-data-model.md) gains them when this design is decided.
- **The Lab.** Frozen label sets, and the credit and calibration numbers, are read by its Compare and Promote (#89, #90); its inspector viewers (#91) are the Labeller's layers and views.
- **The Explorer.** Our plumes are a layer at every zoom there, by the same states and filters ([`target-explorer.md`](target-explorer.md), #119).
