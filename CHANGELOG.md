# Changelog

## [0.0.1](https://github.com/jejjohnson/geoapps/compare/v0.0.1...v0.0.1) (2026-12-16)


### ⚠ BREAKING CHANGES

* **db:** a database migrated with the old chain (0001 to 0006) must be dropped and created again.
* **steps:** LineageTracker.start_run takes parent_id instead of parent, and repo.persistence leaves out looks whose plume is still predicted (n_pending).
* **flows:** repo.claim_job, geoapps_steps.runner and the geoapps-steps submit/once commands are removed; geoapps-steps run <step> '<params>' records and runs a job in-process, and job submission answers 503 when Prefect cannot take the job.

### Features

* **api:** mount plug-in routers under /api/plugins/&lt;name&gt;/ ([#58](https://github.com/jejjohnson/geoapps/issues/58)) ([c0265f3](https://github.com/jejjohnson/geoapps/commit/c0265f3c4975853e2e447376606a139afa221b6c)), refs [#47](https://github.com/jejjohnson/geoapps/issues/47)
* **core:** kind extensions through a geoapps.kind_extensions entry point ([#57](https://github.com/jejjohnson/geoapps/issues/57)) ([4035adf](https://github.com/jejjohnson/geoapps/commit/4035adf171a17a4fa9381fb6a04c618cfd2100b4)), refs [#46](https://github.com/jejjohnson/geoapps/issues/46)
* **db:** bridge pipekit-experiment to the lineage schema with LineageTracker and PostgresTagStore ([#36](https://github.com/jejjohnson/geoapps/issues/36)) ([75017ac](https://github.com/jejjohnson/geoapps/commit/75017ac17b9920f5c268f845aa54fee7ad80501c))
* **db:** plug-in schemas as Alembic branches (geoapps.migrations) ([#59](https://github.com/jejjohnson/geoapps/issues/59)) ([75d841a](https://github.com/jejjohnson/geoapps/commit/75d841a005deeeaf35cb90602f7f84c59210b826)), refs [#48](https://github.com/jejjohnson/geoapps/issues/48)
* **db:** the lineage schema, run parents and recipes, discovery detections, looks' reasons and persistence estimates ([#35](https://github.com/jejjohnson/geoapps/issues/35)) ([e6847a9](https://github.com/jejjohnson/geoapps/commit/e6847a944882cf88b145004454771d54321c16a5))
* **flows:** run every job as a Prefect flow run ([#31](https://github.com/jejjohnson/geoapps/issues/31)) ([9d07ae7](https://github.com/jejjohnson/geoapps/commit/9d07ae7c44f8288535a8f849dd0ca961249dd5ff))
* **steps:** record an EMIT scene's looks, plumes and lineage, and attach confirmed detections to sources ([#37](https://github.com/jejjohnson/geoapps/issues/37)) ([6a3fa5f](https://github.com/jejjohnson/geoapps/commit/6a3fa5f9a45acde6f4c8666e0043ec72c1fb76a6))
* **steps:** run plumax's EMIT chain and record it, fit persistence weekly, and run steps on a schedule ([#38](https://github.com/jejjohnson/geoapps/issues/38)) ([964d695](https://github.com/jejjohnson/geoapps/commit/964d6952226239b6f7dd622bf8025759cb5da5bd))
* **template:** a copier template that generates and updates plug-ins ([#62](https://github.com/jejjohnson/geoapps/issues/62)) ([84487fb](https://github.com/jejjohnson/geoapps/commit/84487fb967f3f5e1f09c06727911a1365bdfc308)), refs [#51](https://github.com/jejjohnson/geoapps/issues/51)


### Bug Fixes

* **deploy:** install git in the image, so uv can fetch the git-pinned GeoStack libraries ([#63](https://github.com/jejjohnson/geoapps/issues/63)) ([bf62c2a](https://github.com/jejjohnson/geoapps/commit/bf62c2a9305113613d40a4b8b0c24d96660f87ea))


### Miscellaneous

* **db:** squash the six migrations into one initial schema ([#41](https://github.com/jejjohnson/geoapps/issues/41)) ([aeeefde](https://github.com/jejjohnson/geoapps/commit/aeeefde13b1e8075704a1f789ddfa17d6d9f625c))

## Changelog

Release-please writes this file from the `feat`, `fix`, `perf` and `revert` commits on `main`.
