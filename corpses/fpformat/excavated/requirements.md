# Requirements Document: fpformat

## Introduction

Python 2 module that formats a number or numeric string as fixed-point text (fix) or scientific text (sci) with a requested number of digits after the point. It works on the decimal text, not on float arithmetic. The text is the string itself, or repr(x) for non-strings. Rounding is decimal half-up, decided by the single digit after the cut. The module has several Python 2 leaks: long ints print with an 'L', fix returns unparseable input unchanged, sci raises NotANumber, and zero in sci gets odd exponents.

_Excavated by the Dead Ringer Archaeologist. Each rule cites its source paragraph._

## Requirements

### R1: Non-string input is converted with Python 2 repr()

Source: `fix`, `sci`

#### Acceptance Criteria

1. WHEN x is not a str (the harness passes int, long or float) THEN the program SHALL Replace x with repr(x) and then treat it as text. int 5 gives '5'. A negative int gives '-5'. A float always gives the shortest round-trip repr: 1.5 gives '1.5', 5.0 gives '5.0', 0.0001 gives '0.0001', 1e-05 gives '1e-05', 1e15 gives '1000000000000000.0', 1e16 gives '1e+16', 1.5e+16 gives '1.5e+16', 1e100 gives '1e+100', and -0.0 gives '-0.0'. Exponent form has no '.0' and has at least two exponent digits with an explicit sign. A long gives digits followed by 'L' (e.g. '123456789012345678901L'). inf, -inf and nan give 'inf', '-inf', 'nan'.
2. Edge case: Float repr switches to exponent form at 1e16 and at 1e-05.
3. Edge case: Ints beyond 64 bits become long and carry the 'L' suffix.
4. Edge case: float('inf') and float('nan') become non-numeric text.

### R2: Accepted number grammar

Source: `extract`

#### Acceptance Criteria

1. WHEN The text is passed to extract THEN the program SHALL The whole text must match ^([-+]?)(\d*)((?:\.\d*)?)(([eE][-+]?\d+)?)$. Digits are ASCII 0-9 only. A single trailing '\n' is tolerated because '$' matches before it, and the newline is dropped from the output. Every part is optional, so '', '.', '-', '+', 'e5' and '.e3' all match and are treated as zero-ish values with empty intpart and fraction. Anything else (leading or trailing spaces, '5L', 'inf', 'nan', '1e', '1.2.3', '0x10', non-ASCII bytes, '1_0') does not match. Sign '+' becomes '' and '-' is kept. intpart has its leading '0' characters stripped, so it is '' or starts with 1-9. fraction loses its leading '.'. The exponent is int(text after e/E), so 'e+5', 'E5' and 'e-05' are valid.
2. Edge case: '007' gives intpart '7'.
3. Edge case: '0' and '000' give intpart ''.
4. Edge case: '1e+05' gives expo 5.
5. Edge case: An exponent too large for 64 bits becomes a long.
6. Edge case: '12\n' matches, '\n12' does not.

### R3: fix returns unparseable input unchanged

Source: `fix`, `extract`

#### Acceptance Criteria

1. WHEN fix gets text that does not match the grammar THEN the program SHALL Catch NotANumber and return x. For str input this is the original string, unmodified. For non-str input it is the repr string, for example 'inf', 'nan' or '123456789012345678901L'. No exception is raised and digs is ignored.
2. Edge case: fix('abc', 2) returns 'abc'.
3. Edge case: fix(' 1', 2) returns ' 1'.
4. Edge case: fix(float('inf'), 2) returns 'inf'.
5. Edge case: A long int returns its repr with the 'L'.

### R4: sci raises NotANumber on unparseable input

Source: `sci`, `extract`

#### Acceptance Criteria

1. WHEN sci gets text that does not match the grammar THEN the program SHALL extract raises NotANumber (a ValueError subclass), which propagates. The harness records the error 'NotANumber' and the result ''.
2. Edge case: sci('abc', 2), sci(float('inf'), 2), sci(float('nan'), 2) and sci(<long>, 2) all raise NotANumber.

### R5: Exponent expansion in fix

Source: `unexpo`, `fix`

#### Acceptance Criteria

1. WHEN The parsed text has a nonzero exponent THEN the program SHALL For expo > 0, move the point right: intpart += fraction[:expo], fraction = fraction[expo:], and if expo exceeds the fraction length, append '0'*(expo - len(fraction)) to intpart. For expo < 0, move the point left: intpart, fraction = intpart[:expo], intpart[expo:] + fraction, and if -expo exceeds the original intpart length, prepend '0'*(-expo - len(intpart)) to fraction. Leading zeros that result in intpart are stripped later by fix.
2. Edge case: fix('1e2', 2) returns '100.00'.
3. Edge case: fix('1.5e-3', 5) returns '0.00150'.
4. Edge case: fix(1e-05, 7) returns '0.0000100'.
5. Edge case: fix(1e16, 0) returns '10000000000000000'.
6. Edge case: An enormous exponent such as '1e1000000000' fails when building '0'*n, with MemoryError or OverflowError for a long exponent.

### R6: Padding and half-up rounding

Source: `roundfrac`, `fix`

#### Acceptance Criteria

1. WHEN roundfrac is applied with digs fraction digits THEN the program SHALL If len(fraction) <= digs, return fraction right-padded with '0' to length digs, with no rounding. Otherwise look at the single digit just after the kept digits (total[len(intpart)+digs] over intpart+fraction). If that digit is >= '5', add 1 to the kept number: the nearest non-'9' digit to the left is incremented, the digits after it become '0', and a run of 9s reaching the left edge prepends a '0' that becomes '1', which makes intpart one digit longer. Otherwise truncate. Only that one digit is examined, so 0.4999 at digs=0 gives 0 and 0.5 gives 1. The comparison is by character, so the decision is exactly half-up on the decimal text. This is not float rounding and not round().
2. Edge case: fix(2.675, 2) returns '2.68'.
3. Edge case: fix('0.005', 2) returns '0.01'.
4. Edge case: fix('0.7', 0) returns '1'.
5. Edge case: fix('9.99', 1) returns '10.0'.
6. Edge case: fix('99.5', 0) returns '100'.
7. Edge case: fix('0.4999', 0) returns '0'.

### R7: Negative digs rounds to tens, hundreds and so on

Source: `roundfrac`, `fix`

#### Acceptance Criteria

1. WHEN digs < 0 in fix THEN the program SHALL roundfrac rounds at the integer digit -digs places left of the point. It drops those digits, applies the half-up rule on the digit at that position, and replaces them with zeros. The result fraction is ''. If len(intpart)+digs < 0, the result is intpart '0'*(-digs) and fraction '', which fix then strips to '0'. Since digs <= 0, fix returns sign+intpart with no point.
2. Edge case: fix('1234', -2) returns '1200'.
3. Edge case: fix('1250', -2) returns '1300'.
4. Edge case: fix('500', -3) returns '1000'.
5. Edge case: fix('4', -3) returns '0'.
6. Edge case: fix('-4', -3) returns '-0'.
7. Edge case: fix('0.5', -1) returns '0'.

### R8: fix output layout

Source: `fix`

#### Acceptance Criteria

1. WHEN Normal formatting in fix THEN the program SHALL After roundfrac, strip leading zeros from intpart, and use '0' if it becomes empty. If digs > 0, return sign + intpart + '.' + fraction, where fraction has exactly digs digits. If digs <= 0, return sign + intpart with no point. The sign is '-' only if the text had '-', and it is kept even when the value rounds to zero.
2. Edge case: fix('', 2) returns '0.00'.
3. Edge case: fix('.', 1) returns '0.0'.
4. Edge case: fix('-', 0) returns '-0'.
5. Edge case: fix('+5', 1) returns '5.0'.
6. Edge case: fix(-0.0, 2) returns '-0.00'.
7. Edge case: fix('-0.001', 2) returns '-0.00'.
8. Edge case: fix(5, 0) returns '5'.
9. Edge case: fix(0, 3) returns '0.000'.
10. Edge case: fix('.5', 1) returns '0.5'.
11. Edge case: fix('1.5', 3) returns '1.500'.
12. Edge case: fix('12\n', 1) returns '12.0'.

### R9: sci normalisation to one leading digit

Source: `sci`, `extract`

#### Acceptance Criteria

1. WHEN sci formats a parsed number THEN the program SHALL Do not call unexpo. If intpart is non-empty, expo += len(intpart)-1, the first intpart digit becomes the leading digit, and the rest of intpart plus fraction becomes the fraction. If intpart is empty, strip leading '0' characters from fraction, decrementing expo once per zero stripped. If a digit remains, it becomes the leading digit and expo is decremented once more. If nothing remains, the leading digit is '0'.
2. Edge case: sci('123.45', 3) returns '1.235e+002'.
3. Edge case: sci('0.00123', 2) returns '1.23e-003'.
4. Edge case: sci('.5e3', 2) returns '5.00e+002'.
5. Edge case: sci(1e-05, 1) returns '1.0e-005'.

### R10: sci digit count and rounding

Source: `sci`, `roundfrac`

#### Acceptance Criteria

1. WHEN sci applies digs THEN the program SHALL digs is first set to max(0, digs), so a negative digs behaves as 0. roundfrac then pads or rounds half-up as in R6. If rounding carries out of the leading digit (intpart becomes 2 characters, e.g. '10'), the leading digit becomes '1', the fraction becomes intpart[1:] + fraction[:-1], and expo increases by 1. A point and fraction are written only if digs > 0; with digs of 0 or less only the leading digit appears, with no point.
2. Edge case: sci('9.5', 0) returns '1e+001'.
3. Edge case: sci('9.99', 1) returns '1.0e+001'.
4. Edge case: sci('123', -5) returns '1e+002'.
5. Edge case: sci('1.5', 0) returns '2e+000'.
6. Edge case: sci('1', 3) returns '1.000e+000'.

### R11: sci exponent text

Source: `sci`

#### Acceptance Criteria

1. WHEN sci builds the exponent THEN the program SHALL Append lowercase 'e' (the docstring says E, but the code writes 'e'), then a sign ('-' if expo < 0, else '+'), then repr(abs(expo)) left-padded with zeros to at least 3 characters. So the exponent has three or more digits: 'e+000', 'e-005', 'e+100', 'e+1000'.
2. Edge case: sci(1e100, 2) returns '1.00e+100'.
3. Edge case: sci(12345.678, 2) returns '1.23e+004'.
4. Edge case: sci(0.5, 1) returns '5.0e-001'.

### R12: Zero handling in sci

Source: `sci`

#### Acceptance Criteria

1. WHEN The value is zero (no non-zero digit anywhere) THEN the program SHALL The leading digit is '0'. The exponent is whatever remains after the stripped fractional zeros each decremented it: expo = (exponent from text) - (number of fraction zeros stripped). It is not forced to 0. This only happens when intpart is empty, which is the case for '0', '0.0', '.', '' and similar.
2. Edge case: sci(0, 2) returns '0.00e+000'.
3. Edge case: sci(0.0, 2) returns '0.00e-001' (repr '0.0' has one fraction zero).
4. Edge case: sci('0.00', 0) returns '0e-002'.
5. Edge case: sci(-0.0, 1) returns '-0.0e-001'.
6. Edge case: sci('0e5', 1) returns '0.0e+005'.

### R13: test() is interactive only

Source: `test`

#### Acceptance Criteria

1. WHEN test() is called THEN the program SHALL It loops on input('Enter (x, digs): '), evaluating the typed expression as a tuple, and prints x, fix(x,digs) and sci(x,digs). EOFError or KeyboardInterrupt ends the loop and the function returns None. Other errors propagate. It is not reachable through the harness's x/digs calls.
2. Edge case: With no stdin it returns None immediately.

## Quirks to preserve

- **Long ints keep the 'L' suffix** Because non-strings go through repr(), an int too large for 64 bits is a Python 2 long and its repr ends in 'L'. fix returns that text unchanged (e.g. '123456789012345678901L'), and sci raises NotANumber. In a rewrite, an int of at least 2**63 must behave this way, and so must one below -2**63. Smaller ints format normally. `fix`, `sci`
- **'L' can also appear inside sci exponent** int() of an exponent string larger than 64 bits yields a long. abs(expo) is then a long and repr() adds 'L', so sci('1e99999999999999999999', 1) ends in 'e+99999999999999999999L'. This is not padded further because its length is already over 3. `sci`, `extract`
- **fix swallows errors, sci does not** The same non-numeric input returns the input text from fix and raises NotANumber from sci. For str input fix returns the exact original string, including surrounding whitespace. `fix`, `sci`, `extract`
- **Rounding is half-up on one digit, not round() or float rounding** Only the digit right after the cut is tested (>= '5' rounds the magnitude up). Values like 2.675 round to 2.68, and 0.5 at digs=0 gives '1'. The rounding is away from zero for negatives, because the sign is handled separately. `roundfrac`, `fix`, `sci`
- **Negative zero and zero-rounded results keep the '-'** fix(-0.0, 1) returns '-0.0' and fix('-0.001', 2) returns '-0.00'. The sign is never dropped. `extract`, `fix`, `sci`
- **Zero in sci gets a negative exponent when written with fraction zeros** Stripping the fraction zeros decrements expo even though the value is zero. 0.0 gives 'e-001' and '0.000' gives 'e-003', but integer 0 gives 'e+000'. `sci`
- **sci uses lowercase e and a minimum of 3 exponent digits** The docstring says 'E[+-]ddd', but the code emits 'e', always with an explicit sign. `sci`
- **digs <= 0 differs between fix and sci** In fix, negative digs rounds integer digits (1234 with -2 gives '1200') and 0 suppresses the point. In sci, any digs <= 0 acts as 0, so only the leading digit is kept. `fix`, `sci`, `roundfrac`
- **Trailing newline accepted** Because '$' matches before a final '\n', the strings '12\n' and '1.5\n' are valid numbers. A successful result does not include the newline. `extract`
- **Odd matches for empty-ish strings** '', '.', '+', '-', 'e5' and '.e3' all match the grammar and are treated as zero. fix gives '0' with the requested zeros and sci gives zero with a possibly negative exponent. `extract`, `fix`, `sci`
- **Huge digs or huge exponents** Zero padding is built with '0'*n, so very large digs or exponents fail with MemoryError, or OverflowError when n is a long. The harness records the class name. `unexpo`, `roundfrac`, `fix`, `sci`
- **Float repr range decides the text, so very large and small floats take the exponent path** Floats >= 1e16 or < 1e-4 have exponent repr (for example '1e+16' and '1e-05'), which is then expanded by unexpo in fix or normalised directly in sci. `fix`, `sci`, `unexpo`
