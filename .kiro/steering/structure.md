---
inclusion: always
---

# Repository structure

```
.kiro/
  steering/        product, tech, structure, cobol-semantics
  specs/           one spec per feature (requirements, design, tasks)
  agents/          Kiro Crew conductor + worker agents (Task 8)
  hooks/           agent hooks
backend/
  necromancer/     Python package (api, cli, crypt/, anatomy/, witness/, agents/)
  tests/
frontend/src/      graveyard UI
corpses/<name>/    legacy source, copybooks, sample data, ADAPTATION.md
prompts/           shared prompts for backend and Crew agents
docker/            Dockerfile
DEVLOG.md          dated log of how Kiro was used (source for the write-up)
```

Conventions:
- One module per concept from the product vocabulary (`crypt`, `anatomy`, `witness`, ...).
- Tests mirror the package path: `necromancer/witness/engine.py` -> `tests/witness/test_engine.py`.
