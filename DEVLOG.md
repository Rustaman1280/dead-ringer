# Dev log

How Kiro was used to build Dead Ringer. Source material for the Devpost write-up.
Newest entries at the bottom.

## 2026-11-29 · Planning and Task 1 (repo skeleton)

- **Kiro features:** planning conversation in the Kiro IDE (Vibe session), web research,
  a Kiro Crew sub-agent consulted for Crew conventions, steering, spec, hooks.
- **What happened:**
  - Chose the idea through a back-and-forth against the judging criteria. Rejected "COBOL
    translator" (AWS Transform already does it) in favor of "proof, not translation".
  - Kiro wrote the 15-task plan; the human reviews each task before the next.
  - Created steering docs. `cobol-semantics.md` is `fileMatch`-scoped so COBOL numeric rules
    only load when COBOL, Anatomy, Witness or prompt files are in context.
  - Created the spec (requirements in EARS form, design, tasks).
  - Built FastAPI `/api/health`, the `ringer` CLI, a Vite/React UI and one Docker image with
    GnuCOBOL 3.1.2, running as a non-root user.
- **Problems solved:** Vitest 2 bundled Vite 5 and clashed with Vite 6 (upgraded to Vitest 3).
  Docker builds timed out on this network; fixed with host-network builds, fewer parallel
  downloads and a uv cache mount so retries resume.

## 2026-11-29/30 · Overnight autonomous run: rename, Tasks 2-5

- **Kiro features:** Autopilot with a user-level `permissions.yaml` (shell/web allowed,
  destructive commands denied) so Kiro could work unattended overnight; steering
  (`cobol-semantics.md` loaded automatically for COBOL, Anatomy and Witness files); the spec's
  task list; property-based testing with Hypothesis throughout.
- **Rename:** Necromancer -> **Dead Ringer** (package `deadringer`, CLI `ringer`).
- **Task 2, Crypt:** sandboxed runner (timeout + process-group kill, rlimits, minimal env so
  AWS secrets never reach legacy/generated code, network namespace via `unshare -rn` when the
  kernel allows it). GnuCOBOL 3.2 installed without root by extracting the Debian packages
  (`scripts/install-gnucobol-user.sh`). Docker image moved to Debian trixie so dev, CI and the
  image all use GnuCOBOL 3.2.
- **Task 3, Anatomy:** copybook parser + byte codec. Verified empirically how GnuCOBOL stores
  signs (`-12.34` in `S9(3)V99` is `0123t`; COMP-3 uses C/D/F nibbles) and cross-checked the
  codec against a file written by the real compiler. PBT roundtrip properties.
- **Task 4, Witness:** differential PBT. Problem found: uniform random numbers almost never hit
  rounding ties, so a float/`round()` port passed 937 comparisons. Fix: bias generators toward
  "human" numbers with few significant digits. Now the one-cent bug is found in 9 of 10 seeds:
  `2200.00 * 9.9999 / 12 = 1833.315`, COBOL ROUNDED gives 1833.32, the float port 1833.31.
  Second problem: Hypothesis left irrelevant records in the counterexample; added a
  record-level delta-debugging pass so counterexamples are truly minimal.
- **Task 5, CardDemo:** CBACT04C runs **unchanged** (hash-guarded). A JCL stand-in driver and
  a CEE3ABD stub replace z/OS services; VSAM KSDS files become GnuCOBOL indexed files built by
  generated loader programs. Exhuming it revealed real legacy behaviour: interest is truncated
  (no ROUNDED), and the last account is never rewritten. Documented in
  `corpses/carddemo/ADAPTATION.md`.
