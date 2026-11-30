"""Python 3 port of CBACT04C (CardDemo interest calculator)."""
import os
import sys


def read_lines(name, reclen):
    with open(name, "rb") as f:
        data = f.read().decode("latin-1")
    lines = data.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    out = []
    for ln in lines:
        if ln.endswith("\r"):
            ln = ln[:-1]
        out.append(ln[:reclen].ljust(reclen))
    return out


def dec_signed(s):
    """Decode DISPLAY signed number (trailing overpunch) to an int of its digits."""
    if not s:
        return 0
    last = s[-1]
    neg = False
    if "p" <= last <= "y":
        neg = True
        last = chr(ord(last) - ord("p") + 48)
    body = s[:-1] + last
    v = 0
    for c in body:
        v = v * 10 + (ord(c) - 48 if "0" <= c <= "9" else (ord(c) - 48) & 15)
    return -v if neg else v


def enc_signed(v, n):
    mag = abs(v) % (10 ** n)
    s = str(mag).rjust(n, "0")
    if v < 0 and mag != 0:
        s = s[:-1] + chr(ord("p") + int(s[-1]))
    return s


def wrap(v, digits):
    """Drop high-order digits, keep sign."""
    mag = abs(v) % (10 ** digits)
    return -mag if v < 0 else mag


def tdiv(a, b):
    q = abs(a) // abs(b)
    return -q if (a < 0) != (b < 0) else q


class Abend(Exception):
    pass


def main():
    parm = os.environ.get("PARM_DATE", "")[:10].ljust(10)
    clock = os.environ.get("RINGER_CLOCK", "")
    ts = (clock[0:4] + "-" + clock[4:6] + "-" + clock[6:8] + "-" + clock[8:10]
          + "." + clock[10:12] + "." + clock[12:14] + "." + clock[14:16] + "0000")
    ts = ts[:26].ljust(26)

    out_tran = []
    acct_recs = []
    acct_ready = False
    status = 0
    try:
        try:
            tcat = read_lines("TCATBALF", 50)
            xref = read_lines("XREFFILE", 50)
            disc = read_lines("DISCGRP", 50)
            acct_recs = read_lines("ACCTFILE", 300)
        except OSError:
            raise Abend()
        acct_recs.sort(key=lambda r: r[0:11])
        acct_ready = True
        acct_idx = {}
        for i, r in enumerate(acct_recs):
            acct_idx.setdefault(r[0:11], i)
        xref_by_acct = {}
        for r in sorted(xref, key=lambda r: r[0:16]):
            xref_by_acct.setdefault(r[25:36], r)
        disc_by_key = {}
        for r in disc:
            disc_by_key.setdefault(r[0:16], r)

        last_acct = None
        first = True
        total = 0
        counter = 0
        cur_idx = None
        card = ""
        group = ""
        for rec in tcat:
            acct_id = rec[0:11]
            type_cd = rec[11:13]
            cat_cd = rec[13:17]
            bal = dec_signed(rec[17:28])
            if last_acct is None or acct_id != last_acct:
                if not first:
                    r = acct_recs[cur_idx]
                    cb = wrap(dec_signed(r[12:24]) + total, 12)
                    r = (r[:12] + enc_signed(cb, 12) + r[24:78]
                         + enc_signed(0, 12) + enc_signed(0, 12) + r[102:])
                    acct_recs[cur_idx] = r
                first = False
                total = 0
                last_acct = acct_id
                if acct_id not in acct_idx:
                    raise Abend()
                cur_idx = acct_idx[acct_id]
                group = acct_recs[cur_idx][112:122]
                if acct_id not in xref_by_acct:
                    raise Abend()
                card = xref_by_acct[acct_id][0:16]
            d = disc_by_key.get(group + type_cd + cat_cd)
            if d is None:
                d = disc_by_key.get("DEFAULT   " + type_cd + cat_cd)
                if d is None:
                    raise Abend()
            rate = dec_signed(d[16:22])
            if rate != 0:
                monthly = wrap(tdiv(bal * rate, 120000), 11)
                total = wrap(total + monthly, 11)
                counter = (counter + 1) % 1000000
                acct = acct_recs[cur_idx][0:11]
                desc = ("Int. for a/c " + acct).ljust(100)
                t = (parm + str(counter).rjust(6, "0") + "01" + "0005"
                     + "System".ljust(10) + desc + enc_signed(monthly, 11)
                     + "000000000" + " " * 50 + " " * 50 + " " * 10
                     + card.ljust(16) + ts + ts + " " * 20)
                out_tran.append(t)
    except Abend:
        status = 231
    finally:
        with open("TRANSACT", "wb") as f:
            f.write("".join(out_tran).encode("latin-1"))
        if acct_ready:
            with open("ACCTFILE", "wb") as f:
                f.write("".join(r.rstrip(" ") + "\n" for r in acct_recs).encode("latin-1"))
    sys.exit(status)


if __name__ == "__main__":
    main()
