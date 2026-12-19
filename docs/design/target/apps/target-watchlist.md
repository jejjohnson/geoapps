# The Watchlist: told when a place we care about changes

Dec 18, 2026 · \@J. Emmanuel Johnson · draft in review: the design below has been shaped in review, but its open questions are not decided yet and no issues are filed

> **Moved 19 Dec 2026** from `docs/design/10-watchlist.md` into the target state's app pages ([design index](../../design-index.md)). The design itself is unchanged; what it shares with the other apps is now in the [core](../core/target-principles.md), which wins where the two differ, and "Where this leaves the other documents" became "Adds to core".

## In short

- **The Watchlist comes after the decisions, and makes none of them.** The Labeller decides whether a plume is real, Attribution decides whose it is, and only then does the Watchlist tell people and follow the source over time. It never keeps, dismisses or founds anything; when something looks wrong, it asks the app that owns the decision.
- **A watch says who is told, not where we look.** Where we look is the Explorer's monitoring locations. A watch points at places (a monitoring location or a drawn area, some sources, a facility, later an operator) and holds rules, and the editor warns when a watched area has no monitoring location behind it, since nothing new will be seen there.
- **Six rules, for the six things that happen at a source.** A new plume above a flux, a new source (one Attribution has just confirmed), persistent (the posterior of how often it is on passes a level), ended (enough clear looks without a plume that the quiet is unlikely by chance, which also verifies a claimed repair), back on (a plume after an end), and overdue (no clear look for too long).
- **One alert per source, and only for sources.** The labelling of pad 7's plume fired the team's new-plume watch and made the source persistent for another watch, and that is one alert with two reasons. A plume that no source explains is not an alert: it waits at Attribution, and the Watchlist only shows it as waiting. Alerts about a condition (persistent, overdue) hold while it is true and resolve on their own.
- **Every alert says why, and leads to its evidence.** The rule, the numbers that crossed it (for pad 7, $\Pr(P > 0.4) = 0.90$ from 6 plumes in 10 clear looks), the plume, the source's last looks, and every plume and source a link to where it is decided.
- **Telling an operator waits for validation.** The outreach action, which a plug-in adds, opens only when every plume behind the alert is confirmed by a second analyst, its persistence holds on confirmed plumes alone, and the source is attributed. Gas plant 6 got there in October; pad 7 has not yet.
- **Sites is the board, and a watch is tuned before it is saved.** Every watched source, ordered by what needs attention, with a page each (its looks, its events, its persistence posterior); and an editor that replays a watch on the last 90 days, so a threshold is chosen against what actually happened.

**The mockup.** [The interactive review page](https://jejjohnson.github.io/geoapps/mockups/10-watchlist-review.html) is the page this design was shaped on, with its reasoning and open questions as they stood. [The mockup](https://jejjohnson.github.io/geoapps/mockups/10-watchlist-app.html) is the app alone, and it is embedded under "The mockup" below. Both are kept in `docs/design/mockups/` (`10-watchlist-review.html` and `10-watchlist-app.html`) and open in a browser with no build. Where either differs from this document, this document wins.

## The mockup

```{iframe} https://jejjohnson.github.io/geoapps/mockups/10-watchlist-app.html
:width: 100%
:title: The Watchlist mockup
```

[Open the mockup full screen](https://jejjohnson.github.io/geoapps/mockups/10-watchlist-app.html).

- **Alerts.** Two strips above the list: what is waiting upstream (a plume no source explains, at Attribution; a candidate, in the Labeller), and what is coming up (a source near overdue, a repair part way to verified, a source just under its persistence level). The list is an Inbox (new, and conditions still holding), Earlier and All, one line per source with its rules as badges. An alert opens with why it fired (each watch it matched, with its numbers), its evidence (the source's last looks, the plume, the persistence posterior, the end counter or the coverage), "Ready to notify?" with its checks and the outreach action behind them, and what a person can do: mute the source for themselves, ask the Labeller or Attribution to look again ("Something looks wrong…"), or ask for fewer like it, which offers the watch at a higher threshold with its replay. Every plume, source, look and watch is a link.
- **Sites.** Count from labelled or confirmed, then every watched source grouped by what needs attention (open alerts, coming up, ended, quiet), each with its state, its last ten looks in the Labeller's four outcomes, its last clear look and how overdue it is, its persistence with the 90 % interval drawn against $p_0$, and its latest plume.
- **A source's page,** reached from Sites or an alert. Its numbers (clear looks, plumes, persistence, the mean and time-averaged flux, the last clear look), its looks over time with its plumes by state, its episode and the end counter, a claimed repair, its persistence posterior, the alerts it raised, the watches that cover it, and links to the same source in the Labeller, Attribution and the Explorer.
- **Watches.** Each watch as a card (its rules, target, the state it counts from, its delivery, its people, how many alerts its replay gives and when it last fired), with Edit and Pause, and New watch.
- **The watch editor,** a page with no tab of its own. Name; target (a monitoring location, a drawn area, sources, a facility, a kind; operators come later), with a warning when no monitoring location covers it; the six rules, each with its threshold; counts from labelled or confirmed; delivery; people. Beside it, the target over the basin and the replay: how many alerts since the target was first monitored, per week by rule, and the last ones it would have raised, updated as a threshold moves.

The sources, looks and plumes in the mockup are illustrative; the numbers the rules compute (persistence, the end counter, overdue, the replay) follow the formulas below.

## Why

The Watchlist today is one panel of about 100 lines (`web/packages/shell/src/apps/watch/AlertsPanel.tsx`) over four routes (`geoapps_api/routers/watch.py`). It creates a watch over the map's current view, with a name and an optional minimum flux, and lists the alerts with Keep and a "Dismiss because…" menu (not a plume, wrong source, below my threshold, already known). Alerts are raised inside `repo.record_verdict`, for every watch that a newly validated plume falls in above the watch's minimum flux, one per watch and detection, each with an `in_app` row in `notify.outbox` that no worker sends. A dismissal writes a `notify.feedback` row that nothing reads yet. A watch has one owner, one polygon and one rule.

The rest of the design plan's workstream G is arithmetic without an app. The persistence posterior and the verification of a repair are functions in `geoapps_core.persistence` (`prob_persistence_above`, `overpasses_needed`, tested as G3), persistence estimates have a table (`monitor.persistence_estimate`), and the Explorer's overdue alert is an issue (#102). None of them raises an alert yet.

## Where it sits

Phase 3 of the methane campaign watches known sites, and the Watchlist is how a person hears about them. For the places that person cares about it answers four questions: what happened since I last looked (a new plume, a new source); is a source on often enough to act on (its persistence); has it stopped, and did a repair hold (ended, back on); and are we still seeing it at all (overdue). Analysts read it every morning. The people who talk to operators use it to choose what to raise, and later to follow what was promised.

It sits after two decisions it does not make. The Labeller decides that a plume is real, and Attribution decides whose it is; the Watchlist starts from there, tells the people who asked, and follows each source over time; and only when the evidence has been checked twice does a team take it outside, to an operator or a government, through its own plug-in. So the Watchlist has no Keep and no Dismiss. Whether a plume is real and whose it is were settled before the alert existed, and when they turn out wrong the fix belongs to the app that settled them.

```mermaid
flowchart LR
  L["Labeller<br/>is it a plume?"] --> A["Attribution<br/>whose is it?"]
  A --> W["Watchlist<br/>who is told, and what happens next"]
  W -->|"ready to notify"| O["outreach<br/>(a plug-in)"]
  W -.->|"a request"| L
  W -.->|"a request"| A
```

## The running example

The morning after the Labeller's. On 28 November EMIT passed over the Permian Basin at 18:20 UTC and the model put new candidates in the Labeller's queue. Overnight JM labelled pad 7's plume (4102, 410 ± 150 kg/h) at 00:31 and tank battery 9's (4088, seen by Tanager on 26 November, 120 ± 40 kg/h) at 00:52, and AR labelled plume 4103 (650 ± 260 kg/h, 1.4 km from pad 14, which no known source explains) at 00:44. At 08:10 Eman opens the Watchlist. Pad 7's and tank battery 9's plumes are alerts, because both sources are known and attributed. Plume 4103 is not: until Attribution decides whose it is, the Watchlist shows it only as waiting upstream.

Five watches cover the basin: the team's "Permian · new plumes ≥ 100 kg/h", and Eman's own for new sources in the Permian, persistent sources in the Delaware sub-basin, overdue sites, and sources that end or come back on (which is following the repair claimed at gas plant 6).

## Watching is not monitoring

Two things are easy to confuse here. A **monitoring location** (the Explorer's) decides what we look at: which sensors' scenes are ingested over an area or around a point, and so which looks a source gets. A **watch** decides who is told about what we found. They are separate rows because they change for different reasons and belong to different people: switching EMIT on over the Permian costs storage and compute and is a team decision, whereas wanting to hear about plumes over 500 kg/h there is one analyst's.

A watch can point at a monitoring location, which is the usual case, or at an area drawn by hand, which is fine as long as it lies inside something we monitor. When it does not, the editor says so: only imported plumes will reach it, and no looks are recorded there, so persistent, ended and overdue can never fire. It links to the Explorer to add a location rather than quietly watching nothing.

## What a watch holds

A watch is a **target**, one or more **rules**, the **state it counts from**, a **delivery** and its **people**.

- **The target** is a monitoring location or a drawn area, a list of sources, a facility, every source of a kind, or (once Attribution's links are in place) an operator, meaning every facility it operates as of the date of what happened.
- **The rules** are the six below, each with its own threshold.
- **The state it counts from** is a step of the Labeller's lifecycle: labelled (the default, which matches what E4 does today with validated) or confirmed. The same choice decides which plumes its persistence counts. Outreach always counts from confirmed, whatever the watch says ("Ready to notify" below).
- **The delivery** is always in the app, and by email either at once or in a daily digest at 08:00 in the watcher's time zone.
- **The people** are an owner and, for a team watch, its subscribers. Each person has their own "seen" and their own mutes, and anyone on the watch can follow an alert to where it is decided.

## Six rules

A rule is either an **event rule**, which fires once when something happens (a plume, a source confirmed, an end, a return), or a **state rule**, which holds over time (persistent, overdue). Event rules are evaluated inside the transaction that caused them (a verdict, an attribution), as alerts are today. State rules are evaluated by a step after each monitoring run, and once a day for overdue, because time alone can make them true.

**1 · New plume.** A plume at a watched source reaches the watch's state with its flux $\hat{Q} \ge Q_0$. This is today's rule, limited to sources: a plume with no source waits upstream. Plume 4102 (410 kg/h) and plume 4088 (120 kg/h) both fire the team's watch at $Q_0 = 100$ kg/h.

**2 · New source.** Attribution confirms a source we did not know: a validated plume that no known source explained, which Attribution has looked at and either linked to a facility or kept as a source of its own. The rule fires on Attribution's decision, not on the plume. Plume 4103 is not one yet: it is labelled and nothing explains it, so it waits at Attribution. Pad 18 and tank battery 2 went through this in October and November. A large emitter we did not know about is usually the most urgent news of a week, so this rule is separate from the new plume rule and usually delivered at once.

**3 · Persistent.** A source's persistence $P$ is the chance that a clear look at it shows a plume. With $N_{\mathrm{valid}}$ clear looks of which $N_{\mathrm{det}}$ showed a plume, and a flat prior, its posterior is

$$
P \mid \mathrm{data} \sim \mathrm{Beta}(1 + N_{\mathrm{det}}, 1 + N_{\mathrm{valid}} - N_{\mathrm{det}})
$$

and the rule holds while $\Pr(P > p_0 \mid \mathrm{data}) \ge 0.9$, where $p_0$ is the watch's level. Intuitively, it fires when we are 90 % sure the source is on more often than $p_0$, so a source with few looks needs a clearer record than one with many. Pad 7, counted from labelled, had 5 plumes in 9 clear looks before last night, which is $\mathrm{Beta}(6, 5)$ and $\Pr(P > 0.4) = 0.83$. Labelling 4102 made it 6 in 10, $\mathrm{Beta}(7, 5)$ and 0.90, so the alert opened at 00:31. Counted from confirmed, pad 7 has 3 plumes in 7 clear looks, $\mathrm{Beta}(4, 5)$ and 0.59, so a watch counting from confirmed stays quiet. A source founded by a plume does not count that plume ([data model](../../03-data-model.md), §7), so a new source cannot be persistent until it has been looked at again.

**4 · Ended.** A source is quiet after a plume, or after a repair its operator claims on a date, and the question is when the quiet is unlikely to be luck. If the source were still on at its persistence $\hat{P}$, the chance of $N'_{\mathrm{valid}}$ clear looks with no plume would be $(1 - \hat{P})^{N'_{\mathrm{valid}}}$, so the end is accepted when

$$
N'_{\mathrm{det}} = 0 \quad \text{and} \quad N'_{\mathrm{valid}} \ge \frac{\log \alpha}{\log(1 - \hat{P})}
$$

where $\alpha$ is the chance we accept of calling it ended while it is still on (0.05 by default). With $\hat{P} = 0.5$ that is 5 clear looks. Gas plant 6's operator says it repaired a leaking vent on 6 November, and since then it has had 3 clear looks with no plume, so it is 3 of 5 and the alert waits. Compressor station 4's event ended without anyone saying so: its last plume was on 2 November with $\hat{P} = 0.6$, and after 4 clear looks ($0.4^4 = 0.026$) the watch said so on 24 November. The event's bounds do not wait for this (its end lies between the last plume and the first clear look after it, [data model](../../03-data-model.md), §6), but the alert does, because one clear look after a plume says little at a source that is on half the time.

**5 · Back on.** A plume at a source whose last event ended, or whose repair was verified. It is the alert a team that talks to operators most needs, since it says a repair did not hold, and it fires whatever the plume's flux.

**6 · Overdue.** From the Explorer's design (#102), a source $k$ whose last clear look was at $t_k$, with a mean clear revisit $\bar{\tau}_k$, is overdue by

$$
o_k = \frac{t - t_k}{\bar{\tau}_k}
$$

and under the Poisson simplification a gap that long happens by chance with probability $\exp(-o_k)$. The Explorer marks a source from $o_k = 2$ and the Watchlist alerts at 3 (5 % by chance). Compressor station 12 last had a clear look on 8 October and its clear revisit is 18 days, so on 29 November $o = 2.9$; unless a sensor gets a clear look first, the alert opens on 1 December. A location's target (a clear look every $N$ days) alerts whenever it is broken, whatever $o$ is, which catches places that are always badly covered.

## Alerts

An alert is about one source and lists every watch that matched it, with the numbers that crossed each rule. Pad 7's alert this morning has two reasons, the team's new plume and Eman's persistence, because one verdict caused both. Grouping by source is what keeps the list short when watches overlap, which they will, since a team watch and a personal one often cover the same basin. A plume that no source explains is not an alert, since there is nothing to follow yet: it waits at Attribution, and the alerts page shows it in a strip of what is waiting upstream, linked to where it is being decided. A candidate waiting in the Labeller shows there too.

An alert is **new** until you open it, per person. After that, an alert about something that happened (a new plume, a new source, an end, a return) moves to **earlier**, while an alert about a condition (persistent, overdue) is **holding** while the condition is true and **resolves** on its own when it ends. Opening and closing use different levels (0.9 and 0.8 for persistence, as drawn) so a source on the edge does not flicker. Pad 7 is exactly on the edge: if JM retracted 4102, its probability would fall back to 0.83, and the alert would hold rather than close and reopen. Above the list sits a **coming up** strip of what is about to fire (a source near overdue, a repair part way to verified, a source just under its persistence level), so a morning's reading also says what to expect tomorrow.

## When something looks wrong

What a person does with an alert is small: read it, follow its links, mute its source for themselves for a while, tune the watch, and, once it is ready, take it outside. When an alert looks wrong, the Watchlist asks rather than decides. Each request goes to the app that owns the decision, is recorded as feedback, and the alert follows the answer.

| Looks wrong because | Goes to | What changes |
| --- | --- | --- |
| It is not a plume | the Labeller | a second-opinion request on the label; if the second analyst rejects it, the plume leaves every count and the alert resolves |
| It is not this source | Attribution | the plume's link to its source goes back for review; the alert moves to the right source if the link moves |
| Too many like this | the watch | the editor, with a threshold just above this plume and the replay of what it would have raised |
| I know about this source | you | the source is muted for you until a date; nothing changes for anyone else, and its counts go on |

## Ready to notify

Telling an operator or a government is a step further than telling the team, so it asks more of the evidence. An alert is **ready to notify** when every plume it rests on is confirmed (a second analyst agreed, in the Labeller's lifecycle), its persistence still holds counting confirmed plumes only, and its source is attributed (Attribution confirmed a facility, and an operator as of the plume's date). The alert shows these checks, and the outreach action, which a plug-in adds, opens only when they all hold. A watch can count from labelled plumes so the team hears early, but outreach always counts from confirmed ones.

Pad 7 is not ready this morning: 4102 is labelled but not confirmed, and counting confirmed plumes only its persistence is 0.59. Gas plant 6 was ready on 26 October (its plume of 25 October was labelled by AR and confirmed by JM, and the plant has been attributed since September), the team started outreach on 28 October, and the reply ("repaired on 6 November") came back as feedback that opened its repair counter.

## Sites

Sites is the board for monitoring: every source under any of my watches, one line each, ordered by what needs attention (open alerts, then what is coming up, then the ended and the quiet ones). Each line has the source's last ten looks as markers, in the Labeller's four outcomes (a plume, a plume below its detection limit, a clear look with nothing, no valid look), the days since its last clear look with $o$, its persistence as a count with its 90 % interval drawn against $p_0$, its latest plume, and its state.

A source's page draws its looks over time with its episode as a bar, its persistence posterior with $p_0$ and the probability above it shaded, the end counter when an end or a repair is pending, and the alerts it has raised. It answers the monitoring questions only, so it links to the same source in the Labeller (its plumes and their labels), Attribution (who operates it) and the Explorer (its scenes and coverage) rather than repeating them.

## Everything leads to its evidence

An alert is worth reading only if one click takes you to what it is about, so every name in the Watchlist is a link, and the Watchlist owns none of the views it links to except its own source page. A plume opens where plumes are decided, a source opens where it is monitored, and from there one more click reaches the same thing in the app that owns the next question.

| You click | It opens |
| --- | --- |
| A plume (4102) | the Labeller's Plumes tab with that plume open: its outline over the scene, its place on the lifecycle and who labelled it; candidate mode instead, if it is still a candidate |
| A source (pad 7) | its page here (looks, events, persistence), one click from the same source in the Labeller (its plumes and labels), Attribution (who operates it) and the Explorer (its scenes and coverage) |
| A plume waiting upstream | the app deciding it: Attribution for a plume no source explains, the Labeller for a candidate |
| A look, in a strip or a timeline | its scene in the Labeller's Scene tab |
| A watch's name | the watch in the editor, with its replay |
| A link in an email | the same views, by their address |

The last row is the catch. Today the shell moves between apps by state (`setTab` and `selectSource` in the shell's context), so a view has no address and an email cannot open one. Each view an alert points at needs an address (`/label/plumes/4102`, `/watch/sources/pad-7`), which also makes it something a colleague can be sent.

## Tuning a watch

A threshold chosen by guessing is either too low (an alert a day, and the watch gets ignored) or too high (the one that mattered never fires). So the editor replays the watch on the last 90 days of the same rows, as if it had existed then, and shows the alerts it would have raised as a count, as bars per week, and as a short list. Moving $Q_0$ or $p_0$ updates them at once. In the running example the Permian has been monitored since 15 September, so the replay covers 75 of the 90 days: at 100 kg/h the team's watch would have raised 20 alerts (about two a week), and at 450 kg/h it would have raised 7. The replay uses what was validated at the time rather than what is validated now, which works because labels are rows with times (a retraction is another row), so the replay is what the watcher would really have seen.

## Delivery, and what stays outside

Everything goes through `notify.outbox`, as today, and a worker sends each row exactly once. In the app, the tab shows a count of unseen alerts. Email is chosen per watch: at once, for the rules where hours matter (a new source, back on, a large plume), or a daily digest, one email listing everything since the last one with a link to each alert.

The design plan's later phase (notifications to operators and governments, with their states and replies) reuses the same outbox and the same evidence, but how a team reaches operators is its own workflow, and lives in its plug-in ([`06-plug-ins.md`](../../06-plug-ins.md)). For the MARS team that is geoapps-mars, which adds a "Start outreach" action to an alert that is ready to notify, and records a reply ("repaired on 6 November") as feedback that opens the end counter. The core Watchlist stops at telling the right people inside the team.

## What exists and what is needed

| Piece | Today | Needed | Where |
| --- | --- | --- | --- |
| Watches | `notify.watch`: one owner, one polygon, a kind and a minimum flux | a target (monitoring location, drawn area, sources, facility, kind, later an operator), several rules with thresholds, the state it counts from, a delivery, subscribers | core, db, api |
| Rules | new plume above a flux, in `repo.record_verdict` | the six rules as pure functions in geoapps-core; event rules in the transaction that caused them, state rules in a step after each monitoring run and daily for overdue | core, steps |
| Alerts | one per watch and detection; raised, seen, kept, dismissed | one per source, with the watches it matched and their numbers; new, earlier, and conditions that hold and resolve with two levels; per-person seen and mute; no Keep and no Dismiss; plumes no source explains shown as waiting, not alerted | db, api |
| Persistence | `geoapps_core.persistence`, `monitor.persistence_estimate` | the posterior per source and state counted from, read by the rule and drawn on the source's page | core, steps |
| Ended and repairs | `overpasses_needed` (G3), not called | a counter on a source, opened by its last plume or by a claimed repair, and the back on rule after it | core, db, steps |
| Overdue | `monitor.location.revisit_days` | $o_k$ and targets, the alert at 3 | core, #102 |
| Requests | a dismissal writes a `notify.feedback` row that nothing reads | requests to the app that owns the decision (a second opinion in the Labeller, a review in Attribution), recorded as feedback, with the alert following the answer; a threshold offer from the replay | db, api, web |
| Ready to notify | none | the checks (every plume confirmed, persistence on confirmed plumes, the source attributed) on the alert, and required by any outreach action | core, api |
| Sites | none | the board of watched sources and a page per source (looks, events, posterior, counter, alerts) | api, web |
| Replay | none | the watch's rules evaluated on the last 90 days as validated at the time, counted per week | core, db, api |
| Delivery | `in_app` rows in `notify.outbox`, no worker | an outbox worker (exactly once), email at once and a daily digest, the unseen count on the tab | flows, api, web |
| Links between apps | `setTab` and `selectSource` in the shell's context; views have no address | an address for every view an alert points at (a plume, a source in each app, a scene, a watch), used by the alerts, the source page and the emails | web (the shell) |
| Outreach | none in core | an action a plug-in adds to an alert that is ready, and replies that come back as feedback | web, geoapps-mars |

## Phasing

1. **Alerts that say why.** One alert per source with its matches and numbers, per-person seen and mute, requests to the apps that own the decisions in place of Keep and Dismiss, what is waiting upstream, and every plume and source a link to its view.
2. **Watch targets and the editor.** Monitoring locations, drawn areas with the warning, sources and facilities; the state counted from; the replay for the new plume rule.
3. **State rules.** Persistent (on the persistence estimates) and overdue (#102), holding and resolving; the coming up strip.
4. **Ended and back on.** The counter after a last plume or a claimed repair, and the return.
5. **Sites.** The board and the source's page.
6. **Delivery.** The outbox worker, email at once and the daily digest.
7. **Ready to notify, and plug-in actions.** The checks on each alert, outreach as a plug-in's action behind them, and operators as targets once Attribution's links are in place.

## Settled in review so far

These came out of the review of the draft on 17 December 2026; the open questions below are not settled.

| Settled | Instead of |
| --- | --- |
| The Watchlist comes after the Labeller and Attribution and decides nothing; when something looks wrong it sends a request to the app that owns the decision | Keep and Dismiss on each alert, with dismissal reasons that act as verdicts |
| A plume that no source explains waits at Attribution and shows only as waiting upstream; the new source rule fires when Attribution confirms a source | an alert, and a source founded, as soon as the plume is labelled |
| Outreach opens only when an alert is ready to notify (every plume confirmed, persistence on confirmed plumes, the source attributed) | outreach from any alert |
| One alert per source, listing every watch it matched | one alert per watch and detection |
| Every plume, source, look and watch is a link to the view that owns it, and those views get addresses | alerts as text with a single link to the detection |
| A watch is separate from a monitoring location, and the editor warns when a target has none | a watch drawn over the map's view |

## Open questions

> **Decided 19 Dec 2026** (question 1). A watch counts from confirmed plumes ([objects and their lifecycle](../core/target-objects.md)); the examples above that count from labelled show what a watch would have said, not what it says. Also decided: a wrong-looking alert sends a request to the app that owns the decision, as drawn here, and no dismissal writes a label ([requests between apps](../core/target-requests.md)). Question 15 is decided too: outreach is not a plug-in contribution; a plug-in (MARS) does it in its own tab and steps, reading the alerts that are ready to notify ([plug-ins](../core/target-plug-ins.md)). Question 14 is decided: one source page with a tab per app, drawn by the shell, in place of the three linked pages drawn here ([the shell](../core/target-shell.md)).

1. **The state a watch counts from.** Chosen per watch, labelled by default so the team hears early, with outreach always counting from confirmed (as drawn); or one setting for the instance that follows the Labeller's lifecycle decision (its open question 4)?
2. **Ready to notify.** Every plume confirmed, persistence on confirmed plumes, and a confirmed attribution (as drawn): is that the bar? Should it also ask for a minimum flux, or more than one confirmed plume, and who may start outreach?
3. **The rules.** Are these six the set? Candidates for more: a large time-averaged flux (pad 7's is about 215 kg/h), a rising trend in flux or persistence, and a change of attribution (a source newly linked to an operator).
4. **Persistence.** Is 90 % sure the right bar, fixed or per watch, with $p_0$ per watch (0.4 drawn)? Does it close at 0.8 (as drawn)? And over which looks: all of them (as drawn), the last 90 days, or the last six months, so that an old record does not keep a reformed source persistent?
5. **The flux of a new plume.** The plume's estimate against $Q_0$ (as drawn), or its lower bound ($\hat{Q} - \sigma \ge Q_0$), so that an uncertain plume does not fire? Plume 4103 is 650 ± 260 kg/h.
6. **Ended.** Is $\alpha = 0.05$ right, fixed or per watch? Which $\hat{P}$ does it use (the persistence up to the last plume or the claimed repair, as drawn)? Do the clear looks have to be in a row, or only since?
7. **Grouping.** One alert per source (as drawn), per source and day, or per event?
8. **Team watches.** Per-person seen and mute (as drawn)? Who may edit a team watch, and may a subscriber leave it?
9. **Targets.** Are operators needed now, or after Attribution's redesign? Should a watch be able to target a list a plug-in keeps (the MARS team's campaign list)?
10. **Delivery.** Email at once and a daily digest (as drawn): which rules default to at once? Other channels (Slack, a webhook) now or later? Quiet hours?
11. **Requests and what waits upstream.** Are a second opinion and a review of the source the requests? Should a plume that no source explains show in the Watchlist at all while it waits at Attribution (as drawn), or only once it is decided?
12. **Mute.** Per person until a date (as drawn), or until something changes (a larger plume, a new event)? Should a team watch have a shared mute too?
13. **The replay.** 90 days (as drawn), or since the target was first monitored? As validated at the time (as drawn), or with today's labels?
14. **One source page or three.** The Watchlist's source page (looks, events, persistence), the Labeller's (plumes, labels, quality) and Attribution's (who operates it) are three views of one source. Three pages that link to each other (as drawn), or one page with a tab per app?
15. **Outreach actions.** A seventh plug-in contribution (actions on an alert that is ready, registered in the shell, as drawn), or the plug-in's own tab reading the ready alerts through the API?
16. **Public watches.** Should anyone be able to subscribe to a region by email from the public viewer, on the public export, later or never?

## Uses from core

- [principles](../core/target-principles.md)
- [objects and their lifecycle](../core/target-objects.md)
- [requests between apps](../core/target-requests.md)
- [jobs, schedules and rules](../core/target-jobs-and-rules.md)
- [the shell](../core/target-shell.md)
- [plug-ins](../core/target-plug-ins.md)

## Adds to core

What this design asks of the shared pages and the other apps. Each item moves into the core page it belongs to once this design is decided.

- **The design plan.** Workstream G's watches and alerts are placed here. G3's "dismissals are labels" becomes requests to the app that owns the decision, and the later outbound phase starts only from an alert that is ready to notify; stage 4's rule is the persistent rule, and stage 5's verification is the end counter.
- **The data model.** A watch's target, rules, state counted from, delivery and subscribers, an alert per source with its matches, per-person seen and mute, and requests are new to `notify`; [`03-data-model.md`](../../03-data-model.md) gains them when this design is decided.
- **The Labeller.** Its lifecycle decides what a watch counts from and what is ready to notify; second-opinion requests land in its queue's second opinions ([`target-labeller.md`](target-labeller.md), its open questions 4 and 7).
- **The Explorer.** Monitoring locations decide what a watch can see, and the overdue alert at 3 is its #102 ([`target-explorer.md`](target-explorer.md)).
- **Attribution.** Its decisions come before the Watchlist's: the new source rule fires on them, and reviews of a plume's source are requested from it. Its redesign comes next.
- **The plug-ins.** Outreach is a plug-in's action on a ready alert, perhaps a seventh contribution ([`06-plug-ins.md`](../../06-plug-ins.md), open question 15).
