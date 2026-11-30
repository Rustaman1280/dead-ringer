import type { ReactNode } from "react";

const COBOL_KEYWORDS =
  /\b(IDENTIFICATION|PROGRAM-ID|ENVIRONMENT|DATA|PROCEDURE|DIVISION|SECTION|SELECT|ASSIGN|ORGANIZATION|INDEXED|SEQUENTIAL|RECORD|KEY|FD|PIC|VALUE|MOVE|COMPUTE|ADD|TO|PERFORM|UNTIL|IF|ELSE|END-IF|END-PERFORM|READ|WRITE|REWRITE|OPEN|CLOSE|INPUT|OUTPUT|I-O|DISPLAY|CALL|USING|STRING|DELIMITED|INTO|GOBACK|STOP|RUN|EXIT|INVALID|NOT|AT|END|COPY|OR|AND)\b/;
const PY_KEYWORDS =
  /\b(def|return|if|elif|else|for|in|while|import|from|as|with|open|not|and|or|is|None|True|False|lambda|try|except|raise|class|assert)\b/;

type Lang = "cobol" | "python";

function highlightLine(line: string, lang: Lang): ReactNode[] {
  if (lang === "cobol" && line.length > 6 && (line[6] === "*" || line[6] === "/")) {
    return [<span key="c" className="tok-comment">{line}</span>];
  }
  const out: ReactNode[] = [];
  const kw = lang === "cobol" ? COBOL_KEYWORDS : PY_KEYWORDS;
  const pattern = new RegExp(
    `(${lang === "python" ? "#.*$|" : ""}"[^"]*"|'[^']*'|${kw.source}|\\b\\d[\\d.]*\\b)`,
    "g",
  );
  let last = 0;
  for (const m of line.matchAll(pattern)) {
    const i = m.index ?? 0;
    if (i > last) out.push(line.slice(last, i));
    const tok = m[0];
    const cls = tok.startsWith("#")
      ? "tok-comment"
      : tok.startsWith('"') || tok.startsWith("'")
        ? "tok-string"
        : /^\d/.test(tok)
          ? "tok-number"
          : "tok-keyword";
    out.push(
      <span key={i} className={cls}>
        {tok}
      </span>,
    );
    last = i + tok.length;
  }
  if (last < line.length) out.push(line.slice(last));
  return out;
}

export function Code({ source, lang, label }: { source: string; lang: Lang; label: string }) {
  const lines = source.replace(/\s+$/, "").split("\n");
  return (
    <figure className="code">
      <figcaption>{label}</figcaption>
      <pre tabIndex={0} aria-label={label}>
        <code>
          {lines.map((line, n) => (
            <span key={n} className={`line ${lang === "cobol" && /^.{7}[0-9A-Z][0-9A-Z-]*\.\s*$/.test(line) ? "line--para" : ""}`}>
              <span className="ln" aria-hidden="true">
                {n + 1}
              </span>
              {highlightLine(lang === "cobol" ? line.slice(0, 72) : line, lang)}
              {"\n"}
            </span>
          ))}
        </code>
      </pre>
    </figure>
  );
}

export function SideBySide({
  cobol,
  port,
  portLabel,
  lang = "cobol",
  originalLabel = "Original COBOL (unchanged source)",
}: {
  cobol: string;
  port: string;
  portLabel: string;
  lang?: Lang;
  originalLabel?: string;
}) {
  return (
    <section className="side-by-side" aria-labelledby="code-title">
      <h2 id="code-title">The dead and its ringer</h2>
      <div className="split">
        <Code source={cobol} lang={lang} label={originalLabel} />
        <Code source={port} lang="python" label={portLabel} />
      </div>
    </section>
  );
}
