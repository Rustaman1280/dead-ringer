"""Record schemas: the Anatomy of a corpse's data."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal

Kind = Literal["alnum", "display", "packed"]
Value = str | Decimal


class AnatomyError(ValueError):
    """A copybook clause or a value that Anatomy cannot represent."""


@dataclass(frozen=True)
class Field:
    """One elementary item, already expanded for OCCURS (names get `(i)` suffixes)."""

    name: str
    kind: Kind
    offset: int
    length: int  # bytes in the record
    digits: int = 0  # total numeric digits (integer + decimal)
    scale: int = 0  # digits after the implied decimal point (V)
    signed: bool = False
    filler: bool = False
    path: tuple[str, ...] = ()  # enclosing group names, outermost first

    @property
    def numeric(self) -> bool:
        return self.kind != "alnum"

    @property
    def max_unscaled(self) -> int:
        return 10**self.digits - 1

    def pic(self) -> str:
        """Human-readable PIC string, used in UI tables and specs."""
        if self.kind == "alnum":
            return f"X({self.length})"
        int_digits = self.digits - self.scale
        s = "S" if self.signed else ""
        body = f"9({int_digits})" if int_digits else ""
        if self.scale:
            body += f"V9({self.scale})"
        usage = " COMP-3" if self.kind == "packed" else ""
        return f"{s}{body}{usage}"


@dataclass(frozen=True)
class Schema:
    name: str
    fields: tuple[Field, ...]
    length: int
    groups: dict[str, tuple[int, int]] = field(default_factory=dict)  # name -> (offset, length)

    def field(self, name: str) -> Field:
        for f in self.fields:
            if f.name == name:
                return f
        raise KeyError(name)

    @property
    def data_fields(self) -> tuple[Field, ...]:
        """Fields that carry data (FILLER excluded)."""
        return tuple(f for f in self.fields if not f.filler)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "length": self.length,
            "fields": [
                {
                    "name": f.name,
                    "pic": f.pic(),
                    "kind": f.kind,
                    "offset": f.offset,
                    "length": f.length,
                    "digits": f.digits,
                    "scale": f.scale,
                    "signed": f.signed,
                    "filler": f.filler,
                    "path": list(f.path),
                }
                for f in self.fields
            ],
        }
