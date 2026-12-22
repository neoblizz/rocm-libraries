# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""TensileLite's configuration space as a document: fields, witnesses and nothing inferred.

``schema`` and ``evidence`` need only the standard library, so a reader without the
generator can import them. ``catalog``, ``rules``, ``probe``, ``activate``, ``copies`` and
``gates`` load the generator on first use.
"""

from importlib import import_module

_EXPORTS = {
    "SCHEMA": "schema",
    "activate": "activate",
    "attach": "evidence",
    "build_catalog": "catalog",
    "classify": "schema",
    "consumed_records": "copies",
    "forecast_text": "evidence",
    "light": "schema",
    "rule_inventory": "rules",
    "strip_evidence": "evidence",
    "strokes": "schema",
    "support": "schema",
    "validate_evidence": "evidence",
}

__all__ = sorted(_EXPORTS)


def __getattr__(name):
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(f".{_EXPORTS[name]}", __name__), name)
    globals()[name] = value
    return value
