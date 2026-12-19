# Target: plug-ins

Dec 19, 2026 · \@J. Emmanuel Johnson · target state, shared by every app; [06](../../06-plug-ins.md) is decided and holds the reasoning; this page adds what the app documents propose

A plug-in is a repository that installs on top of one tagged release and adds to it through entry points; geoapps never imports it by name, and a plug-in writes only its own schema. The six contributions of [06](../../06-plug-ins.md) exist ([current-plug-ins](../../current/current-plug-ins.md)): an event kind, steps, policies on a kind, API routes, its own tables and web apps.

## Proposed by the app documents

| Proposal | What it adds | From |
|---|---|---|
| `geoapps.sheets` | a plug-in declares sheets (columns, types, a rule per column) over its own tables, drawn by the core grid | [the team table](../apps/target-team-table.md) |
| Discover inputs | sources of candidate locations for the Explorer's Discover | [the Explorer](../apps/target-explorer.md) (#109) |

> **Decided 19 Dec 2026.** A plug-in has six contributions plus `geoapps.sheets`. There is no outreach contribution: outreach is the plug-in's own work, done in its own tab and steps that read the Watchlist's ready-to-notify alerts, and replies come back through the plug-in's own tables. Discover inputs is not in that count; it stays a proposal of the Explorer.

The rule they all keep is the one in 06: a plug-in adds, it never changes what a core table or a kind stores.

## What the MARS plug-in will hold

`geoapps-mars` holds the campaign's own workflow: its sheets (focal points, notifications, replies), outreach to operators and governments, and contacts, which stay in its own schema. It reads organisations as of a date from Attribution and the ready-to-notify check from the Watchlist; it decides neither.
