---
paths:
  - "docs/**"
  - "README.md"
  - "myst.yml"
---

# Docs

## Prose and diagrams

- Markdown prose is never hard-wrapped: one line per paragraph or list item in docs, skills and agent instructions; PR text, one line per paragraph. Don't rewrap untouched text in a file you edit.
- The design documents and the README are in the maintainer's voice (`eman-prose-tech`, the docs register): plain words, "we", parentheses rather than em dashes.
- Pseudocode in the design documents follows `code-sketch`: a shapes header, the equation above each line and a status marker on every call into the stack.
- Directory trees stay plain text; a new diagram is Mermaid, not ASCII boxes.

## Documentation

The docs site is MyST Markdown built by the `mystmd` CLI from `myst.yml` at the repo root (book theme) and deployed to GitHub Pages (https://jejjohnson.github.io/geoapps/) by `pages.yml` on every push to `main`; on a pull request that touches `docs/` or `myst.yml`, the same workflow builds it with `--strict` and deploys nothing. Run `uv run poe docs` (or `docs-serve`) after changing a page; mystmd is a Node CLI (`npm install -g mystmd`), not a uv dependency.

- **Pages** live under `docs/`, each listed in the `toc` of `myst.yml`; a page that is not in the toc is not built. URLs are flat (a page's URL is its file name), so keep file names unique.
- **The design documents** in `docs/design/` are read both on GitHub and on the site. Each opens with its date and author, and a decision taken later is recorded where it changes the document (a dated note, or a row in a decisions table), not by rewriting history. A link from a site page to a numbered heading uses MyST's anchor (`#id-4-try-it`); the design documents and the README keep GitHub's (`#4-try-it`).
- **Design mockups.** A design document that was decided on an interactive review page keeps two standalone pages (no build, readable by agents as a spec) in `docs/design/mockups/`: `<document>-review.html`, the full review page as it was decided on, and `<document>-app.html`, the app alone, with no prose around it. The document's "The mockup" section links both, embeds the app from the site (`pages.yml` serves the folder at `/mockups/`), and says in words what each screen and control does; no screenshots. Where a page and the document differ, the document wins.
- **The logo** (`docs/assets/icon.svg`, `logo-light.svg`, `logo-dark.svg`, and `web/packages/shell/public/favicon.svg`) is drawn by `docs/assets/render.py`; the README's overview figure by `docs/images/readme/geoapps_overview/` (HTML source, rendered to light and dark PNGs by its `render.py`). Edit the source, re-render, commit both.
- The README says what GeoApps is and how to run it; the site holds the rest.
