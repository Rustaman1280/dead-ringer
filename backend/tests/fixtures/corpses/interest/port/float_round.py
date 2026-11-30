# Plausible but wrong port: binary floats and Python's round() (banker's rounding).
# Passes the obvious unit tests (12.50, 0.42) but is off by one cent on some inputs.
with open("INFILE", encoding="latin-1") as src, open("OUTFILE", "w", encoding="latin-1") as dst:
    for line in src:
        rec = line.rstrip("\n").ljust(18)
        acct = rec[0:4]
        balance = int(rec[4:13]) / 100
        rate = int(rec[13:18]) / 10000
        interest = round(balance * rate / 12, 2)
        dst.write(f"{acct}{round(interest * 100):09d}\n")
