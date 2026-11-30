# Dead Ringer harness for the fpformat corpse. Python 2.7 only, like the corpse itself.
# Not part of the original module: it reads calls from INPUT (JSON lines), calls
# fpformat.fix / fpformat.sci exactly as a Python 2 program would, and writes OUTPUT.
#
# Each INPUT line: {"fn": "fix"|"sci", "x_type": "str"|"int"|"float", "x": "...", "digs": "..."}
#   x_type "str"   -> x is passed as a byte string (Python 2 str)
#   x_type "int"   -> int(x): a Python 2 int, or a long when it does not fit in 64 bits
#   x_type "float" -> float(x)
# Each OUTPUT line: {"result": "...", "error": ""} or {"result": "", "error": "<ExceptionName>"}
import json

import fpformat


def convert(x_type, x):
    x = x.encode("ascii")
    if x_type == "str":
        return x
    if x_type == "int":
        return int(x)
    if x_type == "float":
        return float(x)
    raise ValueError("unknown x_type %r" % x_type)


def main():
    out = open("OUTPUT", "w")
    for line in open("INPUT"):
        if not line.strip():
            continue
        call = json.loads(line)
        fn = getattr(fpformat, call["fn"].encode("ascii"))
        try:
            result = fn(convert(call["x_type"], call["x"]), int(call["digs"]))
            row = {"result": result, "error": ""}
        except Exception as exc:
            row = {"result": "", "error": type(exc).__name__}
        out.write(json.dumps(row, sort_keys=True) + "\n")
    out.close()


main()
