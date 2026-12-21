# How the design documents are organised

Dec 19, 2026 · \@J. Emmanuel Johnson · being restructured; this page says where each part stands

The design documents are being split in two, so that what geoapps does and what it is meant to do are never on the same page.

- **Current state** says what `main` does today, and nothing about plans. Each page is short and factual, and a PR that changes what a page describes changes the page with it.
- **Target state** says where geoapps is going, in two parts. The **core** is what every app shares (the objects and their lifecycle, provenance, the data model, requests between apps, pipelines, jobs and rules, the shell, access, plug-ins, kinds, deployment), written once. Then **one page per app**, each on the same template, saying only what is particular to that app and linking to the core for the rest.

```text
docs/design/
├── design-index.md        this page
├── current/               what main does today                     written
├── target/
│   ├── core/              what every app shares                    written
│   ├── apps/              Explorer, Labeller, Lab, Watchlist,
│   │                      Attribution, team table (moved from
│   │                      07–12); Research, a stub;
│   │                      Infrastructure (13, 21 Dec)              written
│   └── target-roadmap.md  phasing and open questions, by owner     written
├── archive/               the October design plan, whole           done
├── 02 … 06                background: pipeline, data model, the
│                          methane example, layout, plug-ins
└── mockups/               the review and app pages, unchanged
```

MyST gives each page a URL from its file name alone, so every file name carries its part as a prefix (`current-data-model.md`, and later `target-data-model.md`).

The app documents 07 to 12 moved into `target/apps/` on 19 Dec 2026, unchanged but for a note at the top and two new sections ("Uses from core", and "Adds to core" in place of "Where this leaves the other documents"). The October design plan (01) moved to `archive/` the same day, whole, with a note on top; its URL is unchanged. The numbered documents 02 to 06 stay where they are, as background the current and target pages link to for reasoning.

## Current state

- [Overview](current/current-overview.md): what works end to end, and the apps today against the target's six.
- [Packages and boundaries](current/current-packages.md)
- [Data model](current/current-data-model.md)
- [Pipeline and jobs](current/current-pipeline.md)
- [Event kinds](current/current-kinds.md)
- [Plug-ins](current/current-plug-ins.md)
- [The apps](current/current-apps.md)

## Target state: the core

- [Principles](target/core/target-principles.md): six apps, one decision each, the decision chain, the running example.
- [Objects and their lifecycle](target/core/target-objects.md): the plume's ladder and the source's.
- [Provenance and history](target/core/target-provenance.md)
- [Data model](target/core/target-data-model.md): what each schema gains, and for which app.
- [Requests between apps](target/core/target-requests.md)
- [Pipelines, contracts and streams](target/core/target-pipelines.md)
- [Jobs, schedules and rules](target/core/target-jobs-and-rules.md)
- [The shell](target/core/target-shell.md)
- [Who may do what](target/core/target-access.md)
- [Plug-ins](target/core/target-plug-ins.md)
- [Event kinds](target/core/target-kinds.md)
- [Deployment and data placement](target/core/target-deployment.md)

## Target state: the apps

- [Explorer](target/apps/target-explorer.md) (0 · Explore), [Labeller](target/apps/target-labeller.md) (1 · Reference), [Lab](target/apps/target-lab.md) (2 · Learn), [Watchlist](target/apps/target-watchlist.md) (3 · Monitor), [Attribution](target/apps/target-attribution.md) (4 · Attribute), [Research](target/apps/target-research.md) (5 · Analyse, not designed yet), [team table](target/apps/target-team-table.md), and [Infrastructure](target/apps/target-infrastructure.md) (a context layer beside the chain: facilities, the network and what moves through it; draft for comments, 21 Dec 2026).
- [Roadmap](target/target-roadmap.md): every app's phases side by side, what waits on what, and what is still open.

## Decided for the target core (19 Dec 2026)

These answer places where the app documents disagreed with each other or with the older documents; the core pages will carry them.

- **The lifecycle is the Labeller's ladder**: candidate, draft, labelled, confirmed, public ([the Labeller](target/apps/target-labeller.md)). The Watchlist counts from confirmed plumes.
- **Sources are validated like plumes.** A step may propose a new source, but a source needs two rounds of validation, as a plume does, before it counts downstream ([Attribution](target/apps/target-attribution.md)).
- **A wrong-looking alert is a request**, not a dismissal that writes a label ([target-requests](target/core/target-requests.md)); decided.
- **A solo instance may self-confirm**: the one person does both rounds as separate steps, and the confirmation is marked self-confirmed ([access](target/core/target-access.md)).
- **One source page, with a tab per app**, drawn by the shell, in place of three linked pages ([the shell](target/core/target-shell.md)).
- **Research is left for now**: its app page will be a stub marked not designed yet.

- **A plug-in has six contributions plus `geoapps.sheets`**, and no outreach contribution: outreach is the plug-in's own tab and steps ([plug-ins](target/core/target-plug-ins.md)).
