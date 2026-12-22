# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A reader for ``kintsugi.space/1`` that needs only the standard library.

The contract itself (typed values, support, strokes, request states) and the evidence
validator are defined once, beside the generator, in modules that import nothing from it;
the benchmarks installation ships both, so evidence is always checked. This reader checks a
document against that contract and answers the questions the page answers.
"""

from tensilelite.Kintsugi.space.evidence import validate_evidence
from tensilelite.Kintsugi.space.schema import (
    SCHEMA,
    SpaceError,
    light,
    row_index,
    row_key,
    section_fields,
    strokes,
    support,
    validate,
    witness_rows,
)

from ..schema import SchemaError, decode


def load(data: bytes) -> dict:
    """Decode and check one document. Duplicate fields and broken invariants are errors."""
    document = decode(data)
    try:
        validate(document)
        validate_evidence(document)
    except SpaceError as error:
        raise SchemaError(str(error)) from error
    return document


def rows(document: dict, section: int = 0) -> list:
    """Every slot of one witness section as a complete row, capability facts included."""
    part = document["witnesses"][section]
    return witness_rows(part, section_fields(document, part))


__all__ = [
    "SCHEMA",
    "light",
    "load",
    "row_index",
    "row_key",
    "rows",
    "section_fields",
    "strokes",
    "support",
    "validate",
    "validate_evidence",
]
