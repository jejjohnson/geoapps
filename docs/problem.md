# The problem

Machine detection over satellite archives produces candidates, not facts. Turning them into something people can act on needs the same steps whatever the phenomenon:

```
SCENE           one look by one sensor
  │ a model finds
  ▼
DETECTION       a candidate snapshot: a shape,
  │             a time, its measurements, and
  │             how likely it is to be real
  │ a person confirms or rejects
  ▼
VALIDATED       only these go further
  │ chained over time into
  ▼
EVENT           one episode, start and end
  │             known within bounds
  │ attributed to
  ▼
ENTITY          the place, site or organization
  │             behind it, valid over time
  │ summarized over a window as
  ▼
ESTIMATE        how often and how much: occurrence
  │             (e.g. persistence) and totals, with
  │             uncertainty, rolled up to any entity
  │ watched by
  ▼
ALERT           someone who cares is told;
                their feedback becomes labels

LOOK            every clear look, with or without a
                detection, feeds EVENT bounds and
                ESTIMATE occurrence
```

And underneath, four things that are easy to get wrong:

- **Non-detections matter.** "How often does this happen here?" needs every clear look that found nothing, not only the detections.
- **The world changes.** Who operates a site, which unit a region reports under, which registry names it: all valid over time, and answers depend on the date.
- **Methods change.** Models are retrained, products reprocessed and datasets revised; every row has to say which data and versions produced it, and human labels must survive reprocessing.
- **Scales differ.** Sensors resolve different sizes, revisit at different rates and see different spectra, so the same thing seen twice can be two different-looking rows. Every row keeps its native scale and its detection limit, and scales are combined only in analysis, explicitly ([data model §12](design/03-data-model.md#id-12-scales)).
