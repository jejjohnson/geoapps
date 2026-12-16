#!/usr/bin/env bash
# Render the plug-in template with every part switched on, against this checkout, and
# run the generated repository's own checks (#51, docs/design/06-plug-ins.md).
# Copier reads the committed tree (HEAD), so commit template changes before running it.
# The database tests run when GEOAPPS_TEST_DATABASE_URL points at a throwaway PostGIS.
#   .github/scripts/check-template.sh [output-dir]
set -euo pipefail

root=$(git rev-parse --show-toplevel)
out=${1:-$(mktemp -d)/plug}

# the shell as a plug-in installs it: compiled and packed
(cd "$root/web" && npm ci --no-audit --no-fund && npm run build:shell \
  && npm pack -w @geoapps/shell && mv geoapps-shell-*.tgz geoapps-shell.tgz)

uvx copier copy --defaults --vcs-ref HEAD \
  --data name=outreach --data kind=true --data extension=true \
  --data "description=Outreach to operators and governments after a plume is validated, with a description long enough to wrap." \
  --data geoapps_path="$root" "$root" "$out"

cd "$out"
uv sync
uv run --group lint ruff check .
uv run --group lint ruff format --check .
uv run pytest
cd web && npm install --no-audit --no-fund && npm run build
