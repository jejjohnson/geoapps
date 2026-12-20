# GeoApps

A platform for events that remote sensing sees intermittently: something appears in a scene, may or may not be real, may come back on the next pass, and matters to someone because of where it is and who is behind it.

Trace-gas plumes, oil spills, floods, heavy rain and tropical cyclones all have that shape. Each pass gives a snapshot; snapshots form events with a start and an end; events happen at places that registries know about; and people want to be told when something they care about happens. GeoApps handles that shape once, and each kind of event plugs in what is particular to it.

:::{figure} images/readme/geoapps_overview/geoapps_overview-light.png
:class: dark:hidden
:alt: The path every event takes in GeoApps, from a look by a sensor, through a predicted detection, a person's verdict, an event, the entities behind it, to an estimate and an alert; the six apps, one per phase, four of them built today; and the layers underneath: geoapps-db as the only writer, the steps run as Prefect flows, GeoStack's chain and persistence fit, and the web app.
:::

:::{figure} images/readme/geoapps_overview/geoapps_overview-dark.png
:class: hidden dark:block
:alt: The same figure on a dark background.
:::

## Where to start

- [The system map](https://jejjohnson.github.io/geostack/system-map): how GeoApps sits beside GeoKnowledge, GeoBench and the GeoStack libraries, on the entry page the four repositories share.
- [Getting started](getting-started.md): run the stack with Docker, or each piece by hand, and import your first detections.
- [The problem](problem.md): why detections are not facts, and the four things that are easy to get wrong.
- [Six apps](apps.md) and [event kinds](event-kinds.md): what the platform is made of, and what a new kind of event plugs in.
- [Analysis](analysis.md): how often and how much, from validated events and every clear look.
- [Design](design/design-index.md): the current state, the target core every app shares, one page per app and the roadmap; the October design plan is archived beside them.
- [What is built](whats-built.md): the packages, the registered steps and what is not built yet.
- [Developing](developing.md): the tests and their gates, changing the API and the schema.
