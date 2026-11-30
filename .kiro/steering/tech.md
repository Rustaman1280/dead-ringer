---
inclusion: always
---

# Tech stack and rules

## Stack
- Backend: Python 3.12, FastAPI, Typer (`ringer` CLI), Hypothesis, SQLite. Managed with `uv`.
- Frontend: React 19 + Vite 6 + TypeScript (strict). Tests with Vitest + Testing Library.
- Legacy runtime: GnuCOBOL 3.2 (Docker image on Debian trixie; user-local install via scripts/install-gnucobol-user.sh).
- LLM: Amazon Bedrock via `boto3`, model id from `RINGER_BEDROCK_MODEL_ID`. Default Amazon Nova.
- Packaging: one Docker image (`docker/Dockerfile`), run with `docker compose up`.

## Commands
- Backend tests: `cd backend && uv run pytest -q`
- Backend lint: `cd backend && uv run ruff check . && uv run ruff format --check .`
- Frontend tests: `cd frontend && npm test`
- Frontend build/typecheck: `cd frontend && npm run build`
- Full app: `docker compose up --build`, then http://localhost:8000

## Rules
- Money and COBOL numerics use `decimal.Decimal`, never `float`.
- Legacy and generated code only runs through a Crypt: subprocess, timeout, memory limit,
  no network, temp working dir. Never `exec`/`eval` generated code in the API process.
- Public mode (`RINGER_MODE=public`) only runs curated corpses; no arbitrary uploads.
- Secrets only via env vars or IAM role. Never log prompts containing credentials.
- Every LLM call goes through the `LLMProvider` interface so tests use a fake provider.
- CLI commands used by Kiro Crew agents must support `--json` with a stable schema.
- Witness runs are reproducible: always record and accept a seed.
- Do not add the `.kiro/` directory to `.gitignore`.
