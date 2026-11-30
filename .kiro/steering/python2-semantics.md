---
inclusion: fileMatch
fileMatchPattern: ['corpses/fpformat/**', '**/crypt/python2.py', 'prompts/python2/**']
---

# Python 2 behaviour that Python 3 ports must preserve

Where Python 2 to 3 ports usually break. Generators for Python 2 corpses must hit these, and
the Exorcist prompt for Python 2 corpses includes this file.

## Numbers
- `/` on two ints floors in Python 2 (`7 / 2 == 3`, `-7 / 2 == -4`); Python 3 returns a float.
- `round()` rounds half away from zero and returns a float in Python 2 (`round(2.5) == 3.0`);
  Python 3 rounds half to even and returns an int (`round(2.5) == 2`).
- Integers outside the 64-bit range are `long`; `repr()` adds `L` (`repr(2**64)` is
  `'18446744073709551616L'`), `str()` does not.
- `repr(float)` is the shortest round-trip text in both 2.7 and 3, so float text is a stable
  boundary between the two interpreters.

## Text
- `str` is bytes; `unicode` is separate. `type(x) == type('')` is False for unicode text, so
  code that checks it falls into its non-string branch.
- `'%s' % x` and `str()` differ from `repr()` for floats, longs and unicode.

## Control flow and errors
- `raise E, msg` is Python 2 syntax; the exception class is what callers observe.
- A function that returns its input unchanged on bad data (instead of raising) is a contract:
  ports must keep it.

## Porting rules
- Port the algorithm, not the intent: if the original works on decimal text digit by digit,
  the port must too. Do not replace it with float formatting or `round()`.
- Reproduce `long` reprs (`L` suffix) wherever the original calls `repr()` on an integer.
