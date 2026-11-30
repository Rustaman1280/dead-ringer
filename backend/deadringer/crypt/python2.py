"""Python 2.7 crypt: run an abandoned Python 2 module, unchanged, under a real Python 2.7.

The legacy module and a small driver are copied into a fresh work directory and run with the
same sandbox as every other crypt. The driver reads `INPUT` (JSON lines), calls the module and
writes `OUTPUT` (JSON lines).

Where Python 2.7 comes from, in order:
1. `RINGER_PYTHON2`, a path to a python2.7 binary
2. `python2.7` on PATH (the Docker image copies it from the official python:2.7 image)
3. a user-local copy in ~/.local/opt/python2 (bin/python2.7, lib/python2.7,
   lib/libpython2.7.so.1.0), run with PYTHONHOME and LD_LIBRARY_PATH
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Mapping, Sequence
from pathlib import Path

from deadringer.crypt.command import CommandCrypt

USER_LOCAL = Path.home() / ".local" / "opt" / "python2"


def find_python2() -> tuple[str, dict[str, str]] | None:
    """(binary, extra environment) for a working Python 2.7, or None."""
    explicit = os.environ.get("RINGER_PYTHON2")
    if explicit:
        return explicit, {}
    on_path = shutil.which("python2.7")
    if on_path:
        return on_path, {}
    local = USER_LOCAL / "bin" / "python2.7"
    if local.exists():
        return str(local), {
            "PYTHONHOME": str(USER_LOCAL),
            "LD_LIBRARY_PATH": str(USER_LOCAL / "lib"),
        }
    return None


def python2_crypt(
    module: Path,
    driver: Path,
    *,
    outputs: Sequence[str],
    env: Mapping[str, str] | None = None,
    timeout_s: float = 10.0,
) -> CommandCrypt:
    found = find_python2()
    if found is None:
        raise FileNotFoundError(
            "Python 2.7 not found: set RINGER_PYTHON2 or install it (see crypt/python2.py)"
        )
    binary, extra = found
    module = Path(module)
    return CommandCrypt(
        f"python2:{module.stem}",
        # -E ignores PYTHON* variables from outside, -s skips user site-packages,
        # -W ignore silences the module's own "removed in Python 3" warning on stderr.
        [binary, "-s", "-W", "ignore", "driver.py"],
        outputs=outputs,
        env={**(env or {}), **extra},
        timeout_s=timeout_s,
        files={module.name: module.read_bytes(), "driver.py": Path(driver).read_bytes()},
    )
