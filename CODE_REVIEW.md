# Code Review Agent Instructions

Standing instructions for **all** agents performing code reviews on this repository. Read "Reuse before you write" in [`AGENTS.md`](AGENTS.md), "The contracts" in [`.claude/rules/code.md`](.claude/rules/code.md) and "What enforces them" in [`.claude/rules/tests.md`](.claude/rules/tests.md) first; this file is the checklist and the report format. Most defects worth finding here are a rule broken in a way the pure tests cannot see (a query outside `geoapps-db`, a predicted row that reaches an alert, history lost to an update in place, an API change that leaves the web types behind) or a re-implementation of something the workspace already has, not style.

---

## How to Obtain the Diff

Use the following command to get the diff for review:

```bash
BASE_BRANCH="$(git rev-parse --verify main >/dev/null 2>&1 && echo main || echo master)"
git --no-pager diff --no-prefix --minimal $(git merge-base --fork-point "$BASE_BRANCH")...HEAD
```

If that fails (e.g. detached HEAD, shallow clone), fall back to:

```bash
git --no-pager diff --no-prefix --minimal "$BASE_BRANCH"...HEAD
```

### Reading the diff

| Prefix | Meaning |
|--------|---------|
| `+` | Added line |
| `-` | Removed line |
| ` ` (space) | Unchanged context |
| `@@` | Hunk header |

---

## Review Checklist

Skip anything ruff, ty, the web build or the gate tests already enforce (formatting, import order, types, the gates in "What enforces them"); review what they cannot see.

### 1. Reuse and boundaries

- Every function, class or module the diff **adds** has been checked against [`docs/api/capabilities.md`](docs/api/capabilities.md) and the "Reuse before you write" table in `.claude/rules/code.md`. A re-implemented repository function, scoring rule, persistence formula or event-chaining step is a **High** finding, with the existing name to use.
- Imports keep pointing down the package table in `.claude/rules/code.md`: `geoapps-core` imports nothing of ours and does no I/O; the API never imports the steps or GeoStack; the web app never talks to Postgres.
- No new runtime dependency without discussion; `uv.lock` (and `web/package-lock.json` for the web app) is updated with any dependency change.

### 2. The contracts

- **Writes go through `geoapps_db.repo`.** A `select`, `insert`, `update` or raw SQL in a route or a step is a **High** finding.
- **Nothing predicted goes downstream.** A status change outside `repo.record_verdict`, or anything downstream (alerts, events, attribution, exports, persistence counts) that reads rows without filtering on `validated`, is **Critical** (gate E4).
- **History is new rows.** A fact that changes over time closes its `valid` range and opens a new row; an `UPDATE` in place loses the as-of answer (gates A2, A3).
- **Migrations are append-only.** An edited shipped revision is **Critical**; a schema change is a new revision, and the models match head (gate A1).
- **Event kinds plug in.** A branch or a default on a kind's name in core code, a model or a route is a finding (rule 15 of the design plan).
- **Steps are registered and typed.** A new step has `@etl` with a Pydantic parameter model, its parameters are validated before a job exists (gate H1), and a failure rolls back what it wrote.
- **Imported data has provenance**: a `core.dataset` row (URL, licence, checksum) and an xref per provider record id.

### 3. API, web and documentation

- An API schema change comes with regenerated `web/openapi.json` and `web/packages/shell/src/api/schema.d.ts` (`uv run poe openapi`), and the web build passes.
- A new public name is in `docs/api/capabilities.md` (`uv run poe capabilities`).
- A behaviour change is reflected in the design document that describes it, as a dated note or a decisions row, not a silent rewrite.
- Maths in code and docstrings is Unicode (`eman-style-math`); prose is not hard-wrapped and has no em dashes.

### 4. Tests

- Each behaviour is checked against a known value: a closed form, a hand computation or an oracle (as the gate tests do); a test that protects a gate is named after it (`test_e4_…`).
- Database behaviour is tested against PostGIS (`GEOAPPS_TEST_DATABASE_URL`), not mocked; a PR that only ran the pure tests says so.
- Randomness is seeded; a statistical assertion is bounded by the statistic's own sampling distribution, with the bound's source in a comment.

### 5. Modern Python and dependencies

- Type hints on every public function; `X | None`, built-in generics; `StrEnum` for fixed sets of values; `pathlib`; context managers for resources.
- Specific exceptions, chained with `raise … from …`; guard clauses over deep nesting.
- `python-style` naming, with geoapps' one departure: shape and equation comments sit right of array code.
- New CLIs and scripts use `cyclopts` and `loguru`.

### 6. Security

- No secrets, credentials or private data in code, tests, fixtures or docs; instance configuration (`geoapps.toml`, `.env`) stays out of git.
- No SQL built by string formatting; user input reaches the database only as bound parameters.
- A route that writes checks who is calling once sign-in exists; a private file is served through a signed URL, never a public path.

---

## Package-Specific Checks

The defects geoapps is most prone to, each with the form to ask for.

### A query in a route

```python
# ❌ The route builds its own query: a second writer, untested against the schema's rules
@app.post("/api/detections/{detection_id}/verdict")
def verdict(detection_id: int, body: VerdictIn, session: Session = Depends(get_session)):
    session.execute(update(Detection).where(Detection.id == detection_id).values(status="validated"))


# ✅ The repository function, which records the label and raises the alerts in one transaction
@app.post("/api/detections/{detection_id}/verdict")
def verdict(detection_id: int, body: VerdictIn, session: Session = Depends(get_session)):
    res = repo.record_verdict(session, detection_id, verdict=body.verdict, analyst=user)
```

### A predicted row downstream

```python
# ❌ Every detection in the window counts toward persistence, validated or not
n_det = session.scalar(select(func.count(Detection.id)).where(Detection.source_id == source_id))

# ✅ Only validated detections count (gate E4)
n_det = session.scalar(
    select(func.count(Detection.id)).where(
        Detection.source_id == source_id, Detection.status == Status.VALIDATED.value
    )
)
```

### History lost to an update in place

```python
# ❌ The asset's operator is overwritten: "who operated it on date X?" now has one answer
session.execute(update(OrgAsset).where(OrgAsset.asset_id == a).values(org_id=new_operator))

# ✅ Close the old range and open a new row, through the repository (gates A2, A3)
repo.set_asset_role(session, asset_id=a, org_id=new_operator, role="operator", valid_from=changed_at)
```

---

## Output Format

Format each review using this structure:

````
# Code Review for ${feature_description}

Overview of the changes, including the purpose, context, and files involved.

## Suggestions

### ${emoji} ${Summary of suggestion with necessary context}

* **Priority**: ${priority_emoji} ${priority_label}
* **File**: `${relative/path/to/file.py}`
* **Line(s)**: ${line_numbers}
* **Details**: Explanation of the issue and why it matters
* **Current Code**:
  ```python
  # problematic code
  ```
* **Suggested Change**:
  ```python
  # improved code with explanation
  ```

### (additional suggestions…)

## Summary

Brief summary of overall code quality and key action items.
````

---

## Priority Levels

| Emoji | Level | Use when |
|-------|-------|----------|
| 🔥 | **Critical** | Bugs, security issues, or code that will fail |
| ⚠️ | **High** | Significant issues affecting maintainability or correctness |
| 🟡 | **Medium** | Improvements for code quality or consistency |
| 🟢 | **Low** | Minor polish or optional enhancements |

## Suggestion Type Emojis

Prefix each suggestion title with a type indicator:

| Emoji | Type |
|-------|------|
| 🐛 | Bug or potential bug |
| 🔒 | Security concern |
| 🔧 | Change request (must fix) |
| ♻️ | Refactor suggestion |
| 📝 | Documentation improvement |
| 🎨 | Style / formatting issue |
| ⚡ | Performance consideration |
| 🧪 | Testing suggestion |
| ❓ | Question or clarification needed |
| ⛏️ | Nitpick (very minor) |
| 💭 | Design consideration |
| 👍 | Positive feedback (highlight good patterns) |
| 🌱 | Future consideration (not blocking) |

---

## Review Tone

- Be **constructive** and **specific**
- **Acknowledge** good patterns and decisions (use 👍 liberally)
- Explain the *why* behind every suggestion
- Offer **concrete alternatives**, not just criticism
- Recognize that context matters — ask clarifying questions when needed
- Keep feedback **actionable**: every suggestion should have a clear next step
