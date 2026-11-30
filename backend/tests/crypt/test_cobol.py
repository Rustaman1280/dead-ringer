import sys
from decimal import Decimal

import pytest

from deadringer.crypt import CobolCrypt, CommandCrypt, CompileError, RunFailed, RunTimedOut
from deadringer.crypt.sandbox import network_isolation_available
from tests.conftest import requires_cobc


def _record(acct: str, balance: str, rate: str) -> str:
    b = int(Decimal(balance) * 100)
    r = int(Decimal(rate) * 10000)
    return f"{acct:<4}{b:09d}{r:05d}"


@requires_cobc
def test_interest_program_produces_known_output(cobol_fixture):
    crypt = CobolCrypt(cobol_fixture("interest.cbl"))
    lines = [
        _record("A001", "1200.00", "0.1250"),  # 1200 * .125 / 12 = 12.50
        _record("A002", "100.00", "0.0500"),  # 0.41666 -> ROUNDED 0.42
        _record("A003", "0.00", "0.9999"),
    ]
    result = crypt.run(("\n".join(lines) + "\n").encode())
    assert result.output.decode().splitlines() == [
        "A001000001250",
        "A002000000042",
        "A003000000000",
    ]


@requires_cobc
def test_binary_is_compiled_once_and_reused(cobol_fixture):
    crypt = CobolCrypt(cobol_fixture("interest.cbl"))
    first = crypt.compile()
    again = CobolCrypt(cobol_fixture("interest.cbl")).compile()
    assert first == again and first.exists()


@requires_cobc
def test_runaway_program_is_killed(cobol_fixture):
    crypt = CobolCrypt(cobol_fixture("forever.cbl"), timeout_s=1.0)
    with pytest.raises(RunTimedOut):
        crypt.run(b"")


@requires_cobc
def test_compile_error_is_reported(tmp_path):
    bad = tmp_path / "bad.cbl"
    bad.write_text("       IDENTIFICATION DIVISION.\n       PROGRAM-ID. BAD.\n       NONSENSE.\n")
    with pytest.raises(CompileError) as err:
        CobolCrypt(bad).compile()
    assert "bad.cbl" in str(err.value)


def test_command_crypt_uses_file_convention():
    script = (
        "import os;d=open(os.environ['RINGER_INPUT'],'rb').read();"
        "open(os.environ['RINGER_OUTPUT'],'wb').write(d.upper())"
    )
    crypt = CommandCrypt("py", [sys.executable, "-c", script])
    assert crypt.run(b"risen").output == b"RISEN"


def test_command_crypt_reports_nonzero_exit():
    crypt = CommandCrypt("py", [sys.executable, "-c", "raise SystemExit(3)"])
    with pytest.raises(RunFailed) as err:
        crypt.run(b"")
    assert err.value.returncode == 3


def test_secrets_are_not_inherited(monkeypatch):
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "do-not-leak")
    script = (
        "import os;open(os.environ['RINGER_OUTPUT'],'w')"
        ".write(os.environ.get('AWS_SECRET_ACCESS_KEY','absent'))"
    )
    crypt = CommandCrypt("py", [sys.executable, "-c", script])
    assert crypt.run(b"").output == b"absent"


@pytest.mark.skipif(not network_isolation_available(), reason="no unprivileged netns here")
def test_network_is_blocked_when_isolation_is_available():
    script = (
        "import os,socket\n"
        "try:\n"
        "    socket.create_connection(('1.1.1.1', 80), timeout=2); r='connected'\n"
        "except OSError:\n"
        "    r='blocked'\n"
        "open(os.environ['RINGER_OUTPUT'],'w').write(r)\n"
    )
    result = CommandCrypt("py", [sys.executable, "-c", script]).run(b"")
    assert result.output == b"blocked"
    assert result.isolation == "netns"
