# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The sizes a zero-shot library is chosen and verified on: no size is known in advance.

``sobol`` draws scrambled Sobol points in (log M, log N, log K) over the practical box, so every
octave of every dimension is sampled evenly. ``boundary_strata`` adds the sizes where a GEMM
changes behaviour: M or N below a tile or a vector width, prime and unaligned dimensions,
CU-starved long K, short K, skinny outputs and large compute-bound squares. Each size carries
the regime it falls in (``regime``): the aspect of its output, its arithmetic intensity against
the device's ridge point and whether a reference tile saturates the device's CUs.
"""

from __future__ import annotations

import math

import numpy as np

BOX = {"m": (1, 32768), "n": (1, 32768), "k": (1, 65536)}
# Reference tile for the CU-saturation regime (a common square WMMA macro tile).
REFERENCE_TILE = 128


def _shape(m, n, k, stratum):
    return {"m": int(m), "n": int(n), "k": int(k), "batch": 1, "stratum": stratum}


def _log_uniform(u, low, high):
    return int(round(math.exp(math.log(low) + u * (math.log(high) - math.log(low)))))


def sobol(count, seed, box=BOX, stratum="sobol"):
    """``count`` scrambled Sobol sizes, log-uniform over ``box`` (powers of two keep balance)."""
    from scipy.stats import qmc

    sampler = qmc.Sobol(d=3, scramble=True, seed=seed)
    points = sampler.random(count)
    out = []
    for u_m, u_n, u_k in points:
        out.append(
            _shape(
                _log_uniform(u_m, *box["m"]),
                _log_uniform(u_n, *box["n"]),
                _log_uniform(u_k, *box["k"]),
                stratum,
            )
        )
    return out


def halton(count, seed, low, high, stratum):
    """``count`` scrambled Halton sizes log-uniform in the per-axis ``low``..``high`` box."""
    from scipy.stats import qmc

    sampler = qmc.Halton(d=3, scramble=True, seed=seed)
    out = []
    for point in sampler.random(count):
        out.append(
            _shape(*(_log_uniform(u, lo, hi) for u, lo, hi in zip(point, low, high)), stratum)
        )
    return out


def _primes(low, high, count, rng):
    found = []
    while len(found) < count:
        value = int(rng.integers(low, high))
        if value > 1 and all(value % p for p in range(2, int(value**0.5) + 1)):
            found.append(value)
    return found


def boundary_strata(seed, per_stratum=48):
    """Sizes at the hardware discontinuities, ``per_stratum`` per stratum (Halton draws)."""
    rng = np.random.default_rng(seed)
    out = []
    tiny = [1, 2, 3, 4, 5, 7, 8, 9, 15, 16, 17, 31, 32, 33]
    for index in range(per_stratum):
        # Every tiny value on both axes (index // len(tiny) varies the partner size).
        small = tiny[(index // 2) % len(tiny)]
        big = halton(1, seed + 100 + index, (64, 64, 64), (32768, 32768, 32768), "")[0]
        out.append(_shape(small, big["n"], big["k"], "tiny_m"))
        out.append(_shape(big["m"], small, big["k"], "tiny_n"))
    primes = _primes(2, 16384, 3 * per_stratum, rng)
    for index in range(per_stratum):
        out.append(_shape(*primes[3 * index : 3 * index + 3], "prime"))
    for shape in halton(per_stratum, seed + 1, (65, 65, 65), (16383, 16383, 16383), "unaligned"):
        shape.update({axis: shape[axis] | 1 for axis in ("m", "n", "k")})
        out.append(shape)
    out += halton(per_stratum, seed + 2, (1, 1, 8192), (1024, 1024, 65536), "long_k")
    out += halton(per_stratum, seed + 3, (1024, 1024, 1), (32768, 32768, 128), "short_k")
    out += halton(per_stratum, seed + 4, (1, 2048, 256), (64, 32768, 16384), "skinny_m")
    out += halton(per_stratum, seed + 5, (2048, 1, 256), (32768, 64, 16384), "skinny_n")
    for shape in halton(per_stratum, seed + 6, (2048, 1, 1), (16384, 1, 1), "large_square"):
        side = shape["m"]
        k = int(side * (0.5 + rng.random()))
        out.append(_shape(side, side, k, "large_square"))
    return out


def key(shape):
    return (shape["m"], shape["n"], shape["k"], shape.get("batch", 1))


def exclude(shapes, reserved):
    """``shapes`` without any size of ``reserved`` (after integer rounding)."""
    taken = {key(shape) for shape in reserved}
    return [shape for shape in shapes if key(shape) not in taken]


def dedupe(shapes):
    seen, out = set(), []
    for shape in shapes:
        key = (shape["m"], shape["n"], shape["k"], shape["batch"])
        if key not in seen:
            seen.add(key)
            out.append(shape)
    return out


def regime(shape, ridge):
    """``aspect/intensity/saturation`` of a size; ``ridge`` is the device's flop-per-byte ridge."""
    m, n, k = shape["m"], shape["n"], shape["k"]
    ratio = math.log2(max(m, 1) / max(n, 1))
    aspect = "tall" if ratio > 2 else "wide" if ratio < -2 else "balanced"
    flops = 2.0 * m * n * k
    traffic = shape.get("bytes") or (m * k + k * n + m * n) * 2.0
    intensity = flops / traffic
    level = "memory" if intensity < ridge / 4 else "compute" if intensity >= ridge else "mixed"
    tiles = math.ceil(m / REFERENCE_TILE) * math.ceil(n / REFERENCE_TILE)
    saturation = "saturated" if tiles >= shape.get("cus", 64) else "starved"
    return f"{aspect}/{level}/{saturation}"


def to_problems(shapes):
    return [{key: shape[key] for key in ("m", "n", "k", "batch")} for shape in shapes]
