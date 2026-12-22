# Copilot Instructions

Read [`AGENTS.md`](../AGENTS.md) at the repository root first: it is the single source of truth for every coding agent working here (the boundaries, "reuse before you write", commands, the checks before a pull request, git and PR rules). Rules that matter only for some files are in `.claude/rules/`; `AGENTS.md` has the table of which file to read before you change what.

The essentials, in case you only read this file:

- A uv workspace: `geoapps-core` (rules, no I/O) → `geoapps-db` (the only writer to Postgres) → `geoapps-steps` (registered steps) → `geoapps-flows` (Prefect runs every job) and `geoapps-api` (FastAPI); event kinds as packages under `kinds/`; a React + TypeScript app in `web/`. Search [`docs/api/capabilities.md`](../docs/api/capabilities.md) before writing a helper, and read [`docs/design/archive/01-design-plan.md`](../docs/design/archive/01-design-plan.md) before changing behaviour.
- Keep the contracts in `.claude/rules/code.md`:
  - **writes** go through `geoapps_db.repo`; routes and steps never build their own queries;
  - **every detection is born `predicted`**; only `repo.record_verdict` changes its status, and only validated rows go downstream (gate E4);
  - **history is new rows**: facts that change over time carry a `valid tstzrange`; a shipped migration is never edited;
  - **event kinds plug in**; core code never branches on a kind's name;
  - **steps** are registered with `@etl` and a Pydantic parameter model, validated before a job exists (gate H1).
- Before committing, from the repo root: `uv run poe test` (with `GEOAPPS_TEST_DATABASE_URL` so the database tests run), `uv run --group lint ruff check .`, `uv run --group lint ruff format --check .`, `uv run poe typecheck`, `uv run poe web`; `uv run poe capabilities` after a public API change, `uv run poe openapi` after an API schema change. Lint the whole repo, never a subdirectory.
- When you suggest a change, propose the code; when you fix a bug, add the test that reproduces it, named after its gate when it protects one. Don't nitpick what ruff and the formatter handle.
- House style ("House style" in `.claude/rules/code.md`): the maintainer's `python-style` for Python, with one departure (shape and equation comments sit right of array code), `eman-style-math` for maths (Unicode in code and docstrings), Markdown never hard-wrapped.
- Never push or merge to `main` unless told to; never replace an existing PR description, only append to it.
- No AI attribution: no `Co-Authored-By:` trailer for an AI and no "Generated with …" line, unless asked. PR descriptions open with why, then a small before/after table; one `Closes #N` line per issue.
- Recipes (pre-PR check, review, squash commit, issue links) are plain Markdown in `.claude/skills/<name>/SKILL.md`, and the two review checklists in `.claude/agents/`; follow them as written.
- Path-scoped standards live in `.github/instructions/`; code review follows [`CODE_REVIEW.md`](../CODE_REVIEW.md).
