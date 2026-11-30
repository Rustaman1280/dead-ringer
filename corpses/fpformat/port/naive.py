"""NAIVE Python 3 port of fpformat, the kind a quick translation produces.

It replaces the digit-string arithmetic with Python 3 formatting (f"{x:.{d}f}" and
f"{x:.{d}e}"). That looks equivalent and passes the obvious examples, but Python 3 rounds the
binary value of the float, while fpformat rounds its decimal text: fix(2.675, 2) is "2.68"
in Python 2 and "2.67" here. Kept for the demo; the Witness rejects it.
"""

import json


def fix(x, digs):
    try:
        v = float(x)
    except ValueError:
        return x
    return f"{v:.{max(digs, 0)}f}"


def sci(x, digs):
    v = float(x)
    m, e = f"{v:.{max(digs, 0)}e}".split("e")
    return f"{m}e{int(e):+04d}"


def convert(x_type, x):
    return {"str": str, "int": int, "float": float}[x_type](x)


with open("INPUT") as src, open("OUTPUT", "w") as dst:
    for line in src:
        if not line.strip():
            continue
        call = json.loads(line)
        fn = {"fix": fix, "sci": sci}[call["fn"]]
        try:
            row = {"result": fn(convert(call["x_type"], call["x"]), int(call["digs"])), "error": ""}
        except Exception as exc:  # noqa: BLE001
            row = {"result": "", "error": type(exc).__name__}
        dst.write(json.dumps(row, sort_keys=True) + "\n")
