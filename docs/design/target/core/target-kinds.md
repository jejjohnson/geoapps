# Target: event kinds

Dec 19, 2026 · \@J. Emmanuel Johnson · target state, shared by every app; workstream L of the design plan and the [walkthroughs](../../walkthroughs/README.md)

Every phenomenon is an event kind on one core. A kind registers its geometry, marks, link rule, entities, limit mark and policies ([current-kinds](../../current/current-kinds.md)); core code, the schema and the apps never branch on its name. A second kind is a second folder under `kinds/` (or a plug-in), with no change to `core`, `db` or the apps.

## What every app must hold for every kind

The app pages describe methane, the running example, but each must say how its design reads for a kind it has not seen:

- **The ladder and the requests** are kind-agnostic; a kind's `validation` policy (`per_snapshot`, `per_event`, `trusted_source`) decides how much of the ladder its snapshots climb.
- **Sources and attribution** are only for kinds whose `entities` include a source; a flood or a cyclone has events but no operator.
- **Watch rules** read the kind's limit mark and link rule; "new plume above a flux" is "new snapshot above the kind's limit mark".
- **Contracts** are per kind at the record adapter: a kind-agnostic envelope with marks per kind (#83).
- **Publishing** follows the kind's `publish` policy, which a plug-in may change.

## The kinds after methane

Other trace gases, oil spills, floods, heavy rain and tropical cyclones, in that order, each walked through the shared core in [walkthroughs](../../walkthroughs/README.md). A walkthrough that finds the core cannot hold its kind is a change to these pages, not a branch in code.
