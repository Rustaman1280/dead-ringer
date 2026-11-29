# Design Document

## Overview

```mermaid
flowchart TB
    UI[Graveyard UI] -->|SSE| API[FastAPI]
    API --> J[Job runner + SQLite]
    J --> AR[Archaeologist]
    J --> EX[Exorcist]
    J --> WI[Witness]
    AN[Anatomy] --> WI
    WI --> CR1[Crypt: GnuCOBOL]
    WI --> CR2[Crypt: Python 2.7]
    WI --> NEW[Port: Python 3 / Rust]
    WI -->|counterexample| EX
    WI --> CERT[Certificate]
    CLI[ringer CLI --json] --> WI
    CREW[Kiro Crew conductor + workers] --> CLI
```

## Components and Interfaces

- `Crypt` (protocol): `run(input: bytes) -> RunResult(stdout, output: bytes, duration)`.
  Implementations: `CobolCrypt` (cobc compile cache + run), `Py2Crypt`, `PortCrypt` (Python 3 /
  Rust port under the same sandbox).
- `Anatomy`: `Schema` of `Field(name, kind, length, scale, signed, occurs)`;
  `encode(schema, dict) -> bytes`, `decode(schema, bytes) -> dict`, `strategy(schema)` for Hypothesis.
- `Witness`: `verify(old: Crypt, new: Crypt, schema_in, schema_out, cases, seed) -> Verdict`.
- `LLMProvider` (protocol): `complete(system, prompt) -> str`; `BedrockProvider`, `FakeProvider`,
  `CachedProvider` (keyed by hash of model + prompt).
- `Archaeologist`: `excavate(corpse) -> Spec` (JSON, rendered to Markdown).
- `Exorcist`: `exorcise(spec, counterexample | None) -> port source`.
- `Resurrection` loop: excavate -> exorcise -> witness -> (repair)* -> risen | restless.

## Data Models

- `Verdict { equivalent, cases_run, seed, fields: {name: ok|mismatch}, counterexample? }`
- `Job { id, corpse, state, round, verdict?, created_at }`, events appended to SQLite.

## Error Handling

- Crypt failures (compile error, timeout, non-zero exit) are reported as typed errors and as a
  Verdict mismatch on the port side, never as a crash of the API process.
- Unsupported copybook clauses fail fast with the field name.

## Testing Strategy

- Unit tests per module; Hypothesis property tests for codec roundtrips and Witness.
- A deliberately wrong fake port proves the Witness catches rounding and truncation bugs.
- Fake LLM provider for agent and loop tests; no network in CI.
- Playwright E2E for the UI flow.
