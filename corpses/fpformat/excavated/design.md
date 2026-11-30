# Design Document: fpformat

## Files

- `INPUT` (input): JSONL, one call per line. Each call has x (converted by x_type to a Python 2 str, int/long or float), digs (int) and the function to call (fix or sci). Empty here.
- `OUTPUT` (output): JSONL, one record per call: {"result": <return value>, "error": ""}, or {"result": "", "error": "<ExceptionClassName>"} when the call raises. Empty here.

## Paragraphs

- `NotANumber`: ValueError subclass raised by extract when text does not match the number grammar. The string fallback in the except TypeError branch is never used on 2.7.
- `extract`: Match a string against the decimal grammar and return (sign, intpart without leading zeros, fraction digits, integer exponent), or raise NotANumber. (R2, R3, R4, R9)
- `unexpo`: Fold a decimal exponent into intpart and fraction by moving the point, padding with zeros as needed. (R5)
- `roundfrac`: Pad the fraction with zeros, or round it half-up on the next digit, to exactly digs fraction digits (or to -digs zeroed integer digits when digs is negative). (R6, R7, R10)
- `fix`: Return the fixed-point string for x with digs fraction digits. Unparseable input is returned unchanged. (R1, R3, R5, R6, R7, R8)
- `sci`: Return the scientific string d.ddde+XXX for x with max(0,digs) fraction digits. Unparseable input raises NotANumber. (R1, R4, R9, R10, R11, R12)
- `test`: Interactive loop reading (x, digs) with input() and printing x, fix and sci. Returns None on EOF or Ctrl-C. The harness does not call it. (R13)
