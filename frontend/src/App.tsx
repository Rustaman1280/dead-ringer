import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, watchJob, type CorpseDetail, type CorpseSummary, type Job, type JobEvent, type JobState, type Verdict } from "./api";
import { Graveyard, stonesFor } from "./components/Graveyard";
import { VerdictPanel } from "./components/VerdictPanel";
import { SideBySide } from "./components/CodeView";
import { Markdown } from "./components/Markdown";

const RITUAL: { state: JobState; label: string; kinds: ("witness" | "resurrect")[] }[] = [
  { state: "excavating", label: "Excavate", kinds: ["resurrect"] },
  { state: "transcribing", label: "Exhume", kinds: ["witness", "resurrect"] },
  { state: "exorcising", label: "Exorcise", kinds: ["resurrect"] },
  { state: "witnessing", label: "Witness", kinds: ["witness", "resurrect"] },
];

const PORT_LABEL: Record<string, string> = {
  agent: "Agent port (Archaeologist + Exorcist, via Kiro CLI)",
  cbact04c: "Hand port (written spec-first with Kiro)",
  reference: "Hand port (written spec-first with Kiro)",
  naive: "Naive port (a quick translation)",
};
const PORT_ORDER = ["agent", "cbact04c", "reference", "naive"];
const rank = (name: string) => (PORT_ORDER.includes(name) ? PORT_ORDER.indexOf(name) : PORT_ORDER.length);

const LANGUAGE: Record<string, { name: string; runtime: string; code: "cobol" | "python" }> = {
  cobol: { name: "COBOL", runtime: "GnuCOBOL 3.2", code: "cobol" },
  python2: { name: "Python 2", runtime: "a real Python 2.7.18", code: "python" },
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

  const running = !!run && !["risen", "restless", "failed"].includes(run.state);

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
        setRun((r) =>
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
      <main className="page">
        <Header />
        <p className="warn" role="alert">
          The crypt keeper does not answer ({loadError}). Is the API running?
        </p>
      </main>
    );
  }
  if (!corpse) {
    return (
      <main className="page">
        <Header />
        <p role="status">Opening the crypt…</p>
      </main>
    );
  }

  const selectedPort = corpse.ports.find((p) => p.name === port);
  const portSource =
    run?.job.kind === "resurrect" && typeof run.job.result?.port_source === "string"
      ? run.job.result.port_source
      : selectedPort?.source ?? "";
  const kind = run?.job.kind ?? "witness";
  const lang = LANGUAGE[corpse.language] ?? LANGUAGE.cobol;
  const progress = run ? Math.min(100, Math.round((run.casesRun / Math.max(1, run.job.params.cases)) * 100)) : 0;

  return (
    <main className="page">
      <div className="moon" aria-hidden="true" />
      <div className="fog fog--1" aria-hidden="true" />
      <div className="fog fog--2" aria-hidden="true" />
      <Header />

      {corpses.length > 1 && (
        <nav className="corpse-picker" aria-label="Choose a corpse">
          {corpses.map((c) => (
            <button
              key={c.name}
              className={`corpse-tab ${c.name === corpse.name ? "corpse-tab--on" : ""}`}
              aria-pressed={c.name === corpse.name}
              disabled={running}
              onClick={() => {
                window.history.replaceState(null, "", `?corpse=${c.name}`);
                openCorpse(c.name).catch((e: Error) => setStartError(e.message));
              }}
            >
              <span className="corpse-tab__lang">{(LANGUAGE[c.language] ?? LANGUAGE.cobol).name}</span>
              <span className="corpse-tab__title">{c.title}</span>
            </button>
          ))}
        </nav>
      )}

      <section className="corpse" aria-labelledby="corpse-title">
        <p className="eyebrow">Corpse exhumed from {corpse.origin || "the past"}</p>
        <h2 id="corpse-title">{corpse.title}</h2>
        <Markdown text={corpse.summary} headingOffset={2} />
        <p className="muted">
          The original {lang.name} code runs unchanged under {lang.runtime}. Dead Ringer feeds it and the modern port
          the same generated inputs, then compares every output field.
        </p>
      </section>

      <section className="altar" aria-labelledby="altar-title">
        <h2 id="altar-title">Summon the Witness</h2>
        <fieldset disabled={running}>
          <legend>Which port should face the Witness?</legend>
          <div className="ports">
            {[...corpse.ports]
              .sort((a, b) => rank(a.name) - rank(b.name))
              .map((p) => (
              <label key={p.name} className={`port-choice ${port === p.name ? "port-choice--on" : ""}`}>
                <input type="radio" name="port" value={p.name} checked={port === p.name} onChange={() => setPort(p.name)} />
                <span className="port-choice__name">{PORT_LABEL[p.name] ?? p.name}</span>
                <span className="port-choice__summary">
                  {p.summary || (p.name === "agent" ? "Written by the Archaeologist and Exorcist agents from the original source, then proven by the Witness." : "")}
                </span>
              </label>
            ))}
          </div>
          <div className="knobs">
            <label>
              Generated cases <output>{cases}</output>
              <input type="range" min={20} max={300} step={10} value={cases} onChange={(e) => setCases(Number(e.target.value))} />
            </label>
            <label>
              Seed
              <input type="number" min={0} value={seed} onChange={(e) => setSeed(Math.max(0, Number(e.target.value) || 0))} />
            </label>
          </div>
          <div className="actions">
            <button className="button" onClick={() => start("witness")}>
              {running ? "The Witness is watching…" : "Summon the Witness"}
            </button>
            {corpse.has_recording && (
              <button className="button button--ghost" onClick={() => start("resurrect")}>
                Replay the agent resurrection
              </button>
            )}
          </div>
        </fieldset>
        {startError && (
          <p className="warn" role="alert">
            {startError}
          </p>
        )}

        {run && (
          <div className="ritual" role="status" aria-live="polite">
            <ol className="steps">
              {RITUAL.filter((s) => s.kinds.includes(kind)).map((s) => {
                const order = RITUAL.map((x) => x.state);
                const now = order.indexOf(run.state);
                const mine = order.indexOf(s.state);
                const done = ["risen", "restless", "failed"].includes(run.state) || (now > mine && now >= 0);
                return (
                  <li key={s.state} className={run.state === s.state ? "step step--now" : done ? "step step--done" : "step"}>
                    {s.label}
                  </li>
                );
              })}
              <li className={`step ${run.state === "risen" ? "step--risen" : run.state === "restless" || run.state === "failed" ? "step--restless" : ""}`}>
                {run.state === "risen" ? "Risen" : run.state === "restless" ? "Restless" : run.state === "failed" ? "Failed" : "Verdict"}
              </li>
            </ol>
            <div className="meter" aria-hidden="true">
              <div className="meter__fill" style={{ width: `${run.verdict ? 100 : progress}%` }} />
            </div>
            <p className="counter">
              {run.round > 1 ? `Round ${run.round} · ` : ""}
              {run.casesRun} / {run.job.params.cases} cases · {run.records} output records compared
            </p>
          </div>
        )}
      </section>

      <VerdictPanel verdict={run?.verdict ?? null} jobId={run && !running ? run.job.id : null} error={run?.error} />

      <Graveyard stones={stones} casesRun={run?.casesRun ?? 0} />

      <SideBySide
        cobol={corpse.source}
        lang={lang.code}
        originalLabel={`Original ${lang.name} (unchanged source)`}
        port={portSource}
        portLabel={PORT_LABEL[port] ?? "Python 3 port"}
      />

      {corpse.spec && (
        <section className="notes" aria-labelledby="spec-title">
          <h2 id="spec-title">The Archaeologist's spec</h2>
          <p className="muted">
            Written by the Archaeologist agent from the {lang.name} source alone, in Kiro spec format. Every rule cites
            the {lang.code === "cobol" ? "paragraph" : "function"} it came from.
          </p>
          <details>
            <summary>Read the excavated requirements</summary>
            <Markdown text={corpse.spec.replace(/^# .*\n/, "")} headingOffset={1} />
          </details>
        </section>
      )}

      {corpse.notes && (
        <section className="notes" aria-labelledby="notes-title">
          <h2 id="notes-title">Exhumation notes</h2>
          <Markdown text={corpse.notes.replace(/^# .*\n/, "")} headingOffset={1} />
        </section>
      )}

      <footer className="footer">
        <span>
          Dead Ringer · built with Kiro for Kiroween 2026 · {corpse.public ? "public demo (recorded agent runs)" : "local mode"}
        </span>
        <a href="https://github.com/Rustaman1280/dead-ringer" target="_blank" rel="noreferrer">
          Source on GitHub
        </a>
      </footer>
    </main>
  );
}

function Header() {
  return (
    <header className="masthead">
      <h1>
        Dead <span>Ringer</span>
      </h1>
      <p className="tagline">Your legacy code is dead. Its replacement is a dead ringer. Here is the proof.</p>
    </header>
  );
}
