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
