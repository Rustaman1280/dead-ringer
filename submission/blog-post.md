---
title: "Proof, not translation: resurrecting COBOL and Python 2 with Kiro"
tags: kiro, cobol, python, testing
---

*This post was written as part of the **Kiroween 2026** hackathon.*

Translating legacy code with an LLM takes seconds now. Trusting the result still takes weeks.
I built **Dead Ringer** to close that gap: it runs the original, unchanged legacy program and
the modern port on thousands of generated inputs and compares every output field. Either the
port is a *dead ringer* for the dead code, with a certificate anyone can reproduce, or you get
the smallest input where they disagree.

Live demo: https://8000-agrcyge6hba4ohrdhajqtlqq4q.instabox.tech
Code: https://github.com/Rustaman1280/dead-ringer

## Two corpses, one engine

**AWS CardDemo `CBACT04C`** is the monthly-interest batch job of AWS's mainframe sample app.
It runs byte-for-byte unchanged under GnuCOBOL. Its VSAM files are rebuilt as real indexed
files before every run by small COBOL programs that Dead Ringer generates.

**`fpformat`** was a Python 2 standard-library module, deleted in Python 3.0. It runs unchanged
under a real Python 2.7.

Both hide the same trap. CardDemo truncates interest because its `COMPUTE` has no `ROUNDED`.
fpformat rounds the *decimal text*: `fix(2.675, 2)` is `2.68`, while Python 3's
`f"{2.675:.2f}"` is `2.67`. A port that "looks right" is off by one cent or one digit on some
inputs.

## Why random tests weren't enough

My first Witness used uniform random numbers. A deliberately wrong float/`round()` port passed
**937** comparisons. Rounding ties almost never happen at random. Real data is full of round
numbers like 2200.00 and 9.9999, so I biased the Hypothesis strategies toward values with few
significant digits, PIC limits and sign flips. The same bug then showed up in 9 of 10 seeds,
shrunk to one record: `2200.00 × 9.9999 / 12 = 1833.315`, where COBOL gives 1833.32 and the port
gives 1833.31.

The Witness also caught my own mistake. My hand-written CardDemo port read two fields at the
wrong offsets, and the Witness rejected it within 3 generated cases.

## Agents that write the port, and a Witness that checks them

An **Archaeologist** agent reads the legacy source and writes a Kiro-format spec in which every
rule cites the COBOL paragraph or Python function it came from. An **Exorcist** writes the
Python 3 port, and the Witness feeds any counterexample back to it. With Kiro CLI as the model
(`kiro-cli chat --no-interactive --trust-tools=`, so it can answer but not act), both corpses
rose in **round 1**. The Archaeologist found the quirks on its own: CardDemo never updates the
last account (a real bug in the original), and fpformat leaks Python 2's `L` suffix for big
integers.

## How Kiro shaped the build

- **Specs:** 15 tasks in `.kiro/specs`, each implemented, tested and committed before the next.
  Kiro ran Tasks 2 to 11 overnight in Autopilot while I slept.
- **Steering:** `cobol-semantics.md` and `python2-semantics.md` load only for matching files,
  and the same files are injected into the Exorcist's prompt at runtime. One set of rules steers
  Kiro while developing and the agent while porting.
- **Hooks:** saving a port runs a 40-case Witness check, and a Stop hook keeps a dev log, which
  became this post.
- **Kiro Crew:** a conductor dispatches Archaeologist, Exorcist and Witness workers through the
  work ledger. The workers run the exact prompts the web app uses. Getting it to work taught me
  Crew's trust model: agents that exist only in a cloned repo lose their MCP servers, so the repo
  ships an installer that copies them to user level.

## What I learned

The valuable output of an AI migration isn't the new code. It's the evidence. Property-based
testing turns "the AI says it's fine" into "here is the seed, here are the 518 records, run it
yourself".

#Kiroween2026 #KiroweenHackathon26
