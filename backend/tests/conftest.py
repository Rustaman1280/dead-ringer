import os
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"

# Developer machines without root can use a user-local GnuCOBOL
# (scripts/install-gnucobol-user.sh). CI and Docker have cobc on PATH.
_user_cobol = Path.home() / ".local" / "opt" / "gnucobol"
if "RINGER_GNUCOBOL_HOME" not in os.environ and (_user_cobol / "usr" / "bin" / "cobc").exists():
    os.environ["RINGER_GNUCOBOL_HOME"] = str(_user_cobol)

from deadringer.crypt.cobol import find_cobc  # noqa: E402

requires_cobc = pytest.mark.skipif(find_cobc() is None, reason="GnuCOBOL (cobc) not installed")


@pytest.fixture
def cobol_fixture():
    return lambda name: FIXTURES / "cobol" / name


@pytest.fixture(autouse=True)
def _isolated_cache(tmp_path_factory, monkeypatch):
    monkeypatch.setenv("RINGER_CACHE_DIR", str(tmp_path_factory.getbasetemp() / "cobc-cache"))
