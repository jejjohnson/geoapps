# Changelog

## [0.0.2](https://github.com/jejjohnson/geoapps/compare/v0.0.1...v0.0.2) (2026-12-24)


### Features

* **ch4-plume:** import the current MARS release and keep its map readable ([#145](https://github.com/jejjohnson/geoapps/issues/145)) ([6b497dc](https://github.com/jejjohnson/geoapps/commit/6b497dc89f6c4280412da42a44a3ed5a61933de6))
* **core:** overdue sources, targets and the Watchlist's alert ([#142](https://github.com/jejjohnson/geoapps/issues/142)) ([5f7da94](https://github.com/jejjohnson/geoapps/commit/5f7da940ac8acb4895cda164d801145d76f70b15)), refs [#102](https://github.com/jejjohnson/geoapps/issues/102)
* **core:** the result contract as a kind-agnostic envelope, with each kind's marks ([#133](https://github.com/jejjohnson/geoapps/issues/133)) ([e165a27](https://github.com/jejjohnson/geoapps/commit/e165a27ac5f1a67a358d1eaca959dd4ae7801b37)), refs [#83](https://github.com/jejjohnson/geoapps/issues/83)
* **db:** areas, points and per-source looks ([#134](https://github.com/jejjohnson/geoapps/issues/134)) ([7efae05](https://github.com/jejjohnson/geoapps/commit/7efae05c5a16be44c3e45ab9ec8c59bc069f9e55)), refs [#95](https://github.com/jejjohnson/geoapps/issues/95)
* **db:** the plume's ladder, candidate to confirmed, with drafts and retraction ([#136](https://github.com/jejjohnson/geoapps/issues/136)) ([207ec0d](https://github.com/jejjohnson/geoapps/commit/207ec0d9c8bb39007b80d3fe69c59be1f352109b)), refs [#129](https://github.com/jejjohnson/geoapps/issues/129)
* **explore:** say why a source went unseen, and search Tanager's scenes ([#152](https://github.com/jejjohnson/geoapps/issues/152)) ([633922a](https://github.com/jejjohnson/geoapps/commit/633922a1143d1c096b8c4d7f882f790b3cdd5d8c))
* **steps:** count coverage per day, cell and sensor ([#141](https://github.com/jejjohnson/geoapps/issues/141)) ([043f1c8](https://github.com/jejjohnson/geoapps/commit/043f1c8f5d48fac1831cab64a7f1977e121030f6)), refs [#97](https://github.com/jejjohnson/geoapps/issues/97)
* **web:** a satellites tab, what each satellite has over a view ([#147](https://github.com/jejjohnson/geoapps/issues/147)) ([23a2024](https://github.com/jejjohnson/geoapps/commit/23a2024243f8de79696d3758f202e080ca1e941c))
* **web:** coverage maps, monitoring switches and scenes in the Explorer ([#144](https://github.com/jejjohnson/geoapps/issues/144)) ([74cd340](https://github.com/jejjohnson/geoapps/commit/74cd340533374eae38b3af9706d4f115a5548151)), refs [#100](https://github.com/jejjohnson/geoapps/issues/100) [#101](https://github.com/jejjohnson/geoapps/issues/101) [#103](https://github.com/jejjohnson/geoapps/issues/103)
* **web:** show the sources one level at a time under a time bar, by country or basin ([#146](https://github.com/jejjohnson/geoapps/issues/146)) ([9e2a182](https://github.com/jejjohnson/geoapps/commit/9e2a18222b410de514a4db84af49c7ee71e0278f))
* **web:** show which sources were seen clearly, with their images ([#148](https://github.com/jejjohnson/geoapps/issues/148)) ([8e72915](https://github.com/jejjohnson/geoapps/commit/8e7291577749692ab32b4368a35a5b57fb853d6e))
* **web:** the Explorer's three tabs, one window, and a badge on every number ([#143](https://github.com/jejjohnson/geoapps/issues/143)) ([953735a](https://github.com/jejjohnson/geoapps/commit/953735aeecb825edabb27044372cca09be10628c)), refs [#98](https://github.com/jejjohnson/geoapps/issues/98) [#99](https://github.com/jejjohnson/geoapps/issues/99)


### Bug Fixes

* **explore:** count EMIT's clear passes up to 50 % scene cloud ([#151](https://github.com/jejjohnson/geoapps/issues/151)) ([e51433f](https://github.com/jejjohnson/geoapps/commit/e51433f19deba36eec3bf6b1a773c03a1dce79f6))
* **explore:** count the same satellites for smaller leaks in every region ([#150](https://github.com/jejjohnson/geoapps/issues/150)) ([d2907b9](https://github.com/jejjohnson/geoapps/commit/d2907b958463913384c6fcf7923bbc537ea55414))
* **template:** wrap a long description in the generated package docstring ([#66](https://github.com/jejjohnson/geoapps/issues/66)) ([c69b351](https://github.com/jejjohnson/geoapps/commit/c69b351b2581635f0c2326d2314200866d0108f6)), refs [#52](https://github.com/jejjohnson/geoapps/issues/52)


### Performance Improvements

* **explore:** open the globe map in seconds, not half a minute ([#149](https://github.com/jejjohnson/geoapps/issues/149)) ([f37ec66](https://github.com/jejjohnson/geoapps/commit/f37ec6648abb9b68841985e4eef307a5a157a33b))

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
