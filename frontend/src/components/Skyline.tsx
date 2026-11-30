/** Graveyard silhouette for the hero: hills, headstones, crosses, an iron fence and fog. */
export function Skyline() {
  const fence = Array.from({ length: 60 }, (_, i) => i * 20 + 6);
  return (
    <svg className="skyline" viewBox="0 0 1200 220" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
      <defs>
        <linearGradient id="sk-stone" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#1b2130" />
          <stop offset="1" stopColor="#0a0c12" />
        </linearGradient>
        <linearGradient id="sk-fog" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="rgba(200,215,235,0)" />
          <stop offset="1" stopColor="rgba(200,215,235,0.10)" />
        </linearGradient>
      </defs>
      <path d="M0 150 Q 180 110 360 138 T 720 128 T 1200 120 V220 H0Z" fill="#0d111a" />
      <g fill="url(#sk-stone)">
        <path d="M70 170 v-46 a26 26 0 0 1 52 0 v46z" />
        <rect x="168" y="96" width="10" height="74" />
        <rect x="152" y="112" width="42" height="10" />
        <path d="M232 174 v-62 a32 32 0 0 1 64 0 v62z" />
        <path d="M352 168 v-34 a19 19 0 0 1 38 0 v34z" />
        <rect x="452" y="128" width="46" height="44" rx="4" />
        <path d="M700 172 v-56 a28 28 0 0 1 56 0 v56z" />
        <rect x="820" y="86" width="12" height="86" />
        <rect x="802" y="104" width="48" height="11" />
        <path d="M912 170 v-40 a22 22 0 0 1 44 0 v40z" />
        <path d="M1032 174 v-58 a30 30 0 0 1 60 0 v58z" />
        <path d="M560 150 L590 112 L620 150 Z" />
        <rect x="568" y="150" width="44" height="22" />
      </g>
      <g stroke="#1a2030" strokeWidth="3" strokeLinecap="round">
        <line x1="0" y1="196" x2="1200" y2="196" />
        <line x1="0" y1="170" x2="1200" y2="170" />
        {fence.map((x) => (
          <line key={x} x1={x} y1="204" x2={x} y2="160" />
        ))}
      </g>
      <g fill="#1a2030">
        {fence.map((x) => (
          <path key={x} d={`M${x - 4} 162 L${x} 152 L${x + 4} 162 Z`} />
        ))}
      </g>
      <rect className="skyline__fog" x="-200" y="130" width="1600" height="90" fill="url(#sk-fog)" />
    </svg>
  );
}
