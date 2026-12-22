---
name: geoapps-review
description: Review a change or pull request in geoapps against its own rules — CODE_REVIEW.md, the contracts in .claude/rules/code.md (one writer, nothing predicted downstream, history as rows, append-only migrations, kinds that plug in, typed steps), reuse of what the workspace already provides, and the web types kept in step with the API. Use when asked to review a diff, branch or PR in this repo.
---

# Review a change

1. **Get the diff** as `CODE_REVIEW.md` describes, or from the PR. Note which packages, migrations, routes, web files and design documents it touches.
2. **Reuse** — run the `reuse-reviewer` subagent on the diff: a query written outside `geoapps_db.repo`, or a scoring, chaining or persistence rule written outside `geoapps-core`, is the main way the platform drifts from itself.
3. **Correctness** — run the `correctness-reviewer` subagent in parallel with step 2: writes outside `geoapps-db`, predicted rows downstream, history lost to an update in place, edited migrations, branches on a kind's name, unregistered or untyped steps, API changes without regenerated web types.
4. **Contracts** — for each package touched, the rules under "The contracts" in `.claude/rules/code.md` and "Review guidelines" in `AGENTS.md`, and the gate each change touches in `docs/design/archive/01-design-plan.md`.
5. **Checklist** — the rest of `CODE_REVIEW.md` (API, web and documentation; tests; Python; security), skipping what ruff, ty, the web build or the gate tests already enforce.
6. **House style** — the `python-style` review checklist if the skill is installed, otherwise "House style" in `.claude/rules/code.md`, with geoapps' one departure (shape and equation comments right of array code).
7. **Verify claims** — for anything you flag as a bug, run it: a pure rule with `uv run python -c "..."`, a database behaviour with the relevant test against PostGIS (`GEOAPPS_TEST_DATABASE_URL`), and report what it printed.

Report in the format `CODE_REVIEW.md` gives (overview, suggestions with priority, file, lines and a concrete change, summary).
