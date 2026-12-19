# Target: who may do what

Dec 19, 2026 · \@J. Emmanuel Johnson · target state, shared by every app; brings together [the Explorer](../apps/target-explorer.md) (#111), [the Labeller](../apps/target-labeller.md), [Attribution](../apps/target-attribution.md), [the Lab](../apps/target-lab.md) and [the team table](../apps/target-team-table.md), which each describe their own rights

Today there is no sign-in and everyone may do everything. The target keeps one rule for every app: **actions split by what they cost**, the groups that guard costly actions default to everyone, so a solo instance never asks, and every action is recorded with who did it.

| Who | May | App |
|---|---|---|
| anyone signed in | look at everything; record looks; add a source inside a monitored area; dismiss a candidate; ingest from a source's tab; backfill a source under the budget; draft a tasking request | Explorer |
| analysts | label, redraw, draft; give a second opinion (never on their own label) | Labeller |
| attributors | accept or confirm a source (never both rounds on the same source), link a source to a facility, prefer an inventory | Attribution |
| anyone signed in | make watches, mute a source for themselves, send requests | Watchlist |
| the monitoring group | switch monitoring on, approve an area backfill or one over the budget, turn a candidate into a point location | Explorer |
| the tasking group | send tasking requests within each sensor's budget | Explorer |
| a stream's group | promote a pipeline version on that stream | Lab |
| a sheet's roles and row scopes | edit cells; an edit outside them becomes a suggestion for the row's owner, not a refusal | team table |
| admins | set licence policies and budgets | all |

The two-person rules (a confirmed plume, a confirmed source) need two different people; on a solo instance they cannot be met, so a solo instance either accepts one person's verdict as confirmed or never notifies. Which it does is an instance setting, open until the Labeller's and Attribution's open questions are settled.
