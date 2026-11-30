"""NAIVE port of CBACT04C, the kind a quick LLM translation produces.

It looks right and passes the sample run, but it rounds instead of truncating and it
"fixes" the last-account quirk. The Witness rejects it. Kept for the demo.

Original docstring:

Reference port written spec-first with Kiro in the IDE, from the behaviour documented in
../ADAPTATION.md. The Witness (`ringer verify corpses/carddemo`) proves it against the
original COBOL running under GnuCOBOL.

Files (logical names, in the working directory):
  inputs   TCATBALF, XREFFILE, DISCGRP, ACCTFILE   sequential dumps in primary-key order
  outputs  TRANSACT (fixed 350-byte records), ACCTFILE (updated dump, key order)
Environment: PARM_DATE (JCL PARM), RINGER_CLOCK (CURRENT-DATE, YYYYMMDDHHMMSSss+hhmm).
Abends exit with status 231 (U999), like the CEE3ABD stub.

Arithmetic is done on integers in the smallest unit (cents) so COBOL truncation is exact.
"""

import os
import sys

ABEND = 231


def abend(message: str) -> None:
    print(message, file=sys.stderr)
    sys.exit(ABEND)


def lines(name: str, width: int) -> list[str]:
    with open(name, encoding="latin-1") as f:
        return [ln.rstrip("\n").ljust(width) for ln in f if ln.strip("\n") != ""]


def display_to_int(text: str) -> int:
    """Signed DISPLAY digits with trailing overpunch (GnuCOBOL: p..y = negative 0..9)."""
    last = text[-1]
    if "p" <= last <= "y":
        return -int(text[:-1] + chr(ord(last) - 0x40))
    return int(text)


def int_to_display(n: int, digits: int, signed: bool) -> str:
    body = str(abs(n)).rjust(digits, "0")
    if signed and n < 0:
        body = body[:-1] + chr(ord(body[-1]) + 0x40)
    return body


def store(n: int, digits: int) -> int:
    """Store into a field of `digits` digits: high-order digits are silently dropped."""
    sign = -1 if n < 0 else 1
    return sign * (abs(n) % 10**digits)


def trunc_div(a: int, b: int) -> int:
    """Integer division truncating toward zero (COBOL store without ROUNDED)."""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def main() -> None:
    parm_date = os.environ.get("PARM_DATE", "").ljust(10)[:10]
    clock = os.environ.get("RINGER_CLOCK", "2026103100000000+0000")
    ts = (
        f"{clock[0:4]}-{clock[4:6]}-{clock[6:8]}-"
        f"{clock[8:10]}.{clock[10:12]}.{clock[12:14]}.{clock[14:16]}0000"
    )

    accounts = {r[0:11]: r for r in lines("ACCTFILE", 300)}
    order = list(accounts)  # dump order is primary-key order
    card_by_acct = {r[25:36]: r[0:16] for r in lines("XREFFILE", 50)}
    rates = {r[0:16]: display_to_int(r[16:22]) for r in lines("DISCGRP", 50)}  # S9(4)V99

    tx_out = []
    last_acct = " " * 11
    first_time = True
    total = 0  # WS-TOTAL-INT, S9(9)V99, in cents
    suffix = 0
    account = None
    card = None

    def update_account(rec: str, total_cents: int) -> str:
        bal = display_to_int(rec[12:24])  # ACCT-CURR-BAL S9(10)V99
        bal = store(bal + total_cents, 12)
        zero = int_to_display(0, 12, True)
        # layout from `ringer anatomy CVACT01Y.cpy`: CYC-CREDIT at 78, CYC-DEBIT at 90
        return rec[:12] + int_to_display(bal, 12, True) + rec[24:78] + zero + zero + rec[102:]

    for rec in lines("TCATBALF", 50):
        acct_id, type_cd, cat_cd = rec[0:11], rec[11:13], rec[13:17]
        cat_bal = display_to_int(rec[17:28])  # TRAN-CAT-BAL S9(9)V99

        if acct_id != last_acct:
            if not first_time:
                accounts[account[0:11]] = update_account(account, total)
            else:
                first_time = False
            total = 0
            last_acct = acct_id
            if acct_id not in accounts:
                abend(f"ACCOUNT NOT FOUND: {acct_id}")
            account = accounts[acct_id]
            if acct_id not in card_by_acct:
                abend(f"ACCOUNT NOT FOUND: {acct_id}")
            card = card_by_acct[acct_id]

        group = account[112:122]  # ACCT-GROUP-ID
        rate = rates.get(group + type_cd + cat_cd)
        if rate is None:
            rate = rates.get("DEFAULT   " + type_cd + cat_cd)
            if rate is None:
                abend("ERROR READING DEFAULT DISCLOSURE GROUP")

        if rate != 0:
            # (bal * rate) / 1200: cents * hundredths = 1/10000 units -> cents
            monthly = store(round(cat_bal / 100 * (rate / 100) / 1200 * 100), 11)  # NAIVE: float + round
            total = store(total + monthly, 11)
            suffix = (suffix + 1) % 10**6
            desc = f"Int. for a/c {account[0:11]}".ljust(100)
            tx = (
                parm_date
                + str(suffix).rjust(6, "0")
                + "01"
                + "0005"
                + "System".ljust(10)
                + desc
                + int_to_display(monthly, 11, True)
                + "0" * 9
                + " " * 50
                + " " * 50
                + " " * 10
                + card
                + ts
                + ts
                + " " * 20
            )
            assert len(tx) == 350
            tx_out.append(tx)

    if account is not None:  # NAIVE: also update the last account
        accounts[account[0:11]] = update_account(account, total)

    with open("TRANSACT", "w", encoding="latin-1", newline="") as f:
        f.write("".join(tx_out))
    with open("ACCTFILE", "w", encoding="latin-1") as f:
        f.write("".join(accounts[k] + "\n" for k in order))


if __name__ == "__main__":
    main()
