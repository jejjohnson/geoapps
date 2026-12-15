# Changelog

## [0.1.0](https://github.com/jejjohnson/geoapps/compare/v0.0.1...v0.1.0) (2026-12-15)


### ⚠ BREAKING CHANGES

* **db:** a database migrated with the old chain (0001 to 0006) must be dropped and created again.
* **steps:** LineageTracker.start_run takes parent_id instead of parent, and repo.persistence leaves out looks whose plume is still predicted (n_pending).
* **flows:** repo.claim_job, geoapps_steps.runner and the geoapps-steps submit/once commands are removed; geoapps-steps run <step> '<params>' records and runs a job in-process, and job submission answers 503 when Prefect cannot take the job.

### Features

* **db:** bridge pipekit-experiment to the lineage schema with LineageTracker and PostgresTagStore ([#36](https://github.com/jejjohnson/geoapps/issues/36)) ([75017ac](https://github.com/jejjohnson/geoapps/commit/75017ac17b9920f5c268f845aa54fee7ad80501c))
* **db:** the lineage schema, run parents and recipes, discovery detections, looks' reasons and persistence estimates ([#35](https://github.com/jejjohnson/geoapps/issues/35)) ([e6847a9](https://github.com/jejjohnson/geoapps/commit/e6847a944882cf88b145004454771d54321c16a5))
* **flows:** run every job as a Prefect flow run ([#31](https://github.com/jejjohnson/geoapps/issues/31)) ([9d07ae7](https://github.com/jejjohnson/geoapps/commit/9d07ae7c44f8288535a8f849dd0ca961249dd5ff))
* **steps:** record an EMIT scene's looks, plumes and lineage, and attach confirmed detections to sources ([#37](https://github.com/jejjohnson/geoapps/issues/37)) ([6a3fa5f](https://github.com/jejjohnson/geoapps/commit/6a3fa5f9a45acde6f4c8666e0043ec72c1fb76a6))
* **steps:** run plumax's EMIT chain and record it, fit persistence weekly, and run steps on a schedule ([#38](https://github.com/jejjohnson/geoapps/issues/38)) ([964d695](https://github.com/jejjohnson/geoapps/commit/964d6952226239b6f7dd622bf8025759cb5da5bd))


### Miscellaneous

* **db:** squash the six migrations into one initial schema ([#41](https://github.com/jejjohnson/geoapps/issues/41)) ([aeeefde](https://github.com/jejjohnson/geoapps/commit/aeeefde13b1e8075704a1f789ddfa17d6d9f625c))

## Changelog

Release-please writes this file from the `feat`, `fix`, `perf` and `revert` commits on `main`.
