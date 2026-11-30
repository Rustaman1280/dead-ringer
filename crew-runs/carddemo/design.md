# Design: CBACT04C port

Hand-written from `spec.json`. Not rendered by `ringer spec-check`.

## Flow

```
open all files (any failure -> abend)
last_acct = None; total = 0
for row in TCATBALF (key order):
    if row.acct != last_acct:
        if last_acct is not None:           # not the first row
            acct.curr_bal += total          # R3, wraps at 10 integer digits
            acct.cyc_credit = acct.cyc_debit = 0
            rewrite acct
        total = 0                           # R2
        last_acct = row.acct
        acct = ACCTFILE[row.acct]           # missing -> abend
        card = XREF.by_acct[row.acct]       # missing -> abend
    rate = DISCGRP[(acct.group, row.type, row.cat)]
    if missing: rate = DISCGRP[("DEFAULT", row.type, row.cat)]   # missing -> abend
    if rate != 0:
        m = trunc2((row.bal * rate) / 1200)  # toward zero, keep 9 integer digits
        total = wrap9(total + m)
        counter = (counter + 1) % 10**6
        write TRANSACT(...)                  # R7
# end of file: the last account is NOT rewritten
close all files
```

## Modules

| Part | Job |
|---|---|
| Record layouts | Fixed-width parse and format for the 5 copybooks. Keep filler bytes and trailing spaces. |
| Numeric helpers | `store(value, int_digits, dec_digits)`: truncate toward zero, then keep low-order integer digits with the sign. |
| Indexed access | Dicts keyed on the primary key. XREF also keyed on account id. |
| Run | The loop above. Raises an abend error with exit status non-zero. |
| Timestamp | Build `YYYY-MM-DD-HH.MM.SS.hh0000` from the `RINGER_CLOCK` value. |

## Numeric rules

- All money uses `decimal.Decimal`, never `float`.
- Interest: the exact product divided by 1200 at high precision, then `quantize(Decimal("0.01"), ROUND_DOWN)`.
- Overflow: `sign * (abs(value) mod 10**int_digits)`. Limits: monthly and total 9, balance 10, counter 6.

## Inputs and outputs

- Inputs arrive as sequential dumps in primary-key order (TCATBALF, XREFFILE, DISCGRP, ACCTFILE).
- Outputs: TRANSACT as fixed 350-byte records. ACCTFILE as a sequential dump in key order, all 300 bytes per record.
- Inputs: `PARM_DATE` (default `2026-10-31`) and the fixed clock.
- On abend: write whatever was done so far, then exit non-zero.

## Test hot spots

1. Last account keeps its old balance.
2. Truncation of positive and negative products.
3. Overflow of the 9-digit amount, the 10-digit balance and the 6-digit counter.
4. DEFAULT group present, and absent (abend).
5. Rate 0 and a negative rate.
6. A zero-rate account in the middle: cycle fields zeroed, no transaction.
7. Missing account or XREF row (abend, partial output).
8. Empty TCATBALF, and a single account.
