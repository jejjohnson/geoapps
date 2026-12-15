# Analysis: how often and how much

Events answer "what happened"; most questions people ask are about a window of time: how often does this happen here, how much did it add up to, and is it changing? The analysis component answers them for every kind, from validated events and from every clear look:

| Kind | How often | How much |
|---|---|---|
| Trace-gas plumes | persistence: the share of valid looks with a plume | total mass emitted, and the time-averaged rate |
| Oil spills | recurrence along a route or around a platform | total volume spilled |
| Floods | how often a basin floods | flooded area × days, people × days exposed |
| Heavy rain | exceedances of a return-period threshold | rain volume over a basin |
| Tropical cyclones | landfalls per region | accumulated cyclone energy |

Four rules keep the numbers honest, whatever the kind:

- **Occurrence needs the looks that found nothing, and is defined per size.** A dataset of detections alone gives events but no persistence, and a look counts only toward sizes above its detection limit.
- **Totals carry their uncertainty as samples.** Each estimate keeps Monte Carlo samples, so totals for a facility, an operator or a region are sums of samples, not sums of intervals, and any new grouping can be computed later.
- **Totals are lower bounds on what was observable.** They count what was above the detection limit, at places and times that were seen; each one reports its threshold and its coverage.
- **Estimates at different scales are compared, not added.** A total built up from fine-scale sources and a regional total from a coarse product answer different questions; each estimate names its level.

Estimates are precomputed by jobs, stored with the versions that produced them, and read by the Watchlist and Research apps: a watch can fire when persistence crosses a threshold, and Research compares totals against reported figures.

**Reanalysis is not the same thing.** Analysis computes estimates from what is in the database; reanalysis reruns the archive under a new version tuple (a new model, a new wind product, a new label set) and writes new detections, events and estimates beside the old ones, so the change is something you can compare. It is one of the three scheduled pipeline families: discovery finds new events, monitoring revisits known places and records every look, and reanalysis or backfill recomputes the past.
