import type { Verdict } from "../api";
import parchment from "../assets/certificate-parchment.webp";

const fmt = new Intl.NumberFormat("en-US");

function nonBlank(record: Record<string, string>): [string, string][] {
  return Object.entries(record).filter(([, v]) => v.trim() !== "" && !/^-?0+(\.0+)?$/.test(v.trim()));
}

/** The verdict: a certificate when equivalent, the minimal counterexample when not. */
export function VerdictPanel({
  verdict,
  jobId,
  error,
  hashes,
}: {
  verdict: Verdict | null;
  jobId: string | null;
  error?: string;
  hashes?: { legacy?: string | null; port?: string | null };
}) {
  if (error && !verdict) {
    return (
      <div className="verdict verdict--differs" role="alert">
        <span className="stamp stamp--restless" aria-hidden="true">
          Failed
        </span>
        <div>
          <h3>The run did not finish</h3>
          <p>{error}</p>
        </div>
      </div>
    );
  }
  if (!verdict) {
    return (
      <div className="verdict verdict--empty">
        <div>
          <h3>No verdict yet</h3>
          <p>Run the Witness to compare the port with the original.</p>
        </div>
      </div>
    );
  }
  const cx = verdict.counterexample;
  const ok = verdict.equivalent;
  return (
    <div className={`verdict ${ok ? "verdict--match" : "verdict--differs"}`}>
      <span className={`stamp ${ok ? "stamp--risen" : "stamp--restless"}`} aria-hidden="true">
        {ok ? "Risen" : "Restless"}
      </span>
      <div className="verdict__body">
        <h3>{ok ? "Risen: the port is equivalent" : "Restless: the port differs"}</h3>
        <p>
          {ok ? (
            <>
              <span translate="no">{verdict.new}</span> matched <span translate="no">{verdict.old}</span> on every output
              field across {fmt.format(verdict.cases_run)} generated cases ({fmt.format(verdict.records_compared)} output
              records), seed {verdict.seed}.
            </>
          ) : verdict.error ? (
            verdict.error
          ) : (
            <>
              Found after {fmt.format(verdict.cases_run)} cases (seed {verdict.seed}) and shrunk to the smallest input that
              still shows the difference.{cx && cx.old !== cx.new ? ` Original: ${cx.old}. Port: ${cx.new}.` : ""}
            </>
          )}
        </p>

        {cx && (
          <>
            <table className="diff">
              <caption>Where they differ</caption>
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
                    <th scope="row" translate="no">
                      {m.kind === "value" ? `${m.file}[${m.record}].${m.field}` : `${m.kind} ${m.file ?? ""}`}
                    </th>
                    <td className="diff__old">{m.old}</td>
                    <td className="diff__new">{m.new}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <details className="minimal">
              <summary>
                Minimal input:{" "}
                {Object.entries(cx.inputs)
                  .map(([f, rs]) => `${rs.length} ${f}`)
                  .join(", ")}
              </summary>
              {Object.entries(cx.inputs).map(([file, records]) => (
                <div key={file} className="minimal__file">
                  <h4 translate="no">{file}</h4>
                  {records.map((r, i) => (
                    <dl key={i}>
                      {nonBlank(r).map(([k, v]) => (
                        <div key={k}>
                          <dt translate="no">{k}</dt>
                          <dd>{v.trim()}</dd>
                        </div>
                      ))}
                      {nonBlank(r).length === 0 && <p>All fields blank or zero.</p>}
                    </dl>
                  ))}
                </div>
              ))}
            </details>
          </>
        )}

        {jobId && (
          <div className={`certificate ${ok ? "certificate--risen" : "certificate--restless"}`}>
            {ok && <img className="certificate__bg" src={parchment} alt="" aria-hidden="true" />}
            <div className="certificate__inner">
              <p className="certificate__kicker">{ok ? "Certificate of Resurrection" : "Death Certificate"}</p>
              <dl className="certificate__facts">
                <div>
                  <dt>Legacy program</dt>
                  <dd translate="no">{verdict.old}</dd>
                </div>
                {hashes?.legacy && (
                  <div>
                    <dt>sha256</dt>
                    <dd className="certificate__hash" translate="no">
                      {hashes.legacy}
                    </dd>
                  </div>
                )}
                <div>
                  <dt>Port</dt>
                  <dd translate="no">{verdict.new}</dd>
                </div>
                {hashes?.port && (
                  <div>
                    <dt>sha256</dt>
                    <dd className="certificate__hash" translate="no">
                      {hashes.port}
                    </dd>
                  </div>
                )}
                <div>
                  <dt>Cases · records · seed</dt>
                  <dd>
                    {fmt.format(verdict.cases_run)} · {fmt.format(verdict.records_compared)} · {verdict.seed}
                  </dd>
                </div>
              </dl>
              <p className="verdict__links">
                <a href={`/api/jobs/${jobId}/certificate?format=html`} target="_blank" rel="noreferrer">
                  {ok ? "Open the Certificate" : "Open the Report"}
                </a>
                <a href={`/api/jobs/${jobId}/certificate?format=md`}>Download as Markdown</a>
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
