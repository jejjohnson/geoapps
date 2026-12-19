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
│   │                      Attribution, Research, team table        next
│   └── target-roadmap.md  phasing and open questions, by owner
├── archive/               the October design plan, whole           last
└── mockups/               the review and app pages, unchanged
```

MyST gives each page a URL from its file name alone, so every file name carries its part as a prefix (`current-data-model.md`, and later `target-data-model.md`).

Until the app pages are written, the numbered documents (01 to 12) stay where they are and remain the design; the current-state pages link to them for reasoning and plans.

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

## Decided for the target core (19 Dec 2026)

These answer places where the app documents disagreed with each other or with the older documents; the core pages will carry them.

- **The lifecycle is the Labeller's ladder**: candidate, draft, labelled, confirmed, public ([09-labeller](09-labeller.md)). The Watchlist counts from confirmed plumes.
- **Sources are validated like plumes.** A step may propose a new source, but a source needs two rounds of validation, as a plume does, before it counts downstream ([11-attribution](11-attribution.md)).
- **A wrong-looking alert is a request**, not a dismissal that writes a label ([target-requests](target/core/target-requests.md)); recommended and pending.
- **Research is left for now**: its app page will be a stub marked not designed yet.

Still open: the number of plug-in contributions (six, the proposed `geoapps.sheets`, a possible outreach action), not yet decided.
