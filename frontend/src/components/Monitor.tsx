import type { JobState } from "../api";

type Mode = "idle" | "beating" | "risen" | "restless";

function modeOf(state: JobState | null): Mode {
  if (!state) return "idle";
  if (state === "risen") return "risen";
  if (state === "restless" || state === "failed") return "restless";
  return "beating";
}

const BEAT = "l40 0 l10 0 l8 -26 l10 48 l8 -22 l40 0";

/** A heart monitor: flat while idle, beating while the Witness runs, steady when the port has
 *  risen, and a broken flatline when it is restless. */
export function Monitor({
  state,
  label,
  detail,
}: {
  state: JobState | null;
  label: string;
  detail: string;
}) {
  const mode = modeOf(state);
  const beats = mode === "idle" || mode === "restless" ? "" : Array.from({ length: 10 }, () => BEAT).join(" ");
  const path =
    mode === "restless"
      ? "M0 40 l180 0 l10 0 l8 -26 l10 48 l8 -22 l20 0 m30 0 l1000 0"
      : mode === "idle"
        ? "M0 40 l1300 0"
        : `M0 40 ${beats}`;
  return (
    <div className={`monitor monitor--${mode}`}>
      <div className="monitor__row">
        <span>{label}</span>
        <span>{detail}</span>
      </div>
      <svg viewBox="0 0 600 70" preserveAspectRatio="none" aria-hidden="true">
        <g className="monitor__grid">
          {Array.from({ length: 13 }, (_, i) => (
            <line key={i} x1={i * 50} y1="0" x2={i * 50} y2="70" />
          ))}
          {Array.from({ length: 4 }, (_, i) => (
            <line key={i} x1="0" y1={i * 20 + 5} x2="600" y2={i * 20 + 5} />
          ))}
        </g>
        <g className="monitor__trace">
          <path d={path} />
        </g>
      </svg>
    </div>
  );
}
