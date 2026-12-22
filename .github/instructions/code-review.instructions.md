---
applyTo: "**"
---

# Code Review Instructions

When performing code review, use `/CODE_REVIEW.md` as the source of truth for:

- Review checklist (reuse and boundaries, the contracts, API, web and documentation, tests, modern Python and dependencies, security)
- Package-specific checks (a query in a route, a predicted row downstream, history lost to an update in place)
- Output format and priority levels
- Suggestion type emojis and review tone

Read "Reuse before you write" in `AGENTS.md` and "The contracts" in `.claude/rules/code.md` first, and check every function, class or module the diff adds against `docs/api/capabilities.md`.

Key principles:
- Sacrifice *cleverness* for *clarity*. Sacrifice *brevity* for *explicitness*.
- Don't worry about formatting — CI (ruff format, pre-commit) handles that automatically.
- Be **constructive** and **specific**. Acknowledge good patterns with 👍.
- Every suggestion must include a concrete alternative, not just criticism.

<!-- review-guidelines:start (copied from AGENTS.md by scripts/review_guidelines.py; edit it there) -->

## Review guidelines

Every reviewer reads this section: the geostack plugin's `review` skill and its seven reviewers, this repository's own reviewers in `.claude/agents/`, Codex, and GitHub Copilot, which gets a copy in `.github/instructions/code-review.instructions.md` (`uv run poe review-guidelines` writes it; a test fails when it is stale). When a review misses something that a later review or a person catches, add it here with the PR linked.

### Stack-wide checks

The same in every repository of the stack; the plugin's reviewers hold the full checklists.

- Reuse: nothing the diff adds re-implements a name in this repository, its dependencies or a lower layer of the stack.
- Behaviour: no caller gets a different result unless the PR says so; edge cases (empty, length one, `None`, batch shapes, dtypes, `jit` / `vmap` / `grad`) are handled.
- Numerics: the code matches its maths term by term, uses the stable forms (`logsumexp`, `log1p`, solves over inverses), and keeps gradients finite.
- Tests: each new name, branch and error has a test that would fail on a wrong answer, checked against a known value, and light enough for every push.
- Docs: docstrings, comments and pages say what the code does, in the `style-python` and `style-math` styles, and the PR body's claims are true of the diff.
- Style: names, typing, module layout, errors and JAX idioms match the neighbouring code; nothing a linter already reports.
- API and boundaries: a removed or renamed public name is marked breaking; imports point down the stack; every import is declared.

### Commands a reviewer may run

- `uv run poe check` runs lint, format, types, the tests and the web build; the database tests run only with `GEOAPPS_TEST_DATABASE_URL` pointing at a throwaway PostGIS database.

### Conventions no linter sees

- Only `geoapps_db.repo` writes: a query, an `INSERT` or an `UPDATE` in a route or a step is a finding, whatever it does.
- A status change on a detection goes through `repo.record_verdict`, and anything downstream (alerts, events, attribution, exports, persistence counts) reads only `validated` rows.
- A look's `detection_id` names a plume, not an outcome: a query that counts looks with a plume, or clear looks, joins the detection and reads its status (validated is a detection, rejected is clear, predicted is undecided).
- History is new rows: a fact that changes over time closes its `valid` range and opens a new row; an update in place loses the as-of answer.
- A shipped migration is never edited; a schema change is a new revision, and the models match head.
- An API schema change comes with regenerated web types (`web/openapi.json`, `web/packages/shell/src/api/schema.d.ts`).

### Known traps

- The database tests drop and recreate every geoapps schema: point `GEOAPPS_TEST_DATABASE_URL` at a throwaway database, never at an instance with data.
- Without `GEOAPPS_TEST_DATABASE_URL` the database tests skip, so a green local run proves only the pure tests.

### Do not flag

- Shape and equation comments to the right of array code, and comment lines over 100 columns: a documented departure ("House style" in `.claude/rules/code.md`).

<!-- review-guidelines:end -->
