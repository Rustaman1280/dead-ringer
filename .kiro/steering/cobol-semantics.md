---
inclusion: fileMatch
fileMatchPattern: ['**/*.cbl', '**/*.cob', '**/*.cpy', '**/anatomy/**', '**/witness/**', 'corpses/**', 'prompts/**']
---

# COBOL semantics that ports must preserve

These rules are where COBOL-to-modern ports usually break. Generators in Anatomy/Witness must
deliberately hit them, and Exorcist prompts must mention them.

## Numeric storage
- `PIC 9(n)`: unsigned display digits. `PIC S9(n)`: signed. `V` is an implied decimal point
  (not stored). `PIC S9(7)V99` holds -9999999.99 .. 9999999.99.
- `COMP-3` (packed decimal): 2 digits per byte, last nibble is the sign
  (`C` = +, `D` = -, `F` = unsigned). Byte length = floor(digits / 2) + 1.
- Display signed fields (no SIGN SEPARATE) carry the sign in the last digit's zone
  ("overpunch"). GnuCOBOL default for ASCII: positive `0-9`, negative `p-y`.

## Arithmetic
- Without `ROUNDED`, results are **truncated** toward zero to the target's decimal places.
- With `ROUNDED` the default mode is round-half-away-from-zero (`ROUND_HALF_UP` in
  Python `decimal` applies to magnitude, which matches).
- Without `ON SIZE ERROR`, high-order digits that do not fit the target PIC are silently
  dropped (value mod 10^integer_digits). With it, the target is left unchanged.
- `COMPUTE` intermediate precision is wider than the target; truncate/round only on store.
- Moving a signed value into an unsigned field drops the sign.

## Strings
- `PIC X(n)`: fixed width, padded with spaces on the right, truncated on the right.
- Comparisons pad the shorter operand with spaces.

## Porting rules
- Use `decimal.Decimal` with explicit quantize at every COBOL store point.
- Model each record as a fixed-width layout; never trim trailing spaces implicitly.
