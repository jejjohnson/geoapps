# CLAUDE.md

The rules for every agent live in `AGENTS.md`; this file adds only what is specific to Claude Code.

@AGENTS.md

## Claude Code specifics

- **Reuse first.** Search `docs/api/capabilities.md` (every public name in the workspace) before writing a helper; the "Reuse before you write" table in `AGENTS.md` maps the usual hand-rolled code to what already exists.
- **Skills** in `.claude/skills/` load on their own when a task matches their description (or run them as `/<name>`):
  - shipping: `pre-pr-check`, `geoapps-review`, `squash-commit`;
  - GitHub housekeeping: `link-gh-issues`.
- **Personal skills** from [jejagents](https://github.com/jejjohnson/jejagents), when installed in `~/.claude/skills/`, set the house style: `python-style` for any Python, `eman-style-math` for any maths, `code-sketch` for pseudocode, `eman-prose-tech` for prose in the maintainer's voice, `report` and then `gh-issue` to file an issue. The "House style" and "Personal skills" sections of `AGENTS.md` say which covers what; where a skill and `AGENTS.md` disagree, `AGENTS.md` wins.
- **Subagents** (`.claude/agents/`), both read-only, both used by `geoapps-review`; run them on any diff that adds code, before committing:
  - `reuse-reviewer`: does the diff re-implement something in `docs/api/capabilities.md`, a repository function, or a rule `geoapps-core` already has?
  - `correctness-reviewer`: writes outside `geoapps-db`, predicted rows going downstream, history lost to an update in place, an edited migration, an API change without regenerated web types, a kind's name in core code.
- **Database tests** need `GEOAPPS_TEST_DATABASE_URL` pointing at a throwaway PostGIS database; without it they skip, so say so when you report a test run.
- **GitHub.** GraphQL is blocked in Claude sessions, so issues, sub-issue and blocked-by links go through REST (`gh api repos/...`, as `gh-issue`, `link-gh-issues` and `.github/scripts/link-issues.sh` do). When the `gh` CLI is unavailable, use the GitHub MCP tools for the same operations (PRs, issues, review threads, check runs).
- **Commits.** No `Co-Authored-By: Claude` trailer and no "Generated with Claude Code" line, unless the maintainer asks.
