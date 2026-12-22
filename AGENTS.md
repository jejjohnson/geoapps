# AGENTS.md

Standing instructions for **every** coding agent working in this repository (Claude Code, Copilot, Codex, Gemini, …). This is the single source of truth: `CLAUDE.md` and `.github/copilot-instructions.md` point here. Rules that matter only for some files are in `.claude/rules/`: see "Rules by path".

## What this repo is

geoapps is a platform for events that remote sensing sees intermittently (trace-gas plumes first, then oil spills, floods, heavy rain and tropical cyclones): six apps, one per phase of the methane campaign, as views over one PostgreSQL database, with bring-your-own data and one codebase from a single researcher to a small team. Read [`docs/design/design-index.md`](docs/design/design-index.md) before changing behaviour: `current/` says what the code does today, `target/core/` what every app shares and `target/apps/` each app's design. The workstream letters (A to M) and gate ids (E4, H1, …) used in code and tests come from the October design plan, kept whole in [`docs/design/archive/01-design-plan.md`](docs/design/archive/01-design-plan.md). [`docs/design/03-data-model.md`](docs/design/03-data-model.md) is the reference for tables, and [`docs/design/05-repository-layout.md`](docs/design/05-repository-layout.md) says how the repository is laid out and where it is going.

It is a uv workspace of Python packages under `packages/`, one package per event kind under `kinds/`, and a React + TypeScript app under `web/`. Packages are split by who may write what, and imports only point down this list: `geoapps-core` (science and rules), `geoapps-db` (every write to Postgres), `geoapps-steps` (registered pipeline steps), `geoapps-flows` (Prefect), `geoapps-api` (FastAPI), then the kinds and the web app. What each path owns is the module map in [`.claude/rules/code.md`](.claude/rules/code.md).

Each package keeps its own tests in `packages/<package>/tests/` or `kinds/<kind>/tests/`.

### Boundaries

- **`geoapps-db` is the only writer.** API routes and steps call `geoapps_db.repo`; they never build their own queries. A plug-in writes only its own schema, through its own repository module ([`06-plug-ins.md`](docs/design/06-plug-ins.md)).
- **`geoapps-core` has no I/O**: no database, no HTTP, no files. Science and rules go there so they can be tested without Postgres.
- **GeoStack enters through a kind's steps**, behind its `compute` extra, never through the API, so no request runs JAX.
- **Nothing imports a kind by name.** The registry loads kinds through the `geoapps.kinds` entry point and `geoapps-steps` loads their steps through `geoapps.steps`; the API loads only the first.
- **No sensitive event kinds**, such as conflict events.

## Rules by path

Claude Code loads a rule file when it opens a matching file. With any other agent, read the file before you change anything on its paths.

| Before you change… | Read | It holds |
|---|---|---|
| `packages/**`, `kinds/**`, `web/**`, `template/**`, `scripts/**` | [`.claude/rules/code.md`](.claude/rules/code.md) | Module map, What it is built on, Reuse before you write, The contracts, House style: Python |
| `packages/**`, `kinds/**`, `web/**`, `template/**`, `scripts/**`, `docs/**`, `README.md`, `myst.yml` | [`.claude/rules/maths.md`](.claude/rules/maths.md) | Maths notation |
| `tests/**`, `packages/*/tests/**`, `kinds/*/tests/**` | [`.claude/rules/tests.md`](.claude/rules/tests.md) | What enforces them, Tests that assert on random draws |
| `docs/**`, `README.md`, `myst.yml` | [`.claude/rules/docs.md`](.claude/rules/docs.md) | Prose and diagrams, Documentation |

## Reuse before you write

1. **Search the capability index.** [`docs/api/capabilities.md`](docs/api/capabilities.md) lists every public name in the workspace's packages once, with a one-line summary. It is generated (`uv run poe capabilities`) and checked by `tests/test_capabilities.py`.
2. **Search the design documents** for the gate or workstream the change belongs to, and the walkthroughs for what an event kind plugs in.
3. **If it is missing, add it where it belongs**: a rule or formula to `geoapps-core`, a query to `geoapps-db`'s repository module for its schema, a pipeline step to the step registry (`@etl`); never inline in the one route or step that needs it today.
4. **One object, one name.** A name means one thing across the workspace (`tests/test_capabilities.py`); a deliberate exception is listed with its reason in `ALLOWED_SHARED_NAMES` in `scripts/capabilities.py`.

The table of what to use instead of the usual hand-written code is in [`.claude/rules/code.md`](.claude/rules/code.md), under the same heading.

## Recipes

The step-by-step recipes for the common jobs are the skills in `.claude/skills/<name>/SKILL.md`, plain Markdown that any agent can follow; the read-only reviewers are in `.claude/agents/`.

## Working in the repo

Always run Python tools through `uv run` (never the system Python); `git`, `npm` and other non-Python commands need no `uv run`.

```bash
uv run poe                  # list every task (they live in [tool.poe.tasks] in pyproject.toml)
uv run poe install          # uv sync --all-groups, pre-commit hooks, npm ci in web/
uv run poe test             # every test; the database ones skip without GEOAPPS_TEST_DATABASE_URL
uv run poe lint             # ruff check .   (entire repo)
uv run poe format           # ruff format . && ruff check --fix .
uv run poe typecheck        # ty check on the packages' sources and scripts (what CI runs)
uv run poe web              # type-check and bundle the web app (what CI runs)
uv run poe check            # lint + format-check + typecheck + test + web (everything CI checks)
uv run poe capabilities     # regenerate docs/api/capabilities.md
uv run poe openapi          # regenerate the web app's API types after an API change
uv run poe er-diagrams      # rewrite the data model's ER diagrams after a model change
uv run poe docs             # build the docs site into _build/html (needs mystmd)
uv run poe template-check   # render the plug-in template and run its checks (commit template changes first)
uv run poe precommit        # every pre-commit hook on every file
```

Extra arguments after a task name are passed to its command (`uv run poe test packages/geoapps-core -k persistence`). To run the database tests locally:

```bash
GEOAPPS_TEST_DATABASE_URL=postgresql+psycopg://geoapps:geoapps@localhost:5432/geoapps_test uv run poe test
```

### Before every commit

While you work, run the tests of what you changed, once. Before the pull request, run the checks below once, from the repo root, and fix every failure. While you fix one, re-run only what failed; do not repeat a check that passed on the same files. For a bug that is hard to reproduce or a risky change, check as much as you need to.

1. `uv run poe test`, with `GEOAPPS_TEST_DATABASE_URL` set so the database tests run.
2. `uv run --group lint ruff check .`: the **entire** repo. Never lint a subdirectory.
3. `uv run --group lint ruff format --check .`
4. `uv run poe typecheck`.
5. `uv run poe web`.
6. After changing a public name: `uv run poe capabilities`. After changing the API's schema: `uv run poe openapi`. After changing a model: `uv run poe er-diagrams`.
7. After changing a dependency: `uv lock` (and `npm install` in `web/` for a web dependency), and commit the lock files.

If a check cannot run where you are, say which one and leave it to CI.

## How to work

- State your assumptions. If a request has several readings, name them; if something is unclear, stop and ask; say so when a simpler approach exists.
- Do what was asked, with the least code that solves it, in the style of the file you are in. If you notice other work worth doing, list it at the end and leave it alone.
- A bug fix or a feature comes with the test that would have caught it.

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

## Git, commits and pull requests

- **Never** push to or merge into `main` unless explicitly told to ("push to main", "merge to main"). Work on a feature branch and commit locally; never run `git push` unless asked. "Merge the branch" means push the feature branch, not merge into `main`. Confirm before any action that affects a shared branch.
- Commit messages and PR titles follow [Conventional Commits](https://www.conventionalcommits.org/) with a lowercase subject (`feat(db): add …`); CI validates PR titles (`conventional-commits.yml`). Types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`. Breaking changes use `!` and a `BREAKING CHANGE:` footer. Scopes name a package or app (`core`, `db`, `steps`, `api`, `web`, `design`).
- **No AI attribution.** No `Co-Authored-By:` trailer for an AI on any commit and no "Generated with …" line in a PR description, unless the maintainer asks for one; keep human co-authors' trailers. The one standing request is the PR template's short "Who did the work" section, which names the model and harness when an agent did the work and is deleted otherwise.
- **PR descriptions are for a human who did not watch the work:** why first, a small before/after table, what stays the same, one or two bullets on how it was tested. Label behaviour as "Today (bug): …" and "After this PR: …". Link review comments rather than naming reviewers.
- Write one `Closes #N` line per issue.
- Releases are cut by release-please (`release-please-config.json`): it bumps the version of every package (the pyprojects and `@geoapps/shell`) and writes `CHANGELOG.md` from the `feat`, `fix`, `perf` and `revert` commits; don't bump versions by hand. Each release publishes what plug-ins build on: the image `ghcr.io/jejjohnson/geoapps:<tag>` and `geoapps-shell-<version>.tgz` on the GitHub release (`release-please.yml`).
- **Never replace or remove an existing PR title or description.** Read the existing description first and only append checklist items or update their status. Change the title only to fix a Conventional Commits violation.
- Code review follows [`CODE_REVIEW.md`](CODE_REVIEW.md); issues follow the label taxonomy and epic model in [`docs/contributing.md`](docs/contributing.md).
- After you fix a review comment, resolve its thread. Fix it in code and push the fix first; do not post a reply. Don't resolve threads you didn't address. Where GraphQL is refused (Claude's cloud sessions), use the GitHub tools the session offers for review threads.

## Plans

Plans and scratch design notes go in `.plans/` (gitignored, never committed); track work in GitHub issues.
