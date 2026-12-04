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

## 2026-11-30 · Overnight run, continued: Tasks 6, 7, 9, 10, 11

- **Reference port + naive port for CardDemo.** The Witness caught a real mistake in the first
  reference port within 3 cases: wrong offsets for `ACCT-GROUP-ID` and the cycle fields. Fixed
  by reading the layout from `ringer anatomy CVACT01Y.cpy`. Now equivalent on 950 cases across
  3 seeds. The naive port (float + `round()`, and "fixing" the last-account bug) is rejected.
- **Readable counterexamples.** Shrinking first gave extreme values (-9999999999.99) because
  edge values were ordered numerically; ordering them by magnitude makes Hypothesis shrink
  toward small numbers. Added a field-simplification pass (blank/zero every irrelevant field).
- **Speed.** A CardDemo run spawned 6 processes (111 ms). One generated COBOL program now loads
  all indexed files at once: 57 ms. A 150-case witness run in the UI takes about 30 s. Shrinking
  has a deterministic execution budget so a failing run never stalls the demo.
- **Tasks 6-7, agents:** `LLMProvider` with Bedrock (Converse API), Kiro CLI (headless
  `kiro-cli chat --no-interactive --trust-tools=`, so the model cannot act), a fake for tests,
  and a disk cache whose key ignores the provider so recorded answers replay in the public demo
  with no model at all. The Archaeologist output is validated (every rule must cite a real
  paragraph) and retried once with the validation error. The Exorcist prompt embeds the
  `cobol-semantics` steering file: the same rules steer Kiro while developing and the agent at
  runtime. The loop test uses a fake LLM that is wrong in round 1 and right in round 2.
- **Task 9, API:** jobs in SQLite, Server-Sent Events replayable via `Last-Event-ID`, public
  mode caps cases, rate-limits per client, allows only curated ports, and never calls a model.
- **Task 10, UI:** one tombstone per output field; it rises when every comparison matched and
  cracks when the port disagrees. Shareable `?job=<id>` links. Reduced-motion support.
- **Task 11, certificate:** HTML and Markdown, with hashes of both programs, seed, per-field
  counts and the exact `ringer verify` command to reproduce it.
- **CI race fixed:** a job could read as `restless` before its result was saved. Terminal
  states are now written together with the result, and the SSE stream ends only after that.
  Docker image now ships the steering docs (used by the Exorcist prompt) and a writable data
  dir; verified end-to-end in public mode.
- **Not done yet (need the human):** Bedrock access (no model has been called; no LLM answers
  are recorded yet), Kiro Crew agents in `.kiro/agents` (writes there need approval), AWS deploy.

## 2026-11-30 · Task 8: Kiro Crew app

- **Kiro features:** Kiro Crew custom agents, the work ledger (`work_dispatch`, `work_brief`,
  `work_report`), agent hooks (`PostFileSave` and `PostToolUse`), a Kiro Crew sub-agent used
  for research on agent-spec fields and ledger tool names.
- **Built:** `ringer-conductor` plus `archaeologist`, `exorcist` and `witness` workers in
  `.kiro/agents/`. Validated with `kirocrew agent validate .kiro/agents` (0 problems). The
  workers do not get their own copy of the instructions: `ringer prompt <role>` prints the exact
  prompt the backend sends to Bedrock, so the web app and the Crew run the same agents. Each
  worker's shell is allow-listed to the `ringer` commands it needs; the witness cannot edit code.
  New CLI commands `ringer prompt` and `ringer spec-check`, with JSON contract tests.
- **Design choice:** one ledger item per stage and repair round, not per COBOL paragraph. The
  Witness proves whole-program equivalence, so per-paragraph items would claim a proof that
  does not exist.
- **Hooks:** saving a port (or an agent editing one) runs a 40-case Witness check and prints
  whether the port is still a dead ringer.
- **Not yet verified:** a live Crew run needs `kiro-cli login`; the relative `file://` prompt
  paths are unconfirmed until then.

## 2026-11-30 · First real agent resurrection (Kiro CLI as the model)

- **Kiro features:** Kiro CLI headless (`kiro-cli chat --no-interactive --trust-tools=`) as the
  LLM provider for the Archaeologist and Exorcist; the `cobol-semantics` steering doc inside the
  Exorcist prompt.
- **Result:** `ringer resurrect corpses/carddemo --llm kiro-cli` reached **risen in round 1**
  (253 s, 2 model calls). The agent port then held on 300 more cases for each of seeds 1 and 2.
- **The Archaeologist found the legacy quirks from the COBOL alone** (its context lists only
  the adapters, not our findings): the never-updated last account, truncation instead of
  rounding, silent high-order overflow, the global 6-digit transaction suffix, the stub fees
  paragraph. Spec in `corpses/carddemo/excavated/`.
- **Public demo:** the two answers are recorded in `corpses/carddemo/llm-cache/` and replay
  with no model ("Replay the agent resurrection" button). The agent port is now the default
  port (`port/agent.py`, byte-identical to the model output). Note: editing the prompts or the
  steering doc changes the cache keys, so the recording must be redone after such edits.
- **Checked:** project agents are listed by `kiro-cli agent list`; the relative `file://`
  prompt path loads (tested with a copy of the witness agent). Standalone `kiro-cli --agent
  witness` hangs because the `kirocrew mcp-work` server expects a Crew session; inside Crew
  this is expected to work (not yet run).

## 2026-11-30 · Crew run fix: agent prompts inside the agent directory

- **Problem:** Kiro Crew (KAS backend) refused `ringer-conductor`: a project agent's relative
  prompt `../../prompts/crew/conductor.md` "escapes the agent directory". Plain kiro-cli had
  accepted it, so the earlier test did not catch it.
- **Fix:** moved the Crew worker instructions to `.kiro/agents/prompts/` and pointed the specs
  at `file://./prompts/<role>.md`. The shared model prompts stay in `prompts/`, reached through
  `ringer prompt <role>`.
- **Migration:** Kiro migrated the four agent files to its v3 format on first load
  (`permissions.rules` replaced the regex `allowedCommands`, plus a `kiroUpgrade` stamp). The
  regex allow-lists for `ringer` commands were dropped in that migration, so they were re-added
  as `shell` allow rules (`cd backend && uv run ringer verify *` etc.). `kiro-cli agent
  validate` passes; `kirocrew agent validate` only flags the `kiroUpgrade` field that Kiro
  itself wrote.

- **Second Crew problem:** the conductor session had no `work_ledger_record` / `work_dispatch`.
  Crew starts MCP servers with a minimal PATH, so the bare `"command": "kirocrew"` was not found
  (reproduced: `FileNotFoundError` with PATH=/usr/bin:/bin). The built-in agents use an
  absolute, machine-specific path. Fix that still works for anyone who clones the repo: start
  the servers through `sh -c` and resolve `kirocrew` from PATH, falling back to the installer's
  default `$HOME/.kiro/crew-venv/bin/kirocrew`. Verified both servers start with a minimal PATH
  and expose `work_ledger_record` and `work_dispatch`.

- **Third Crew problem (root cause):** still no ledger tools. Reading the installed Kiro Crew
  source showed that an agent declared only in a project checkout is untrusted: when it is
  projected onto KAS, only `name`, `description`, `prompt`, `tools`, `excludedTools` and
  `model` are kept, and `mcpServers`, `allowedTools` and `permissions` are dropped, because a
  cloned repo must not be able to launch commands. That is a sensible security rule, so we
  work with it: `scripts/install-crew-agents.py` copies `.kiro/agents/` (still the source of
  truth in the repo) to user-level `~/.kiro/agents/`, with an absolute prompt path and the
  absolute `kirocrew` path. Installing is an explicit, reversible user action (`--remove`).
  `kirocrew agent validate ~/.kiro/agents`: 0 problems.

- **First real Crew progress:** with the user-level agents, `ringer-conductor` opened the work
  ledger and dispatched the `archaeologist` (item `it_2951dde9`, accepted). The worker wrote
  `crew-runs/carddemo/spec.json` (10 rules, 9 quirks); `ringer spec-check` confirms it is valid.
  It flagged that it could not run `spec-check` itself: shell approvals timed out after 600 s
  while nobody was at the dashboard (plus a network outage in between).
- **Fourth problem:** Crew logged "refusing its whole `permissions` block -- it references named
  policy bundles". Kiro's own v3 migration had added `"policies": ["read-only-shell"]`, and
  Crew cannot see those rules, so it dropped every allow rule and each `ringer` command asked
  for approval. Removed `policies` from the worker specs and reinstalled.

## 2026-11-30 · Public demo and Crew moved to an instabox VM

- **Why:** the laptop (7 GB RAM, ~2 GB free) kept hitting Kiro Crew's memory admission gate
  (`host_memory_critical`), so the Crew run stalled after the archaeologist.
- **Public demo:** Debian 13 VM (4 vCPU, 8 GB). `docker compose up` in public mode, container
  set to restart automatically, published with `instabox-port publish 8000`:
  https://deadringer.rus.my.id . Verified from outside: health, UI,
  a witness job and its SSE stream through the proxy. A 150-case witness takes 14 s (30 s on the
  laptop).
- **Crew on the VM:** official Kiro Crew 0.13.1 wheel from the GitHub release (sha256 matched
  the laptop install; an unrelated `kirocrew 1.0.1` exists on PyPI and was not used), kiro-cli
  via the official installer, GnuCOBOL 3.2 from apt, crew agents via
  `scripts/install-crew-agents.py`. Login with `kiro-cli login --use-device-flow`, since the VM
  has no browser of its own. Dashboard reached through an SSH tunnel, not a public port.

- **Crew run complete (on the VM):** `ringer-conductor` dispatched archaeologist, exorcist and
  witness through the work ledger; all three items accepted. CardDemo **risen in round 1**:
  equivalent on 150 cases, 518 records, 0 mismatches. The whole run took about 2.5 minutes
  (11:18 to 20:50 ledger timestamps). Independent re-check of the crew's port: 300 cases each
  for seeds 1 and 2, still a dead ringer. The archaeologist reused the `spec.json` from the
  earlier laptop run (it was in the clone), validated it and kept it. Artifacts and ledger
  events committed in `crew-runs/carddemo/`.
- **Agent ports now:** two independent agent paths both produced proven ports: the backend loop
  with Kiro CLI as the model (`corpses/carddemo/port/agent.py`) and the Kiro Crew run
  (`crew-runs/carddemo/round-1/port.py`).

## 2026-11-30 · Task 12: second corpse, a Python 2 module (fpformat)

- **Kiro features:** a new `fileMatch` steering doc, `python2-semantics.md`, which loads for
  the Python 2 corpse and is also injected into the Exorcist prompt for Python 2 corpses (the
  COBOL corpse keeps `cobol-semantics.md`); spec task 12 closed; PBT generators and a mutation
  test; Kiro CLI as the model for the agents.
- **Choice of corpse:** `fpformat`, deleted from Python in 3.0, unchanged 2.7.18 source run by a
  real Python 2.7 copied from the official image (user-local for dev, multi-stage `COPY` into
  the Docker image). It is small, deterministic, and has a sharp port trap: decimal-text
  rounding (`fix(2.675, 2) == '2.68'`, Python 3 gives `2.67`) and Python 2 long reprs.
- **Engine changes, no corpse-specific code:** JSON-lines contracts next to fixed-width
  records; a `python2` crypt; Python "units" (functions and classes, found by regex because
  Python 2 source does not parse as Python 3) instead of COBOL paragraphs; per-language prompt
  files in `prompts/python2/`. The COBOL prompts were left byte-identical, so the recorded
  CardDemo answers still replay (checked).
- **Problems solved:** field simplification blanked every JSON field and produced inputs the
  generator can never make (`x_type=''`); it is now skipped for JSON-lines files. Rule
  citations were compared case-sensitively against uppercase COBOL names; now case-insensitive.
- **Result:** `ringer resurrect corpses/fpformat --llm kiro-cli`: risen in round 1 (75 s), then
  300 more cases each for seeds 1 to 3 still equivalent. The Archaeologist listed 12 quirks
  unaided, including the `L` suffix, fix() swallowing errors while sci() raises, and `$`
  matching before a trailing newline. The naive f-string port is rejected on the first case
  (`fix('', 0)` is `'0'`). A mutation test proves the generator reaches 64-bit-overflow ints.
- **UI:** corpse picker; labels and code highlighting follow the corpse's language.
- **Deploy note:** on the VM, `docker compose build -q` silently skipped the build ("additional
  privileges requested" for the host-network build), so the public site kept the old UI. The
  plain `docker compose build --progress=plain` works; the redeploy was verified by checking the
  served JS bundle. Both corpses and the fpformat replay run on the public URL.

## 2026-11-30 · Task 15: submission materials

- **Built:** `submission/` with the Devpost description and per-feature "How Kiro was used"
  write-up (`devpost.md`), a scene-by-scene video script under 3 minutes (`video-script.md`), a
  blog draft that states it was written for Kiroween 2026 (`blog-post.md`), the social post
  starting with `#KiroweenHackathon26` (`social-post.md`), and an Indonesian guide and checklist
  for the human (`PANDUAN-ID.md`).
- **Source:** every number and claim is taken from this DEVLOG. Kiro Powers were not used, and
  the write-up says so.

## 2026-11-30 · Public demo moved to the owner's server: deadringer.rus.my.id

- **Host:** an existing Ubuntu 24.04 arm64 server (2 vCPU, 1.8 GB RAM, nginx + certbot, no
  Docker). Runs natively under systemd (`deploy/dead-ringer.service`, memory capped at 700 MB
  so the other sites on the host are safe) behind nginx (`deploy/nginx-deadringer.conf`).
- **Runtimes on arm64:** GnuCOBOL 3.1.2 from Ubuntu's apt; the CardDemo golden tests pass
  unchanged on it. Python 2.7.18 for arm64 extracted from the official image on the cloud VM and
  copied to the user-local location the Python 2 crypt already supports.
- **DNS:** `cf dns records create` added `deadringer.rus.my.id` (DNS only, so certbot's HTTP
  challenge works); certificate from Let's Encrypt with HTTPS redirect.
- **Problems solved:** `location /api/jobs/` made nginx 301-redirect `POST /api/jobs`, which
  broke job creation; changed to a prefix without the slash. Behind a proxy every visitor would
  share one rate-limit bucket; forwarding headers are now honoured, but only when the connection
  comes from localhost (tests added).
- **Checked:** a 150-case CardDemo witness (28 s) and the fpformat agent replay (15 s) through
  https://deadringer.rus.my.id, including the SSE stream. The earlier instabox URL in this log
  and in `submission/` now points here.

## 2026-11-30 · Redesign of the web app

- **Process:** an HTML mock (artifact) was shown and approved before any code changed, so the
  design was agreed once. Each section was then checked with headless-Chrome screenshots at
  1440 px and 390 px, and fixed where it broke (headline wrapping, moon overlapping the kicker,
  stamp over the certificate title, wrapping nav on phones).
- **Built:** full-bleed hero with a certificate card from the real Crew run (150 cases, 518
  records, 0 mismatches) and an SVG graveyard skyline; corpses as gravestones; ports as tagged
  cards (Agents, Hand, Trap); the Witness as a heart monitor (beats while running, steady when
  risen, broken flatline when restless); verdicts as a coroner's report on paper with a stamp;
  tombstones with engraved field names; a how-it-works strip for the three agents; collapsible
  field notes. Fonts are self-hosted (Cormorant Garamond, Inter, JetBrains Mono), no third-party
  requests. Contrast stays at WCAG AA, controls work by keyboard, motion respects
  `prefers-reduced-motion`. Component tests unchanged and passing.

## 2026-11-30 · Second redesign: formal verification report, guided by design skills

- **Why:** the first redesign was judged "AI slop". Instead of guessing, the most-installed
  design skills on skills.sh (found with `npx skills find`) were read and used as a checklist:
  `anthropics/skills@frontend-design`, `pbakaus/impeccable` (craft floor), `leonxlnx/taste-skill`
  and `vercel-labs/agent-skills@web-design-guidelines`. The old page hit most of their listed
  tells: near-black with one acid-green accent, tracked all-caps eyebrows above every heading,
  one italic coloured word in the headline, middle-dot meta strings, a hero-stats strip,
  monospace as decoration, glow instead of shadow, motion everywhere, and the product not visible
  in the first viewport.
- **Kiro skills:** `frontend-design` and `web-design-guidelines` are installed for Kiro in
  `.kiro/skills/` (via `npx skills add ... -a kiro-cli`, pinned in `skills-lock.json`; reviewed:
  Markdown only, no scripts), so Kiro applies them to future UI work in this repo.
- **Direction:** a verification report for modernization teams. Cool paper ground and ink;
  colour only carries meaning (green = match, red = differs, blue = link); IBM Plex Serif/Sans/
  Mono, chosen because IBM is the mainframe's own house, mono only for code and data. The
  first viewport shows the product: the Witness bench with corpse tabs, port choices, run
  controls and the verdict with the minimal counterexample. Tombstones became a field ledger
  table with tabular numerals. One motion only (progress). Removed: moon, fog, skyline, stamps,
  heart monitor.
- **Guidelines applied:** skip link, visible focus, `text-wrap: balance`, tabular numerals,
  `Intl.NumberFormat`, `translate="no"` on identifiers, `theme-color`, safe-area padding,
  `touch-action: manipulation`, `overscroll-behavior`, no `transition: all`, reduced motion,
  errors that say what to do next, title-case action labels. Checked by screenshots at 1440 px
  and 390 px; component tests updated (6 passing).
- **Submission materials updated to the new UI:** the video script now follows the current
  buttons and views (Run the Witness, Replay Agent Run, field table, Documents), and the Devpost
  write-up, README and Indonesian guide no longer mention the graveyard UI or the instabox demo
  URL. The write-up gains a "Skills" section for the design skills installed in `.kiro/skills/`.

## 2026-11-30 · Deploy of the owner's cinematic redesign (d5927f1)

- **Change (by the owner):** a frontend redesign matching the 3D demo video (Cinzel display
  face, illustrated hero, agent portraits, parchment certificate) plus CSS in the certificate
  page template. No API change.
- **Checked before deploy:** frontend tests 6 passing, production build clean, backend API tests
  8 passing, ruff clean on `certificate.py`.
- **Deploy:** the server's previous build was kept as `frontend/dist.bak` for rollback, then
  `git pull`, the new `dist/`, and a service restart. Verified on https://deadringer.rus.my.id:
  the served bundle matches the new build, a CardDemo agent replay reaches risen through the SSE
  stream, the certificate page returns 200, and the page renders at 1440 px and 390 px.
