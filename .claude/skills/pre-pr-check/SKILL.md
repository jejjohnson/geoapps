---
name: pre-pr-check
description: Run geoapps' full pre-PR verification — ruff lint and format on the whole repo, ty on the packages and scripts, the tests with the database ones run against a throwaway PostGIS, the web build, the capability index, the OpenAPI types and the lockfiles — the way CI runs them. Use before committing, pushing or opening a pull request, and after any change to a package, the API, the web app, a migration or a dependency.
---

# Pre-PR check

Run from the repo root and fix what fails before committing. Report results honestly: what ran, what passed, what was skipped and why.

## Always

```bash
uv run --group lint ruff check .          # the entire repo
uv run --group lint ruff format --check .
uv run poe typecheck                      # ty on the packages' sources and scripts (what CI runs)
uv run poe web                            # the web app type-checks and bundles (what CI runs)
GEOAPPS_TEST_DATABASE_URL=postgresql+psycopg://geoapps:geoapps@localhost:5432/geoapps_test uv run poe test
```

The database tests drop and recreate every geoapps schema, so the URL must point at a throwaway PostGIS database (`docker compose -f deploy/compose.local.yml up db` gives one, or a local PostgreSQL with PostGIS). Without the variable they skip; say so in the report rather than calling the suite green.

## When a public name changed

```bash
uv run poe capabilities
uv run pytest tests/test_capabilities.py
```

## When the API's schema changed

```bash
uv run poe openapi        # web/openapi.json and web/packages/shell/src/api/schema.d.ts
uv run poe web
```

## When the schema changed

- A new Alembic revision, never an edit to a shipped one; the database tests include gate A1 (head → base → head, and the models match head).

## When AGENTS.md's "Review guidelines" changed

```bash
uv run poe review-guidelines
```

## When dependencies changed

`uv lock` and commit `uv.lock`; for the web app, `npm install` in `web/` and commit `web/package-lock.json`. A new runtime dependency needs discussion ("Boundaries" in `AGENTS.md`).

## Before pushing

- `git status` shows no stray files (`.plans/`, `geoapps.toml`, `.env`, `web/dist/` are ignored; check nothing else is).
- `uv run poe precommit` runs the git hooks (whitespace, end-of-file, YAML, large files, ruff); fix what it reports in the files you touched.
- Conventional Commits title with a lowercase subject; `!` and a `BREAKING CHANGE:` footer for a breaking change.
- Push only to your feature branch, only when asked.
- No AI attribution in commits or the PR description (no `Co-Authored-By:` trailer for an AI, no "Generated with …" line) unless the maintainer asks.
- The PR description is for a human who did not watch the work: why first, a small before/after table, what stays the same, one or two bullets on testing, one `Closes #N` line per issue.
