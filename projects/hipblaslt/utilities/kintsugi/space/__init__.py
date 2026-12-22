# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Read ``kintsugi.space/1`` documents without the generator."""

from .reader import (
    light,
    load,
    load_query,
    row_index,
    row_key,
    rows,
    section_fields,
    strokes,
    support,
    validate,
)

__all__ = [
    "light",
    "load",
    "load_query",
    "row_index",
    "row_key",
    "rows",
    "section_fields",
    "strokes",
    "support",
    "validate",
]
