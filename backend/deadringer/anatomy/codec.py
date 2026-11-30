"""Encode and decode fixed-width COBOL records, byte-compatible with GnuCOBOL (ASCII).

Value model:
- alphanumeric fields are `str` of exactly the field length (space padded)
- numeric fields are `Decimal` with exactly `scale` decimal places

Signed DISPLAY fields use trailing embedded sign ("overpunch"). GnuCOBOL writes positive
digits unchanged and negative last digits as `p`..`y` (digit + 0x40). On decode we also
accept the EBCDIC-style overpunch letters (`{A-I}` positive, `}J-R` negative) that appear in
data converted from mainframes.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from decimal import Decimal
from typing import Literal

from deadringer.anatomy.schema import AnatomyError, Field, Schema, Value

Framing = Literal["line", "fixed", "jsonl"]

_NEG_ASCII = {chr(ord("0") + d + 0x40): d for d in range(10)}  # p..y
_POS_EBCDIC = {"{": 0, **{chr(ord("A") + d - 1): d for d in range(1, 10)}}
_NEG_EBCDIC = {"}": 0, **{chr(ord("J") + d - 1): d for d in range(1, 10)}}


class DecodeError(AnatomyError):
    def __init__(self, field: str, raw: bytes, reason: str):
        super().__init__(f"{field}: {reason} (raw {raw!r})")
        self.field = field
        self.raw = raw


def _unscaled(f: Field, value: Value) -> int:
    if not isinstance(value, Decimal | int):
        raise AnatomyError(f"{f.name}: expected a number, got {value!r}")
    d = Decimal(value)
    q = d.scaleb(f.scale)
    if q != q.to_integral_value():
        raise AnatomyError(f"{f.name}: {value} has more than {f.scale} decimal places")
    n = int(q)
    if n < 0 and not f.signed:
        raise AnatomyError(f"{f.name}: negative value {value} in an unsigned field")
    if abs(n) > f.max_unscaled:
        raise AnatomyError(f"{f.name}: {value} does not fit {f.pic()}")
    return n


def encode_field(f: Field, value: Value) -> bytes:
    if f.kind == "alnum":
        if not isinstance(value, str):
            raise AnatomyError(f"{f.name}: expected text, got {value!r}")
        try:
            raw = value.encode("latin-1")
        except UnicodeEncodeError as exc:
            raise AnatomyError(f"{f.name}: non latin-1 text {value!r}") from exc
        if len(raw) > f.length:
            raise AnatomyError(f"{f.name}: {len(raw)} chars do not fit X({f.length})")
        return raw.ljust(f.length, b" ")

    n = _unscaled(f, value)
    digits = str(abs(n)).rjust(f.digits, "0")
    if f.kind == "display":
        if f.signed and n < 0:
            digits = digits[:-1] + chr(ord(digits[-1]) + 0x40)
        return digits.encode("ascii")

    # packed decimal: an odd number of nibbles plus the sign nibble
    nibbles = digits.rjust(f.length * 2 - 1, "0")
    sign = 0xF if not f.signed else (0xD if n < 0 else 0xC)
    values = [int(c) for c in nibbles] + [sign]
    return bytes((values[i] << 4) | values[i + 1] for i in range(0, len(values), 2))


def decode_field(f: Field, raw: bytes) -> Value:
    if len(raw) != f.length:
        raise DecodeError(f.name, raw, f"expected {f.length} bytes, got {len(raw)}")
    if f.kind == "alnum":
        return raw.decode("latin-1")

    if f.kind == "display":
        text = raw.decode("latin-1")
        last = text[-1]
        negative = False
        if last in _NEG_ASCII:
            last, negative = str(_NEG_ASCII[last]), True
        elif last in _NEG_EBCDIC:
            last, negative = str(_NEG_EBCDIC[last]), True
        elif last in _POS_EBCDIC:
            last = str(_POS_EBCDIC[last])
        body = text[:-1] + last
        if not body.isdigit() or not body.isascii():
            raise DecodeError(f.name, raw, "not a valid numeric DISPLAY value")
        if negative and not f.signed:
            raise DecodeError(f.name, raw, "negative sign in an unsigned field")
        n = -int(body) if negative else int(body)
    else:
        nibbles = []
        for b in raw:
            nibbles += [b >> 4, b & 0xF]
        sign = nibbles.pop()
        if any(d > 9 for d in nibbles):
            raise DecodeError(f.name, raw, "invalid packed-decimal digit")
        if sign not in (0xA, 0xB, 0xC, 0xD, 0xE, 0xF):
            raise DecodeError(f.name, raw, "invalid packed-decimal sign nibble")
        n = int("".join(map(str, nibbles)) or "0")
        if sign in (0xB, 0xD):
            n = -n
        if abs(n) > f.max_unscaled:
            raise DecodeError(f.name, raw, f"value exceeds {f.pic()}")
    return Decimal(n).scaleb(-f.scale)


def encode_record(schema: Schema, values: Mapping[str, Value]) -> bytes:
    """Encode one record. FILLER fields default to spaces; data fields are required."""
    out = bytearray()
    for f in schema.fields:
        if f.name in values:
            out += encode_field(f, values[f.name])
        elif f.filler:
            out += b" " * f.length
        else:
            raise AnatomyError(f"{f.name}: missing value")
    return bytes(out)


def decode_record(schema: Schema, raw: bytes, *, include_filler: bool = False) -> dict[str, Value]:
    if len(raw) != schema.length:
        raise DecodeError(
            schema.name, raw[:40], f"record is {len(raw)} bytes, expected {schema.length}"
        )
    return {
        f.name: decode_field(f, raw[f.offset : f.offset + f.length])
        for f in schema.fields
        if include_filler or not f.filler
    }


def encode_file(
    schema: Schema, records: Iterable[Mapping[str, Value]], framing: Framing = "line"
) -> bytes:
    """Encode records as a LINE SEQUENTIAL ('line') or record SEQUENTIAL ('fixed') file, or
    as JSON lines ('jsonl', for corpses that are functions rather than record programs)."""
    if framing == "jsonl":
        return encode_jsonl(schema, records)
    chunks = [encode_record(schema, r) for r in records]
    if framing == "fixed":
        return b"".join(chunks)
    for c in chunks:
        if b"\n" in c or b"\r" in c:
            raise AnatomyError(f"{schema.name}: binary data cannot use line framing")
    return b"".join(c + b"\n" for c in chunks)


def split_file(schema: Schema, data: bytes, framing: Framing = "line") -> list[bytes]:
    """Split a file into raw records.

    GnuCOBOL strips trailing spaces when writing LINE SEQUENTIAL records, so short lines are
    padded back to the record length here.
    """
    if framing == "fixed":
        if len(data) % schema.length:
            raise DecodeError(schema.name, data[-40:], "file size is not a multiple of the record")
        return [data[i : i + schema.length] for i in range(0, len(data), schema.length)]
    lines = data.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    out = []
    for line in lines:
        line = line.rstrip(b"\r")
        if len(line) > schema.length:
            raise DecodeError(schema.name, line[:40], f"line longer than {schema.length} bytes")
        out.append(line.ljust(schema.length, b" "))
    return out


def decode_file(
    schema: Schema, data: bytes, framing: Framing = "line", *, include_filler: bool = False
) -> list[dict[str, Value]]:
    if framing == "jsonl":
        return decode_jsonl(schema, data)
    return [
        decode_record(schema, r, include_filler=include_filler)
        for r in split_file(schema, data, framing)
    ]


# --- JSON lines --------------------------------------------------------------------------
# One JSON object per line; every field value is a string, so both sides agree on the exact
# text (no float or integer reinterpretation between Python 2 and Python 3).


def encode_jsonl(schema: Schema, records: Iterable[Mapping[str, Value]]) -> bytes:
    lines = []
    for r in records:
        missing = [f.name for f in schema.data_fields if f.name not in r]
        if missing:
            raise AnatomyError(f"{schema.name}: missing {', '.join(missing)}")
        obj = {f.name: str(r[f.name]) for f in schema.data_fields}
        lines.append(json.dumps(obj, ensure_ascii=True, sort_keys=True))
    return "".join(line + "\n" for line in lines).encode("ascii")


def decode_jsonl(schema: Schema, data: bytes) -> list[dict[str, Value]]:
    out: list[dict[str, Value]] = []
    for n, line in enumerate(data.decode("utf-8", errors="strict").splitlines()):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise DecodeError(schema.name, line[:40].encode(), f"line {n + 1}: not JSON") from exc
        if not isinstance(obj, dict):
            raise DecodeError(schema.name, line[:40].encode(), f"line {n + 1}: not an object")
        rec: dict[str, Value] = {}
        for f in schema.data_fields:
            if f.name not in obj:
                raise DecodeError(schema.name, line[:40].encode(), f"line {n + 1}: no {f.name}")
            value = obj[f.name]
            rec[f.name] = value if isinstance(value, str) else json.dumps(value)
        out.append(rec)
    return out
