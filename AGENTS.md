# AGENTS.md

Standing instructions for **every** coding agent working in this repository (Claude Code, Copilot, Codex, Gemini, …). This is the single source of truth: `CLAUDE.md` and `.github/copilot-instructions.md` point here.

The house style (Python, maths notation, prose, pseudocode, reports) comes from the maintainer's personal skills in [jejagents](https://github.com/jejjohnson/jejagents); "House style" and "Personal skills" below say which skill covers what and carry the essentials, so an agent without those skills installed can still follow them. The repository practices (this file, the review files, the GitHub set-up, the tasks) come from the [pypackage template](https://github.com/jejjohnson/pypackage_template), adapted to a uv workspace with a web app.

## What this repo is

geoapps is a platform for events that remote sensing sees intermittently (trace-gas plumes first, then oil spills, floods, heavy rain and tropical cyclones): six apps, one per phase of the methane campaign, as views over one PostgreSQL database, with bring-your-own data and one codebase from a single researcher to a small team. Read [`docs/design/design-index.md`](docs/design/design-index.md) before changing behaviour: `current/` says what the code does today, `target/core/` what every app shares and `target/apps/` each app's design. The workstream letters (A to M) and gate ids (E4, H1, …) used in code and tests come from the October design plan, kept whole in [`docs/design/archive/01-design-plan.md`](docs/design/archive/01-design-plan.md). [`docs/design/03-data-model.md`](docs/design/03-data-model.md) is the reference for tables, and [`docs/design/05-repository-layout.md`](docs/design/05-repository-layout.md) says how the repository is laid out and where it is going.

It is a uv workspace of Python packages under `packages/`, one package per event kind under `kinds/`, and a React + TypeScript app under `web/`. Packages are split by who may write what, and imports only point down this table:

| Path | Owns |
|---|---|
| `packages/geoapps-core` | Science and rules with no I/O: the event-kind registry, queue priority, persistence, event chaining, attribution weights, label carry-over, the instance config |
| `packages/geoapps-db` | The only code that writes to Postgres: SQLAlchemy models and repository functions, one module per schema (`core`, `ref`, `review`, `attribution`, `monitor`, `notify`, `lineage`), re-exported from `geoapps_db.models` and `geoapps_db.repo`; the lineage bridges (`geoapps_db.lineage`: `LineageTracker`, and `PostgresTagStore`, pipekit's `TagStore` over `lineage.model_tag`); the Alembic migration (one initial revision since 15 Dec 2026) |
| `packages/geoapps-steps` | Registered steps (`@etl`) with typed parameters, the kind-agnostic ones (`import_detections`, `attach_sources`) here and each kind's in its package; the registry mirrored into `core.etl`; running one job (`geoapps_steps.jobs`), whoever calls it |
| `packages/geoapps-flows` | Prefect: the `run-step` flow every job runs as, one deployment per step (`geoapps-flows serve`), and `scheduled-step/<step>` for every step registered with a `schedule` |
| `packages/geoapps-api` | FastAPI: the HTTP contract, one router per app in `geoapps_api.routers` (plus `shell`, `reference` and `jobs`, which every app shares), each installed plug-in's router under `/api/plugins/<name>/` (`geoapps_api.plugins`), job submission (a flow run through Prefect's REST API, never an import of Prefect or the steps), the OpenAPI schema the web app's types are generated from |
| `kinds/ch4-plume` | The methane plume kind: `CH4_PLUME` and its marks (needs `geoapps-core` only), and behind its `compute` extra its steps (`import_eye_on_methane`, `seed_demo`, `record_emit_scene`) and the `SceneResult` contract the EMIT chain hands to geoapps (`scene.py`); found through the `geoapps.kinds` and `geoapps.steps` entry points |
| `web/` | An npm workspace. `packages/shell` is `@geoapps/shell`: the shell (the MapLibre map, tabs, the generated API client in `src/api/`, the Jobs panel), the app registry (`registerApp`), the four core apps in `src/apps/<app>/` (each imports the shell and never another app), the styles and the offline basemap in `public/`; `src/main.tsx` is geoapps' own build, which registers the core apps. A plug-in's web build uses the same package from the release tarball. Types generated from the OpenAPI schema |
| `docs/`, `myst.yml` | The docs site: getting started, concepts, reference, and `docs/design/`, the design documents; the logo and figures under `docs/assets/` and `docs/images/` |
| `template/`, `copier.yml` | The copier template that generates and updates plug-ins ([`06-plug-ins.md`](docs/design/06-plug-ins.md)); `.github/scripts/check-template.sh` (`uv run poe template-check`, and CI's `template` job) renders it with every part on and runs the generated repository's checks against this tree |
| `scripts/` | `capabilities.py` (the capability index), `review_guidelines.py` (Copilot's copy of "Review guidelines"), `er_diagrams.py` (the data model's ER diagrams) |
| `tests/` | Repository-level tests: the capability index, the review guidelines and the data model's ER diagrams are current |
| `deploy/`, `Dockerfile` | `deploy/compose.local.yml`: PostGIS, migrations, api, the Prefect server and `geoapps-flows serve`, titiler and web on one machine; `Dockerfile`, one image for the api, the flows and migrations |

Each package keeps its own tests in `packages/<package>/tests/` or `kinds/<kind>/tests/`.

### Boundaries

- **`geoapps-db` is the only writer.** API routes and steps call `geoapps_db.repo`; they never build their own queries. A plug-in writes only its own schema, through its own repository module ([`06-plug-ins.md`](docs/design/06-plug-ins.md)).
- **`geoapps-core` has no I/O**: no database, no HTTP, no files. Science and rules go there so they can be tested without Postgres.
- **GeoStack enters through a kind's steps**, behind its `compute` extra, never through the API, so no request runs JAX.
- **Nothing imports a kind by name.** The registry loads kinds through the `geoapps.kinds` entry point and `geoapps-steps` loads their steps through `geoapps.steps`; the API loads only the first.
- **No sensitive event kinds**, such as conflict events.

## What it is built on

Each foundation brings a rule. Breaking one runs fine on a laptop and fails with two users, after a reprocessing or in CI.

| Foundation | geoapps uses it for | The rule it brings |
|---|---|---|
| **PostgreSQL + PostGIS** (`btree_gist`, exclusion constraints) | Every row: detections, labels, entities, watches, runs | Facts that change over time carry a `valid tstzrange`; a change closes the old range and opens a new row. The database enforces what it can (no two operators of one asset at once). |
| **SQLAlchemy 2 + GeoAlchemy2 + Alembic** | Models, queries, migrations | Never edit a shipped migration; add one. The models match head exactly (gate A1). |
| **FastAPI + Pydantic** | The HTTP contract | The OpenAPI schema is the contract: after changing it, regenerate the web types (`uv run poe openapi`), or the web build fails. |
| **React + TypeScript + MapLibre** | The shell and the apps | The web app talks to the API, titiler and the public files, never to Postgres. |
| **titiler** | Raster tiles from COGs | Pixels stay on object storage; rows point at them by URI. |

## Reuse before you write

1. **Search the capability index.** [`docs/api/capabilities.md`](docs/api/capabilities.md) lists every public name in the workspace's packages once, with a one-line summary. It is generated (`uv run poe capabilities`) and checked by `tests/test_capabilities.py`.
2. **Search the design documents** for the gate or workstream the change belongs to, and the walkthroughs for what an event kind plugs in.
3. **If it is missing, add it where it belongs**: a rule or formula to `geoapps-core`, a query to `geoapps-db`'s repository module for its schema, a pipeline step to the step registry (`@etl`); never inline in the one route or step that needs it today.
4. **One object, one name.** A name means one thing across the workspace (`tests/test_capabilities.py`); a deliberate exception is listed with its reason in `ALLOWED_SHARED_NAMES` in `scripts/capabilities.py`.

| You are about to write… | Use instead |
|---|---|
| A query in a route or a step | a function in `geoapps_db.repo` |
| A status change on a detection | `repo.record_verdict` |
| A distance, bearing or attribution weight | `geoapps_core.attribution` |
| Persistence, chaining or event bounds | `geoapps_core.persistence`, `geoapps_core.events` |
| A branch on an event kind's name | the kind's registration (`geoapps_core.kinds`): its marks, link rule and entities |
| A script that loads data | a registered step (`@etl`) with a Pydantic parameter model |

## The contracts

### 1. Writes go through `geoapps-db`

- Models and repository functions live in one module per schema and are re-exported from `geoapps_db.models` and `geoapps_db.repo`.
- Imported data records its `core.dataset` (URL, licence, checksum) and an xref per provider record id.
- Facts that change over time carry `valid tstzrange`; history is new rows, never an update in place.
- A plug-in owns one schema, migrated as an Alembic branch (`geoapps.migrations`, `geoapps-db revision --plugin <name>`); its revisions touch no core table, which `geoapps_db.testing.core_tables_written_by` checks.

### 2. Nothing predicted goes downstream

- Every detection is born `predicted`. Only `repo.record_verdict` changes its status, and only a validated detection raises alerts, joins events or reaches attribution and exports (gate E4).

### 3. Event kinds plug in

- A kind is a package under `kinds/` that registers its geometry, marks, link rule, entities and policies (`geoapps_core.register_kind`) in a light module, and its steps in another; core code, the schema and apps never branch on a kind's name or default to one. A second kind is a second folder, with no change to `core`, `db` or the apps.
- A plug-in in another repository may change a kind's policies (`title`, `validation`, `publish`) through `geoapps_core.extend_kind` and the `geoapps.kind_extensions` entry point, never what it stores; code that reads a kind's policies asks `get_kind` rather than holding the module's constant ([`06-plug-ins.md`](docs/design/06-plug-ins.md)).

### 4. Steps are registered and typed

- Steps are registered with `@etl(name=..., params=SomePydanticModel)`. Parameters are validated before a job exists (gate H1), and a failed step rolls back everything it wrote.
- A job is a `core.job` row and runs once, as a Prefect flow run of `run-step/<step>` (or in-process with `geoapps-steps run`); the row, not Prefect's pruned history, is the record.

## What enforces them

Tests are named after the design plan's gates, so a failing test points at the decision it protects. The database tests need a throwaway PostGIS database (`GEOAPPS_TEST_DATABASE_URL`), because they drop and recreate every geoapps schema; without it they skip.

| Check | Enforces |
|---|---|
| `test_a1_migrations_round_trip` | Migrations go head → base → head, and the models match head exactly (A1) |
| `test_a2_no_overlapping_operators`, `test_a3_as_of_oracle` | No overlapping role links; "who operated it on date X?" is right (A2, A3) |
| `test_e1_label_carry_over` | A label carries over to a reprocessed shape when IoU ≥ 0.5 (E1) |
| `test_e4_verdicts_set_status`, `test_e4_only_validated_reaches_alerts` | Only a confirmed detection reaches watches (E4) |
| `test_e5_*` | Queue priority and the alerts for closing windows (E5) |
| `test_f1_scoring_oracle` | A candidate directly downwind scores zero (F1) |
| `test_l2_*` | Marks are validated against the event kind before a row exists (L2) |
| `test_k1_idempotent_jobs` | Resubmitting a job with the same key returns the same job (K1) |
| `test_k_job_runs_once`, `test_k_*` (API, flows) | A job starts only from queued; the API records a flow run, or a failed job when Prefect cannot take it; a failed step fails its flow run |
| `test_openapi_contract_lists_routes` | The API's routes are in its OpenAPI schema |
| `tests/test_capabilities.py` | `docs/api/capabilities.md` is current; no name bound to two objects |
| `tests/test_review_guidelines.py` | Copilot's review instructions carry the current "Review guidelines" of this file |
| `tests/test_er_diagrams.py` | The ER diagrams in `docs/design/current/current-data-model.md` are those the models give |
| ruff (`uv run poe lint`), ty (`uv run poe typecheck`) | Lint (`E F I UP B SIM RUF`) on the repo, types on the packages' sources and `scripts/` |
| `npm run build` (`uv run poe web`) | The web app type-checks against the generated API types and bundles |
| `.pre-commit-config.yaml` (`uv run poe precommit`) | ruff, ruff-format, whitespace, YAML syntax, files over the size limit |
| `conventional-commits.yml` | PR titles are Conventional Commits with a lowercase subject |

## Recipes

Step-by-step recipes live as plain Markdown in `.claude/skills/<name>/SKILL.md` (Claude Code loads them automatically; any agent can read and follow them), and two read-only review checklists in `.claude/agents/`:

| Job | Recipe |
|---|---|
| Verify before a PR | `pre-pr-check` |
| Review a change | `geoapps-review` (+ the read-only `.claude/agents/reuse-reviewer.md` and `correctness-reviewer.md`); every reviewer also reads "Review guidelines" below |
| Write a squash commit message | `squash-commit` |
| Open or link GitHub issues | `link-gh-issues` (templates in `.github/ISSUE_TEMPLATE/`; `uv run poe gh-labels`, `gh-sub`, `gh-block`, `gh-show`) |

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

### Tests that assert on random draws

- **Incidental randomness** (any draw would do): seed it (`numpy.random.default_rng(0)`) so a failure reproduces; the gate tests do.
- **Sampling behaviour under test** (a posterior, a Monte Carlo total): bound the statistic by its own sampling distribution, not by a tolerance tuned on one draw, and say in a comment where the bound comes from.

### Before every commit

All of these must pass, from the repo root:

1. `uv run poe test`, with `GEOAPPS_TEST_DATABASE_URL` set so the database tests run.
2. `uv run --group lint ruff check .`: the **entire** repo. Never lint a subdirectory.
3. `uv run --group lint ruff format --check .`
4. `uv run poe typecheck`.
5. `uv run poe web`.
6. After changing a public name: `uv run poe capabilities`. After changing the API's schema: `uv run poe openapi`. After changing a model: `uv run poe er-diagrams`.
7. After changing a dependency: `uv lock` (and `npm install` in `web/` for a web dependency), and commit the lock files.

## Coding principles

1. **Think before coding.** State assumptions; if a request has several readings, name them instead of picking one silently; if something is unclear, stop and ask; push back when a simpler approach exists.
2. **Simplicity first.** The minimum code that solves the problem: no speculative features, no single-use abstractions, no configurability nobody asked for, no error handling for impossible cases.
3. **Surgical changes.** Touch only what the task needs; match the existing style; don't refactor or add docstrings to code you didn't change; remove only what your change made unused, and mention (don't delete) unrelated dead code.
4. **Goal-driven.** Turn the task into a check (a failing test, a reproduced bug, a gate to pass) and loop until it passes; for multi-step work, state the plan with a check per step.

These are the `karpathy-coding-principles` skill in four lines. When you suggest a change, propose the code; when you fix a bug or add a feature, add the test that checks it, named after its gate when it protects one.

## House style

### Python

`python-style` is the house style. Its general rules hold here:

- Python 3.12+, type hints on every public function, `X | None` over `Optional`, specific exceptions with `raise … from …`, pure functions with side effects isolated in `geoapps-db`, the steps and the API.
- Every module opens with a docstring saying what it holds, in one or two sentences, and names the workstream or gate it serves.
- Names are descriptive (`posterior_precision`, not `Lam`); the symbol lives only in the equation comment.
- Extract only real duplicates (code that must change together); code that merely looks alike stays separate.

One departure, on purpose: **shape and equation comments sit to the right of array code** (`t = np.asarray(t_det, dtype=float)  # (K,)`), where `python-style` puts them above the line. That is why ruff's line length is 100 and long comment lines are allowed (`pyproject.toml`). Other comments go above the line and say why, not what.

**CLIs and scripts** use `cyclopts` for arguments and `loguru` for output in new code; `scripts/capabilities.py` still uses `argparse` and `print`, and the packages' CLIs predate the rule; move them over when you next change them.

### Maths notation

Maths follows `eman-style-math`: the letter says what kind of object a symbol is, the subscript says which variable it belongs to, and every symbol is defined before it is used. In code, comments and docstrings it is Unicode only (π_d, Σ⁻¹, ∑, ℓ), never `$…$`; identifiers stay ASCII. In GitHub issues and PRs, display maths goes in a `math` fence.

### Prose and diagrams

- Markdown prose is never hard-wrapped: one line per paragraph or list item in docs, skills and agent instructions; PR text, one line per paragraph. Don't rewrap untouched text in a file you edit.
- The design documents and the README are in the maintainer's voice (`eman-prose-tech`, the docs register): plain words, "we", parentheses rather than em dashes.
- Pseudocode in the design documents follows `code-sketch`: a shapes header, the equation above each line and a status marker on every call into the stack.
- Directory trees stay plain text; a new diagram is Mermaid, not ASCII boxes.

## Personal skills

The maintainer's skills live in [jejagents](https://github.com/jejjohnson/jejagents) and install into `~/.claude/skills/` with its `install.sh`. Use them when they are installed; the sections above carry what an agent without them needs. Where a skill and this file disagree, this file wins.

| Job | Skill |
|---|---|
| Write, review or refactor Python | `python-style` |
| Maths in docstrings, design documents, issues or PRs | `eman-style-math` |
| Pseudocode in a design document, issue or README | `code-sketch` |
| Prose in the maintainer's voice (design documents, README, PR descriptions) | `eman-prose-tech` |
| Write up a research, feature, bug, design, epic or chore report | `report`, then file it with `gh-issue` |
| File or link issues in another of the maintainer's repos | `gh-issue` (in this repo, `link-gh-issues` follows it) |
| General coding discipline | `karpathy-coding-principles` ("Coding principles" above) |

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

- Shape and equation comments to the right of array code, and comment lines over 100 columns: a documented departure ("House style").

## Git, commits and pull requests

- **Never** push to or merge into `main` unless explicitly told to ("push to main", "merge to main"). Work on a feature branch and commit locally; never run `git push` unless asked. "Merge the branch" means push the feature branch, not merge into `main`. Confirm before any action that affects a shared branch.
- Commit messages and PR titles follow [Conventional Commits](https://www.conventionalcommits.org/) with a lowercase subject (`feat(db): add …`); CI validates PR titles (`conventional-commits.yml`). Types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`. Breaking changes use `!` and a `BREAKING CHANGE:` footer. Scopes name a package or app (`core`, `db`, `steps`, `api`, `web`, `design`).
- **No AI attribution.** No `Co-Authored-By:` trailer for an AI on any commit and no "Generated with …" line in a PR description, unless the maintainer asks for one; keep human co-authors' trailers. The one standing request is the PR template's short "Who did the work" section, which names the model and harness when an agent did the work and is deleted otherwise.
- **PR descriptions are for a human who did not watch the work:** why first, a small before/after table, what stays the same, one or two bullets on how it was tested. Label behaviour as "Today (bug): …" and "After this PR: …". Link review comments rather than naming reviewers.
- Write one `Closes #N` line per issue.
- Releases are cut by release-please (`release-please-config.json`): it bumps the version of every package (the pyprojects and `@geoapps/shell`) and writes `CHANGELOG.md` from the `feat`, `fix`, `perf` and `revert` commits; don't bump versions by hand. Each release publishes what plug-ins build on: the image `ghcr.io/jejjohnson/geoapps:<tag>` and `geoapps-shell-<version>.tgz` on the GitHub release (`release-please.yml`).
- **Never replace or remove an existing PR title or description.** Read the existing description first and only append checklist items or update their status. Change the title only to fix a Conventional Commits violation.
- Code review follows [`CODE_REVIEW.md`](CODE_REVIEW.md); issues follow the label taxonomy and epic model in [`docs/contributing.md`](docs/contributing.md).

### Pull Request Review Comments

Fix a review comment in code, push the fix to the PR branch, then resolve its thread; don't post a reply comment. Don't resolve threads you didn't address.

```bash
# 1. List the review threads and their IDs
gh api graphql -f query='
  query($owner: String!, $repo: String!, $pr: Int!) {
    repository(owner: $owner, name: $repo) {
      pullRequest(number: $pr) {
        reviewThreads(first: 100) {
          nodes { id isResolved comments(first: 1) { nodes { body path line } } }
        }
      }
    }
  }' -f owner=OWNER -f repo=REPO -F pr=PR_NUMBER

# 2. Resolve an addressed thread
gh api graphql -f query='mutation($threadId: ID!) {
  resolveReviewThread(input: {threadId: $threadId}) { thread { isResolved } } }' \
  -f threadId=THREAD_ID
```

GraphQL is blocked in Claude sessions; there, and whenever the `gh` CLI is unavailable, use the GitHub MCP tools for the same operations (they can resolve review threads).

## Documentation

The docs site is MyST Markdown built by the `mystmd` CLI from `myst.yml` at the repo root (book theme) and deployed to GitHub Pages (https://jejjohnson.github.io/geoapps/) by `pages.yml` on every push to `main`; on a pull request that touches `docs/` or `myst.yml`, the same workflow builds it with `--strict` and deploys nothing. Run `uv run poe docs` (or `docs-serve`) after changing a page; mystmd is a Node CLI (`npm install -g mystmd`), not a uv dependency.

- **Pages** live under `docs/`, each listed in the `toc` of `myst.yml`; a page that is not in the toc is not built. URLs are flat (a page's URL is its file name), so keep file names unique.
- **The design documents** in `docs/design/` are read both on GitHub and on the site. Each opens with its date and author, and a decision taken later is recorded where it changes the document (a dated note, or a row in a decisions table), not by rewriting history. A link from a site page to a numbered heading uses MyST's anchor (`#id-4-try-it`); the design documents and the README keep GitHub's (`#4-try-it`).
- **Design mockups.** A design document that was decided on an interactive review page keeps two standalone pages (no build, readable by agents as a spec) in `docs/design/mockups/`: `<document>-review.html`, the full review page as it was decided on, and `<document>-app.html`, the app alone, with no prose around it. The document's "The mockup" section links both, embeds the app from the site (`pages.yml` serves the folder at `/mockups/`), and says in words what each screen and control does; no screenshots. Where a page and the document differ, the document wins.
- **The logo** (`docs/assets/icon.svg`, `logo-light.svg`, `logo-dark.svg`, and `web/packages/shell/public/favicon.svg`) is drawn by `docs/assets/render.py`; the README's overview figure by `docs/images/readme/geoapps_overview/` (HTML source, rendered to light and dark PNGs by its `render.py`). Edit the source, re-render, commit both.
- The README says what GeoApps is and how to run it; the site holds the rest.

## Plans

Plans and scratch design notes go in `.plans/` (gitignored, never committed); track work in GitHub issues.
