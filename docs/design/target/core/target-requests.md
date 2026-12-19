# Target: requests between apps

Dec 19, 2026 · \@J. Emmanuel Johnson · target state, shared by every app; consolidates the request tables of [the Labeller](../apps/target-labeller.md), [the Watchlist](../apps/target-watchlist.md), [Attribution](../apps/target-attribution.md) and [the Explorer](../apps/target-explorer.md)

An app that disagrees with a decision another app owns does not change it: it sends a request to that app, the request is recorded, the owning app answers in its own queue, and the asking app follows the answer. This keeps each decision in one place, with the evidence beside it ([target-principles](target-principles.md)).

## The requests

| From | To | "This looks wrong because…" | Lands in | When answered |
|---|---|---|---|---|
| Watchlist | Labeller | it is not a plume | the queue's second opinions | if rejected, the plume leaves every count and the alert resolves |
| Watchlist | Attribution | it is not this source | the Attribution queue, with the plume's link reopened | the alert moves with the link |
| Attribution | Labeller | the origin looks wrong (it comes from the outline) | the queue's second opinions | the proposal is rescored on the new outline |
| Labeller | Labeller | unsure | a second analyst | the second verdict decides |
| Explorer | Attribution | a Discover candidate looks like a source | the Attribution queue as a proposed source | accepted and confirmed in two rounds ([target-objects](target-objects.md)) |
| Attribution | Explorer | a new source needs a point location | Explorer's proposals | the monitoring group switches it on |
| Watchlist | the watch's owner | too many like this | the watch editor, with a threshold offer and its replay | the watch changes |

## Dismissing an alert

The design plan said a dismissal becomes a label (G3, and [05](../../05-repository-layout.md)'s table of apps); the Watchlist's design replaces that with the requests above, and has no Keep and no Dismiss ([the Watchlist](../apps/target-watchlist.md)). This page follows the Watchlist's design, as recommended on 19 Dec 2026, pending Eman's answer: a dismissal from an alert inbox would otherwise overturn a verdict without anyone seeing the evidence. What a person can still do alone is mute a source for themselves until a date, which changes nothing for anyone else.

## How a request is stored

A request is a `notify.feedback` row (today written by a dismissal and read by nothing) with what it is about, who asked, why, and the answer when it comes, so an alert can show "asked AR for a second opinion, 2 h ago". Each owning app reads the requests addressed to it into its own queue. Replies from outside (an operator's answer to outreach) come back the same way.
