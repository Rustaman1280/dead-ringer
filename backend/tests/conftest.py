from pathlib import Path

import pytest

from deadringer.crypt.cobol import find_cobc

FIXTURES = Path(__file__).parent / "fixtures"
REPO = Path(__file__).resolve().parents[2]

requires_cobc = pytest.mark.skipif(find_cobc() is None, reason="GnuCOBOL (cobc) not installed")


@pytest.fixture
def cobol_fixture():
    return lambda name: FIXTURES / "cobol" / name


@pytest.fixture(autouse=True)
def _isolated_cache(tmp_path_factory, monkeypatch):
    monkeypatch.setenv("RINGER_CACHE_DIR", str(tmp_path_factory.getbasetemp() / "cobc-cache"))
