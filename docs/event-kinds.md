# Event kinds

Core tables and apps never branch on what an event is. A kind registers:

- **geometry** of one snapshot: a point, an outline, a track segment;
- **marks**: what a detection measures, validated before a row exists;
- **link rule**: how detections chain into events (same source, overlap, a tracker);
- **entities** it may be attributed to;
- **publication policy**: whether and how validated events may be exported.

Methane plumes are the kind implemented first and the running example in the design documents ([`04-running-example-methane.md`](design/04-running-example-methane.md) shows it on public data). [Walkthroughs](design/walkthroughs/README.md) cover the other kinds discussed so far:

| Kind | Snapshot | Linked into events by | Attributed to |
|---|---|---|---|
| [Trace-gas plumes](design/walkthroughs/01-other-trace-gases.md) (CH₄, CO₂, NO₂, SO₂) | outline + source point | same source over passes | facility, operator, government |
| [Oil spills](design/walkthroughs/02-oil-spills.md) | slick outline | overlap after drift | vessel, platform, pipeline |
| [Floods](design/walkthroughs/03-floods.md) | flood extent per pass | overlap within a basin | basin, admin region |
| [Heavy rain](design/walkthroughs/04-heavy-rain.md) | footprint per time step | contiguous in space and time | basin, admin region |
| [Tropical cyclones](design/walkthroughs/05-tropical-cyclones.md) | centre + wind radii | the system's tracker | landfall regions |

A chain hands a kind's results to geoapps through one envelope, the result contract (`geoapps_core.SceneResult`: the scene, the recipe, the looks at watch areas, the evidence and the candidates); the kind binds the candidates' marks to its own model, `SceneResult[<its marks>]`, so a second kind needs no envelope of its own.

Each kind is a package under `kinds/`, with its own steps ([layout](design/05-repository-layout.md#event-kinds-are-packages)); sensitive kinds, such as conflict events, are out of scope.
