#!/usr/bin/env python3
"""Install the Dead Ringer crew as user-level Kiro agents (~/.kiro/agents).

Why: Kiro Crew treats agents that exist only in a project checkout as untrusted and strips
their `mcpServers`, so the conductor would get no work ledger and no dispatch. A user-level copy
of the same spec is trusted. This script makes that copy from `.kiro/agents/` (the source of
truth, kept in the repo) and fixes the two machine-specific parts:

- `prompt` becomes an absolute file:// path into this checkout's `.kiro/agents/prompts/`
- the `kirocrew` MCP servers use the absolute path of your kirocrew install

Usage:  python3 scripts/install-crew-agents.py            install or update
        python3 scripts/install-crew-agents.py --remove   remove the copies again
Re-run it after editing anything in .kiro/agents/.
"""

import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO / ".kiro" / "agents"
TARGET = Path.home() / ".kiro" / "agents"
AGENTS = ["ringer-conductor", "archaeologist", "exorcist", "witness"]
STATE = Path.home() / ".kiro" / "dead-ringer-agents.json"  # outside agents/: not a spec


def kirocrew_path() -> str:
    found = shutil.which("kirocrew")
    if found:
        return str(Path(found).resolve())
    default = Path.home() / ".kiro" / "crew-venv" / "bin" / "kirocrew"
    if default.exists():
        return str(default)
    sys.exit("kirocrew not found: install Kiro Crew first")


def install() -> None:
    exe = kirocrew_path()
    TARGET.mkdir(parents=True, exist_ok=True)
    installed = []
    for name in AGENTS:
        spec = json.loads((SOURCE / f"{name}.json").read_text())
        dest = TARGET / f"{name}.json"
        if dest.exists() and name not in _previously_installed():
            sys.exit(f"{dest} exists and was not installed by this script; not overwriting it")
        prompt = spec.get("prompt", "")
        if prompt.startswith("file://./"):
            spec["prompt"] = (SOURCE / prompt.removeprefix("file://./")).resolve().as_uri()
        for server, entry in spec.get("mcpServers", {}).items():
            if server.startswith("kirocrew-"):
                sub = "mcp-" + server.removeprefix("kirocrew-")
                spec["mcpServers"][server] = {"command": exe, "args": [sub]}
        spec.pop("kiroUpgrade", None)
        dest.write_text(json.dumps(spec, indent=2) + "\n")
        installed.append(name)
        print(f"installed {dest}")
    STATE.write_text(json.dumps({"repo": str(REPO), "agents": installed}, indent=2))


def _previously_installed() -> list[str]:
    try:
        return json.loads(STATE.read_text())["agents"]
    except (FileNotFoundError, KeyError, json.JSONDecodeError):
        return []


def remove() -> None:
    for name in _previously_installed():
        dest = TARGET / f"{name}.json"
        if dest.exists():
            dest.unlink()
            print(f"removed {dest}")
    STATE.unlink(missing_ok=True)


if __name__ == "__main__":
    remove() if "--remove" in sys.argv else install()
