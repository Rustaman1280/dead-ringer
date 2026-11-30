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

**Live demo:** https://8000-agrcyge6hba4ohrdhajqtlqq4q.instabox.tech (no login) ·
**Submission materials:** [`submission/`](submission)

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

## The second corpse: `fpformat`, the module Python 3 deleted

The same engine resurrects Python 2 code. `fpformat` was part of the Python 2 standard library
and was **deleted in Python 3.0**. It runs unchanged under a real Python 2.7.18 and faces the
Witness through a small harness. The obvious replacement, `f"{x:.2f}"`, is wrong:
`fpformat.fix(2.675, 2)` is `2.68` because fpformat rounds the decimal text, while Python 3
rounds the binary float and gives `2.67`. Integers beyond 64 bits are Python 2 `long`s whose
repr ends in `L`, and that `L` leaks into fix()'s output. The agents found all of this on their
own and their port was a dead ringer in round 1. See
[`corpses/fpformat/ADAPTATION.md`](corpses/fpformat/ADAPTATION.md).

For CardDemo, three Python ports ship with the corpse. The reference port is proven equivalent. The "naive"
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

## Run it as a Kiro Crew app

The same resurrection can run as a crew of Kiro agents (in [`.kiro/agents/`](.kiro/agents)):

| Agent | Role |
|---|---|
| `ringer-conductor` | Opens the work ledger, dispatches one worker per step, reads their reports, runs up to 4 repair rounds |
| `archaeologist` | Follows `ringer prompt archaeologist` (the exact backend prompt), writes `spec.json`, validates it with `ringer spec-check` |
| `exorcist` | Follows `ringer prompt exorcist` / `ringer prompt repair`, writes the port |
| `witness` | Runs `ringer verify --json` and reports the Verdict as structured artifacts; cannot edit code |

Each worker's shell is allow-listed to the `ringer` commands it needs. Outputs land in
`crew-runs/<corpse>/` (spec, one folder per round with port and verdict, summary).

1. Install [Kiro Crew](https://kiro.dev) and log in to Kiro CLI (`kiro-cli login`).
2. Install the crew as user-level agents: `python3 scripts/install-crew-agents.py`.
   Kiro Crew does not trust agents that exist only in a cloned repo, so it strips their MCP
   servers (the work ledger). The script copies `.kiro/agents/` to `~/.kiro/agents/` with
   absolute paths. Run it again after editing the specs; `--remove` uninstalls.
3. In the Crew dashboard, open a chat in this repository with agent **`ringer-conductor`** and
   send: `Resurrect corpses/carddemo`. Watch the items move on the Board.

**A recorded Crew run** is in [`crew-runs/carddemo/`](crew-runs/carddemo): the spec, the
round-1 port, the Witness verdict, the conductor's summary and the work-ledger events. The
crew raised CardDemo in round 1 (equivalent on 150 cases, 518 records, 0 mismatches); the same
port then held on 300 more cases for each of seeds 1 and 2. The spec comes from an earlier
archaeologist run on the same ledger design; the rerun checked it and kept it.

Two hooks keep the Witness in the loop while you (or an agent) edit a port:
`witness-on-port-save` and `witness-after-agent-port-edit` run a 40-case check and print
whether the port is still a dead ringer.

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
| Hooks | [`.kiro/hooks/`](.kiro/hooks): Witness on port save / after agent edits, dev log after every agent turn |
| Kiro Crew + custom agents | [`.kiro/agents/`](.kiro/agents): conductor + archaeologist, exorcist, witness workers on the work ledger |
| Property-based testing | Hypothesis drives the Witness, plus codec roundtrip properties |
| Kiro CLI | optional LLM provider for local resurrections |

A dated log of how Kiro was used is in [`DEVLOG.md`](DEVLOG.md).

## License

[MIT](LICENSE). Third-party code keeps its license; see [`NOTICE`](NOTICE).
