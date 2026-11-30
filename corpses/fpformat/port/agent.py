import sys
import re
import json

try:
    sys.set_int_max_str_digits(0)
except Exception:
    pass


class NotANumber(ValueError):
    pass


_numre = re.compile(r'^([-+]?)(\d*)((?:\.\d*)?)(([eE][-+]?\d+)?)$', re.ASCII)


def zeros(n):
    if n > sys.maxsize:
        raise OverflowError("cannot fit 'long' into an index-sized integer")
    if n > 10 ** 9:
        raise MemoryError()
    return '0' * n


def extract(s):
    m = _numre.match(s)
    if m is None:
        raise NotANumber(s)
    sign, intpart, fraction, expo = m.group(1), m.group(2), m.group(3), m.group(4)
    if sign == '+':
        sign = ''
    intpart = intpart.lstrip('0')
    if fraction:
        fraction = fraction[1:]
    if expo:
        expo = int(expo[1:])
    else:
        expo = 0
    return sign, intpart, fraction, expo


def unexpo(intpart, fraction, expo):
    if expo > 0:
        f = len(fraction)
        intpart, fraction = intpart + fraction[:expo], fraction[expo:]
        if expo > f:
            intpart = intpart + zeros(expo - f)
    elif expo < 0:
        i = len(intpart)
        intpart, fraction = intpart[:expo], intpart[expo:] + fraction
        if expo < -i:
            fraction = zeros(-expo - i) + fraction
    return intpart, fraction


def roundfrac(intpart, fraction, digs):
    f = len(fraction)
    if f <= digs:
        return intpart, fraction + zeros(digs - f)
    i = len(intpart)
    if i + digs < 0:
        return zeros(-digs), ''
    total = list(intpart + fraction)
    nextdigit = total[i + digs]
    if nextdigit >= '5':
        n = i + digs - 1
        while n >= 0:
            if total[n] == '9':
                total[n] = '0'
                n -= 1
            else:
                total[n] = chr(ord(total[n]) + 1)
                break
        else:
            total.insert(0, '1')
            i += 1
    kept = ''.join(total[:i + digs])
    if digs < 0:
        return kept + zeros(-digs), ''
    return kept[:i], kept[i:]


def fix(x, digs):
    if not isinstance(x, str):
        x = pyrepr(x)
    try:
        sign, intpart, fraction, expo = extract(x)
    except NotANumber:
        return x
    intpart, fraction = unexpo(intpart, fraction, expo)
    intpart, fraction = roundfrac(intpart, fraction, digs)
    intpart = intpart.lstrip('0')
    if not intpart:
        intpart = '0'
    if digs > 0:
        return sign + intpart + '.' + fraction
    return sign + intpart


def sci(x, digs):
    if not isinstance(x, str):
        x = pyrepr(x)
    digs = max(0, digs)
    sign, intpart, fraction, expo = extract(x)
    if not intpart:
        while fraction and fraction[0] == '0':
            expo -= 1
            fraction = fraction[1:]
        if fraction:
            lead = fraction[0]
            fraction = fraction[1:]
            expo -= 1
        else:
            lead = '0'
    else:
        lead = intpart[0]
        expo += len(intpart) - 1
        fraction = intpart[1:] + fraction
    intpart, fraction = roundfrac(lead, fraction, digs)
    if len(intpart) > 1:
        lead = intpart[0]
        fraction = intpart[1:] + fraction[:-1]
        expo += 1
    else:
        lead = intpart
    s = sign + lead
    if digs > 0:
        s = s + '.' + fraction[:digs]
    if expo < 0:
        e = '-'
    else:
        e = '+'
    a = abs(expo)
    r = str(a)
    if a > 2 ** 63 - 1:
        r += 'L'
    r = r.rjust(3, '0')
    return s + 'e' + e + r


def pyrepr(x):
    if isinstance(x, int):
        r = str(x)
        if x >= 2 ** 63 or x < -2 ** 63:
            r += 'L'
        return r
    return repr(x)


def main():
    out = []
    with open('INPUT') as fh:
        lines = [l for l in fh.read().split('\n') if l.strip()]
    for line in lines:
        d = json.loads(line)
        result = ''
        error = ''
        try:
            fn = d['fn']
            t = d['x_type']
            xs = d['x']
            if t in ('str', 'string', 'unicode'):
                x = xs
            elif t == 'float':
                x = float(xs)
            else:
                x = int(xs)
            digs = int(d['digs'])
            if fn == 'fix':
                result = fix(x, digs)
            else:
                result = sci(x, digs)
        except Exception as e:
            result = ''
            error = type(e).__name__
        out.append(json.dumps({"result": result, "error": error}))
    with open('OUTPUT', 'w') as fo:
        fo.write('\n'.join(out) + ('\n' if out else ''))


main()
