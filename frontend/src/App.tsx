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
import { Graveyard, stonesFor } from "./components/Graveyard";
import { VerdictPanel } from "./components/VerdictPanel";
import { SideBySide } from "./components/CodeView";
import { Markdown } from "./components/Markdown";
import { Monitor } from "./components/Monitor";
import { Skyline } from "./components/Skyline";

const REPO = "https://github.com/Rustaman1280/dead-ringer";

const RITUAL: { state: JobState; label: string; kinds: ("witness" | "resurrect")[] }[] = [
  { state: "excavating", label: "Excavate", kinds: ["resurrect"] },
  { state: "transcribing", label: "Exhume", kinds: ["witness", "resurrect"] },
  { state: "exorcising", label: "Exorcise", kinds: ["resurrect"] },
  { state: "witnessing", label: "Witness", kinds: ["witness", "resurrect"] },
];

type PortInfo = { label: string; tag: string; tone: "ecto" | "bone" | "ember"; blurb: string };
const PORTS: Record<string, PortInfo> = {
  agent: {
    label: "Agent port",
    tag: "Agents",
    tone: "ecto",
    blurb: "Written by the Archaeologist and Exorcist agents from the original source, with Kiro CLI as the model.",
  },
  cbact04c: { label: "Hand port", tag: "Hand", tone: "bone", blurb: "Written spec-first with Kiro, line by line." },
  reference: { label: "Hand port", tag: "Hand", tone: "bone", blurb: "Written spec-first with Kiro, line by line." },
  naive: { label: "Naive port", tag: "Trap", tone: "ember", blurb: "The quick translation that looks right." },
};
const PORT_ORDER = ["agent", "cbact04c", "reference", "naive"];
const rank = (name: string) => (PORT_ORDER.includes(name) ? PORT_ORDER.indexOf(name) : PORT_ORDER.length);

const LANGUAGE: Record<string, { name: string; runtime: string; code: "cobol" | "python"; era: string }> = {
  cobol: { name: "COBOL", runtime: "GnuCOBOL", code: "cobol", era: "Mainframe batch job" },
  python2: { name: "Python 2", runtime: "a real Python 2.7.18", code: "python", era: "Deleted in Python 3.0" },
};

type Run = {
  job: Job;
  state: JobState;
  casesRun: number;
  records: number;
  round: number;
  verdict: Verdict | null;
  error?: string;
};

const TERMINAL: JobState[] = ["risen", "restless", "failed"];

export default function App() {
  const [corpses, setCorpses] = useState<CorpseSummary[]>([]);
  const [corpse, setCorpse] = useState<CorpseDetail | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [port, setPort] = useState<string>("");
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
        if (!list.length) throw new Error("no corpses");
        setCorpses(list);
        // Shareable verdicts: /?job=<id> reopens a finished (or running) job on its corpse.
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
      setStartError((e as Error).message);
    }
  };

  const stones = useMemo(
    () => (corpse ? stonesFor(corpse.output_layouts, run?.verdict ?? null, running) : []),
    [corpse, run?.verdict, running],
  );

  if (loadError) {
    return (
      <Shell>
        <section className="section">
          <p className="warn" role="alert">
            The crypt keeper does not answer ({loadError}). Is the API running?
          </p>
        </section>
      </Shell>
    );
  }
  if (!corpse) {
    return (
      <Shell>
        <section className="section">
          <p role="status">Opening the crypt…</p>
        </section>
      </Shell>
    );
  }

  const lang = LANGUAGE[corpse.language] ?? LANGUAGE.cobol;
  const selectedPort = corpse.ports.find((p) => p.name === port);
  const portSource =
    run?.job.kind === "resurrect" && typeof run.job.result?.port_source === "string"
      ? run.job.result.port_source
      : (selectedPort?.source ?? "");
  const kind = run?.job.kind ?? "witness";
  const total = run?.job.params.cases ?? cases;
  const monitorDetail = run
    ? `${run.round > 1 ? `round ${run.round} · ` : ""}${run.casesRun} / ${total} cases · ${run.records} records`
    : `${cases} cases ready · seed ${seed}`;
  const portInfo = (name: string): PortInfo =>
    PORTS[name] ?? { label: name, tag: "Port", tone: "bone", blurb: "" };

  return (
    <Shell>
      <Hero corpses={corpses} />

      <section id="ritual" className="section" aria-labelledby="ritual-title">
        <div className="section-head">
          <p className="kicker">The ritual</p>
          <h2 id="ritual-title">Choose a grave, then summon the Witness</h2>
          <p className="sub">
            The original {lang.name} code runs unchanged under {lang.runtime}. The Witness feeds it and the port the same
            generated inputs and compares every output field.
          </p>
        </div>

        <div className="stage">
          <nav className="graves" aria-label="Choose a corpse">
            {corpses.map((c) => {
              const l = LANGUAGE[c.language] ?? LANGUAGE.cobol;
              const on = c.name === corpse.name;
              return (
                <button
                  key={c.name}
                  className={`grave ${on ? "grave--on" : ""}`}
                  aria-pressed={on}
                  disabled={running}
                  onClick={() => {
                    window.history.replaceState(null, "", `?corpse=${c.name}`);
                    openCorpse(c.name).catch((e: Error) => setStartError(e.message));
                  }}
                >
                  <span className="grave__lang">{l.name}</span>
                  <span className="grave__title">{c.title}</span>
                  <span className="grave__era">{l.era}</span>
                </button>
              );
            })}
          </nav>

          <div className="altar">
            <div className="altar__corpse">
              <p className="eyebrow">Exhumed from {corpse.origin || "the past"}</p>
              <h3 id="corpse-title">{corpse.title}</h3>
              <Markdown text={corpse.summary} headingOffset={3} />
            </div>

            <fieldset disabled={running}>
              <legend>Which port faces the Witness?</legend>
              <div className="ports">
                {[...corpse.ports]
                  .sort((a, b) => rank(a.name) - rank(b.name))
                  .map((p) => {
                    const info = portInfo(p.name);
                    return (
                      <label key={p.name} className={`port ${port === p.name ? "port--on" : ""}`}>
                        <input
                          type="radio"
                          name="port"
                          value={p.name}
                          checked={port === p.name}
                          onChange={() => setPort(p.name)}
                        />
                        <span className={`tag tag--${info.tone}`}>{info.tag}</span>
                        <span className="port__name">{info.label}</span>
                        <span className="port__blurb">{info.blurb || p.summary}</span>
                      </label>
                    );
                  })}
              </div>

              <div className="controls">
                <label className="control">
                  <span>
                    Generated cases <output>{cases}</output>
                  </span>
                  <input type="range" min={20} max={300} step={10} value={cases} onChange={(e) => setCases(Number(e.target.value))} />
                </label>
                <label className="control control--seed">
                  <span>Seed</span>
                  <input type="number" min={0} value={seed} onChange={(e) => setSeed(Math.max(0, Number(e.target.value) || 0))} />
                </label>
                <div className="actions">
                  <button className="btn btn--primary" onClick={() => start("witness")}>
                    {running ? "The Witness is watching…" : "Summon the Witness"}
                  </button>
                  {corpse.has_recording && (
                    <button className="btn btn--ghost" onClick={() => start("resurrect")}>
                      Replay the agent resurrection
                    </button>
                  )}
                </div>
              </div>
            </fieldset>
            {startError && (
              <p className="warn" role="alert">
                {startError}
              </p>
            )}

            <div role="status" aria-live="polite">
              <Monitor state={run?.state ?? null} label={`Witness · seed ${run?.job.params.seed ?? seed}`} detail={monitorDetail} />
              {run && (
                <ol className="steps">
                  {RITUAL.filter((s) => s.kinds.includes(kind)).map((s) => {
                    const order = RITUAL.map((x) => x.state);
                    const now = order.indexOf(run.state);
                    const mine = order.indexOf(s.state);
                    const done = TERMINAL.includes(run.state) || (now > mine && now >= 0);
                    return (
                      <li key={s.state} className={run.state === s.state ? "step step--now" : done ? "step step--done" : "step"}>
                        {s.label}
                      </li>
                    );
                  })}
                  <li
                    className={`step ${run.state === "risen" ? "step--risen" : run.state === "restless" || run.state === "failed" ? "step--restless" : ""}`}
                  >
                    {run.state === "risen" ? "Risen" : run.state === "restless" ? "Restless" : run.state === "failed" ? "Failed" : "Verdict"}
                  </li>
                </ol>
              )}
            </div>
          </div>
        </div>
      </section>

      <section className="section section--report" aria-labelledby="report-title">
        <div className="section-head">
          <p className="kicker">The coroner's report</p>
          <h2 id="report-title">A certificate, or the input that proves it wrong</h2>
        </div>
        <VerdictPanel verdict={run?.verdict ?? null} jobId={run && !running ? run.job.id : null} error={run?.error} />
      </section>

      <div className="section">
        <Graveyard stones={stones} casesRun={run?.casesRun ?? 0} />
      </div>

      <div className="section">
        <SideBySide
          cobol={corpse.source}
          lang={lang.code}
          originalLabel={`Original ${lang.name}, unchanged`}
          port={portSource}
          portLabel={`${portInfo(port).label} (Python 3)`}
        />
      </div>

      <HowItWorks />

      {(corpse.spec || corpse.notes) && (
        <section className="section" aria-labelledby="dig-title">
          <div className="section-head">
            <p className="kicker">Field notes</p>
            <h2 id="dig-title">What the dig turned up</h2>
          </div>
          <div className="notes-grid">
            {corpse.spec && (
              <details className="note-card">
                <summary>
                  <span className="note-card__title">The Archaeologist's spec</span>
                  <span className="note-card__sub">
                    Written by the agent from the {lang.name} source alone. Every rule cites the{" "}
                    {lang.code === "cobol" ? "paragraph" : "function"} it came from.
                  </span>
                </summary>
                <Markdown text={corpse.spec.replace(/^# .*\n/, "")} headingOffset={2} />
              </details>
            )}
            {corpse.notes && (
              <details className="note-card">
                <summary>
                  <span className="note-card__title">Exhumation notes</span>
                  <span className="note-card__sub">How the corpse runs unchanged, and the quirks found on the way.</span>
                </summary>
                <Markdown text={corpse.notes.replace(/^# .*\n/, "")} headingOffset={2} />
              </details>
            )}
          </div>
        </section>
      )}

      <footer className="footer">
        <div>
          <strong>Dead Ringer</strong> · built with Kiro for Kiroween 2026 ·{" "}
          {corpse.public ? "public demo, agent runs replayed from recordings" : "local mode"}
        </div>
        <a href={REPO} target="_blank" rel="noreferrer">
          Source on GitHub
        </a>
      </footer>
    </Shell>
  );
}

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <div className="shell">
      <header className="nav">
        <a className="nav__brand" href="/">
          Dead <span>Ringer</span>
        </a>
        <nav aria-label="Sections">
          <a href="#ritual">Witness</a>
          <a href="#how">How it works</a>
          <a href={REPO} target="_blank" rel="noreferrer">
            GitHub
          </a>
        </nav>
      </header>
      <main>{children}</main>
    </div>
  );
}

function Hero({ corpses }: { corpses: CorpseSummary[] }) {
  return (
    <section className="hero" aria-labelledby="hero-title">
      <div className="hero__moon" aria-hidden="true" />
      <div className="hero__grid">
      <div className="hero__copy">
        <p className="kicker">Kiroween 2026 · Resurrection</p>
        <h1 id="hero-title">
          Bring it back.
          <br />
          <em>Prove</em> it's the same.
        </h1>
        <p className="hero__lead">
          AI can translate your legacy code in seconds. Dead Ringer runs the dead original next to its replacement on
          thousands of generated inputs, and shows you the proof, or the one input where they disagree.
        </p>
        <div className="hero__cta">
          <a className="btn btn--primary" href="#ritual">
            Witness a resurrection
          </a>
          <a className="btn btn--ghost" href="#how">
            How it works
          </a>
        </div>
      </div>
      <figure className="proof-card" aria-label="Example verdict from a real Kiro Crew run">
        <div className="proof-card__stamp">RISEN</div>
        <p className="proof-card__kicker">Certificate of Resurrection</p>
        <p className="proof-card__title">CardDemo CBACT04C</p>
        <dl>
          <div>
            <dt>Original</dt>
            <dd>COBOL, unchanged</dd>
          </div>
          <div>
            <dt>Ringer</dt>
            <dd>Python 3, by the agents</dd>
          </div>
          <div>
            <dt>Cases</dt>
            <dd>150 generated</dd>
          </div>
          <div>
            <dt>Records</dt>
            <dd>518 compared</dd>
          </div>
          <div>
            <dt>Mismatches</dt>
            <dd className="proof-card__zero">0</dd>
          </div>
        </dl>
        <figcaption className="mono">ringer verify corpses/carddemo --seed 0</figcaption>
      </figure>
      </div>
      <Skyline />
      <dl className="stats">
        <div>
          <dt>{corpses.length || 2} corpses</dt>
          <dd>AWS CardDemo COBOL and Python 2's deleted fpformat</dd>
        </div>
        <div>
          <dt>Round 1</dt>
          <dd>both raised by the agents on the first try</dd>
        </div>
        <div>
          <dt>0 lines changed</dt>
          <dd>in the legacy source, guarded by hashes</dd>
        </div>
      </dl>
    </section>
  );
}

function HowItWorks() {
  const steps = [
    {
      n: "I",
      title: "Archaeologist",
      body: "Reads the dead code and writes a Kiro spec. Every rule cites the paragraph or function it came from, quirks included.",
    },
    {
      n: "II",
      title: "Exorcist",
      body: "Writes the Python 3 port from the spec, under the same semantics rules that steer Kiro while developing.",
    },
    {
      n: "III",
      title: "Witness",
      body: "Runs original and port on the same generated inputs and compares every field. A counterexample goes back to the Exorcist.",
    },
  ];
  return (
    <section id="how" className="section how" aria-labelledby="how-title">
      <div className="section-head">
        <p className="kicker">How it works</p>
        <h2 id="how-title">Three agents, one rule: proof, not translation</h2>
        <p className="sub">
          The same loop runs in this web app and as a Kiro Crew app, where a conductor dispatches the three workers through
          the work ledger.
        </p>
      </div>
      <ol className="how__steps">
        {steps.map((s) => (
          <li key={s.n}>
            <span className="how__n">{s.n}</span>
            <h3>{s.title}</h3>
            <p>{s.body}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}
