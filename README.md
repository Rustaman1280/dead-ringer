# 🪦 Dead Ringer

**Proof, not translation.** Dead Ringer resurrects dead code (COBOL batch programs, abandoned
Python 2 libraries) into modern Python, and proves the new code behaves exactly like the old one.
It runs both on thousands of identical random inputs (differential property-based testing). The
result is either "equivalent on N cases with seed S" or the smallest input where they disagree.

Built for **Kiroween 2026** (category: Resurrection) with [Kiro](https://kiro.dev).

> Status: early development. See [`.kiro/specs/dead-ringer/tasks.md`](.kiro/specs/dead-ringer/tasks.md).

## Quick start

Requires Docker.

```bash
docker compose up --build
# open http://localhost:8000
```

If image downloads time out on your network, run `docker compose build` again; downloads are
cached between attempts.

## Development

```bash
# backend (Python 3.12, uv)
cd backend && uv sync && uv run pytest -q
uv run ringer serve            # API on http://127.0.0.1:8000

# frontend (Node 22)
cd frontend && npm install && npm run dev   # UI on http://localhost:5173, proxies /api
```

## How Kiro is used

| Kiro feature | Where |
|---|---|
| Steering | [`.kiro/steering/`](.kiro/steering): product vocabulary, tech rules, COBOL numeric semantics |
| Specs | [`.kiro/specs/dead-ringer/`](.kiro/specs/dead-ringer): requirements, design, tasks |
| Hooks | [`.kiro/hooks/`](.kiro/hooks): dev log after each agent turn (verify-on-save planned) |
| Kiro Crew | conductor + Archaeologist / Exorcist / Witness agents (planned) |
| Property-based testing | Hypothesis, the core of the Witness |

A running log of how Kiro was used is kept in [`DEVLOG.md`](DEVLOG.md).

## License

[MIT](LICENSE)
