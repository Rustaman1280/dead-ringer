import type { Layout, Verdict } from "../api";

export type StoneState = "buried" | "stirring" | "risen" | "uneasy" | "restless";

export type Stone = {
  id: string; // FILE.FIELD
  file: string;
  field: string;
  pic: string;
  compared: number;
  mismatched: number;
  state: StoneState;
};

/** One tombstone per output field. A field rises when every comparison of it matched and
 *  the whole verdict is a dead ringer. */
export function stonesFor(layouts: Layout[], verdict: Verdict | null, running: boolean): Stone[] {
  return layouts.flatMap((layout) =>
    layout.fields
      .filter((f) => !f.filler)
      .map((f) => {
        const id = `${layout.name}.${f.name}`;
        const stat = verdict?.fields[id] ?? { compared: 0, mismatched: 0 };
        let state: StoneState = running ? "stirring" : "buried";
        if (verdict) {
          if (stat.mismatched > 0) state = "restless";
          else if (verdict.equivalent && stat.compared > 0) state = "risen";
          else state = "uneasy";
        }
        return { id, file: layout.name, field: f.name, pic: f.pic, ...stat, state };
      }),
  );
}

const EPITAPH: Record<StoneState, string> = {
  buried: "awaiting the witness",
  stirring: "the witness is watching",
  risen: "every comparison matched",
  uneasy: "unproven",
  restless: "the port disagrees",
};

const RIP: Record<StoneState, string> = {
  buried: "R.I.P.",
  stirring: "R.I.P.",
  risen: "RISEN",
  uneasy: "R.I.P.",
  restless: "RESTLESS",
};

export function Graveyard({ stones, casesRun }: { stones: Stone[]; casesRun: number }) {
  const files = [...new Set(stones.map((s) => s.file))];
  const risen = stones.filter((s) => s.state === "risen").length;
  return (
    <section className="graveyard" aria-labelledby="plots-title">
      <div className="section-head">
        <p className="kicker">The graveyard</p>
        <h2 id="plots-title">One tombstone for every output field</h2>
        <p className="sub">
          A tombstone rises when the port matched the original code on every comparison of that field, and cracks
          when they disagree. {risen > 0 && <strong>{risen} of {stones.length} have risen.</strong>}
        </p>
      </div>
      {files.map((file) => (
        <div key={file} className="plot">
          <h3 className="plot__title">
            <span className="mono">{file}</span> <span className="muted">output file</span>
          </h3>
          <ul className="stones">
            {stones
              .filter((s) => s.file === file)
              .map((s, i) => (
                <li
                  key={s.id}
                  className={`stone stone--${s.state}`}
                  style={{ animationDelay: `${(i % 14) * 60}ms` }}
                  aria-label={`${s.field}: ${EPITAPH[s.state]}${s.compared ? `, ${s.compared} comparisons, ${s.mismatched} mismatches` : ""}`}
                >
                  <span className="stone__rip" aria-hidden="true">
                    {RIP[s.state]}
                  </span>
                  <span className="stone__name">{s.field}</span>
                  <span className="stone__pic">{s.pic}</span>
                  <span className="stone__count">
                    {s.compared > 0 ? `${s.compared - s.mismatched}/${s.compared}` : s.state === "stirring" ? `${casesRun}…` : "·"}
                  </span>
                </li>
              ))}
          </ul>
        </div>
      ))}
    </section>
  );
}
