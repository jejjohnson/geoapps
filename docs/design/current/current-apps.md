# Current state: the apps

Dec 19, 2026 · \@J. Emmanuel Johnson · current state: true of `main` at `f684161`; change this page in the PR that changes what it describes

The shell (`@geoapps/shell`) draws one map, the shared layers (detections, the queue, sources, facilities, watches, alerts, datasets) and one tab per registered app, with Jobs last. An app may draw a stage of its own in place of the shared layers, as Sources does. geoapps' own web build registers five core apps. Apps share objects through the API and the shell's context, never by importing each other; one app sends the user to another with `setTab` and `selectSource`, and no view has an address of its own.

The map has three basemaps: streets (OpenFreeMap), imagery (EOX Sentinel-2 cloudless) and an offline Natural Earth map served by the app itself, which it falls back to when a remote basemap cannot be reached.

## Validate (target: the Labeller)

The queue of candidate detections, highest priority first (`repo.queue`, π_d from `geoapps_core.priority`), with `j` and `k` to step through it. For the current plume it shows its size (the flux, for methane) and its uncertainty, the probability `p`, the priority and the scene, and a link to its source. The analyst confirms or rejects, with an optional note. Redraw exists in the API (`POST /api/detections/{id}/verdict`) but not in the app.

Routes: `GET /api/detections`, `GET /api/queue` (`?rung=labelled` for second opinions), `POST /api/detections/{id}/verdict`, `POST /api/labels/{id}/retract`, `GET`/`PUT`/`DELETE /api/detections/{id}/draft`, `GET /api/detections/{id}/relations`. The app does not show second opinions, drafts or retraction yet.

## Sources (target: Attribution)

Three levels, one at a time, under one time window and a breadcrumb. While the app is open the map holds only what its level shows, in place of the shared layers.

- **World** counts the sources with a plume in the window in hexagons on the map, and lists them by country or by basin, the most sources first. The basins are the reference areas of kind `basin` (`import_reference_areas`): a source is in the smallest one around it, and those outside every basin are a group of their own. Without basins the choice is disabled and says why.
- **Country or basin** ranks its sources by mean flux or by number of plumes. The first 20 are numbered, in the list and on the map, where a circle grows with the mean flux; the others are small dots until "Show more" numbers them.
- **Source** shows one plume of the window at a time, the newest first: its outline, its flux with the uncertainty, date, sensor and status, with steps to the plume before and after, a chart of the fluxes over the window, and a switch that draws every outline of the window at once. Below, folded, are its events (chained from validated detections only, and closed after 30 days without a plume when no clear looks are recorded) and who is behind it (facility, asset, operator, government) as of today. **Propose** lists facilities within 2 km with a score; each is confirmed or rejected.

The window has a first and a last day, set by dragging either end over a histogram of plumes per month, with the arrow keys, or as dates; dragging the middle moves both. It starts as the 90 days up to the newest plume, not up to today, since an archive can end weeks ago. A menu over the map finds a source by name, filters by status (rejected plumes start hidden), sector and satellite, and adds the plumes with no source as grey dots. An empty window is not evidence that a source stopped: the app counts plumes, not clear looks.

Routes: `GET /api/sources`, `GET /api/sources/{id}`, `GET /api/facilities`, `GET /api/events`, `POST /api/sources/{id}/propose`, `POST /api/attributions/{link_id}`.

## Watches (target: the Watchlist)

A watch is the map's current view, with a name and an optional minimum size, in the unit of its kind; with more than one kind installed, a list picks the kind. Every confirmed plume inside a watch raises an alert (in `record_verdict`, when the second verdict agrees with the first); a source inside it that goes too long without a clear look raises one too (`check_overdue`, daily); the alert can be kept, or dismissed with a reason, which writes a `notify.feedback` row that nothing reads. Alerts land only in the app: outbound notifications come later.

Routes: `GET /api/watches`, `POST /api/watches`, `GET /api/alerts`, `PATCH /api/alerts/{id}`, `GET /api/feedback`.

## Explore (target: the Explorer)

Three zooms, Globe, Region and Source, under one time window, one set of sensors and a breadcrumb. The window is a time bar along the bottom of the page, the one the Sources app has, over the clear looks of each month (at the source, or per cell on average over the region or everywhere we searched) since the first day searched, with a start, an end and three presets: the last 90 days, the last 12 months and the last full season. The zoom, region, source, window, sensors, leak size and statistic live in the page's address, so a view is sent as a link, and the browser's back button undoes a change of zoom.

- **Globe** maps a statistic on H3 cells of about 12,400 km² wherever a catalog was searched: the clear revisit, the longest gap, the share nobody sees or the detection limit, each from one in seven of the finer cells inside. A click on a cell opens its region; so does the list of our areas and the reference areas, or the map's view taken as a box.
- **Region** opens on its sources, in three groups: a plume was reported (by any satellite), somebody looked and no plume was reported, or nobody had a clear look, so we can't tell quiet from unseen. The last group is split by why: no pass in the catalogs, only passes in the dark, or too cloudy (at least one pass by daylight). A tap on a group, or on one of those reasons, keeps it alone on the map, whose dots show the group or the days since a clear look, and the list has the longest waits first, back to before the window. A switch asks for smaller or large leaks: smaller ones count only the satellites whose plumes, taken over the world, reach below the kind's `fine_below` (EMIT, EnMAP, PRISMA and Tanager for methane, the same in every region with sources, so regions compare; one without counts every satellite), since Sentinel-2 passes every few days and would make every source look well seen, by a satellite that misses most of what they leak. How weak a leak a satellite reaches in a region, which the panel shows, is the 10th percentile of its validated plumes in the region, or of all of them where it has fewer than 20 there: Sentinel-2 reaches about 700 kg/h over the bright Algerian desert and 2,400 over the Permian.
- The region's **Statistics** view maps the days since the last clear look, the revisit, the longest gap or the detection limit on cells of about 5 km², with a line that sums it up. An area of ours has a switch per sensor (each switch is a row of the location's history; what the sensor saw stays), and any other region a button that makes it one. Below, each source has its past (scenes held and not, valid looks, revisit), its present (what monitors it, its last clear look) and its next 14 days (the chance of no free look, and the priority for tasking: o times that chance), the most overdue first (`check_overdue` alerts on the same number, taken over a year). Where no leak size is known and no sensor is named, a source counts the sensors that monitor it, as the alert does, and any other whose looks we hold; a source no catalog was searched for comes last. Its **Scenes** view lists the overpasses instead, with their footprints on the map (solid if held, dashed if not) and what each one showed at each source under it; a tap on one draws its image.
- **Source** says how long ago the source was last seen clearly and why not since (passes too cloudy, or in the dark), whether it may have gone quiet (the clear looks after its last plume, by the satellites able to see one that weak, up to the newest plume of any source, since a provider publishes late), and draws every pass of the window, a line per satellite. The map opens near enough to see the site, on the newest clear image of it; a tap on a pass shows that one, cloudy or not, and two buttons step through the clear ones. The images are the map tiles that the `[[satellites]]` entries of `geoapps.toml` name (Sentinel-2 and Landsat), drawn in place as the Satellites app does, and a pass of a satellite with none, such as EMIT, shows the nearest clear one that has. Folded below, it searches one configured STAC catalog over the map's view, within the window: a collection, and a stretch for previews. Results list each item's footprint and its COG assets, which preview through titiler. Nothing is ingested from here; the search runs `pystac_client` in the route.

A look is clear when we hold the scene and saw the ground there, or when a validated plume of the source was seen in it, whoever reported it. A scene that only a catalog lists is likely clear under 30 % cloud over the whole scene (50 % for EMIT), and never in the dark (the sun under 5° over the source): EMIT flies on the Space Station and also crosses at night, and its catalog gives those scenes 0 % cloud. On the MARS plumes over the Permian, each of which proves a clear view, 98 % of the Sentinel-2 scenes, 97 % of the Landsat ones and 85 % of the EnMAP ones are under the 30 %.

EMIT has a limit of its own because the 30 % missed about one clear look in five. We read it from its 10,011 MARS plumes over the world (August 2022 to November 2026) and all its daylight passes over the same sources: if a source shows plumes in a share $r_0$ of its passes under 10 % cloud, and in a share $r(c)$ of those at scene cloud $c$, then the chance that the source itself was in view is about $r(c) / r_0$. It is 0.77 at 20 to 30 % cloud, 0.50 at 40 to 50 %, 0.48 at 50 to 60 % and 0.31 at 60 to 70 %. So 50 % is where a pass stops being more likely clear than not, and there as many passes count as clear as were. Of the passes counted, 89 % were clear (95 % under the old limit), and of the clear ones we count 89 % (80 %). It assumes that nearly every pass under 10 % cloud did see its source. NASA lists most scenes twice, and the first version overstates the clouds (54 % on average against 37 % in the second, on the same scenes); a pass counts as clear when either version is under the limit. The scenes of May to August 2026 mostly have the first version only, so over those months we still count about 30 % too few clear looks.

Every number the Explorer's own routes return says where it comes from (`schemas.Num`): held (our database), catalog (its metadata) or estimate, which must name what it rests on. `ProvenanceBadge` in `@geoapps/shell` shows it.

Routes: `GET /api/explore/options`, `GET /api/explore/weeks`, `GET /api/explore/coverage`, `GET /api/explore/region`, `GET /api/explore/region/sources`, `GET /api/explore/region/passes`, `GET /api/explore/reach`, `GET /api/explore/source/{id}`, `POST /api/locations`, `POST /api/locations/{id}/sensors`, `GET /api/explore/search`.

## Satellites (target: the Explorer's search, #104)

What each satellite has over the map's view between two dates, from public metadata. Nothing is downloaded or stored, and it works with an empty database.

- **The list** has a row per satellite, with a strip of when it saw the view: a tick per overpass (paler the cloudier its scenes) or a bar for a regular series of images. A satellite whose catalog does not answer says so and holds up no other.
- **One satellite** draws one overpass or one image at a time, stepped from the panel or from the bar along the bottom of the page. The moment is kept from one satellite to the next, so a Sentinel-2 pass opens beside the GOES image of the same ten minutes.

Which satellites there are is configuration: a `[[satellites]]` entry names a `[[sources]]` entry and a layer of it, and the source's kind says how to ask.

| Kind of source | Example | What is available comes from | Pixels |
|---|---|---|---|
| `stac` | Sentinel-2 on Planetary Computer, EMIT on NASA's CMR | a STAC search: scenes, grouped by overpass | the TileJSON the item or the entry names; without one, the outline and the catalog's preview |
| `gibs` | VIIRS, MODIS, GOES, Himawari on NASA GIBS | its DescribeDomains request: the days or ten-minute steps it holds | its WMTS tiles |
| `wms` | MTG on EUMETView | the time dimension of the layer's capabilities | its WMS |

A team's own archive in Postgres joins as one more `stac` source, once pgSTAC serves it as a STAC API; there is no other way in yet.

Routes: `GET /api/satellites`, `GET /api/satellites/{name}/available`.

## Jobs (the shell's)

Every registered step with its parameter schema, a JSON form filled with its defaults, and the jobs submitted, with their state.

Routes: `GET /api/etl`, `POST /api/etl/{name}/jobs`, `GET /api/jobs/{id}`.

## Shared routes

`GET /api/health`, `/api/stats`, `/api/config`, `/api/kinds`, `/api/sensors`, `/api/datasets`.

## Not yet

The Lab, Research and the team table have no tab. There is no sign-in: the API takes the user's name from an `X-Geoapps-User` header, and every user may do everything.
