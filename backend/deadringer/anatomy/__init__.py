"""Anatomy: data layouts of a corpse (COBOL copybooks) and their byte codec."""

from deadringer.anatomy.codec import (
    DecodeError,
    decode_field,
    decode_file,
    decode_record,
    encode_field,
    encode_file,
    encode_record,
    split_file,
)
from deadringer.anatomy.copybook import parse_copybook
from deadringer.anatomy.schema import AnatomyError, Field, Schema, Value

__all__ = [
    "AnatomyError",
    "DecodeError",
    "Field",
    "Schema",
    "Value",
    "decode_field",
    "decode_file",
    "decode_record",
    "encode_field",
    "encode_file",
    "encode_record",
    "parse_copybook",
    "split_file",
]
