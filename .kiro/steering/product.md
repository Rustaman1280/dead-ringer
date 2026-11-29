---
inclusion: always
---

# Product: Dead Ringer

Dead Ringer resurrects dead code (COBOL batch programs, abandoned Python 2 libraries) into a
modern language and produces **evidence of behavioral equivalence**.

## Name
A "dead ringer" is an exact look-alike (originally a substitute racehorse indistinguishable from
the real one). The resurrected port must be a dead ringer for the dead code, and we prove it.
Tagline: "Your legacy code is dead. Its replacement is a dead ringer. Here's the proof."
Package `deadringer`, CLI `ringer`, env prefix `RINGER_`.

## Pitch
"Proof, not translation." LLMs make translation cheap. Nobody turns off a legacy system on an
LLM's word. Dead Ringer runs the old and the new code on thousands of identical random inputs
(differential property-based testing) and reports either "equivalent on N cases with seed S" or
the smallest input where they differ. It complements translators such as AWS Transform or IBM
watsonx: any port can be fed into the Witness.

## Audience
- Teams modernizing mainframe COBOL (banks, insurers, government).
- Developers stuck on an abandoned dependency that needs a modern rewrite.

## Vocabulary (use these terms consistently in code, UI and docs)
| Term | Meaning |
|---|---|
| Corpse | A curated piece of legacy code plus its data layout and sample data |
| Crypt | Sandboxed runner for legacy code (GnuCOBOL, Python 2.7) |
| Anatomy | Input/output schema derived from PIC clauses or function signatures |
| Archaeologist | Agent that turns legacy code into a spec |
| Exorcist | Agent that writes the modern port from the spec and repairs it |
| Witness | Differential PBT engine; produces a Verdict |
| Verdict | Cases run, seed, per-field equality, minimal counterexample |
| Risen / Restless | Final job states: proven equivalent / still differs after N rounds |

## Hackathon context
Kiroween 2026, category Resurrection. Deadline Friday Dec 4 2026, 14:00 PT. Judges value:
real impact, deep Kiro usage, polished design, novelty, and a clear < 3 min demo. Every
feature should be demoable.
