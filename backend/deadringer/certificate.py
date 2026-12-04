"""Certificate of Resurrection: a self-contained record of what was proven and how to
reproduce it."""

from __future__ import annotations

import html
import time
from typing import Any

from deadringer import __version__
from deadringer.corpse import Corpse
from deadringer.jobs import Job


def _facts(job: Job, corpse: Corpse) -> dict[str, Any]:
    result = job.result or {}
    v = result.get("verdict") or {}
    port = job.params.get("port") or (corpse.port.stem if corpse.port else "port")
    repro = (
        f"ringer verify corpses/{corpse.name} "
        f"--seed {v.get('seed', 0)} --cases {v.get('cases_run', 0)}"
    )
    if job.kind == "witness" and job.params.get("port"):
        repro += f" --port corpses/{corpse.name}/port/{port}.py"
    return {
        "risen": job.state == "risen",
        "verdict": v,
        "legacy": v.get("old", corpse.program_source.stem),
        "port": v.get("new", port),
        "legacy_sha": result.get("legacy_sha"),
        "port_sha": result.get("port_sha"),
        "issued": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(job.finished or time.time())),
        "repro": repro,
    }


def render_markdown(job: Job, corpse: Corpse) -> str:
    f = _facts(job, corpse)
    v = f["verdict"]
    title = "Certificate of Resurrection" if f["risen"] else "Death Certificate (still restless)"
    lines = [
        f"# {title}",
        "",
        f"**{corpse.title}**",
        "",
        "| | |",
        "|---|---|",
        f"| Legacy program | `{f['legacy']}` (sha256 `{f['legacy_sha']}`) |",
        f"| Port | `{f['port']}` (sha256 `{f['port_sha']}`) |",
        f"| Verdict | {'dead ringer: no divergence found' if f['risen'] else 'diverges'} |",
        f"| Generated cases | {v.get('cases_run', 0)} |",
        f"| Output records compared | {v.get('records_compared', 0)} |",
        f"| Seed | {v.get('seed', 0)} |",
        f"| Network isolation | {v.get('isolation', 'none')} |",
        f"| Job | `{job.id}` ({job.kind}), issued {f['issued']} |",
        f"| Tool | Dead Ringer {__version__} |",
        "",
        "## Fields compared",
        "",
        "| Field | Comparisons | Mismatches |",
        "|---|---:|---:|",
    ]
    for name, st in (v.get("fields") or {}).items():
        lines.append(f"| `{name}` | {st['compared']} | {st['mismatched']} |")
    cx = v.get("counterexample")
    if cx:
        lines += ["", "## Minimal counterexample", ""]
        for m in cx["mismatches"]:
            where = (
                f"{m['file']}[{m['record']}].{m['field']}" if m["kind"] == "value" else m["kind"]
            )
            lines.append(f"- `{where}`: legacy `{m['old']}`, port `{m['new']}`")
    lines += [
        "",
        "## What this proves, and what it does not",
        "",
        "Both programs received the same generated input files and every output field was "
        "compared. This is strong evidence of equivalence on the input space the generator "
        "covers, not a formal proof for all possible inputs.",
        "",
        "## Reproduce",
        "",
        "```bash",
        f.get("repro", ""),
        "```",
        "",
    ]
    return "\n".join(lines)


def render_html(job: Job, corpse: Corpse) -> str:
    f = _facts(job, corpse)
    v = f["verdict"]
    e = html.escape
    rows = "".join(
        f"<tr><td><code>{e(n)}</code></td><td>{s['compared']}</td>"
        f"<td class='{'bad' if s['mismatched'] else ''}'>{s['mismatched']}</td></tr>"
        for n, s in (v.get("fields") or {}).items()
    )
    cx = v.get("counterexample")
    cx_html = ""
    if cx:
        items = "".join(
            f"<li><code>{e(str(m.get('file') or m['kind']))}"
            f"{'[' + str(m['record']) + '].' + e(m['field']) if m['kind'] == 'value' else ''}"
            f"</code>: legacy <b>{e(str(m['old']))}</b>, port <b>{e(str(m['new']))}</b></li>"
            for m in cx["mismatches"]
        )
        cx_html = f"<h2>Minimal counterexample</h2><ul>{items}</ul>"
    title = "Certificate of Resurrection" if f["risen"] else "Death Certificate"
    seal = "RISEN" if f["risen"] else "RESTLESS"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{title} · {e(corpse.title)}</title>
<style>
body{{background:#05080f;color:#2e2113;font-family:Georgia,'Times New Roman',serif;margin:0;padding:3rem 1rem;
background-image:radial-gradient(1px 1px at 18% 24%,rgba(207,224,255,.5) 50%,transparent 51%),
radial-gradient(1px 1px at 74% 12%,rgba(207,224,255,.4) 50%,transparent 51%),
radial-gradient(1.5px 1.5px at 88% 58%,rgba(207,224,255,.3) 50%,transparent 51%)}}
main{{max-width:760px;margin:auto;border:3px double #8a6a2f;border-radius:6px;padding:2.6rem 2.4rem;position:relative;
background:linear-gradient(160deg,#f3e7c8 0%,#ecd9ac 55%,#e2c98d 100%);color:#2e2113;
box-shadow:0 30px 80px -30px rgba(0,0,0,.9),0 0 60px -20px rgba(255,180,84,.35),inset 0 0 60px rgba(138,106,47,.25)}}
main::before{{content:"";position:absolute;inset:10px;border:1px solid rgba(138,106,47,.55);border-radius:4px;pointer-events:none}}
h1{{color:#5a3d14;letter-spacing:.08em;margin:0;font-variant:small-caps;font-size:1.9rem}}
.seal{{float:right;border:3px double #1d6b4a;border-radius:50%;width:92px;height:92px;display:flex;align-items:center;
justify-content:center;color:#1d6b4a;font-weight:bold;letter-spacing:.12em;transform:rotate(-12deg);
box-shadow:inset 0 0 14px rgba(29,107,74,.25);margin:0 0 1rem 1rem;text-align:center}}
.restless{{background:linear-gradient(160deg,#171019 0%,#120a10 60%,#0d0709 100%);color:#e9d5d5;border-color:#7a2b2b;
box-shadow:0 30px 80px -30px rgba(0,0,0,.9),0 0 60px -20px rgba(255,107,107,.35)}}
.restless::before{{border-color:rgba(255,107,107,.4)}}
.restless h1{{color:#ff8f8f}} .restless .seal{{color:#ff6b6b;border-color:#ff6b6b;box-shadow:inset 0 0 14px rgba(255,107,107,.3)}}
table{{border-collapse:collapse;width:100%;margin:1rem 0}} td,th{{border-bottom:1px solid rgba(138,106,47,.35);
padding:.4rem .5rem;text-align:left}} .restless td,.restless th{{border-bottom-color:rgba(255,107,107,.25)}}
code{{font-family:ui-monospace,monospace;font-size:.9em;word-break:break-all}}
.bad{{color:#b3261e;font-weight:bold}} .restless .bad{{color:#ff6b6b}}
pre{{background:rgba(46,33,19,.08);border:1px solid rgba(138,106,47,.35);border-radius:6px;padding:1rem;overflow:auto}}
.restless pre{{background:rgba(0,0,0,.4);border-color:rgba(255,107,107,.3)}}
small{{opacity:.8}}
@media print{{body{{background:#fff}} main{{box-shadow:none}}}}
</style></head>
<body><main class="{"risen" if f["risen"] else "restless"}">
<div class="seal">{seal}</div>
<h1>{title}</h1>
<p><em>{e(corpse.title)}</em></p>
<table>
<tr><td>Legacy program</td><td><code>{e(f["legacy"])}</code><br><small>sha256 {e(str(f["legacy_sha"]))}</small></td></tr>
<tr><td>Port</td><td><code>{e(f["port"])}</code><br><small>sha256 {e(str(f["port_sha"]))}</small></td></tr>
<tr><td>Generated cases</td><td>{v.get("cases_run", 0)}</td></tr>
<tr><td>Output records compared</td><td>{v.get("records_compared", 0)}</td></tr>
<tr><td>Seed</td><td>{v.get("seed", 0)}</td></tr>
<tr><td>Network isolation</td><td>{e(str(v.get("isolation", "none")))}</td></tr>
<tr><td>Issued</td><td>{e(f["issued"])} · job <code>{e(job.id)}</code> · Dead Ringer {__version__}</td></tr>
</table>
<h2>Fields compared</h2>
<table><tr><th>Field</th><th>Comparisons</th><th>Mismatches</th></tr>{rows}</table>
{cx_html}
<h2>Reproduce</h2><pre>{e(f["repro"])}</pre>
<p><small>Evidence of equivalence on the generated input space, not a formal proof for all
inputs.</small></p>
</main></body></html>"""
