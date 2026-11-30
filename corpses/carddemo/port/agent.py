#!/usr/bin/env python3
"""Python 3.12 port of COBOL batch interest calculator CBACT04C.
Dead-ringer port: byte-for-byte identical output files.
Standard library only.
"""
import os
import sys
from decimal import Decimal, ROUND_DOWN

ABEND_STATUS = 231


# ---------------------------------------------------------------------------
# Overpunch (GnuCOBOL ASCII default) for signed DISPLAY numbers.
#   positive last digit: '0'..'9'
#   negative last digit: 'p'..'y'  (p=0 .. y=9)
# ---------------------------------------------------------------------------
_NEG_OVERPUNCH = {chr(ord('p') + d): d for d in range(10)}
_NEG_OVERPUNCH_ENC = {d: chr(ord('p') + d) for d in range(10)}


def read_signed_display(raw: bytes, dec_digits: int) -> Decimal:
    """Decode a signed DISPLAY numeric field (trailing overpunch sign)."""
    s = raw.decode('latin-1')
    if len(s) == 0:
        return Decimal(0)
    body = s[:-1]
    last = s[-1]
    sign = 1
    if last in _NEG_OVERPUNCH:
        last_digit = str(_NEG_OVERPUNCH[last])
        sign = -1
    elif '0' <= last <= '9':
        last_digit = last
    elif last == ' ':
        last_digit = '0'
    else:
        last_digit = '0'
    digits = (body + last_digit)
    # non-digit bytes in body (e.g. spaces) treated as 0
    digits = ''.join(ch if '0' <= ch <= '9' else '0' for ch in digits)
    if dec_digits > 0:
        intpart = digits[:-dec_digits] if len(digits) > dec_digits else '0'
        fracpart = digits[-dec_digits:].rjust(dec_digits, '0')
        val = Decimal(f"{intpart}.{fracpart}") if intpart else Decimal(f"0.{fracpart}")
    else:
        val = Decimal(digits or '0')
    return val * sign


def read_unsigned_display(raw: bytes) -> int:
    s = raw.decode('latin-1')
    digits = ''.join(ch if '0' <= ch <= '9' else '0' for ch in s)
    return int(digits) if digits else 0


def write_signed_display(value: Decimal, total_digits: int, dec_digits: int) -> bytes:
    """Encode a signed DISPLAY numeric field with trailing overpunch sign.
    Value is assumed already fitted (quantized + overflow-trimmed)."""
    neg = value < 0
    q = Decimal(1).scaleb(-dec_digits) if dec_digits > 0 else Decimal(1)
    mag = (abs(value)).quantize(q, rounding=ROUND_DOWN)
    # build digit string of length total_digits
    if dec_digits > 0:
        scaled = int((mag * (10 ** dec_digits)).to_integral_value(rounding=ROUND_DOWN))
    else:
        scaled = int(mag.to_integral_value(rounding=ROUND_DOWN))
    digits = str(scaled).rjust(total_digits, '0')
    digits = digits[-total_digits:]
    if neg:
        last = _NEG_OVERPUNCH_ENC[int(digits[-1])]
        digits = digits[:-1] + last
    return digits.encode('latin-1')


def fit(value: Decimal, int_digits: int, dec_digits: int) -> Decimal:
    """COBOL store into a numeric field: truncate to dec places toward zero,
    then drop high-order integer digits beyond int_digits (no SIZE ERROR),
    preserving sign."""
    q = Decimal(1).scaleb(-dec_digits) if dec_digits > 0 else Decimal(1)
    v = value.quantize(q, rounding=ROUND_DOWN)
    sign = -1 if v < 0 else 1
    mag = abs(v)
    # split integer and fractional
    scaled = int((mag * (10 ** dec_digits)).to_integral_value(rounding=ROUND_DOWN))
    modulus = 10 ** (int_digits + dec_digits)
    scaled %= modulus
    result = Decimal(scaled).scaleb(-dec_digits) if dec_digits > 0 else Decimal(scaled)
    return result * sign


# ---------------------------------------------------------------------------
# Field accessors on fixed-width records (bytes)
# ---------------------------------------------------------------------------
def pad_record(line: bytes, length: int) -> bytes:
    """Pad/truncate a line-oriented record to fixed width with spaces."""
    if len(line) < length:
        return line + b' ' * (length - len(line))
    return line[:length]


class Abend(Exception):
    pass


def display(msg: str) -> None:
    sys.stdout.write(msg + "\n")


def display_io_status(status: str) -> None:
    # 9910-DISPLAY-IO-STATUS
    display("FILE STATUS IS: " + status)


def abend_program() -> None:
    display("ABENDING PROGRAM")
    raise Abend()


def main() -> int:
    parm_date = os.environ.get("PARM_DATE", "")
    parm_date = (parm_date + " " * 10)[:10]

    ringer_clock = os.environ.get("RINGER_CLOCK", "")
    # format: YYYYMMDDHHMMSShh+ZZZZ -> YYYY-MM-DD-HH.MM.SS.hh0000
    c = ringer_clock
    ts = (
        f"{c[0:4]}-{c[4:6]}-{c[6:8]}-{c[8:10]}.{c[10:12]}.{c[12:14]}.{c[14:16]}0000"
    )

    display("START OF EXECUTION OF PROGRAM CBACT04C")

    # ---- Open files (as input / I-O / output) ----
    # TCATBALF, XREFFILE, DISCGRP input; ACCTFILE I-O; TRANSACT output.
    def open_input(name):
        try:
            with open(name, "rb") as f:
                data = f.read()
        except FileNotFoundError:
            display(f"ERROR OPENING {name}")
            display_io_status("35")
            abend_program()
        return data

    try:
        tcatbalf_data = open_input("TCATBALF")
        xref_data = open_input("XREFFILE")
        discgrp_data = open_input("DISCGRP")
        acct_data = open_input("ACCTFILE")
        # TRANSACT output - create (truncate) empty
        try:
            tran_out = open("TRANSACT", "wb")
        except OSError:
            display("ERROR OPENING TRANSACT")
            display_io_status("35")
            abend_program()
    except Abend:
        return ABEND_STATUS

    def split_records(data: bytes, length: int):
        """Split a line-oriented sequential dump into fixed-width records."""
        if data == b"":
            return []
        # Records are one per line. Strip a single trailing newline on each.
        text = data
        # Normalize: split on \n, drop a trailing empty from final newline.
        parts = text.split(b"\n")
        if parts and parts[-1] == b"":
            parts.pop()
        recs = []
        for p in parts:
            if p.endswith(b"\r"):
                p = p[:-1]
            recs.append(pad_record(p, length))
        return recs

    tcatbalf = split_records(tcatbalf_data, 50)
    xref_recs = split_records(xref_data, 50)
    discgrp_recs = split_records(discgrp_data, 50)
    acct_recs = split_records(acct_data, 300)

    # Build indexes for random reads.
    # XREFFILE alternate key: XREF-ACCT-ID at offset 25 len 11.
    xref_by_acct = {}
    for r in xref_recs:
        key = r[25:36].decode("latin-1")
        if key not in xref_by_acct:
            xref_by_acct[key] = r

    # DISCGRP primary key: group id(10)+type(2)+cat(4) offsets 0..16
    discgrp_by_key = {}
    for r in discgrp_recs:
        key = r[0:16]
        if key not in discgrp_by_key:
            discgrp_by_key[key] = r

    # ACCTFILE primary key ACCT-ID offset 0 len 11 (as 11-char string).
    acct_index = {}  # key -> position in acct_recs list
    for i, r in enumerate(acct_recs):
        key = r[0:11].decode("latin-1")
        if key not in acct_index:
            acct_index[key] = i

    # mutable working copies of account records
    acct_work = list(acct_recs)

    # ---- Working storage ----
    ws_record_count = 0
    ws_tranid_suffix = 0           # 9(6), run-wide
    ws_last_acct_num = " " * 11    # starts spaces
    ws_first_time = True
    ws_total_int = Decimal(0)      # S9(9)V99 per account

    # current account / xref context
    cur_acct_pos = None
    cur_acct_rec = None            # bytes, 300
    cur_xref_card = " " * 16

    def rewrite_account(pos, rec):
        acct_work[pos] = rec

    try:
        # ---- 1050-UPDATE-ACCOUNT ----
        def update_account():
            nonlocal cur_acct_rec
            rec = bytearray(cur_acct_rec)
            curr_bal = read_signed_display(bytes(rec[12:24]), 2)
            new_bal = fit(curr_bal + ws_total_int, 10, 2)
            rec[12:24] = write_signed_display(new_bal, 12, 2)
            rec[78:90] = write_signed_display(fit(Decimal(0), 10, 2), 12, 2)
            rec[90:102] = write_signed_display(fit(Decimal(0), 10, 2), 12, 2)
            rewrite_account(cur_acct_pos, bytes(rec))
            cur_acct_rec = bytes(rec)

        # ---- 1100-GET-ACCT-DATA ----
        def get_acct_data(acct_id):
            nonlocal cur_acct_pos, cur_acct_rec
            pos = acct_index.get(acct_id)
            if pos is None:
                display("ACCOUNT NOT FOUND: " + acct_id)
                display("ERROR READING ACCOUNT FILE")
                display_io_status("23")
                abend_program()
            cur_acct_pos = pos
            cur_acct_rec = acct_work[pos]

        # ---- 1110-GET-XREF-DATA ----
        def get_xref_data(acct_id):
            nonlocal cur_xref_card
            r = xref_by_acct.get(acct_id)
            if r is None:
                display("ACCOUNT NOT FOUND: " + acct_id)
                display("ERROR READING XREF FILE")
                display_io_status("23")
                abend_program()
            cur_xref_card = r[0:16].decode("latin-1")

        # ---- 1200-GET-INTEREST-RATE ----
        def get_interest_rate(type_cd: bytes, cat_cd: bytes) -> Decimal:
            group_id = cur_acct_rec[112:122]  # ACCT-GROUP-ID X(10)
            key = group_id + type_cd + cat_cd
            r = discgrp_by_key.get(key)
            if r is None:
                # status 23 -> default fallback
                display("DISCLOSURE GROUP RECORD MISSING")
                display("TRY WITH DEFAULT GROUP CODE")
                dkey = b"DEFAULT   " + type_cd + cat_cd
                r = discgrp_by_key.get(dkey)
                if r is None:
                    display("ERROR READING DEFAULT DISCLOSURE GROUP")
                    display_io_status("23")
                    abend_program()
            return read_signed_display(r[16:22], 2)

        # ---- 1300-B-WRITE-TX ----
        def write_tx(monthly_int: Decimal, acct_id: str):
            nonlocal ws_tranid_suffix
            ws_tranid_suffix = (ws_tranid_suffix + 1) % 1000000
            tran_id = (parm_date + f"{ws_tranid_suffix:06d}")[:16]
            rec = bytearray(b" " * 350)
            rec[0:16] = tran_id.encode("latin-1")
            rec[16:18] = b"01"
            rec[18:22] = b"0005"
            rec[22:32] = pad_record(b"System", 10)
            desc = ("Int. for a/c " + acct_id)
            rec[32:132] = pad_record(desc.encode("latin-1"), 100)
            rec[132:143] = write_signed_display(monthly_int, 11, 2)
            rec[143:152] = b"000000000"
            rec[152:202] = b" " * 50
            rec[202:252] = b" " * 50
            rec[252:262] = b" " * 10
            rec[262:278] = pad_record(cur_xref_card.encode("latin-1"), 16)
            rec[278:304] = pad_record(ts.encode("latin-1"), 26)
            rec[304:330] = pad_record(ts.encode("latin-1"), 26)
            rec[330:350] = b" " * 20
            tran_out.write(bytes(rec))

        # ---- 1300-COMPUTE-INTEREST ----
        def compute_interest(tran_cat_bal: Decimal, rate: Decimal, acct_id: str):
            nonlocal ws_total_int
            monthly = fit((tran_cat_bal * rate) / Decimal(1200), 9, 2)
            ws_total_int = fit(ws_total_int + monthly, 9, 2)
            write_tx(monthly, acct_id)

        # ---- Main loop (PERFORM UNTIL END-OF-FILE = Y) ----
        end_of_file = False
        idx = 0
        while not end_of_file:
            if idx >= len(tcatbalf):
                end_of_file = True
                break
            rec = tcatbalf[idx]
            idx += 1
            ws_record_count += 1
            # DISPLAY the whole 50-byte record
            display(rec.decode("latin-1"))

            acct_id = rec[0:11].decode("latin-1")
            type_cd = rec[11:13]
            cat_cd = rec[13:17]
            tran_cat_bal = read_signed_display(rec[17:28], 2)

            # Control break
            if acct_id != ws_last_acct_num:
                if not ws_first_time:
                    update_account()
                else:
                    ws_first_time = False
                ws_total_int = Decimal(0)
                ws_last_acct_num = acct_id
                get_acct_data(acct_id)
                get_xref_data(acct_id)

            rate = get_interest_rate(type_cd, cat_cd)
            if rate != 0:
                compute_interest(tran_cat_bal, rate, acct_id)
            # rate == 0 -> skip entirely

        # NOTE (quirk): the last account is never updated because the
        # final 1050-UPDATE-ACCOUNT lives in the dead ELSE branch.

        tran_out.close()

        # ---- Write ACCTFILE output (full dump, primary-key/input order) ----
        with open("ACCTFILE", "wb") as af:
            for r in acct_work:
                af.write(r)
                af.write(b"\n")

    except Abend:
        try:
            tran_out.close()
        except Exception:
            pass
        return ABEND_STATUS

    display("END OF EXECUTION OF PROGRAM CBACT04C")
    return 0


if __name__ == "__main__":
    sys.exit(main())
