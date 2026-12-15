# Six apps on one platform

One app per phase of the [methane campaign](https://jejjohnson.github.io/geoknowledge/campaign-methane), all views over one database:

| App | Phase | What it is for |
|---|---|---|
| Explorer | Explore | Browse scenes, enhancement maps and candidates; preview a public catalog and ingest it if it is worth it. Built without an API, it is also the public viewer. |
| Labeller | Reference | A person has the final say on every predicted detection. Nothing unvalidated goes downstream. |
| Model lab | Learn | Compare detector versions on frozen label sets, map their errors, and promote one. |
| Watchlist | Monitor | Watch an area, a site or a kind of event; validated detections raise alerts; dismissals become labels. |
| Attribution | Attribute | A validated detection reaches the entities behind it, each link valid over a time window. |
| Research | Analyse | Every layer, what-if reruns in a sandbox, totals and reports, and a notebook client. |

geoapps is an app, not a dataset. Each instance brings its own data, public or private, its own storage and its own compute. One person on a laptop and a small team run the same code with different configuration, with PostgreSQL in both cases.
