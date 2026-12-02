import type { Layout, Verdict } from "../api";

export type FieldState = "pending" | "running" | "match" | "unproven" | "differs";

export type FieldRow = {
  id: string; // FILE.FIELD
  file: string;
  field: string;
  pic: string;
  compared: number;
  mismatched: number;
  state: FieldState;
};

/** One row per output field. A field is a match only when every comparison of it matched and
 *  the whole verdict is equivalent. */
export function fieldRows(layouts: Layout[], verdict: Verdict | null, running: boolean): FieldRow[] {
  return layouts.flatMap((layout) =>
    layout.fields
      .filter((f) => !f.filler)
      .map((f) => {
        const id = `${layout.name}.${f.name}`;
        const stat = verdict?.fields[id] ?? { compared: 0, mismatched: 0 };
        let state: FieldState = running ? "running" : "pending";
        if (verdict) {
          if (stat.mismatched > 0) state = "differs";
          else if (verdict.equivalent && stat.compared > 0) state = "match";
          else state = "unproven";
        }
        return { id, file: layout.name, field: f.name, pic: f.pic, ...stat, state };
      }),
  );
}

const LABEL: Record<FieldState, string> = {
  pending: "Not run",
  running: "Comparing",
  match: "Match",
  unproven: "No difference",
  differs: "Differs",
};

const fmt = new Intl.NumberFormat("en-US");

export function Ledger({ rows }: { rows: FieldRow[] }) {
  const files = [...new Set(rows.map((r) => r.file))];
  const matched = rows.filter((r) => r.state === "match").length;
  const differs = rows.filter((r) => r.state === "differs").length;
  return (
    <div className="ledger">
      <p className="ledger__summary" aria-live="polite">
        {differs > 0
          ? `${differs} of ${rows.length} output fields differ from the original.`
          : matched > 0
            ? `All ${rows.length} output fields match the original.`
            : `${rows.length} output fields will be compared.`}
      </p>
      {files.map((file) => (
        <table key={file} className="ledger__table">
          <caption>
            <span translate="no">{file}</span> output file
          </caption>
          <thead>
            <tr>
              <th scope="col">Field</th>
              <th scope="col">Picture</th>
              <th scope="col" className="num">
                Compared
              </th>
              <th scope="col" className="num">
                Differences
              </th>
              <th scope="col">Result</th>
            </tr>
          </thead>
          <tbody>
            {rows
              .filter((r) => r.file === file)
              .map((r) => (
                <tr key={r.id} className={`row row--${r.state}`}>
                  <th scope="row" translate="no">
                    {r.field}
                  </th>
                  <td translate="no">{r.pic}</td>
                  <td className="num">{r.compared ? fmt.format(r.compared) : "–"}</td>
                  <td className="num">{r.compared ? fmt.format(r.mismatched) : "–"}</td>
                  <td>
                    <span className={`result result--${r.state}`}>{LABEL[r.state]}</span>
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      ))}
    </div>
  );
}
