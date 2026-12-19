# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Decide a paired measurement from per-call times, in microseconds."""

import math
from statistics import median, variance

from .schema import require


def decide(pairs_us, noise_floor_pct, bitwise_ok=None):
    """Compare the median change with both a fixed margin and observed noise.

    Compute sample variance before taking the square root so saved measurements
    replay with the same rounding across Python versions.
    """
    require(
        type(noise_floor_pct) in (int, float) and 0 < noise_floor_pct < 100,
        "noise_floor_pct must be between 0 and 100",
    )
    require(
        bitwise_ok is None or type(bitwise_ok) is bool,
        "expected a boolean bitwise result",
    )
    require(
        isinstance(pairs_us, list) and len(pairs_us) >= 2,
        "need at least two timing pairs",
    )
    for pair in pairs_us:
        require(
            isinstance(pair, dict) and pair.keys() == {"baseline", "edited"},
            "expected a baseline and edited time in each pair",
        )
        require(
            all(
                type(time) in (int, float) and 0 < time < math.inf
                for time in pair.values()
            ),
            "expected positive finite timings",
        )

    baseline = median(pair["baseline"] for pair in pairs_us)
    edited = median(pair["edited"] for pair in pairs_us)
    ratio = edited / baseline
    require(0 < ratio < math.inf, "timing ratio is out of range")
    ln_ratio = math.log(ratio)
    sd_log = {
        name: math.sqrt(variance(math.log(pair[name]) for pair in pairs_us))
        for name in ("baseline", "edited")
    }
    dispersion = math.hypot(sd_log["baseline"], sd_log["edited"])
    decision = "unresolved"
    if bitwise_ok is False:
        decision = "loss"
    elif (
        abs(ln_ratio) > dispersion
        and 100 * abs(edited - baseline) > noise_floor_pct * baseline
    ):
        decision = "win" if edited < baseline else "loss"
    return {
        "baseline_median_us": baseline,
        "edited_median_us": edited,
        "ln_ratio": ln_ratio,
        "sd_log": sd_log,
        "dispersion_log": dispersion,
        "decision": decision,
    }
