# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Opt-in incumbent analysis. Importing this package does not enable tracing.

Public names load their modules on first use, so ``tensilelite.Kintsugi.parameters``
stays importable without loading the kernel generator.
"""

from importlib import import_module

_EXPORTS = {
    "Fingerprint": "fingerprint",
    "Oracle": "legality",
    "Trace": "derivation_trace",
    "TunableParameter": "parameters",
    "Verdict": "legality",
    "dumps": "legality",
    "enumerate_edits": "planner",
    "equivalence_groups": "fingerprint",
    "load_logic": "logic_loader",
    "solution_fingerprints": "planner",
    "track": "derivation_trace",
    "tunable_parameter": "parameters",
    "tunable_parameters": "parameters",
}

__all__ = sorted(_EXPORTS)


def __getattr__(name):
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(f".{_EXPORTS[name]}", __name__), name)
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | set(_EXPORTS))
