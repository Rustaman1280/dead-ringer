import type { Verdict } from "../api";

function nonBlank(record: Record<string, string>): [string, string][] {
  return Object.entries(record).filter(([, v]) => v.trim() !== "" && !/^-?0+(\.0+)?$/.test(v.trim()));
}

/** The coroner's report: a certificate when the port has risen, a death certificate with the
 *  minimal counterexample when it is restless. */
export function VerdictPanel({ verdict, jobId, error }: { verdict: Verdict | null; jobId: string | null; error?: string }) {
  if (error && !verdict) {
    return (
      <article className="paper paper--restless" aria-live="polite">
        <div className="stamp">FAILED</div>
        <h3>The ritual failed</h3>
        <p>{error}</p>
      </article>
    );
  }
  if (!verdict) {
    return (
      <article className="paper paper--empty">
        <h3>No verdict yet</h3>
        <p>Summon the Witness. The report appears here: a certificate, or the smallest input that proves the port wrong.</p>
      </article>
    );
  }
  const cx = verdict.counterexample;
  return (
    <article className={`paper ${verdict.equivalent ? "paper--risen" : "paper--restless"}`} aria-live="polite">
      <div className="stamp">{verdict.equivalent ? "RISEN" : "RESTLESS"}</div>
      {verdict.equivalent ? (
        <>
          <h3>Risen: a dead ringer</h3>
          <p className="paper__meta">
            {verdict.new} vs {verdict.old} · seed {verdict.seed}
          </p>
          <p>
            <strong>{verdict.new}</strong> matched <strong>{verdict.old}</strong> on every output field across{" "}
            <strong>{verdict.cases_run}</strong> generated cases ({verdict.records_compared} output records).
          </p>
        </>
      ) : (
        <>
          <h3>Restless: the port diverges</h3>
          <p className="paper__meta">
            {verdict.new} vs {verdict.old} · found after {verdict.cases_run} cases · seed {verdict.seed}
          </p>
          {verdict.error ? (
            <p>{verdict.error}</p>
          ) : (
            <p>
              Shrunk to the smallest input that still shows the difference. Original: {cx?.old}. Port: {cx?.new}.
            </p>
          )}
          {cx && (
            <div className="cx">
              <h4>Where they disagree</h4>
              <table>
                <thead>
                  <tr>
                    <th scope="col">Output</th>
                    <th scope="col">Original</th>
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
              <h4>The minimal input</h4>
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
        <p className="paper__links">
          <a href={`/api/jobs/${jobId}/certificate?format=html`} target="_blank" rel="noreferrer">
            {verdict.equivalent ? "Open the Certificate of Resurrection" : "Open the death certificate"}
          </a>
          <a href={`/api/jobs/${jobId}/certificate?format=md`}>Download as Markdown</a>
        </p>
      )}
    </article>
  );
}
