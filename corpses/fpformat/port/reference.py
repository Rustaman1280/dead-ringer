"""Python 3 port of the Python 2.7 fpformat module (hand port, written spec-first with Kiro).

fpformat works on the decimal *text* of a number, digit by digit, so it never suffers binary
float rounding. This port keeps that algorithm and reproduces the Python 2 details that leak
into the output:
- non-strings are formatted from repr(); in Python 2 an integer outside the 64-bit range is a
  `long`, and its repr ends in "L" (repr(2**64) == "18446744073709551616L"), which is not a
  number to fpformat: fix() returns that text unchanged and sci() raises NotANumber
- fix() returns a string that is not a number unchanged; sci() raises NotANumber
- the empty string and "." are numbers to the regular expression (zero)
"""

import json
import re

decoder = re.compile(r"^([-+]?)(\d*)((?:\.\d*)?)(([eE][-+]?\d+)?)$")
INT64 = (-(2**63), 2**63 - 1)


class NotANumber(ValueError):
    pass


def py2_repr(x):
    if isinstance(x, int) and not (INT64[0] <= x <= INT64[1]):
        return repr(x) + "L"
    return repr(x)


def extract(s):
    res = decoder.match(s)
    if res is None:
        raise NotANumber(s)
    sign, intpart, fraction, exppart = res.group(1, 2, 3, 4)
    intpart = intpart.lstrip("0")
    if sign == "+":
        sign = ""
    if fraction:
        fraction = fraction[1:]
    expo = int(exppart[1:]) if exppart else 0
    return sign, intpart, fraction, expo


def unexpo(intpart, fraction, expo):
    if expo > 0:
        f = len(fraction)
        intpart, fraction = intpart + fraction[:expo], fraction[expo:]
        if expo > f:
            intpart = intpart + "0" * (expo - f)
    elif expo < 0:
        i = len(intpart)
        intpart, fraction = intpart[:expo], intpart[expo:] + fraction
        if expo < -i:
            fraction = "0" * (-expo - i) + fraction
    return intpart, fraction


def roundfrac(intpart, fraction, digs):
    f = len(fraction)
    if f <= digs:
        return intpart, fraction + "0" * (digs - f)
    i = len(intpart)
    if i + digs < 0:
        return "0" * -digs, ""
    total = intpart + fraction
    nextdigit = total[i + digs]
    if nextdigit >= "5":
        n = i + digs - 1
        while n >= 0:
            if total[n] != "9":
                break
            n = n - 1
        else:
            total = "0" + total
            i = i + 1
            n = 0
        total = total[:n] + chr(ord(total[n]) + 1) + "0" * (len(total) - n - 1)
        intpart, fraction = total[:i], total[i:]
    if digs >= 0:
        return intpart, fraction[:digs]
    return intpart[:digs] + "0" * -digs, ""


def fix(x, digs):
    if not isinstance(x, str):
        x = py2_repr(x)
    try:
        sign, intpart, fraction, expo = extract(x)
    except NotANumber:
        return x
    intpart, fraction = unexpo(intpart, fraction, expo)
    intpart, fraction = roundfrac(intpart, fraction, digs)
    intpart = intpart.lstrip("0") or "0"
    return sign + intpart + "." + fraction if digs > 0 else sign + intpart


def sci(x, digs):
    if not isinstance(x, str):
        x = py2_repr(x)
    sign, intpart, fraction, expo = extract(x)
    if not intpart:
        while fraction and fraction[0] == "0":
            fraction = fraction[1:]
            expo = expo - 1
        if fraction:
            intpart, fraction = fraction[0], fraction[1:]
            expo = expo - 1
        else:
            intpart = "0"
    else:
        expo = expo + len(intpart) - 1
        intpart, fraction = intpart[0], intpart[1:] + fraction
    digs = max(0, digs)
    intpart, fraction = roundfrac(intpart, fraction, digs)
    if len(intpart) > 1:
        intpart, fraction, expo = intpart[0], intpart[1:] + fraction[:-1], expo + len(intpart) - 1
    s = sign + intpart
    if digs > 0:
        s = s + "." + fraction
    e = str(abs(expo)).rjust(3, "0")
    return s + "e" + ("-" if expo < 0 else "+") + e


def convert(x_type, x):
    if x_type == "str":
        return x
    if x_type == "int":
        return int(x)
    if x_type == "float":
        return float(x)
    raise ValueError(f"unknown x_type {x_type!r}")


def main():
    with open("INPUT") as src, open("OUTPUT", "w") as dst:
        for line in src:
            if not line.strip():
                continue
            call = json.loads(line)
            fn = {"fix": fix, "sci": sci}[call["fn"]]
            try:
                row = {"result": fn(convert(call["x_type"], call["x"]), int(call["digs"])),
                       "error": ""}
            except Exception as exc:  # noqa: BLE001 - mirror any exception by class name
                row = {"result": "", "error": type(exc).__name__}
            dst.write(json.dumps(row, sort_keys=True) + "\n")


main()
