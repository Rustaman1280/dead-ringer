# fpformat: how the corpse was exhumed

Source: `Lib/fpformat.py` from Python 2.7.18, taken from the official `python:2.7-slim-buster`
image. Licensed under the Python Software Foundation License (see
[`LICENSE-PSF`](LICENSE-PSF)).

## Why this corpse

`fpformat` is dead in the most literal way: it was deprecated in Python 2.6 and **deleted from
the language** in Python 3.0. Old Python 2 code that formats numbers for reports still calls
it, and the obvious replacement (`f"{x:.2f}"`) is subtly wrong.

## Zero changes to the module

`original/fpformat.py` is byte-for-byte the 2.7.18 file; `original/fpformat.sha256` records
its hash and a test fails if it changes. It runs under a real Python 2.7.18 interpreter (in
the Docker image, copied from the official Python 2.7 image).

The only addition is `driver.py`, a Python 2 harness that reads calls from `INPUT` (JSON
lines), converts `x` the way old callers pass it (byte string, int/long, or float) and writes
the return value or the exception class name to `OUTPUT`.

## Behaviour worth knowing (found while exhuming)

- **Decimal-text rounding.** fpformat rounds the digits of `repr(x)`, half up. `fix(2.675, 2)`
  is `2.68`; Python 3's `f"{2.675:.2f}"` and `round(2.675, 2)` give `2.67`, because the binary
  float is slightly below 2.675.
- **Python 2 longs leak through repr.** An integer beyond 64 bits is a `long`, so
  `repr(2**64)` is `'18446744073709551616L'`. That is not a number to fpformat's regular
  expression, so `fix()` returns it unchanged, `L` included, and `sci()` raises `NotANumber`.
- **fix() and sci() disagree on garbage.** `fix('abc', 2)` returns `'abc'`; `sci('abc', 2)`
  raises `NotANumber`.
- **The empty string is zero.** Every part of the number pattern is optional, so
  `fix('', 0)` is `'0'` and `fix('-', 2)` is `'-0.00'`.

## Ports

- `port/reference.py`: hand port, keeps the digit-string algorithm and the Python 2 reprs.
- `port/naive.py`: the "obvious" Python 3 version with f-strings. The Witness rejects it.
- `port/agent.py`: written by the Archaeologist and Exorcist agents, proven by the Witness.
