# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Verification records. Per-call times are in us, not totals for 48 iterations."""

import math
import re
from fractions import Fraction
from statistics import median
from typing import Protocol

from .contracts import document, fields, finite, is_hex, require

REPEATS = 5
MOCK_DEVICE = {
    "git_sha": "0" * 40,
    "gpu_sku": "MOCK",
    "pci_device": "0x0000",
    "pci_revision": "0x00",
    "power_cap_w": 0,
    "vbios": "MOCK",
    "rocm_version": "MOCK",
}


class Verifier(Protocol):
    def verify(self, edit: dict) -> dict:
        """Return one optgraph.verify/1 record, never a substitute solution."""
        ...


def validate_provenance(device):
    require(
        isinstance(device, dict) and device.keys() == MOCK_DEVICE.keys(),
        "invalid provenance fields",
    )
    require(is_hex(device["git_sha"], 40), "invalid library git_sha")
    require(finite(device["power_cap_w"]) and device["power_cap_w"] > 0, "invalid power cap")
    patterns = {
        "gpu_sku": r"[A-Za-z0-9 _-]{1,64}",
        "pci_device": r"0x[0-9a-fA-F]{4}",
        "pci_revision": r"0x[0-9a-fA-F]{2}",
        "vbios": r"[A-Za-z0-9._-]{1,96}",
        "rocm_version": r"[0-9]+\.[0-9]+(?:\.[0-9]+)?(?:[-+][A-Za-z0-9._-]+)?",
    }
    for name, pattern in patterns.items():
        value = device[name]
        require(
            isinstance(value, str) and value.strip() and re.fullmatch(pattern, value),
            f"invalid {name}",
        )


def result(edit, verifier, provenance, floor, argv=()):
    """Start fail-closed; completion requires every slot of every pair."""
    require(finite(floor) and 0 <= floor < 100, "invalid noise floor")
    return {
        "schema": "optgraph.verify/1",
        "edit_id": edit["id"],
        "verifier": verifier,
        "argv": list(argv),
        "s_median_us": None,
        "t_median_us": None,
        "ln_ratio": None,
        "noise_floor_pct": floor,
        "repeats": REPEATS,
        "bitwise_ok": None,
        "decision": "error",
        "provenance": provenance,
    }


def _log_stdev(samples):
    """Round the exact sample variance of the float logs before sqrt, as in Python 3.10."""
    logs = [Fraction(math.log(sample)) for sample in samples]
    mean = sum(logs) / len(logs)
    variance = sum((value - mean) ** 2 for value in logs) / (len(logs) - 1)
    return math.sqrt(float(variance))


def measure(record, pairs, bitwise_ok=None):
    """Keep the raw E1b sign; require both fixed and measured margins for delivery."""
    require(isinstance(pairs, list) and len(pairs) == REPEATS, "incomplete ST pairs")
    require(bitwise_ok is None or type(bitwise_ok) is bool, "invalid bitwise result")
    for pair in pairs:
        require(isinstance(pair, dict) and pair.keys() == {"S", "T"}, "invalid ST pair")
        require(all(finite(value) and value > 0 for value in pair.values()), "invalid timing")
    baseline, edited = (median(pair[arm] for pair in pairs) for arm in "ST")
    ratio = edited / baseline
    require(math.isfinite(ratio) and ratio > 0, "invalid timing ratio")
    ln_ratio = math.log(ratio)
    sd_log = {arm: _log_stdev(pair[arm] for pair in pairs) for arm in "ST"}
    dispersion = math.hypot(sd_log["S"], sd_log["T"])
    floor = record["noise_floor_pct"]
    delta = 100 * (edited - baseline)
    margin = floor * baseline
    decision = "unresolved"
    if bitwise_ok is False:
        decision = "loss"
    elif floor == 0 or abs(ln_ratio) > dispersion:
        if delta > margin:
            decision = "loss"
        elif delta < -margin:
            decision = "win"
    return dict(
        record,
        pairs_us=pairs,
        s_median_us=baseline,
        t_median_us=edited,
        ln_ratio=ln_ratio,
        sd_log=sd_log,
        dispersion_log=dispersion,
        bitwise_ok=bitwise_ok,
        decision=decision,
    )


class MockVerifier:
    def __init__(self, fixture, noise_floor_pct=1.0):
        document(fixture, "mock", "cases")
        self.cases = fixture["cases"]
        require(isinstance(self.cases, dict), "invalid cases")
        self.default = fixture.get("default")
        self.floor = noise_floor_pct

    def verify(self, edit):
        record = result(edit, "mock", MOCK_DEVICE, self.floor)
        case = self.cases.get(edit["id"], self.default)
        if case is None:
            return dict(record, detail="no mock fixture for edit")
        fields(case, "pairs_us")
        return measure(record, case["pairs_us"], case.get("bitwise_ok"))


class CompileBenchVerifier:
    """Reserved for code-object edits. Never fall through to an indexed runtime run."""

    def verify(self, edit):
        return dict(
            result(edit, "compile-bench", {}, 0), detail="compile-and-bench is not implemented"
        )
