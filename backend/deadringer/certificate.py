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
body{{background:#0b0d12;color:#e8e4d8;font-family:Georgia,serif;margin:0;padding:3rem 1rem}}
main{{max-width:760px;margin:auto;border:2px solid #7dffb0;border-radius:14px;padding:2.5rem;
background:#141821;box-shadow:0 0 40px rgba(125,255,176,.15)}}
h1{{color:#7dffb0;letter-spacing:.06em;margin:0}} .seal{{float:right;border:3px double #7dffb0;
border-radius:50%;padding:1.1rem .8rem;color:#7dffb0;font-weight:bold;transform:rotate(-12deg)}}
.restless h1,.restless .seal{{color:#ff9b54;border-color:#ff9b54}}
table{{border-collapse:collapse;width:100%;margin:1rem 0}} td,th{{border-bottom:1px solid #2c3242;
padding:.35rem .5rem;text-align:left}} code{{font-family:ui-monospace,monospace;font-size:.9em}}
.bad{{color:#ff9b54;font-weight:bold}} pre{{background:#0b0d12;padding:1rem;overflow:auto}}
@media print{{body{{background:#fff;color:#000}} main{{background:#fff;box-shadow:none}}}}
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
