import type { Verdict } from "../api";

function nonBlank(record: Record<string, string>): [string, string][] {
  return Object.entries(record).filter(([, v]) => v.trim() !== "" && !/^-?0+(\.0+)?$/.test(v.trim()));
}

export function VerdictPanel({ verdict, jobId, error }: { verdict: Verdict | null; jobId: string | null; error?: string }) {
  if (error && !verdict) {
    return (
      <section className="verdict verdict--restless" aria-live="polite">
        <h2>Restless</h2>
        <p>{error}</p>
      </section>
    );
  }
  if (!verdict) return null;
  const cx = verdict.counterexample;
  return (
    <section className={`verdict ${verdict.equivalent ? "verdict--risen" : "verdict--restless"}`} aria-live="polite">
      {verdict.equivalent ? (
        <>
          <h2>Risen: a dead ringer</h2>
          <p>
            <strong>{verdict.new}</strong> matched <strong>{verdict.old}</strong> on every output field across{" "}
            <strong>{verdict.cases_run}</strong> generated cases ({verdict.records_compared} output records), seed{" "}
            {verdict.seed}.
          </p>
        </>
      ) : (
        <>
          <h2>Restless: the port diverges</h2>
          {verdict.error ? (
            <p>{verdict.error}</p>
          ) : (
            <p>
              Found after {verdict.cases_run} cases (seed {verdict.seed}) and shrunk to the smallest input that still
              shows the difference. Original: {cx?.old}. Port: {cx?.new}.
            </p>
          )}
          {cx && (
            <div className="cx">
              <h3>Where they disagree</h3>
              <table>
                <thead>
                  <tr>
                    <th scope="col">Output</th>
                    <th scope="col">Original COBOL</th>
                    <th scope="col">Port</th>
                  </tr>
                </thead>
                <tbody>
                  {cx.mismatches.map((m, i) => (
                    <tr key={i}>
                      <th scope="row">
                        <code>{m.kind === "value" ? `${m.file}[${m.record}].${m.field}` : `${m.kind} ${m.file ?? ""}`}</code>
                      </th>
                      <td className="old">{m.old}</td>
                      <td className="new">{m.new}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <h3>The minimal input</h3>
              {Object.entries(cx.inputs).map(([file, records]) => (
                <details key={file} open={records.length <= 2}>
                  <summary>
                    {file}: {records.length} record{records.length === 1 ? "" : "s"}
                  </summary>
                  {records.map((r, i) => (
                    <dl key={i} className="record">
                      {nonBlank(r).map(([k, v]) => (
                        <div key={k}>
                          <dt>{k}</dt>
                          <dd>{v.trim()}</dd>
                        </div>
                      ))}
                      {nonBlank(r).length === 0 && <div className="muted">all blank or zero</div>}
                    </dl>
                  ))}
                </details>
              ))}
            </div>
          )}
        </>
      )}
      {jobId && (
        <p className="cert-links">
          <a className="button button--ghost" href={`/api/jobs/${jobId}/certificate?format=html`} target="_blank" rel="noreferrer">
            {verdict.equivalent ? "Open the Certificate of Resurrection" : "Open the death certificate"}
          </a>
          <a className="button button--ghost" href={`/api/jobs/${jobId}/certificate?format=md`}>
            Download as Markdown
          </a>
        </p>
      )}
    </section>
  );
}
