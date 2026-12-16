# One image for the API, the flows and migrations; compose picks the command.
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1

# uv fetches the GeoStack libraries plumax pins by git commit (the methane kind's compute extra)
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

# dependencies first so code edits don't reinstall them
COPY pyproject.toml uv.lock ./
COPY packages/geoapps-core/pyproject.toml packages/geoapps-core/
COPY packages/geoapps-db/pyproject.toml packages/geoapps-db/
COPY packages/geoapps-api/pyproject.toml packages/geoapps-api/
COPY packages/geoapps-steps/pyproject.toml packages/geoapps-steps/
COPY packages/geoapps-flows/pyproject.toml packages/geoapps-flows/
COPY kinds/ch4-plume/pyproject.toml kinds/ch4-plume/
RUN uv sync --frozen --no-dev --no-install-workspace

COPY packages ./packages
COPY kinds ./kinds
RUN uv sync --frozen --no-dev

ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
CMD ["geoapps-api"]
