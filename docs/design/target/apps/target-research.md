# Research: not designed yet

Dec 19, 2026 · \@J. Emmanuel Johnson · placeholder: left for now (19 Dec 2026); no design, no mockup, no issues

Research is the sixth app, phase 5 of the methane campaign (Analyse): every layer, what-if reruns in a sandbox, totals and reports, and the notebook client. It has no design document yet, and was left for later on 19 Dec 2026, while the other apps are settled.

## What already points at it

- **The design plan** gives it workstream I (the researcher's client), J3 (every layer) and J4 (what-ifs in a sandbox stream), and stages 7 and 8 ([the design plan](../../archive/01-design-plan.md)).
- **The data model** plans the `analysis` schema it reads: totals over a window from a source's events, roll-ups over sets of sources, with their Monte Carlo samples ([03](../../03-data-model.md) §11, [target data model](../core/target-data-model.md)).
- **The core** gives it sandbox streams only, so nothing it runs reaches production ([pipelines](../core/target-pipelines.md)), and `geoapps-client` as its way in and out ([deployment](../core/target-deployment.md)).
- **The app pages** leave it questions: totals per operator ([Attribution](target-attribution.md), open question 10) and coarse plumes reported as shares ([Attribution](target-attribution.md), open question 11).

When it is designed, it follows the same template as the other app pages, and this page is replaced.
