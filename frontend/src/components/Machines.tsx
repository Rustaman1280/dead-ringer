const fmt = new Intl.NumberFormat("en-US");

export type MachineState = "idle" | "running" | "risen" | "restless" | "failed";

function Lights({ count, tone }: { count: number; tone: "amber" | "green" }) {
  return (
    <span className={`lights lights--${tone}`} aria-hidden="true">
      {Array.from({ length: count }, (_, i) => (
        <i key={i} style={{ animationDelay: `${(i * 0.37) % 2.4}s` }} />
      ))}
    </span>
  );
}

/** The two programs face to face: the original machine and its ringer, with the
 *  generated cases streaming between them. Pure CSS motion; state drives the glow. */
export function Machines({
  originalName,
  originalRuntime,
  program,
  portName,
  portLabel,
  casesRun,
  total,
  records,
  state,
  duel,
}: {
  originalName: string;
  originalRuntime: string;
  program: string;
  portName: string;
  portLabel: string;
  casesRun: number;
  total: number;
  records: number;
  state: MachineState;
  duel: boolean;
}) {
  return (
    <div className={`machines machines--${state}`}>
      <div className="machine machine--original">
        <span className="machine__chip">
          {originalName} · Original
        </span>
        <span className="machine__program" translate="no">
          {program}
        </span>
        <Lights count={12} tone="amber" />
        <span className="machine__runtime">runs unchanged under {originalRuntime}</span>
      </div>

      <div className="flow" aria-hidden="true">
        <span className="flow__line" />
        <span className="flow__dots">
          <i />
          <i />
          <i />
          <i />
          <i />
        </span>
        <span className="flow__count">
          <b>{fmt.format(casesRun)}</b> / {fmt.format(total)}
          <small>cases · {fmt.format(records)} records</small>
        </span>
      </div>

      <div className="machine machine--port">
        <span className="machine__chip">The port</span>
        <span className="machine__program" translate="no">
          {portName || "—"}
        </span>
        <Lights count={12} tone="green" />
        <span className="machine__runtime">{portLabel}, Python 3</span>
      </div>

      {duel && (
        <p className="duel" aria-hidden="true">
          <span className="duel__expr">
            fix(2.675, 2) → <b className="duel__old">2.68</b>
          </span>
          <span className="duel__vs">vs</span>
          <span className="duel__expr">
            modern Python → <b className="duel__new">2.67</b>
          </span>
        </p>
      )}
    </div>
  );
}
