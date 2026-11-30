#!/usr/bin/env python3
"""Kiro hook: when a port file is saved, run a quick Witness check against its corpse.

Reads the hook event JSON on stdin, finds the saved path, and if it is a port
(`corpses/<name>/port/*.py` or `crew-runs/<name>/round-*/port.py`) runs
`ringer verify` with a small number of cases. Prints one line; never blocks the save.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PORT = re.compile(r"(?:corpses/([\w-]+)/port/[\w-]+\.py|crew-runs/([\w-]+)/round-\d+/port\.py)$")


def saved_path(event: dict) -> str:
    for key in ("file_path", "filePath", "path", "file"):
        value = event.get(key) or event.get("tool_input", {}).get(key)
        if isinstance(value, str):
            return value
    return ""


def main() -> int:
    try:
        event = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        event = {}
    path = saved_path(event) or (sys.argv[1] if len(sys.argv) > 1 else "")
    rel = Path(path).resolve()
    try:
        rel = rel.relative_to(REPO)
    except ValueError:
        return 0
    m = PORT.search(rel.as_posix())
    if not m:
        return 0
    corpse = m.group(1) or m.group(2)
    proc = subprocess.run(
        ["uv", "run", "-q", "ringer", "verify", f"../corpses/{corpse}", "--port", f"../{rel}",
         "--cases", "40", "--json"],
        cwd=REPO / "backend", capture_output=True, text=True, timeout=300, check=False,
    )
    try:
        v = json.loads(proc.stdout.strip().splitlines()[-1])["verdict"]
    except (IndexError, KeyError, json.JSONDecodeError):
        print(f"Witness could not run on {rel}: {proc.stderr.strip()[-300:]}")
        return 0
    if v["equivalent"]:
        print(f"Witness: {rel} is a dead ringer on {v['cases_run']} quick cases (seed 0).")
    else:
        m0 = (v.get("counterexample") or {}).get("mismatches", [{}])[0]
        where = f"{m0.get('file')}[{m0.get('record')}].{m0.get('field')}"
        print(
            f"Witness: {rel} DIVERGES at {where}: original={m0.get('old')} port={m0.get('new')}. "
            f"Run `ringer verify corpses/{corpse} --port {rel}` for the full counterexample."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
