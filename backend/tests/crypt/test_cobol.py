import sys
from decimal import Decimal

import pytest

from deadringer.crypt import CobolCrypt, CommandCrypt, CompileError, RunFailed, RunTimedOut
from deadringer.crypt.sandbox import network_isolation_available
from tests.conftest import FIXTURES, requires_cobc

INTEREST = FIXTURES / "corpses" / "interest" / "INTEREST.cbl"


def _record(acct: str, balance: str, rate: str) -> str:
    b = int(Decimal(balance) * 100)
    r = int(Decimal(rate) * 10000)
    return f"{acct:<4}{b:09d}{r:05d}"


@requires_cobc
def test_interest_program_produces_known_output(cobol_fixture):
    crypt = CobolCrypt(INTEREST)
    lines = [
        _record("A001", "1200.00", "0.1250"),  # 1200 * .125 / 12 = 12.50
        _record("A002", "100.00", "0.0500"),  # 0.41666 -> ROUNDED 0.42
        _record("A003", "0.00", "0.9999"),
    ]
    result = crypt.run({"INFILE": ("\n".join(lines) + "\n").encode()})
    assert result.output.decode().splitlines() == [
        "A001000001250",
        "A002000000042",
        "A003000000000",
    ]


@requires_cobc
def test_binary_is_compiled_once_and_reused(cobol_fixture):
    crypt = CobolCrypt(INTEREST)
    first = crypt.compile()
    again = CobolCrypt(INTEREST).compile()
    assert first == again and first.exists()


@requires_cobc
def test_runaway_program_is_killed(cobol_fixture):
    crypt = CobolCrypt(cobol_fixture("forever.cbl"), timeout_s=1.0)
    with pytest.raises(RunTimedOut):
        crypt.run({})


@requires_cobc
def test_compile_error_is_reported(tmp_path):
    bad = tmp_path / "bad.cbl"
    bad.write_text("       IDENTIFICATION DIVISION.\n       PROGRAM-ID. BAD.\n       NONSENSE.\n")
    with pytest.raises(CompileError) as err:
        CobolCrypt(bad).compile()
    assert "bad.cbl" in str(err.value)


def test_command_crypt_uses_file_convention():
    script = "d=open('INFILE','rb').read();open('OUTFILE','wb').write(d.upper())"
    crypt = CommandCrypt("py", [sys.executable, "-c", script])
    assert crypt.run({"INFILE": b"risen"}).output == b"RISEN"


def test_command_crypt_reports_nonzero_exit():
    crypt = CommandCrypt("py", [sys.executable, "-c", "raise SystemExit(3)"])
    with pytest.raises(RunFailed) as err:
        crypt.run({})
    assert err.value.returncode == 3


def test_secrets_are_not_inherited(monkeypatch):
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "do-not-leak")
    script = "import os;open('OUTFILE','w').write(os.environ.get('AWS_SECRET_ACCESS_KEY','absent'))"
    crypt = CommandCrypt("py", [sys.executable, "-c", script])
    assert crypt.run({}).output == b"absent"


@pytest.mark.skipif(not network_isolation_available(), reason="no unprivileged netns here")
def test_network_is_blocked_when_isolation_is_available():
    script = (
        "import os,socket\n"
        "try:\n"
        "    socket.create_connection(('1.1.1.1', 80), timeout=2); r='connected'\n"
        "except OSError:\n"
        "    r='blocked'\n"
        "open('OUTFILE','w').write(r)\n"
    )
    result = CommandCrypt("py", [sys.executable, "-c", script]).run({})
    assert result.output == b"blocked"
    assert result.isolation == "netns"


_IX_READER = """\
       IDENTIFICATION DIVISION.
       PROGRAM-ID. IXREAD.
      * Random-reads an INDEXED file by primary and by alternate key, rewrites one record.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT KF ASSIGN TO KEYFILE
               ORGANIZATION IS INDEXED ACCESS MODE IS RANDOM
               RECORD KEY IS K-ID ALTERNATE RECORD KEY IS K-ALT
               FILE STATUS IS ST.
           SELECT OUT-FILE ASSIGN TO OUTFILE
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  KF.
       01  K-REC.
           05 K-ID   PIC X(3).
           05 K-NAME PIC X(5).
           05 K-ALT  PIC X(2).
       FD  OUT-FILE.
       01  O-REC PIC X(10).
       WORKING-STORAGE SECTION.
       01  ST PIC XX.
       PROCEDURE DIVISION.
           OPEN I-O KF OUTPUT OUT-FILE
           MOVE "002" TO K-ID
           READ KF
           WRITE O-REC FROM K-REC
           MOVE "ZZ" TO K-ALT
           READ KF KEY IS K-ALT
           WRITE O-REC FROM K-REC
           MOVE "RISEN" TO K-NAME
           REWRITE K-REC
           CLOSE KF OUT-FILE
           STOP RUN.
"""


@requires_cobc
def test_indexed_files_are_loaded_and_unloaded(tmp_path):
    from deadringer.crypt.cobol import IndexedFile, Key

    src = tmp_path / "ixread.cbl"
    src.write_text(_IX_READER)
    crypt = CobolCrypt(
        src,
        inputs=["KEYFILE"],
        outputs=["OUTFILE", "KEYFILE"],
        indexed={"KEYFILE": IndexedFile(10, Key(0, 3), (Key(8, 2),))},
    )
    # Deliberately unsorted: the loader must order records by key.
    result = crypt.run({"KEYFILE": b"003carolZZ\n001alice01\n002bob  02\n"})
    assert result.outputs["OUTFILE"] == b"002bob  02\n003carolZZ\n"
    assert result.outputs["KEYFILE"] == b"001alice01\n002bob  02\n003RISENZZ\n"


@requires_cobc
def test_duplicate_primary_keys_are_rejected(tmp_path):
    from deadringer.crypt.cobol import IndexedFile, Key

    src = tmp_path / "ixread.cbl"
    src.write_text(_IX_READER)
    crypt = CobolCrypt(
        src,
        inputs=["KEYFILE"],
        outputs=["OUTFILE"],
        indexed={"KEYFILE": IndexedFile(10, Key(0, 3), (Key(8, 2),))},
    )
    with pytest.raises(RunFailed, match="DUPLICATE"):
        crypt.run({"KEYFILE": b"001alice01\n001bob  02\n"})


@requires_cobc
def test_clock_is_deterministic(tmp_path):
    src = tmp_path / "clock.cbl"
    src.write_text(
        "       IDENTIFICATION DIVISION.\n       PROGRAM-ID. CLK.\n"
        "       PROCEDURE DIVISION.\n           DISPLAY FUNCTION CURRENT-DATE.\n"
        "           STOP RUN.\n"
    )
    crypt = CobolCrypt(src, inputs=(), outputs=(), clock="2026103123595800+0000")
    assert crypt.run({}).stdout.strip() == "2026103123595800+0000"
