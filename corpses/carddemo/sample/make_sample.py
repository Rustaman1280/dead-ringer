"""Write the hand-made CardDemo sample bank as sequential dumps (one file per input).

Run from the repo root:  cd backend && uv run python ../corpses/carddemo/sample/make_sample.py
"""

from decimal import Decimal as D
from pathlib import Path

from deadringer.corpse import load_corpse

HERE = Path(__file__).resolve().parent


def acct(acct_id, group, bal, limit="5000.00"):
    return {
        "ACCT-ID": D(acct_id),
        "ACCT-ACTIVE-STATUS": "Y",
        "ACCT-CURR-BAL": D(bal),
        "ACCT-CREDIT-LIMIT": D(limit),
        "ACCT-CASH-CREDIT-LIMIT": D("1000.00"),
        "ACCT-OPEN-DATE": "2014-11-20",
        "ACCT-EXPIRAION-DATE": "2027-05-20",
        "ACCT-REISSUE-DATE": "2025-05-20",
        "ACCT-CURR-CYC-CREDIT": D("120.00"),
        "ACCT-CURR-CYC-DEBIT": D("340.50"),
        "ACCT-ADDR-ZIP": "98101".ljust(10),
        "ACCT-GROUP-ID": group.ljust(10),
    }


def xref(card, cust, acct_id):
    return {"XREF-CARD-NUM": card, "XREF-CUST-ID": D(cust), "XREF-ACCT-ID": D(acct_id)}


def tcat(acct_id, type_cd, cat, bal):
    return {
        "TRANCAT-ACCT-ID": D(acct_id),
        "TRANCAT-TYPE-CD": type_cd,
        "TRANCAT-CD": D(cat),
        "TRAN-CAT-BAL": D(bal),
    }


def disc(group, type_cd, cat, rate):
    return {
        "DIS-ACCT-GROUP-ID": group.ljust(10),
        "DIS-TRAN-TYPE-CD": type_cd,
        "DIS-TRAN-CAT-CD": D(cat),
        "DIS-INT-RATE": D(rate),
    }


SAMPLE = {
    "ACCTFILE": [
        acct(1, "GOLD", "1940.00"),
        acct(2, "SILVER", "-25.10"),
        acct(3, "GOLD", "880.00"),
    ],
    "XREFFILE": [
        xref("4111000000000001", 101, 1),
        xref("4111000000000002", 102, 2),
        xref("4111000000000003", 103, 3),
    ],
    "TCATBALF": [
        tcat(1, "01", 1, "1500.00"),
        tcat(1, "01", 2, "250.75"),
        tcat(2, "01", 1, "1000.00"),  # SILVER has no rate: falls back to DEFAULT
        tcat(3, "02", 5, "-1200.00"),
    ],
    "DISCGRP": [
        disc("GOLD", "01", 1, "18.99"),
        disc("GOLD", "01", 2, "24.99"),
        disc("GOLD", "02", 5, "0.00"),  # zero rate: no interest transaction
        disc("DEFAULT", "01", 1, "15.00"),
    ],
}


if __name__ == "__main__":
    corpse = load_corpse(HERE.parent)
    for name, data in corpse.contract().encode(SAMPLE).items():
        (HERE / f"{name}.dat").write_bytes(data)
        print(f"wrote sample/{name}.dat ({len(data)} bytes)")
