---
paths:
  - "tests/**"
  - "packages/*/tests/**"
  - "kinds/*/tests/**"
---

# Tests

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
| `tests/test_review_guidelines.py` | Copilot's review instructions carry the current "Review guidelines" of `AGENTS.md` |
| `tests/test_er_diagrams.py` | The ER diagrams in `docs/design/current/current-data-model.md` are those the models give |
| ruff (`uv run poe lint`), ty (`uv run poe typecheck`) | Lint (`E F I UP B SIM RUF`) on the repo, types on the packages' sources and `scripts/` |
| `npm run build` (`uv run poe web`) | The web app's pure functions pass their tests (`npm test`), and it type-checks against the generated API types and bundles |
| `.pre-commit-config.yaml` (`uv run poe precommit`) | ruff, ruff-format, whitespace, YAML syntax, files over the size limit |
| `conventional-commits.yml` | PR titles are Conventional Commits with a lowercase subject |

### Tests that assert on random draws

- **Incidental randomness** (any draw would do): seed it (`numpy.random.default_rng(0)`) so a failure reproduces; the gate tests do.
- **Sampling behaviour under test** (a posterior, a Monte Carlo total): bound the statistic by its own sampling distribution, not by a tolerance tuned on one draw, and say in a comment where the bound comes from.
