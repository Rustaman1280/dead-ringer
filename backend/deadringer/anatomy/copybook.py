"""Parse COBOL copybooks / record descriptions into a `Schema`.

Supported: level numbers, group items, FILLER, PIC X/A/9/S/V with repeat counts,
USAGE DISPLAY and COMP-3 / PACKED-DECIMAL, simple OCCURS n (TIMES), VALUE (ignored),
level 88 condition names (ignored). Anything else fails with an `AnatomyError` that names
the item and the clause, so the user knows exactly why a corpse cannot be dissected.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from deadringer.anatomy.schema import AnatomyError, Field, Kind, Schema

_UNSUPPORTED_CLAUSES = {
    "REDEFINES": "REDEFINES",
    "COMP": "COMP/BINARY",
    "COMP-1": "COMP-1",
    "COMP-2": "COMP-2",
    "COMP-4": "COMP-4",
    "COMP-5": "COMP-5",
    "BINARY": "COMP/BINARY",
    "INDEX": "USAGE INDEX",
    "POINTER": "USAGE POINTER",
    "DEPENDING": "OCCURS DEPENDING ON",
    "SYNC": "SYNCHRONIZED",
    "SYNCHRONIZED": "SYNCHRONIZED",
    "JUSTIFIED": "JUSTIFIED",
    "JUST": "JUSTIFIED",
    "SEPARATE": "SIGN SEPARATE",
    "LEADING": "SIGN LEADING",
}

_PIC_TOKEN = re.compile(r"([XA9SVP])(?:\((\d+)\))?")


def strip_source(text: str, *, fixed: bool = True) -> str:
    """Return the code area without comments.

    Fixed format (the mainframe default): columns 1-6 are a sequence area, column 7 is the
    indicator (`*` or `/` marks a comment), code is columns 8-72, the rest is ignored.
    Free format: `*>` starts a comment.
    """
    out = []
    for line in text.splitlines():
        if fixed:
            if len(line) < 8 or line[6] in "*/":
                continue
            out.append(line[7:72])
        else:
            out.append(line.split("*>", 1)[0])
    return "\n".join(out)


@dataclass
class _Item:
    level: int
    name: str
    pic: str | None = None
    usage: str = "DISPLAY"
    occurs: int = 1
    children: list[_Item] = field(default_factory=list)


def _parse_pic(item: str, pic: str) -> tuple[Kind, int, int, bool, int]:
    """Return (kind-without-usage, digits, scale, signed, display_length)."""
    pic = pic.upper().rstrip(".")
    pos = 0
    signed = False
    alnum_len = 0
    int_digits = 0
    scale = 0
    after_v = False
    for m in _PIC_TOKEN.finditer(pic):
        if m.start() != pos:
            raise AnatomyError(f"{item}: unsupported PIC symbol in {pic!r} (editing pictures)")
        pos = m.end()
        sym, rep = m.group(1), int(m.group(2) or 1)
        if sym in "XA":
            alnum_len += rep
        elif sym == "9":
            if after_v:
                scale += rep
            else:
                int_digits += rep
        elif sym == "S":
            if m.start() != 0:
                raise AnatomyError(f"{item}: S must be the first symbol in {pic!r}")
            signed = True
        elif sym == "V":
            after_v = True
        elif sym == "P":
            raise AnatomyError(f"{item}: PIC P (scaling positions) is not supported")
    if pos != len(pic):
        raise AnatomyError(f"{item}: unsupported PIC symbol in {pic!r} (editing pictures)")
    if alnum_len and (int_digits or scale):
        raise AnatomyError(f"{item}: mixed alphanumeric/numeric PIC {pic!r} is not supported")
    if alnum_len:
        return "alnum", 0, 0, False, alnum_len
    digits = int_digits + scale
    if digits == 0:
        raise AnatomyError(f"{item}: numeric PIC {pic!r} has no digits")
    if digits > 31:
        raise AnatomyError(f"{item}: more than 31 digits is not supported")
    return "display", digits, scale, signed, digits


def _tokenize_entries(code: str) -> list[list[str]]:
    """Split data-description entries (each ends with a period followed by space/EOL)."""
    flat = " ".join(code.split())
    # Remove quoted literals so periods inside VALUE '...' do not split entries.
    literals: list[str] = []

    def keep(m: re.Match) -> str:
        literals.append(m.group(0))
        return f"\x00{len(literals) - 1}\x00"

    flat = re.sub(r"'[^']*'|\"[^\"]*\"", keep, flat)
    entries = []
    for chunk in re.split(r"\.(?:\s|$)", flat):
        words = chunk.split()
        if words:
            entries.append(words)
    return entries


def _parse_entry(words: list[str]) -> _Item | None:
    if not words[0].isdigit():
        raise AnatomyError(f"expected a level number, got {' '.join(words[:4])!r}")
    level = int(words[0])
    if level == 88:
        return None
    if level == 66:
        raise AnatomyError(f"level 66 RENAMES is not supported ({' '.join(words[:3])})")
    name = words[1].upper() if len(words) > 1 else "FILLER"
    rest = [w.upper() for w in words[2:]]
    if name in {"PIC", "PICTURE"}:  # unnamed item: `05 PIC X(10).`
        rest = [name, *rest]
        name = "FILLER"
    item = _Item(level=level, name=name)
    i = 0
    while i < len(rest):
        w = rest[i]
        if w in ("PIC", "PICTURE"):
            i += 1
            if i < len(rest) and rest[i] == "IS":
                i += 1
            item.pic = rest[i]
        elif w in ("COMP-3", "COMPUTATIONAL-3", "PACKED-DECIMAL"):
            item.usage = "COMP-3"
        elif w in ("USAGE", "IS", "DISPLAY", "TIMES"):
            pass
        elif w == "OCCURS":
            i += 1
            if not rest[i].isdigit():
                raise AnatomyError(f"{name}: OCCURS needs a fixed count")
            item.occurs = int(rest[i])
            if i + 2 < len(rest) and rest[i + 1] == "TO":
                raise AnatomyError(f"{name}: OCCURS ... TO ... DEPENDING ON is not supported")
        elif w == "VALUE" or w == "VALUES":
            i += 1
            if i < len(rest) and rest[i] in ("IS", "ARE"):
                i += 1
            # skip the literal (a single token after literal masking)
        elif w in _UNSUPPORTED_CLAUSES or w.startswith("COMPUTATIONAL"):
            label = _UNSUPPORTED_CLAUSES.get(w, w)
            raise AnatomyError(f"{name}: {label} is not supported")
        elif w in ("SIGN", "TRAILING"):
            pass  # default trailing embedded sign
        i += 1
    return item


def _build_tree(entries: list[list[str]]) -> list[_Item]:
    roots: list[_Item] = []
    stack: list[_Item] = []
    for words in entries:
        item = _parse_entry(words)
        if item is None:
            continue
        while stack and stack[-1].level >= item.level:
            stack.pop()
        if stack:
            if stack[-1].pic is not None:
                raise AnatomyError(f"{stack[-1].name}: elementary item cannot have children")
            stack[-1].children.append(item)
        else:
            roots.append(item)
        stack.append(item)
    return roots


def _layout(
    item: _Item,
    offset: int,
    path: tuple[str, ...],
    suffix: str,
    out: list[Field],
    groups: dict[str, tuple[int, int]],
) -> int:
    """Append fields for `item` (expanding OCCURS) and return the next offset."""
    for n in range(1, item.occurs + 1):
        sfx = f"{suffix}({n})" if item.occurs > 1 else suffix
        name = item.name + sfx
        start = offset
        if item.pic is None:
            if not item.children:
                raise AnatomyError(f"{item.name}: group item has no children and no PIC")
            for child in item.children:
                offset = _layout(child, offset, (*path, name), sfx, out, groups)
            if item.name != "FILLER":
                groups[name] = (start, offset - start)
        else:
            kind, digits, scale, signed, disp_len = _parse_pic(item.name, item.pic)
            if item.usage == "COMP-3":
                if kind == "alnum":
                    raise AnatomyError(f"{item.name}: COMP-3 on an alphanumeric PIC")
                kind = "packed"
                length = digits // 2 + 1
            else:
                length = disp_len
            out.append(
                Field(
                    name=name,
                    kind=kind,
                    offset=offset,
                    length=length,
                    digits=digits,
                    scale=scale,
                    signed=signed,
                    filler=item.name == "FILLER",
                    path=path,
                )
            )
            offset += length
    return offset


def parse_copybook(text: str, record: str | None = None, *, fixed: bool = True) -> Schema:
    """Parse a copybook. With several 01 records, pick one by name (default: the first)."""
    roots = _build_tree(_tokenize_entries(strip_source(text, fixed=fixed)))
    if not roots:
        raise AnatomyError("no data description entries found")
    if record is None:
        root = roots[0]
    else:
        matches = [r for r in roots if r.name == record.upper()]
        if not matches:
            names = ", ".join(r.name for r in roots)
            raise AnatomyError(f"record {record!r} not found (have: {names})")
        root = matches[0]
    fields: list[Field] = []
    groups: dict[str, tuple[int, int]] = {}
    if root.pic is not None:  # 01 with a PIC: single-field record
        length = _layout(root, 0, (), "", fields, groups)
    else:
        length = 0
        for child in root.children:
            length = _layout(child, length, (root.name,), "", fields, groups)
    return Schema(name=root.name, fields=tuple(fields), length=length, groups=groups)
