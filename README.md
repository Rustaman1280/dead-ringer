# 🪦 Dead Ringer

**Your legacy code is dead. Its replacement is a dead ringer. Here is the proof.**

LLMs made translating legacy code cheap. Nobody switches off a bank's COBOL because a model
said the rewrite is fine. Dead Ringer runs the **original, unchanged program** and the **modern
port** on the same generated inputs (differential property-based testing) and compares every
output field. The answer is either:

- **Risen:** "matched on every output field across N generated cases, seed S", with a
  downloadable Certificate of Resurrection, or
- **Restless:** the smallest input where the two disagree, shown field by field.

Built for **Kiroween 2026** (category: Resurrection) with [Kiro](https://kiro.dev).

## The corpse: AWS CardDemo `CBACT04C`

The demo resurrects the monthly-interest batch job of
[AWS CardDemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo).
The COBOL source is **byte-for-byte unchanged** (a test checks its hash). It runs under
GnuCOBOL 3.2 with small adapters for z/OS services: a JCL stand-in, a `CEE3ABD` stub, and VSAM
files rebuilt as real indexed files before every run. See
[`corpses/carddemo/ADAPTATION.md`](corpses/carddemo/ADAPTATION.md).

Exhuming it surfaced real legacy behaviour a port must keep:

- interest is **truncated**, not rounded (no `ROUNDED` clause)
- amounts silently lose high-order digits on overflow
- the **last account is never rewritten** (a loop bug in the original)

Two Python ports ship with the corpse. The reference port is proven equivalent. The "naive"
port, the kind a quick translation produces, is rejected with a minimal counterexample.

## Quick start

Requires Docker.

```bash
docker compose up --build
# open http://localhost:8000 and press "Summon the Witness"
```

If image downloads time out on your network, run `docker compose build` again; downloads are
cached between attempts.

## Command line

```bash
cd backend && uv sync
uv run ringer anatomy ../corpses/carddemo/original/cpy/CVACT01Y.cpy    # record layout
uv run ringer verify ../corpses/carddemo                               # RISEN
uv run ringer verify ../corpses/carddemo --port ../corpses/carddemo/port/naive.py  # RESTLESS
uv run ringer resurrect ../corpses/carddemo --llm bedrock              # agents write the port
```

`ringer resurrect` runs the agent loop: the **Archaeologist** turns the COBOL into a Kiro-style
spec (EARS requirements, each rule citing its paragraph), the **Exorcist** writes a Python port,
and the **Witness** tests it; counterexamples go back to the Exorcist until the port is a dead
ringer or the rounds run out. LLM providers: Amazon Bedrock (`RINGER_BEDROCK_MODEL_ID`, default
Amazon Nova Pro), a local Kiro CLI (`--llm kiro-cli`), or recorded answers (`--llm replay`, used
by the public demo so it never calls a model).

Without Docker you need GnuCOBOL 3.2: `sudo apt-get install gnucobol3`, or without root
`scripts/install-gnucobol-user.sh`.

## How it works

```mermaid
flowchart LR
    A[Archaeologist<br/>COBOL to spec] --> E[Exorcist<br/>spec to Python]
    E --> W{Witness<br/>differential PBT}
    C[CobolCrypt<br/>GnuCOBOL, sandboxed] --> W
    P[Port crypt<br/>Python 3, sandboxed] --> W
    W -->|minimal counterexample| E
    W -->|no divergence| R[Risen + certificate]
```

| Module | Role |
|---|---|
| `crypt` | Runs legacy and generated code in a sandbox: timeout, rlimits, no inherited secrets, no network when the kernel allows a network namespace |
| `anatomy` | Parses copybooks; byte-exact codec for DISPLAY, overpunch signs and COMP-3, cross-checked against files written by GnuCOBOL |
| `witness` | Hypothesis strategies from the layouts (biased to rounding ties, PIC limits and signs), field-by-field comparison, shrinking plus delta debugging |
| `agents` | Archaeologist and Exorcist prompts, shared with the Kiro Crew agents (`prompts/`) |
| `api` / `frontend` | Jobs with live Server-Sent Events, the graveyard UI, certificates |

## Development

```bash
cd backend && uv sync && uv run pytest -q          # Python 3.12, uv
cd frontend && npm install && npm test && npm run dev
```

## How Kiro is used

| Kiro feature | Where |
|---|---|
| Steering | [`.kiro/steering/`](.kiro/steering): product vocabulary, tech rules, and `cobol-semantics.md`, which loads only for COBOL/Witness files and is also injected into the Exorcist prompt at runtime |
| Specs | [`.kiro/specs/dead-ringer/`](.kiro/specs/dead-ringer): requirements, design, tasks; the Archaeologist writes specs in the same format |
| Hooks | [`.kiro/hooks/`](.kiro/hooks): dev log after every agent turn |
| Property-based testing | Hypothesis drives the Witness, plus codec roundtrip properties |
| Kiro CLI | optional LLM provider for local resurrections |

A dated log of how Kiro was used is in [`DEVLOG.md`](DEVLOG.md).

## License

[MIT](LICENSE). Third-party code keeps its license; see [`NOTICE`](NOTICE).
