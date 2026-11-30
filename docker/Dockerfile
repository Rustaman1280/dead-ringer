# Single image: built UI + Python API + GnuCOBOL (legacy runtime for the COBOL crypt).

# ---- UI build ----
FROM node:22-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- Runtime ----
# ---- Python 2.7 (legacy runtime for Python 2 corpses), from the official image ----
FROM python:2.7-slim-buster AS py2

# Debian trixie ships GnuCOBOL 3.2, the same version used in development and CI.
FROM python:3.12-slim-trixie
# Python 2.7.18 interpreter and standard library. It needs only libc/libm, which trixie's
# newer glibc still provides. Distinct paths: nothing of Python 3.12 is overwritten.
COPY --from=py2 /usr/local/bin/python2.7 /usr/local/bin/python2.7
COPY --from=py2 /usr/local/lib/python2.7 /usr/local/lib/python2.7
COPY --from=py2 /usr/local/lib/libpython2.7.so.1.0 /usr/local/lib/libpython2.7.so.1.0
RUN ldconfig && python2.7 -c "import fpformat"
RUN apt-get update \
    && apt-get install -y --no-install-recommends gnucobol3 gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Run as an unprivileged user.
RUN useradd --create-home --uid 10001 ringer
WORKDIR /app/backend

# Fewer parallel downloads + longer timeout + cache mount: survives slow or flaky networks.
ENV UV_CONCURRENT_DOWNLOADS=2 UV_HTTP_TIMEOUT=120 UV_LINK_MODE=copy
COPY backend/pyproject.toml backend/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project
COPY backend/ ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev
COPY corpses/ /app/corpses/
COPY prompts/ /app/prompts/
# The Exorcist prompt includes the cobol-semantics steering doc at runtime.
COPY .kiro/steering/ /app/.kiro/steering/
COPY --from=ui /ui/dist /app/static

ENV PATH="/app/backend/.venv/bin:$PATH" \
    RINGER_STATIC_DIR=/app/static \
    RINGER_MODE=public

RUN mkdir -p /app/var && chown ringer /app/var
ENV RINGER_DATA_DIR=/app/var
USER ringer
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/health')"
CMD ["ringer", "serve", "--host", "0.0.0.0", "--port", "8000"]
