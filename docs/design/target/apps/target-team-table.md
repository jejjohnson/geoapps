# The team table: a spreadsheet whose rules live in the backend

Dec 18, 2026 · \@J. Emmanuel Johnson · draft in review: the design below has been shaped in review, but its open questions are not decided yet and no issues are filed

> **Moved 19 Dec 2026** from `docs/design/12-team-table.md` into the target state's app pages ([design index](../../design-index.md)). The design itself is unchanged; what it shares with the other apps is now in the [core](../core/target-principles.md), which wins where the two differ, and "Where this leaves the other documents" became "Adds to core".

## In short

- **Spreadsheets drift, and these ones matter.** The government relations team keeps who to contact, what was sent and what came back in a dozen files, one per person or region, each with its own spelling of the same country, its own list of statuses and no history. None of it joins to the plumes, sources and operators the apps hold.
- **A grid with no rules of its own.** The backend declares each sheet: its columns, their types, and a rule per column (read-only, pick from a list, validated, a workflow, computed). The grid draws what the backend says and sends every edit back, and the backend answers cell by cell: saved, refused with a reason, or held as a suggestion for whoever owns the row.
- **History is rows, as everywhere in geoapps.** Every change is a new row with who, when and why, so a cell has a history and "what did we tell them on 28 October?" has an answer. Writes go through `geoapps_db.repo`, like every other app.
- **Import is the product.** The first screen the team needs is "bring your spreadsheet": map its columns, normalise its values ("USA", "United States" and "U.S." become one country), match organisations to Attribution's, preview what will be accepted, and keep what could not be placed in a small queue. That is where the standards get set.
- **Core holds the grid, the plug-in holds the sheets.** geoapps gives the grid and the sheet API; the MARS team's sheets (focal points, notifications, replies) live in geoapps-mars and its own schema, registered through a new plug-in contribution, `geoapps.sheets`.
- **It is not DBeaver.** Nobody edits a table: people edit a sheet, which is a view the backend owns, and the rules are the same in the grid, in an import and in a notebook.

**The mockup.** [The interactive review page](https://jejjohnson.github.io/geoapps/mockups/12-team-table-review.html) is the page this design was shaped on, with its diagrams, API examples and open questions as they stood. [The mockup](https://jejjohnson.github.io/geoapps/mockups/12-team-table-app.html) is the app alone, and it is embedded under "The mockup" below. Both are kept in `docs/design/mockups/` (`12-team-table-review.html` and `12-team-table-app.html`) and open in a browser with no build. Where either differs from this document, this document wins.

## The mockup

```{iframe} https://jejjohnson.github.io/geoapps/mockups/12-team-table-app.html
:width: 100%
:title: The team table mockup
```

[Open the mockup full screen](https://jejjohnson.github.io/geoapps/mockups/12-team-table-app.html).

- **Who you are.** A picker at the top: JM looks after the Americas, LS Africa, TK Central Asia, and the lead can do everything. Every answer the grid gives depends on it.
- **Focal points, Notifications, Replies.** One tab per sheet. The column headers say each column's kind (read-only, pick from, validated, workflow, computed); read-only columns carry a lock and computed ones are in italics. Click or use the arrow keys to move, Enter, F2 or typing to edit, Esc to cancel, Tab to move on. A pick-from cell opens a list, a workflow cell offers only the steps the workflow allows from where it is, and the answer comes back on the cell: green for saved, red for refused, yellow for a suggestion, with the reason in a line at the bottom.
- **The cell panel.** Beside the grid, the selected cell: its rule, what you may do with it, the answer to the last edit, the suggestions waiting on it (with Approve and Reject for the row's owner) and its history, each value with who, when and where it came from.
- **Paste.** A paste from your own spreadsheet, or "Paste an example", opens a preview with the answer for every cell before anything is written; Apply writes what passes. In Focal points the example saves six cells, refuses a "left" with no date and turns an Algerian email into a suggestion for LS. In Notifications, sending N-0012 (pad 7) is refused with the Watchlist's reason.
- **Saved views and filters.** All, My region, and one view per sheet (contacts not confirmed in 60 days, notifications past their deadline with no reply), with a text filter; Export .xlsx.
- **Import.** JM's old file, "US outreach v3 FINAL.xlsx", in five steps: upload, map the columns (guessed from the headers), normalise the values (countries matched, statuses mapped once for the file, day first or month first chosen once), preview (to add, already there, needs a match, refused, each with its reason) and commit, which adds the rows to Notifications with the file as their source and leaves the rest in JM's import queue.

The people, organisations, sites and operators in the mockup are made up, and the emails use example.org.

## Why

MARS notifies governments and operators about large emissions, and a handful of people do that work across many countries. Each of them keeps their records the way that works for them, which is a spreadsheet: who the focal point is in each ministry, which notifications went out and when, what came back. Three such files, side by side, look something like this (the rows are made up, the problems are not).

| File | Country | Ministry | Contact | Status | Sent |
| --- | --- | --- | --- | --- | --- |
| US outreach v3 FINAL.xlsx | USA | EPA? | d.ortiz@example.org | sent (email) | 28/10 |
| US outreach v3 FINAL.xlsx | U.S. | federal environment agency | Dana O. (new email?) | waiting | Nov 29 |
| Africa contacts.xlsx | Algeria | MinEnergy | k.haddad@example.org | replied!! | 2026-11-03 |
| CA notifications 2026.xlsx | Turkmenistan / TM | Ministry of Energy | see other sheet | resend? | 3/11 |

Each cell is a small problem, and together they are a big one. One country has many spellings, so "how many notifications went to the United States this year?" means reading every file by hand. Statuses are free text, so nobody can tell at a glance what is overdue, and no two people mean the same thing by "waiting". Dates come in four formats, one of them ambiguous (is 3/11 the third of November or the eleventh of March?). The same person appears in several files with different emails, and there is no way to know which is current. Nothing has a history, so when a contact changes the old value is gone, and so is who changed it. A row says "pad 7, notified" but not which plume, which operator on the day, or whether the repair the operator claimed was ever verified, since all of that lives in the apps. And officials' names, emails and phone numbers travel as attachments that are never deleted.

We could ask for discipline, or write a template with data validation, but both fail the same way: the rules live in the file, and every copy of the file is a new version of the rules. The rules have to live somewhere the copies cannot reach, which is the backend.

| Option | What it gets right | Why not, here |
| --- | --- | --- |
| Excel or Google Sheets with validation | everyone knows it | the rules live in the file and are copied with it; no history per cell; no link to the apps' rows |
| DBeaver, pgAdmin | the real tables, live | edits tables directly, past every rule and past `geoapps_db.repo`, the only writer; built for engineers |
| NocoDB, Baserow, Directus | a friendly grid over Postgres | they write to the tables themselves, and their rules are kept in the tool, so the apps and the grid would enforce different things |
| Grist | a spreadsheet with relations and access rules | the closest in spirit, and the one to learn from; but its data and its rules live in its own document, not in our database |

So the grid is ours and thin, built on an open grid library (Glide Data Grid or AG Grid Community, both MIT; not Handsontable, whose licence does not fit), and everything that matters is in the backend.

## The idea

A sheet is a typed view the backend declares, not a table. It names its rows (where they come from), its columns, and for every column a rule saying who may change it and how. The grid asks for the sheet's schema, draws it (locking what is read-only, giving a picker where the value comes from a list), and sends every edit back as a patch. The backend checks each cell against its rule and the user's rights, writes what passes through the repository, and answers cell by cell. A paste of a hundred cells takes the same path and gets a hundred answers back.

```mermaid
flowchart TB
  D["the backend declares a sheet<br/>columns, types, a rule per column, who owns each row"] -->|schema| G["the grid draws it<br/>locks, pickers, the user's rights; keyboard, paste, filters, saved views"]
  G -->|"PATCH: the cells that changed"| R["the rules check each cell<br/>type and range, the allowed list, the workflow's next steps,<br/>required-when, the user's rights on this row and column"]
  R --> S["saved<br/>a new row through geoapps_db.repo, with who, when and why"]
  R --> X["refused<br/>with the reason, shown on the cell"]
  R --> U["suggested<br/>allowed for someone else: waits for the row's owner"]
```

Every column has exactly one kind, and the kind is what the grid draws and what the backend enforces.

| Kind | What it means | In the grid | Example |
| --- | --- | --- | --- |
| Read-only | owned by another app or the system, and shown for context | locked, greyed | a notification's operator, from Attribution, as of the plume's date |
| Pick from | one of a list the backend holds (a reference table, another sheet) | a searchable picker; pasted text is matched | a country (ISO code), a ministry (an organisation in Attribution) |
| Validated | free input checked on the server: type, range, format, required-when | a plain editor, with a red mark and the reason when refused | an email, a phone number, the date a reply came |
| Workflow | a status that moves only along listed steps, some with a check | a menu with only the allowed next steps | a notification: drafted, reviewed, sent, acknowledged, responded, closed |
| Computed | worked out by the server from other rows, never typed | locked, italic | days since a focal point was last confirmed; a repair's verification, from the Watchlist |

There are no user formulas. Formulas are how spreadsheets drift apart, so a calculation the team needs becomes a computed column, the same for everyone; filters, sorting and saved views cover most of what a formula is used for in practice.

## Who may edit what

Rights come in two parts: a role per column (only a regional lead may change a ministry, while anyone in government relations may correct an email) and a scope per row (JM looks after the Americas, so JM's rights apply to rows whose country is in the Americas). When an edit falls outside them, the backend does not refuse it outright. It keeps it as a suggestion, shown in yellow on the cell, and the row's owner approves or rejects it. A refusal is only for an edit nobody could make (a date in the future for a reply received, a step the workflow does not have), and it always says why. This is the difference between a system people put up with and one they work around: the first permission error should not send anyone back to their old file.

## History and provenance

A change never overwrites. Each one is a new row with the old value, the new one, who made it, when, and a reason when the rule asks for one, and the rows behind a sheet carry a `valid` range like every other fact in geoapps that changes over time. So a cell has a history you can open, a row can be read as of a date, and "who did we have as Algeria's focal point when we notified them on 3 November?" is a query rather than a memory. An import records the file it came from, so a value that arrived from "Africa contacts.xlsx" says so.

## Bringing the old spreadsheets in

Nobody will retype their records, and nobody should. The import takes a spreadsheet as it is and turns it into rows the rules accept, in five steps, each shown to the person importing before anything is written.

```mermaid
flowchart TB
  U["1 · Upload<br/>an .xlsx or .csv, kept as the provenance of what it brings"] --> M["2 · Map the columns<br/>guessed from the headers, confirmed by the person;<br/>unmapped columns kept as a note"]
  M --> N["3 · Normalise the values<br/>USA, U.S. → United States; 28/10 → 28 Oct 2026, day first chosen once;<br/>replied!! → responded"]
  N --> R["4 · Match references<br/>MinEnergy → an organisation in Attribution, with a score;<br/>a name nothing matches is proposed, not invented"]
  R --> P["5 · Preview, then commit<br/>accepted, refused with reasons, needing a match;<br/>the rest wait in the importer's queue"]
```

Every mapping made once is remembered, so the second file from the same person needs almost no answers. The import uses the same rules as the grid, so there is no second door: a value the grid would refuse is refused here too, with the same reason. It runs as a job (a registered step), so a large file does not block the API.

## The running example

Three sheets cover what the spreadsheets above hold, and each one points at rows the apps already keep. A **focal point** is a person at an organisation (a ministry, a regulator) for a country, with a status and the date they were last confirmed. A **notification** is one message about one Watchlist alert to one focal point, with the source and the operator on the day read from Attribution. A **reply** belongs to a notification and has a type from the design plan's list (repaired on a date, not our asset, no leak found, planned venting); a repair opens the Watchlist's end counter, and its verification shows back here as a computed column.

```mermaid
flowchart LR
  subgraph mars["mars schema (the plug-in's own)"]
    FP["focal point<br/>country, organisation, name, email,<br/>status, last confirmed"]
    NT["notification<br/>alert, focal point, source, operator,<br/>status, sent on, deadline"]
    RP["reply<br/>notification, type, repaired on,<br/>verified (computed)"]
  end
  NT --> FP
  RP --> NT
  FP -.-> ORG["attribution.org"]
  NT -.-> AL["notify.alert"]
  NT -.-> SRC["ref.source and its operator on the day"]
```

A notification's status is a workflow, the one the design plan drew for its outbound phase (G1), and one step of it has a check the backend owns: a notification can only be marked sent when its alert is ready to notify (every plume confirmed, persistence on confirmed plumes, the source attributed, from [`target-watchlist.md`](target-watchlist.md)).

```mermaid
flowchart TB
  D[drafted] -->|"a second person reviews"| R[reviewed]
  R -->|"only if the alert is ready to notify"| S["sent<br/>a deadline 45 days later (computed)"]
  S --> A[acknowledged]
  A -->|"a reply is recorded"| P[responded]
  P -->|"verified by the looks after it, in the Watchlist"| C["closed<br/>mitigated · not ours · no action"]
  D --> W[withdrawn]
  R -->|"if the attribution is reversed"| W
  S -->|"nothing back by the deadline"| E[expired]
  A --> E
```

In the running example, notification N-0007 told the United States' focal point about gas plant 6 on 28 October; the reply on 7 November said "repaired on 6 November", and its verified column reads 3 of 5 clear looks, from the Watchlist. N-0012, about pad 7's plume 4102, is drafted, and moving it to sent is refused with the reason the Watchlist gives: plume 4102 is labelled, not confirmed, and pad 7's persistence on confirmed plumes is 0.59. Its operator column reads Operator B, because Attribution says the pad changed hands on 1 November ([`target-attribution.md`](target-attribution.md)).

## Where it sits

The rules are core code and the sheets are the plug-in's, which keeps each team's records out of geoapps while every team gets the same grid. It is the team table the repository layout already names ([`05-repository-layout.md`](../../05-repository-layout.md), "comes later as a seventh route on the same API"), and a new kind of plug-in contribution ([`06-plug-ins.md`](../../06-plug-ins.md)).

```mermaid
flowchart TB
  subgraph core["geoapps (core)"]
    C1["geoapps-core: sheets, column kinds and their checks, no I/O"]
    C2["geoapps-db: writes and history through geoapps_db.repo"]
    C3["geoapps-api: the sheet routes"]
    C4["web: the grid, in the shell"]
  end
  subgraph plug["geoapps-mars (the plug-in)"]
    P1["its schema, mars: focal points, notifications, replies"]
    P2["its sheet declarations, guards and repository functions"]
  end
  plug -->|"geoapps.sheets entry point"| core
```

## The API

Three layers, each in the package that already owns that kind of code: the declarations and the rule checks in geoapps-core (no I/O, so they can be tested without Postgres), the writes in geoapps-db's repository, and the routes in geoapps-api. Every name below is proposed; nothing exists yet.

### Declaring a sheet

A sheet is a class of rows. Its fields are the columns, each with a kind, and the decorator names where the rows come from, which repository function writes them, and who owns a row.

```python
# proposed (team table)
class SheetRow(BaseModel):
    """One row of a sheet: a Pydantic model whose fields are its columns."""

# proposed (team table)
def sheet(*, name: str, title: str, rows: RowSource, write: RowWriter,
          scope: Scope | None = None, key: str = "id") -> Callable[[type[SheetRow]], type[SheetRow]]:
    """Register a sheet: where its rows come from, who writes them, who owns a row."""

# proposed (team table): the five kinds of column
def ReadOnly(*, label: str, source: str | None = None) -> Any: ...
def Pick(*, label: str, choices: ChoiceSource, editable_by: Role, match: Matcher | None = None) -> Any: ...
def Field(*, label: str, editable_by: Role, required_when: Predicate | None = None,
          check: Check | None = None, reason: bool = False) -> Any: ...
def Workflow(*, label: str, steps: dict[str, list[str]], editable_by: Role,
             guards: dict[str, Guard] | None = None) -> Any: ...
def Computed(*, label: str, compute: Compute) -> Any: ...

# proposed (team table): the answer for one cell, the same from the grid, an import or a notebook
class CellResult(BaseModel):
    row: str
    column: str
    status: Literal["saved", "refused", "suggested", "conflict"]
    value: Any
    reason: str | None = None
    version: int | None = None
```

A `Guard` is a function of the row (and the session, through a repository read) that returns a reason or nothing, so a step like sent can ask the Watchlist whether the alert is ready. A `Role` is a name the instance config maps to people, and a `Scope` says which rows a person's role applies to (by region, by country).

### Routes

| Route | Does |
| --- | --- |
| `GET /api/sheets` | the sheets this person can see |
| `GET /api/sheets/{name}/schema` | the columns with their kinds, labels, choices and steps, resolved for this person (what they may edit, what would be a suggestion) |
| `GET /api/sheets/{name}/rows` | a page of rows, filtered and sorted on the server, each with its version; `?as_of=` reads them as they were on a date |
| `GET /api/sheets/{name}/choices/{column}?q=` | the values a pick-from column accepts, searched |
| `PATCH /api/sheets/{name}/cells` | any number of cell changes, each with the row version it was made on; answers one `CellResult` per cell |
| `GET /api/sheets/{name}/rows/{key}/history` | every change to a row (or one column of it), with who, when, why and where it came from |
| `POST /api/sheets/{name}/suggestions/{id}/approve`, `…/reject` | the row owner's answer to a suggestion |
| `POST /api/sheets/{name}/imports` | upload a file; answers the detected columns and a guessed mapping |
| `PUT /api/sheets/{name}/imports/{id}/mapping` | the confirmed mapping and the normalisations |
| `GET /api/sheets/{name}/imports/{id}/preview` | what would be accepted, refused and needs a match, row by row |
| `POST /api/sheets/{name}/imports/{id}/commit` | writes the accepted rows as a job; the rest stay queued |
| `GET /api/sheets/{name}/export.xlsx` | the sheet as it is filtered, with a second tab saying when and by whom it was exported |

The plug-in registers its module of sheets as it registers its steps and routes:

```toml
[project.entry-points."geoapps.sheets"]
mars = "geoapps_mars.sheets"
```

### Using it

**Declaring the focal points sheet,** in geoapps-mars. The country comes from the reference table and is matched from whatever a person types or pastes; the organisation must exist in Attribution; an email is checked; a person who left needs a date; and whether the contact is stale is worked out, never typed.

```python
# geoapps_mars/sheets.py
from geoapps_core.sheets import Computed, Field, Pick, SheetRow, Workflow, sheet
from geoapps_mars.db import repo

@sheet(name="focal_points", title="Focal points",
       rows=repo.focal_points, write=repo.set_focal_point, scope=repo.region_of_country)
class FocalPoint(SheetRow):
    # pick from: an ISO country, matched from "USA", "U.S.", "United States"
    country: CountryCode = Pick(label="Country", choices="ref.country",
                                editable_by="lead", match="country_names")
    # pick from: an organisation Attribution already holds
    organisation: OrgId = Pick(label="Organisation", choices="attribution.org",
                               editable_by="lead", match="org_names")
    name: str = Field(label="Name", editable_by="gov_relations")
    email: EmailStr = Field(label="Email", editable_by="gov_relations")
    status: str = Workflow(label="Status", editable_by="gov_relations",
                           steps={"active": ["left", "unknown"], "unknown": ["active", "left"], "left": []})
    # required when the person has left, and never in the future
    left_on: date | None = Field(label="Left on", editable_by="gov_relations",
                                 required_when=lambda r: r.status == "left",
                                 check=lambda r: "in the future" if r.left_on and r.left_on > today() else None)
    # computed: days since someone last confirmed the contact
    stale_days: int = Computed(label="Last confirmed", compute=repo.days_since_confirmed)
```

**Declaring notifications, with a workflow the Watchlist guards.** The source and the operator are read-only, read from Attribution as of the plume's date; the status moves only along the listed steps; and the step to sent asks the Watchlist whether the alert is ready to notify, with its reason when it is not.

```python
@sheet(name="notifications", title="Notifications",
       rows=repo.notifications, write=repo.set_notification, scope=repo.region_of_country)
class Notification(SheetRow):
    alert: AlertId = ReadOnly(label="Alert", source="notify.alert")
    source: str = ReadOnly(label="Source", source="ref.source")
    # the operator on the day of the plume, from Attribution's chain
    operator: str = ReadOnly(label="Operator on the day", source="attribution.as_of")
    to: FocalPointId = Pick(label="Sent to", choices="sheet:focal_points",
                            editable_by="gov_relations")
    status: str = Workflow(
        label="Status", editable_by="gov_relations",
        steps={"drafted": ["reviewed", "withdrawn"], "reviewed": ["sent", "withdrawn"],
               "sent": ["acknowledged", "expired"], "acknowledged": ["responded", "expired"],
               "responded": ["closed"], "expired": [], "withdrawn": [], "closed": []},
        # a second person reviews; only a ready alert can be sent
        guards={"reviewed": guards.not_the_drafter, "sent": guards.alert_ready_to_notify},
    )
    sent_on: date | None = Field(label="Sent on", editable_by="gov_relations",
                                 required_when=lambda r: r.status in {"sent", "acknowledged", "responded", "closed"})
    deadline: date | None = Computed(label="Deadline", compute=lambda r: r.sent_on and r.sent_on + timedelta(days=45))
```

**The grid reads the schema and a page of rows.**

```text
GET /api/sheets/notifications/schema
→ 200
{"name": "notifications", "title": "Notifications",
 "columns": [
   {"key": "operator", "label": "Operator on the day", "kind": "readonly"},
   {"key": "to", "label": "Sent to", "kind": "pick", "choices": "/api/sheets/notifications/choices/to", "you": "edit"},
   {"key": "status", "label": "Status", "kind": "workflow",
    "steps": {"drafted": ["reviewed", "withdrawn"], "...": "..."}, "you": "edit"},
   {"key": "deadline", "label": "Deadline", "kind": "computed"}]}

GET /api/sheets/notifications/rows?filter=country:US&sort=-sent_on&page=1
→ 200
{"rows": [{"key": "N-0012", "version": 3, "cells": {"source": "pad 7", "operator": "Operator B",
            "status": "drafted", "sent_on": null}, "you": {"status": "edit"}}],
 "total": 2}
```

**A paste: three cells, three answers.** JM pastes three cells into focal points. The email is fine; the status "left" needs a date the paste did not bring; and Algeria's organisation is outside JM's region, so it becomes a suggestion for its owner. Moving N-0012 to sent in the notifications sheet would be refused the same way, with the Watchlist's reason.

```text
PATCH /api/sheets/focal_points/cells
{"changes": [
  {"row": "FP-US-1", "column": "email", "value": "dana.ortiz@example.org", "base_version": 4},
  {"row": "FP-US-2", "column": "status", "value": "left", "base_version": 2},
  {"row": "FP-DZ-1", "column": "organisation", "value": "MinEnergy", "base_version": 2}]}
→ 207
[{"row": "FP-US-1", "column": "email", "status": "saved", "value": "dana.ortiz@example.org", "version": 5},
 {"row": "FP-US-2", "column": "status", "status": "refused", "value": "active",
  "reason": "a focal point who left needs “Left on”: paste it with the status, or fill it first"},
 {"row": "FP-DZ-1", "column": "organisation", "status": "suggested", "value": "org:412",
  "reason": "matched “MinEnergy” to Ministry of Energy and Mines (DZ); Algeria is LS's region, so LS approves"}]
```

A change made on an old version of a row gets `conflict`, with the current value, so two people editing the same cell never overwrite each other silently. The answer is 207 (several results), never a single error for the whole paste: a paste of a hundred cells where three are wrong saves ninety-seven.

**Approving a suggestion, and a cell's history.**

```text
POST /api/sheets/focal_points/suggestions/88/approve
{"reason": "confirmed by phone"}
→ 200 {"row": "FP-DZ-1", "column": "organisation", "status": "saved", "version": 3}

GET /api/sheets/focal_points/rows/FP-US-1/history?column=email
→ 200
[{"value": "d.ortiz@example.org", "by": "import", "at": "2026-12-01", "from": "US outreach v3 FINAL.xlsx, row 4"},
 {"value": "dana.ortiz@example.org", "by": "JM", "at": "2026-12-18T09:20", "reason": "new address in her signature"}]
```

**Importing JM's spreadsheet.**

```text
POST /api/sheets/notifications/imports   (multipart: US outreach v3 FINAL.xlsx)
→ 201 {"id": 31, "columns": ["Country", "Ministry", "Contact", "Status", "Sent"],
       "guess": {"Country": "country", "Contact": "to", "Status": "status", "Sent": "sent_on"}}

PUT /api/sheets/notifications/imports/31/mapping
{"columns": {"Country": "country", "Contact": "to", "Status": "status", "Sent": "sent_on", "Ministry": null},
 "dates": "day_first",
 "values": {"status": {"sent (email)": "sent", "waiting": "acknowledged", "replied!!": "responded"}}}

GET /api/sheets/notifications/imports/31/preview
→ 200 {"accepted": 41, "refused": 3, "needs_a_match": 5, "rows": [...]}

POST /api/sheets/notifications/imports/31/commit
→ 202 {"job": 7712}   the 41 rows are written; 8 wait in JM's import queue
```

**From a notebook.** The same rules hold outside the grid. A researcher reads a sheet as a table through the client, and a write from a script gets the same answers a paste would.

```python
from geoapps_client import Client

gc = Client("https://geoapps.example.org")
# read: as it was on a date, as a DataFrame
df = gc.sheet("notifications").rows(as_of="2026-11-30", filter={"country": "US"})
# write: one CellResult per cell, exactly as from the grid
res = gc.sheet("focal_points").patch([("FP-KZ-1", "email", "not-an-email")])
# → [CellResult(status="refused", reason="not an email address")]
```

## What exists and what is needed

| Piece | Today | Needed | Where |
| --- | --- | --- | --- |
| Sheets and columns | none; the layout names a "team table" route for later | `sheet`, `SheetRow` and the five column kinds, with their rule checks, and no I/O | core |
| The sheet API | none | schema, rows (filtered, sorted, as of a date), choices, a patch answered cell by cell, history, suggestions, import, export | api |
| Writes and history | `geoapps_db.repo` writes every core table; history as rows | a sheet's writer is a repository function; every change a new row with who, when, why and where from; suggestions as rows | db, the plug-in's repo |
| Rights | a user on each request, no roles | roles per column and scopes per row (region, country), from the instance config | core, api |
| The grid | none in the shell | an open grid library driven by the schema: locks, pickers, keyboard, paste with a preview, fill down, filters, saved views | web |
| Import | none | upload, column mapping, value normalisation, reference matching, preview, commit as a job, a queue for what was not placed, mappings remembered | core, steps, api, web |
| The plug-in contribution | six contributions ([`06-plug-ins.md`](../../06-plug-ins.md)) | one more, `geoapps.sheets` | core |
| The MARS sheets | a dozen spreadsheets | focal points, notifications and replies in the `mars` schema, with their sheets and guards | geoapps-mars |
| Personal data | in emailed spreadsheets | access by role and region, an audit of reads of personal columns, a retention period for people who left | api, geoapps-mars |

## Phasing

1. **Read-only sheets.** The sheet API's schema and rows, the grid with filters and saved views, export; core sheets of sources and plumes, so the grid is useful before anyone edits.
2. **Editing with rules.** The five kinds, the patch answered cell by cell, history per cell, rights by role and region.
3. **Suggestions.** Edits outside one's rights held for the row's owner.
4. **Import.** The five steps, the queue, remembered mappings.
5. **The MARS sheets.** Focal points, notifications (with the Watchlist's guard) and replies (opening the end counter), in geoapps-mars.

## Settled so far

The review of 18 December 2026 took this draft as drawn; its open questions below are not settled. One choice came before the draft and shaped it:

| Settled | Instead of |
| --- | --- |
| The rules live in the backend, declared per sheet, and the grid is thin; every write goes through `geoapps_db.repo` | a spreadsheet template with data validation, or a generic database grid (DBeaver, NocoDB, Baserow, Directus) that writes the tables itself |

## Open questions

1. **The name.** "Team table" (as the layout calls it), "sheets", or something the government relations team would say?
2. **The grid library.** Glide Data Grid (canvas, very fast, fewer built-ins) or AG Grid Community (DOM, more built-ins, heavier)? Both are MIT.
3. **Suggestions.** An edit outside one's rights becomes a suggestion for the row's owner (as drawn), or is refused, with a "request a change" button?
4. **Who owns a row.** By the row's region (as drawn), by who created it, or named on the row?
5. **Formulas.** None (as drawn), or a small, safe set in saved views (sums and counts per group) once the sheets are in use?
6. **Import.** Should imported history count as history (with the file as its source, as drawn), or should an import start each row fresh? How long are the uploaded files kept?
7. **Imported statuses.** A notification imported as "sent" never passed the ready-to-notify guard: keep it as recorded and flagged (as drawn), or import it as drafted?
8. **Live editing.** Two people in one sheet: a version check and a conflict per cell (as drawn), or live cursors and updates (server-sent events) from the start?
9. **Offline and Excel round trips.** Is export to .xlsx enough, or does the team need to edit an exported file and bring it back (an import that matches rows by key)?
10. **Core sheets.** Which read-only sheets should core offer from the start (sources, plumes, organisations, alerts), and may any of them become editable here rather than in their app?
11. **Personal data.** Which columns are personal, who may read them, is reading them logged, and when are a person's details deleted after they leave?
12. **Notifications' workflow.** The design plan's states (as drawn): is a second person's review required before sending, and is 45 days the deadline?

## Uses from core

- [principles](../core/target-principles.md)
- [provenance and history](../core/target-provenance.md)
- [who may do what](../core/target-access.md)
- [the shell](../core/target-shell.md)
- [plug-ins](../core/target-plug-ins.md)

## Adds to core

What this design asks of the shared pages and the other apps. Each item moves into the core page it belongs to once this design is decided.

- **The design plan.** The outbound phase (stage 4) and its workstream G1 get their tool here: the notification workflow is a sheet with the plan's states, and the replies are its rows.
- **The repository layout.** The "team table" it names is this design; it adds a route to the API, `/api/sheets`, and a grid to the shell ([`05-repository-layout.md`](../../05-repository-layout.md)).
- **The plug-ins.** A new contribution, `geoapps.sheets`, beside the six [`06-plug-ins.md`](../../06-plug-ins.md) lists; it gains a row and the template a part when this design is decided.
- **The data model.** History per cell and suggestions are new; the core tables need nothing new until core sheets become editable ([`03-data-model.md`](../../03-data-model.md)).
- **The Watchlist.** Its "ready to notify" check guards the step to sent, and a reply that claims a repair opens its end counter ([`target-watchlist.md`](target-watchlist.md)).
- **Attribution.** Organisations are picked from its rows, and the operator on the day is read from its chain ([`target-attribution.md`](target-attribution.md)).
