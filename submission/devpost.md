# Devpost submission: Dead Ringer

Copy each section into the matching Devpost field.

- **Project name:** Dead Ringer
- **Tagline (one line):** Your legacy code is dead. Its replacement is a dead ringer. Here's the proof.
- **Category:** Resurrection
- **Bonus prizes to tick:** Best Student Project (Resurrection), Best Kiro Crew App, Best Demo
  (automatic), Bonus Blog Prize, Social Blitz Prize
- **Try it:** https://deadringer.rus.my.id (no login)
- **Code:** https://github.com/Rustaman1280/dead-ringer (MIT)
- **Kiro Crew app repo:** https://github.com/Rustaman1280/dead-ringer (agents in `.kiro/agents/`)
- **Built with:** kiro, kiro-cli, kiro-crew, python, fastapi, hypothesis, gnucobol, cobol,
  python-2, react, typescript, vite, sqlite, docker

---

## Inspiration

LLMs made translating legacy code cheap. Trusting the translation did not get any cheaper.
Nobody switches off a bank's COBOL because a model said the rewrite looks right, and a port
that is off by one cent on some inputs is worse than no port at all. The hard part of
modernization has moved from writing the new code to proving it behaves exactly like the old.

## What it does

Dead Ringer runs the **original, unchanged legacy program** and the **modern Python 3 port**
side by side on thousands of generated inputs and compares every output field
(differential property-based testing). The verdict is either:

- **Risen:** "matched on every output field across N generated cases, seed S", with a
  downloadable Certificate of Resurrection that anyone can reproduce with one command, or
- **Restless:** the smallest input where the two disagree, shown field by field.

It also resurrects the code itself: an **Archaeologist** agent reads the legacy source and
writes a Kiro-format spec (EARS requirements, every rule citing its source paragraph or
function), an **Exorcist** agent writes the port, and the **Witness** sends every
counterexample back for repair until the port is a dead ringer.

Two corpses, one engine:

1. **AWS CardDemo `CBACT04C`** (COBOL), the monthly-interest batch job of AWS's mainframe
   sample app. Byte-for-byte unchanged source under GnuCOBOL, with VSAM files rebuilt as real
   indexed files before every run.
2. **`fpformat`** (Python 2), a standard-library module that Python 3.0 deleted. Unchanged
   2.7.18 source under a real Python 2.7.

The obvious ports are wrong in both, in the same way. CardDemo **truncates** interest (no
`ROUNDED`), so a port using `round()` drifts by a cent. `fpformat.fix(2.675, 2)` is `2.68`
because it rounds decimal text, while Python 3's `f"{2.675:.2f}"` gives `2.67`. The Witness
catches both, and the agents found both on their own.

Exhuming CardDemo also surfaced a real bug in the original: **the last account is never
updated** (the loop exits before its final rewrite). A faithful port must keep it, and Dead
Ringer makes that decision visible instead of silently "fixing" it.

## How we built it

- **Crypt:** runs legacy and generated code in a sandbox: timeout with process-group kill,
  rlimits, no inherited secrets, no network when the kernel allows a network namespace.
- **Anatomy:** parses COBOL copybooks and encodes/decodes records byte-exactly (DISPLAY,
  overpunch signs, COMP-3), cross-checked against files written by GnuCOBOL itself.
- **Witness:** Hypothesis strategies built from the layouts and biased toward the places ports
  break (rounding ties, PIC limits, signs, 64-bit overflow), field-by-field comparison,
  shrinking plus delta debugging so counterexamples are minimal and readable.
- **Agents:** an `LLMProvider` interface with Amazon Bedrock, a headless **Kiro CLI** provider,
  and a recording cache, so the public demo replays the real agent run without calling a model.
- **Web app:** FastAPI jobs with live Server-Sent Events, laid out as a verification report:
  the Witness bench (original vs port, verdict, minimal counterexample) in the first screen, a
  table of every output field with its comparison count, and HTML/Markdown certificates.
- **Kiro Crew app:** a conductor plus Archaeologist, Exorcist and Witness workers on the Crew
  work ledger, running the same prompts as the web app.

## Challenges we ran into

- **Uniform random tests miss the one-cent bug.** A float/`round()` port passed 937 random
  comparisons. Biasing generators toward "human" numbers like 2200.00 and 9.9999 made the
  Witness find it in 9 of 10 seeds: `2200.00 × 9.9999 / 12 = 1833.315`, COBOL gives 1833.32.
- **Mainframe files without a mainframe.** CBACT04C reads VSAM KSDS files. Instead of editing
  the program, Dead Ringer generates COBOL loader/unloader programs that build real indexed
  files before each run.
- **Kiro Crew trust model.** Crew strips MCP servers from agents that exist only in a cloned
  repo (a sensible security rule), so the conductor had no work ledger. We read the installed
  Crew source to find the cause, and ship an installer that copies the specs to user level.
- **A 7 GB laptop.** Crew's memory gate refused new workers, so the Crew run and the public
  demo moved to a cloud VM.

## Accomplishments that we're proud of

- Both corpses were resurrected by the agents **in round 1**, and each agent port then held on
  hundreds of extra cases with new seeds.
- The Witness caught a real offset mistake in our own hand-written CardDemo port within 3
  generated cases.
- The legacy source is never modified; tests guard the hashes.
- Every verdict is reproducible from its certificate with one `ringer verify` command.

## What we learned

The most valuable output of an AI migration is not the new code, it is the evidence. Spec,
port and proof belong in one loop, and property-based testing is the piece that makes the
loop honest.

## What's next for Dead Ringer

Plug in ports from other translators (any port can face the Witness), CICS screens and DB2 for
COBOL, Rust as an additional target, and a CI action that refuses a merge when a port stops
being a dead ringer.

---

## How Kiro was used

**Kiro wrote nearly all of the code; the human chose the idea, made the decisions, reviewed
each task and ran the parts that needed a human (logins, approvals, recording).** A dated log
of every step is in [`DEVLOG.md`](https://github.com/Rustaman1280/dead-ringer/blob/main/DEVLOG.md).

### Three Kiro apps, three jobs

- **Kiro IDE (Autopilot)** built the project: planning against the judging criteria, then 15
  spec tasks. With a user-level `permissions.yaml` (shell allowed, destructive commands denied),
  Kiro worked through Tasks 2 to 11 overnight unattended, committing and pushing after each.
- **Kiro CLI** is a runtime dependency: `kiro-cli chat --no-interactive --trust-tools=` is the
  model behind the Archaeologist and Exorcist (no tools trusted, so the model can only answer).
  Its recorded answers power the public "Replay Agent Run" button.
- **Kiro Crew** runs the same resurrection as a crew of agents on the work ledger.

### Spec-driven development

`.kiro/specs/dead-ringer/` holds requirements in EARS form, a design and 15 tasks. Each task
was implemented, tested, demoed and committed before the next. The product itself is spec-driven
too: the Archaeologist writes Kiro-format specs (`corpses/*/excavated/requirements.md`), and
validation rejects any rule that does not cite a real paragraph or function.

### Steering

- `product.md` fixes the vocabulary (corpse, crypt, Witness, risen, restless), so code, UI and
  docs use the same words.
- `tech.md` holds the rules Kiro must follow: `Decimal` never `float`, legacy code only through
  the sandbox, `--json` contracts for agent-facing commands, seeds always recorded.
- `cobol-semantics.md` and `python2-semantics.md` are `fileMatch` docs: they load only when
  COBOL or Python 2 corpse files are in context. **The same files are injected into the Exorcist
  prompt at runtime**, so the rules that steer Kiro while developing also steer the agent that
  writes ports.

### Agent hooks

- `devlog-after-turn` (Stop): keeps `DEVLOG.md` current after every turn; this write-up comes
  from it.
- `witness-on-port-save` (PostFileSave) and `witness-after-agent-port-edit` (PostToolUse): saving
  or agent-editing a port runs a 40-case Witness check and prints whether it is still a dead ringer.

### Custom agents and Kiro Crew

`.kiro/agents/` defines `ringer-conductor` and three workers. The conductor opens the work
ledger, dispatches each worker with `work_dispatch`, and decides the next round from their
`work_report` artifacts. Workers do not carry their own copy of the instructions: they run
`ringer prompt <role>`, which prints exactly what the backend sends to the model. Each worker's
shell is allow-listed to the `ringer` commands it needs; the Witness cannot edit code. The
recorded run (spec, port, verdict, ledger events) is in `crew-runs/carddemo/`: risen in round 1
in about 2.5 minutes.

### MCP

The crew talks through Kiro Crew's MCP servers: `kirocrew-work` (ledger: `work_ledger_record`,
`work_brief`, `work_report`) and `kirocrew-dashboard` (`work_dispatch`). We debugged their
startup (minimal PATH, trust rules) by probing the servers over stdio and reading Crew's source.

### Property-based testing

Hypothesis is the core of the product, not only of the tests:
- the Witness itself is a differential property ("same input, same output files");
- codec roundtrip properties (`decode(encode(x)) == x`) and a cross-check against bytes written
  by the real COBOL compiler;
- a mutation test proves the fpformat generator reaches integers beyond 64 bits.

PBT found what unit tests missed: the one-cent rounding drift (937 uniform cases passed), our own
CardDemo port's wrong field offsets (3 cases), and fpformat's `fix('', 0) == '0'`.

### Skills

The web app was redesigned against the most-installed design skills on skills.sh
(`anthropics/skills@frontend-design`, `vercel-labs/agent-skills@web-design-guidelines`,
`pbakaus/impeccable`, `leonxlnx/taste-skill`). The first two are installed for Kiro in
`.kiro/skills/` and pinned in `skills-lock.json`, so Kiro applies them to UI work in this repo.

### Sub-agents

Kiro's Crew and introspect sub-agents researched agent-spec fields, ledger tool names and
permission settings before code was written against them.

### Powers

Not used in this project.
