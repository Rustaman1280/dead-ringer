// Typed client for the Dead Ringer API.

export type FieldLayout = {
  name: string;
  pic: string;
  kind: "alnum" | "display" | "packed";
  offset: number;
  length: number;
  filler: boolean;
};

export type Layout = { name: string; indexed: boolean; length: number; fields: FieldLayout[] };

export type Port = { name: string; default: boolean; summary: string; source: string };

export type CorpseSummary = {
  name: string;
  title: string;
  language: string;
  summary: string;
  program: string;
  origin: string;
  cases: number;
  outputs: { name: string; fields: string[] }[];
};

export type CorpseDetail = CorpseSummary & {
  source: string;
  adapters: { name: string; source: string }[];
  inputs: Layout[];
  output_layouts: Layout[];
  ports: Port[];
  notes: string;
  spec: string;
  has_recording: boolean;
  public: boolean;
};

export type Mismatch = {
  kind: "value" | "count" | "abend" | "decode" | "stdout";
  file: string | null;
  record: number | null;
  field: string | null;
  old: string | null;
  new: string | null;
};

export type Verdict = {
  contract: string;
  old: string;
  new: string;
  seed: number;
  equivalent: boolean;
  cases_run: number;
  records_compared: number;
  executions: number;
  duration_s: number;
  isolation: string;
  fields: Record<string, { compared: number; mismatched: number }>;
  counterexample: {
    inputs: Record<string, Record<string, string>[]>;
    mismatches: Mismatch[];
    old: string;
    new: string;
  } | null;
  error: string | null;
};

export type JobState =
  | "queued"
  | "excavating"
  | "transcribing"
  | "exorcising"
  | "witnessing"
  | "risen"
  | "restless"
  | "failed";

export type Job = {
  id: string;
  corpse: string;
  kind: "witness" | "resurrect";
  params: { port: string | null; cases: number; seed: number };
  state: JobState;
  result: ({ verdict?: Verdict | null; error?: string; port_source?: string } & Record<string, unknown>) | null;
};

export type JobEvent =
  | { type: "state"; state: JobState; round?: number; error?: string }
  | { type: "progress"; round: number; phase: string; cases_run: number; records_compared: number; executions: number }
  | { type: "verdict"; round: number; verdict: Verdict }
  | { type: "port"; round: number; name?: string; sha?: string }
  | { type: "spec"; rules: number; program: string };

async function json<T>(resp: Response): Promise<T> {
  if (!resp.ok) {
    let message = `${resp.status}`;
    try {
      message = (await resp.json()).detail ?? message;
    } catch {
      /* keep status */
    }
    throw new Error(message);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  corpses: () => fetch("/api/corpses").then((r) => json<CorpseSummary[]>(r)),
  corpse: (name: string) => fetch(`/api/corpses/${name}`).then((r) => json<CorpseDetail>(r)),
  job: (id: string) => fetch(`/api/jobs/${id}`).then((r) => json<Job>(r)),
  start: (body: { corpse: string; kind: "witness" | "resurrect"; port?: string; cases?: number; seed?: number }) =>
    fetch("/api/jobs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).then((r) => json<Job>(r)),
  certificateUrl: (id: string, format: "html" | "md" = "html") => `/api/jobs/${id}/certificate?format=${format}`,
};

/** Subscribe to a job's Server-Sent Events. Returns an unsubscribe function. */
export function watchJob(id: string, onEvent: (e: JobEvent) => void, onEnd: () => void): () => void {
  const source = new EventSource(`/api/jobs/${id}/events`);
  for (const type of ["state", "progress", "verdict", "port", "spec"]) {
    source.addEventListener(type, (msg) => onEvent(JSON.parse((msg as MessageEvent).data)));
  }
  source.addEventListener("end", () => {
    source.close();
    onEnd();
  });
  source.onerror = () => {
    // EventSource reconnects by itself with Last-Event-ID; nothing to do here.
  };
  return () => source.close();
}
