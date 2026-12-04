import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  api,
  watchJob,
  type CorpseDetail,
  type CorpseSummary,
  type Job,
  type JobEvent,
  type JobState,
  type Verdict,
} from "./api";
import { Ledger, fieldRows } from "./components/Ledger";
import { VerdictPanel } from "./components/VerdictPanel";
import { SideBySide } from "./components/CodeView";
import { Markdown } from "./components/Markdown";
import { Ambience } from "./components/Ambience";
import { Machines, type MachineState } from "./components/Machines";
import heroArt from "./assets/hero-graveyard.webp";
import agentArchaeologist from "./assets/agent-archaeologist.webp";
import agentExorcist from "./assets/agent-exorcist.webp";
import agentWitness from "./assets/agent-witness.webp";

const REPO = "https://github.com/Rustaman1280/dead-ringer";
const TERMINAL: JobState[] = ["risen", "restless", "failed"];
const fmt = new Intl.NumberFormat("en-US");

const STAGES: { state: JobState; label: string; kinds: ("witness" | "resurrect")[] }[] = [
  { state: "excavating", label: "Spec", kinds: ["resurrect"] },
  { state: "transcribing", label: "Load original", kinds: ["witness", "resurrect"] },
  { state: "exorcising", label: "Write port", kinds: ["resurrect"] },
  { state: "witnessing", label: "Compare", kinds: ["witness", "resurrect"] },
];

const PORTS: Record<string, { label: string; blurb: string }> = {
  agent: { label: "Agent port", blurb: "Written by the Archaeologist and Exorcist agents, with Kiro CLI as the model." },
  cbact04c: { label: "Hand port", blurb: "Written spec-first with Kiro." },
  reference: { label: "Hand port", blurb: "Written spec-first with Kiro." },
  naive: { label: "Naive port", blurb: "A quick translation that looks right but is not." },
};
const PORT_ORDER = ["agent", "cbact04c", "reference", "naive"];
const rank = (n: string) => (PORT_ORDER.includes(n) ? PORT_ORDER.indexOf(n) : PORT_ORDER.length);
const portInfo = (n: string) => PORTS[n] ?? { label: n, blurb: "" };

const LANGUAGE: Record<string, { name: string; runtime: string; code: "cobol" | "python" }> = {
  cobol: { name: "COBOL", runtime: "GnuCOBOL", code: "cobol" },
  python2: { name: "Python 2", runtime: "Python 2.7.18", code: "python" },
};

const AGENTS = [
  {
    name: "Archaeologist",
    img: agentArchaeologist,
    tone: "amber",
    text: "Reads the legacy source and writes a Kiro spec. Every rule cites the paragraph or function it comes from.",
  },
  {
    name: "Exorcist",
    img: agentExorcist,
    tone: "violet",
    text: "Writes the Python 3 port from the spec, under the same semantics rules that guide Kiro while developing.",
  },
  {
    name: "Witness",
    img: agentWitness,
    tone: "blue",
    text: "Compares both programs field by field. A difference goes back to the Exorcist with the minimal input.",
  },
];

type Run = {
  job: Job;
  state: JobState;
  casesRun: number;
  records: number;
  round: number;
  verdict: Verdict | null;
  error?: string;
};

export default function App() {
  const [corpses, setCorpses] = useState<CorpseSummary[]>([]);
  const [corpse, setCorpse] = useState<CorpseDetail | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [port, setPort] = useState("");
  const [cases, setCases] = useState(150);
  const [seed, setSeed] = useState(0);
  const [run, setRun] = useState<Run | null>(null);
  const [startError, setStartError] = useState<string | null>(null);
  const unsubscribe = useRef<(() => void) | null>(null);

  const openCorpse = useCallback(async (name: string) => {
    const c = await api.corpse(name);
    unsubscribe.current?.();
    setRun(null);
    setStartError(null);
    setCorpse(c);
    setPort(c.ports.find((p) => p.default)?.name ?? c.ports[0]?.name ?? "");
    setCases(Math.min(c.cases, 300));
    return c;
  }, []);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const shared = params.get("job");
    api
      .corpses()
      .then(async (list) => {
        if (!list.length) throw new Error("no legacy programs are configured");
        setCorpses(list);
        if (shared && /^[a-f0-9]{6,32}$/.test(shared)) {
          const job = await api.job(shared).catch(() => null);
          if (job) {
            await openCorpse(job.corpse);
            if (job.params.port) setPort(job.params.port);
            const v = (job.result?.verdict as Verdict | undefined) ?? null;
            setRun({
              job,
              state: job.state,
              casesRun: v?.cases_run ?? 0,
              records: v?.records_compared ?? 0,
              round: 1,
              verdict: v,
              error: job.result?.error as string | undefined,
            });
            return;
          }
        }
        const wanted = params.get("corpse");
        await openCorpse(list.some((c) => c.name === wanted) ? wanted! : list[0].name);
      })
      .catch((e: Error) => setLoadError(e.message));
    return () => unsubscribe.current?.();
  }, [openCorpse]);

  const running = !!run && !TERMINAL.includes(run.state);

  const onEvent = useCallback((e: JobEvent) => {
    setRun((r) => {
      if (!r) return r;
      switch (e.type) {
        case "state":
          return { ...r, state: e.state, round: e.round ?? r.round, error: e.error ?? r.error };
        case "progress":
          return { ...r, casesRun: e.cases_run, records: e.records_compared, round: e.round };
        case "verdict":
          return { ...r, verdict: e.verdict, casesRun: e.verdict.cases_run, records: e.verdict.records_compared };
        default:
          return r;
      }
    });
  }, []);

  const start = async (kind: "witness" | "resurrect") => {
    if (!corpse) return;
    setStartError(null);
    unsubscribe.current?.();
    try {
      const job = await api.start({ corpse: corpse.name, kind, port: kind === "witness" ? port : undefined, cases, seed });
      window.history.replaceState(null, "", `?job=${job.id}`);
      setRun({ job, state: job.state, casesRun: 0, records: 0, round: 1, verdict: null });
      unsubscribe.current = watchJob(job.id, onEvent, async () => {
        const done = await api.job(job.id);
        setRun(
          (r) =>
            r && {
              ...r,
              job: done,
              state: done.state,
              verdict: (done.result?.verdict as Verdict | undefined) ?? r.verdict,
              error: done.result?.error as string | undefined,
            },
        );
      });
    } catch (e) {
      setStartError(`Could not start the run: ${(e as Error).message}. Wait a minute and try again.`);
    }
  };

  const rows = useMemo(
    () => (corpse ? fieldRows(corpse.output_layouts, run?.verdict ?? null, running) : []),
    [corpse, run?.verdict, running],
  );

  if (loadError || !corpse) {
    return (
      <Shell>
        <div className="wrap status-page">
          {loadError ? (
            <p role="alert">The service did not respond ({loadError}). Reload the page in a moment.</p>
          ) : (
            <p role="status">Loading…</p>
          )}
        </div>
      </Shell>
    );
  }

  const lang = LANGUAGE[corpse.language] ?? LANGUAGE.cobol;
  const selected = corpse.ports.find((p) => p.name === port);
  const portSource =
    run?.job.kind === "resurrect" && typeof run.job.result?.port_source === "string"
      ? run.job.result.port_source
      : (selected?.source ?? "");
  const kind = run?.job.kind ?? "witness";
  const total = run?.job.params.cases ?? cases;
  const progress = run ? (run.verdict ? 100 : Math.min(100, Math.round((run.casesRun / Math.max(1, total)) * 100))) : 0;
  const machineState: MachineState = run?.verdict
    ? run.verdict.equivalent
      ? "risen"
      : "restless"
    : running
      ? "running"
      : run?.state === "failed"
        ? "failed"
        : "idle";

  return (
    <Shell>
      <section className="hero" aria-labelledby="title">
        <img className="hero__art" src={heroArt} alt="" aria-hidden="true" />
        <div className="hero__shade" aria-hidden="true" />
        <Ambience />
        <div className="wrap hero__inner">
          <p className="eyebrow">The legacy problem</p>
          <p className="wordmark" translate="no">
            Dead Ringer
          </p>
          <h1 id="title">Prove a rewrite behaves exactly like the legacy code.</h1>
          <p className="tagline">
            Your legacy code is dead. Its replacement is a dead ringer. Here&rsquo;s the proof.
          </p>
          <p className="lead">
            Dead Ringer runs the unchanged original and its Python&nbsp;3 replacement on the same generated inputs and
            compares every output field. You get a certificate anyone can reproduce, or the smallest input where the two
            disagree.
          </p>
          <dl className="facts">
            <div>
              <dt>Legacy code</dt>
              <dd>AWS CardDemo COBOL and the Python&nbsp;2 module fpformat</dd>
            </div>
            <div>
              <dt>Source changes</dt>
              <dd>None. Tests check the original files&rsquo; hashes.</dd>
            </div>
            <div>
              <dt>Agent ports</dt>
              <dd>Both proven equivalent in the first round</dd>
            </div>
          </dl>
          <p className="hero__cta">
            <a className="btn btn--primary btn--big" href="#witness">
              Enter the Witness bench
            </a>
          </p>
        </div>
      </section>

      <section className="wrap benchwrap" aria-label="Witness bench">
        <div className="bench" id="witness">
          <div className="bench__bar">
            <div className="tabs" role="group" aria-label="Legacy program">
              {corpses.map((c) => (
                <button
                  key={c.name}
                  type="button"
                  className="tab"
                  aria-pressed={c.name === corpse.name}
                  disabled={running}
                  onClick={() => {
                    window.history.replaceState(null, "", `?corpse=${c.name}`);
                    openCorpse(c.name).catch((e: Error) => setStartError(e.message));
                  }}
                >
                  <span className="tab__lang">{(LANGUAGE[c.language] ?? LANGUAGE.cobol).name}</span>
                  <span className="tab__name">{c.title.split(":")[0].replace(/ \(.*\)$/, "")}</span>
                </button>
              ))}
            </div>
          </div>

          <div className="bench__body">
            <p className="eyebrow eyebrow--bench">The Witness · same data, both programs, every field</p>
            <h2 className="bench__title">{corpse.title}</h2>
            <Markdown text={corpse.summary} headingOffset={3} />

            <Machines
              originalName={lang.name}
              originalRuntime={lang.runtime}
              program={corpse.program}
              portName={port}
              portLabel={portInfo(port).label}
              casesRun={run?.casesRun ?? 0}
              total={total}
              records={run?.records ?? 0}
              state={machineState}
              duel={corpse.language === "python2"}
            />

            <fieldset className="choices" disabled={running}>
              <legend>Port to test</legend>
              {[...corpse.ports]
                .sort((a, b) => rank(a.name) - rank(b.name))
                .map((p) => (
                  <label key={p.name} className="choice">
                    <input type="radio" name="port" value={p.name} checked={port === p.name} onChange={() => setPort(p.name)} />
                    <span className="choice__text">
                      <span className="choice__name">{portInfo(p.name).label}</span>
                      <span className="choice__blurb">{portInfo(p.name).blurb || p.summary}</span>
                    </span>
                  </label>
                ))}
            </fieldset>

            <div className="runbar">
              <label className="field">
                <span>Cases</span>
                <select name="cases" value={cases} disabled={running} onChange={(e) => setCases(Number(e.target.value))}>
                  {[50, 100, 150, 300].map((n) => (
                    <option key={n} value={n}>
                      {n}
                    </option>
                  ))}
                </select>
              </label>
              <label className="field">
                <span>Seed</span>
                <input
                  name="seed"
                  type="number"
                  inputMode="numeric"
                  autoComplete="off"
                  min={0}
                  value={seed}
                  disabled={running}
                  onChange={(e) => setSeed(Math.max(0, Number(e.target.value) || 0))}
                />
              </label>
              <div className="runbar__actions">
                {corpse.has_recording && (
                  <button type="button" className="btn btn--secondary" disabled={running} onClick={() => start("resurrect")}>
                    Replay Agent Run
                  </button>
                )}
                <button type="button" className="btn btn--primary" disabled={running} onClick={() => start("witness")}>
                  {running ? "Comparing…" : "Run the Witness"}
                </button>
              </div>
            </div>
            {startError && (
              <p className="error" role="alert">
                {startError}
              </p>
            )}

            <div className="progress" role="status" aria-live="polite">
              {run ? (
                <>
                  <ol className="stages">
                    {STAGES.filter((s) => s.kinds.includes(kind)).map((s) => {
                      const order = STAGES.map((x) => x.state);
                      const now = order.indexOf(run.state);
                      const mine = order.indexOf(s.state);
                      const done = TERMINAL.includes(run.state) || (now > mine && now >= 0);
                      return (
                        <li key={s.state} className={run.state === s.state ? "is-now" : done ? "is-done" : ""}>
                          {s.label}
                        </li>
                      );
                    })}
                  </ol>
                  <div className="meter" aria-hidden="true">
                    <span style={{ transform: `scaleX(${progress / 100})` }} />
                  </div>
                  <p className="progress__text">
                    {run.round > 1 ? `Round ${run.round}. ` : ""}
                    {fmt.format(run.casesRun)} of {fmt.format(total)} cases, {fmt.format(run.records)} output records compared
                  </p>
                </>
              ) : (
                <p className="progress__text">
                  The original runs under {lang.runtime}. Both programs receive the same {cases} generated cases.
                </p>
              )}
            </div>
          </div>

          <VerdictPanel
            verdict={run?.verdict ?? null}
            jobId={run && !running ? run.job.id : null}
            error={run?.error}
            hashes={{
              legacy: run?.job.result?.legacy_sha as string | undefined,
              port: run?.job.result?.port_sha as string | undefined,
            }}
          />
        </div>
      </section>

      <section className="wrap band" aria-labelledby="fields-title">
        <div className="band__head">
          <h2 id="fields-title">Every output field, compared</h2>
          <p>
            A port is equivalent only if every field of every output record matches the original on every generated case.
          </p>
        </div>
        <Ledger rows={rows} />
      </section>

      <section className="wrap band" aria-labelledby="code-title">
        <div className="band__head">
          <h2 id="code-title">The original and the port</h2>
          <p>The legacy source is shown exactly as it runs. The port is the file the Witness tested.</p>
        </div>
        <SideBySide
          cobol={corpse.source}
          lang={lang.code}
          originalLabel={`Original ${lang.name}, unchanged`}
          port={portSource}
          portLabel={`${portInfo(port).label}, Python 3`}
        />
      </section>

      <section className="wrap band" id="method" aria-labelledby="method-title">
        <div className="band__head">
          <h2 id="method-title">How a port is raised and proven</h2>
          <p>
            The same three steps run in this app and as a Kiro Crew app, where a conductor dispatches each agent through the
            work ledger.
          </p>
        </div>
        <ol className="method">
          {AGENTS.map((a) => (
            <li key={a.name} className={`agent agent--${a.tone}`}>
              <img className="agent__img" src={a.img} alt="" aria-hidden="true" loading="lazy" />
              <div className="agent__body">
                <h3>The {a.name}</h3>
                <p>{a.text}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      {(corpse.spec || corpse.notes) && (
        <section className="wrap band" aria-labelledby="docs-title">
          <div className="band__head">
            <h2 id="docs-title">Documents</h2>
            <p>The spec the Archaeologist wrote, and the notes on how this program runs unchanged.</p>
          </div>
          <div className="docs">
            {corpse.spec && (
              <details className="doc">
                <summary>
                  <span className="doc__title">Archaeologist spec</span>
                  <span className="doc__sub">
                    Written from the {lang.name} source alone. Rules cite their {lang.code === "cobol" ? "paragraph" : "function"}.
                  </span>
                </summary>
                <Markdown text={corpse.spec.replace(/^# .*\n/, "")} headingOffset={2} />
              </details>
            )}
            {corpse.notes && (
              <details className="doc">
                <summary>
                  <span className="doc__title">Exhumation notes</span>
                  <span className="doc__sub">Adapters, data, and the legacy behaviour a port must keep.</span>
                </summary>
                <Markdown text={corpse.notes.replace(/^# .*\n/, "")} headingOffset={2} />
              </details>
            )}
          </div>
        </section>
      )}

      <footer className="wrap footer">
        <p>
          Dead Ringer was built with Kiro for Kiroween 2026.{" "}
          {corpse.public ? "Agent runs on this site replay recorded model answers." : "Running in local mode."}
        </p>
        <a href={REPO}>Source code on GitHub</a>
      </footer>
    </Shell>
  );
}

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <header className="masthead">
        <div className="wrap masthead__inner">
          <a className="brand" href="/" translate="no">
            <svg viewBox="0 0 22 22" width="22" height="22" fill="none" aria-hidden="true">
              <path d="M4 20V9a7 7 0 0 1 14 0v11" />
              <path d="M8 13l2.4 2.4L15 10.8" />
              <path d="M2 20h18" />
            </svg>
            Dead Ringer
          </a>
          <nav aria-label="Primary">
            <a href="#witness">Witness</a>
            <a href="#method">Method</a>
            <a href={REPO}>GitHub</a>
          </nav>
        </div>
      </header>
      <main id="main">{children}</main>
    </>
  );
}
