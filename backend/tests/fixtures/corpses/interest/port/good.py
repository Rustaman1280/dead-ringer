# Correct port: Decimal arithmetic, ROUNDED = half away from zero on store.
from decimal import ROUND_HALF_UP, Decimal

with open("INFILE", encoding="latin-1") as src, open("OUTFILE", "w", encoding="latin-1") as dst:
    for line in src:
        rec = line.rstrip("\n").ljust(18)
        acct = rec[0:4]
        balance = Decimal(rec[4:13]).scaleb(-2)
        rate = Decimal(rec[13:18]).scaleb(-4)
        interest = (balance * rate / 12).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        dst.write(f"{acct}{int(interest * 100):09d}\n")
