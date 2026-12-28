# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Predict the latency of a stored kernel on a GEMM size, on the CPU.

Two kinds of backend answer the same question, "how long does this kernel take on this size":

- ``roofline``: a first-order model in this file, with no dependency. It counts tiles, waves of
  workgroups, loop iterations and bytes, and bounds them by the nominal matrix throughput,
  L2 bandwidth and HBM bandwidth of the device. It is a ranking aid, not a measurement, and it
  is unvalidated: an agent must say so when it reports a number from it.
- ``origami-analytical`` and ``formocast``: Origami's models, through the existing
  ``origami-score`` executable. That executable scores the stored kernel of an exact row, so
  each (kernel, size) pair is laid out as one exact row of a scratch probe file, and the
  incumbent's latency (``base_us``) is read back. The edited endpoint the scorer also computes
  is a probe artefact and is discarded.
"""

import math
import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field, replace
from pathlib import Path

from ..schema import edit_id, encode, sha256
from .spec import TYPE_BYTES


@dataclass(frozen=True)
class Hardware:
    """Nominal device limits. Peaks are dense matrix TFLOPS by input type class."""

    arch: str
    name: str
    compute_units: int
    clock_ghz: float
    hbm_gbps: float
    lds_bytes: int
    peak_tflops: dict
    l2_bytes_per_clock_per_cu: float = 64.0
    launch_us: float = 4.0
    source: str = "nominal public specifications"

    def peak(self, a, b, compute):
        """Peak TFLOPS for these types; an eighth of the f16 peak when the class has none."""
        return self.peak_tflops.get(type_class(a, b, compute)) or self.peak_tflops["f16"] / 8


# Nominal values from public product specifications. Override any field with ``hardware``.
HARDWARE = {
    "gfx942": Hardware(
        "gfx942",
        "MI300X",
        304,
        2.1,
        5300.0,
        65536,
        {"f16": 1307.4, "f8": 2614.9, "i8": 2614.9, "xf32": 653.7, "f32": 163.4, "f64": 163.4},
    ),
    "gfx950": Hardware(
        "gfx950",
        "MI355X",
        256,
        2.4,
        8000.0,
        163840,
        {
            "f16": 2516.6,
            "f8": 5033.2,
            "i8": 5033.2,
            "f6": 10066.3,
            "f4": 10066.3,
            "f32": 157.3,
            "f64": 78.6,
        },
    ),
    "gfx90a": Hardware(
        "gfx90a",
        "MI250X (one die)",
        110,
        1.7,
        1638.4,
        65536,
        {"f16": 191.5, "i8": 191.5, "f32": 47.9, "f64": 47.9},
    ),
    "gfx1201": Hardware(
        "gfx1201",
        "Radeon RX 9070 XT",
        64,
        2.97,
        644.6,
        65536,
        {"f16": 194.7, "f8": 389.4, "i8": 389.4, "f32": 48.7},
    ),
    "gfx1100": Hardware(
        "gfx1100",
        "Radeon RX 7900 XTX",
        96,
        2.5,
        960.0,
        65536,
        {"f16": 122.8, "i8": 122.8, "f32": 61.4},
    ),
}


# Every ``peak_tflops`` key ``type_class`` returns.
PEAK_CLASSES = ("f64", "xf32", "i8", "f32", "f16", "f8", "f6", "f4")


def type_class(a, b, compute):
    """The ``peak_tflops`` key for these input and compute type characters."""
    if compute == "D" or a == "D":
        return "f64"
    if a == "X" or compute == "X":
        return "xf32"
    sizes = [TYPE_BYTES.get(value, 2) for value in (a, b) if value]
    widest = max(sizes, default=2)
    if a in ("I8",) or b in ("I8",):
        return "i8"
    if widest >= 4:
        return "f32"
    if widest >= 2:
        return "f16"
    if widest >= 1:
        return "f8"
    if widest >= 0.75:
        return "f6"
    return "f4"


def hardware(arch, compute_units=None, override=None):
    """The device the model assumes. Unknown architectures need an override with every field."""
    override = dict(override or {})
    base = HARDWARE.get(arch)
    if base is None:
        needed = {"compute_units", "clock_ghz", "hbm_gbps", "peak_tflops"}
        if not needed <= set(override):
            raise ValueError(
                f"The roofline model has no nominal limits for {arch}. Pass hardware with "
                f"{', '.join(sorted(needed))} (peak_tflops by class: f16, f8, i8, f32, ...), "
                "or use an Origami backend."
            )
        base = Hardware(arch, arch, 1, 1.0, 1.0, 65536, {"f16": 1.0}, source="user")
    if compute_units:
        override["compute_units"] = compute_units
    if override:
        known = set(Hardware.__dataclass_fields__) - {"arch"}
        unknown = set(override) - known
        if unknown:
            raise ValueError(f"unknown hardware fields {sorted(unknown)}")
        source = base.source if set(override) == {"compute_units"} else "nominal, with overrides"
        base = replace(base, **override, source=source)
    return base


@dataclass(frozen=True)
class Types:
    """Type characters of the A, B and D matrices and of the accumulator."""

    a: str
    b: str
    d: str
    compute: str

    @classmethod
    def of(cls, problem_type):
        """Storage types, with TF32 matrix math shown as the ``X`` input type."""
        from .corpus import features

        found = features(problem_type)
        a, b = found["a"], found["b"]
        if found["tf32"]:
            a, b = ("X" if value == "S" else value for value in (a, b))
        return cls(a, b, found["d"], found["compute"])


@dataclass(frozen=True)
class Geometry:
    """What the model reads from a stored kernel."""

    tile0: int
    tile1: int
    depth: int
    split: int  # 0 or less: the runtime chooses
    stream_k: bool
    threads: int
    wave: int
    lds: int
    matrix: bool
    swap: bool

    @classmethod
    def of(cls, solution, problem_type, stream_k=None):
        """Read the stored fields (or decode the solution name); None without a macro tile."""
        values = dict(solution)
        if not all(
            type(values.get(name)) is int for name in ("MacroTile0", "MacroTile1", "DepthU")
        ):
            from ..graph import decode_solution_name

            values.update(decode_solution_name(values.get("SolutionNameMin") or ""))
        try:
            tile0, tile1, depth = (
                int(values[name]) for name in ("MacroTile0", "MacroTile1", "DepthU")
            )
        except (KeyError, TypeError, ValueError):
            return None
        if min(tile0, tile1, depth) <= 0:
            return None
        threads = values.get("NumThreads")
        if type(threads) is not int or threads <= 0:
            group = values.get("WorkGroup") or [256]
            threads = math.prod(group) if all(type(item) is int for item in group) else 256
        split = values.get("GlobalSplitU")
        return cls(
            tile0=tile0,
            tile1=tile1,
            depth=depth,
            split=split if type(split) is int else 1,
            stream_k=(
                stream_k
                if stream_k is not None
                else type(values.get("StreamK")) is int and values["StreamK"] > 0
            ),
            threads=threads,
            wave=values.get("WavefrontSize") if values.get("WavefrontSize") in (32, 64) else 64,
            lds=values.get("LdsNumBytes") if type(values.get("LdsNumBytes")) is int else 0,
            matrix=bool(values.get("EnableMatrixInstruction", True))
            and bool(values.get("MatrixInstruction", [1])),
            swap=problem_type.get("Index01B") == 0,
        )


def _sizes(assertion):
    """An ``{index: size}`` assertion, stored as a mapping or a one-mapping list."""
    if isinstance(assertion, list) and assertion and isinstance(assertion[0], dict):
        assertion = assertion[0]
    if not isinstance(assertion, dict):
        return {}
    return {
        int(key): value for key, value in assertion.items() if type(value) is int and value >= 0
    }


def not_applicable(solution, problem, types, problem_type=None, *, stream_k=False):
    """Why a kernel cannot serve a size by its own predicates, or None if it can.

    With ``problem_type``, the predicates TensileLite's ``CompoundPredicates`` derives from the
    kernel's fields are checked too (``runtime_predicates``).
    """
    m, n, k, batch = problem["m"], problem["n"], problem["k"], problem["batch"]
    dims = {0: m, 1: n, 2: batch, 3: k}
    for name, value in (
        ("AssertFree0ElementMultiple", m),
        ("AssertFree1ElementMultiple", n),
        ("AssertSummationElementMultiple", k),
    ):
        step = solution.get(name, 1)
        if type(step) is int and step > 1 and value % step:
            return f"{name} {step}"
    for index, size in _sizes(solution.get("AssertSizeEqual")).items():
        if index in dims and size >= 0 and dims[index] != size:
            return f"AssertSizeEqual {index}={size}"
    for index, size in _sizes(solution.get("AssertSizeGreaterThan")).items():
        if index in dims and not dims[index] > size:
            return f"AssertSizeGreaterThan {index}>{size}"
    for index, size in _sizes(solution.get("AssertSizeLessThan")).items():
        if index in dims and not dims[index] < size:
            return f"AssertSizeLessThan {index}<{size}"
    anyless = _sizes(solution.get("AssertAnySizeLessThan"))
    if anyless and not any(index in dims and dims[index] < size for index, size in anyless.items()):
        return "AssertAnySizeLessThan"
    low, high = solution.get("AssertAIGreaterThanEqual", -1), solution.get(
        "AssertAILessThanEqual", -1
    )
    if (type(low) in (int, float) and low > 0) or (type(high) in (int, float) and high > 0):
        intensity = arithmetic_intensity(problem, types)
        if type(low) in (int, float) and low > 0 and intensity < low:
            return f"AssertAIGreaterThanEqual {low}"
        if type(high) in (int, float) and high > 0 and intensity > high:
            return f"AssertAILessThanEqual {high}"
    if problem_type is not None:
        return runtime_predicates(solution, problem, problem_type, types, stream_k=stream_k)
    return None


MIN_K_FOR_GSU = 32  # Contractions.MIN_K_FOR_GSU
BUFFER_LOAD_LIMIT = 1 << 32
BUFFER_STORE_LIMIT = 0xFFFFF000  # BufferStoreOffsetLimitCheck::BufferOOBBytes
MAX_GSU_WORKSPACE = 128 << 20  # MAX_GSU_WORKSPACE_SIZE of WorkspaceCheck


def _int(solution, name, default=None):
    value = solution.get(name, default)
    return value if type(value) is int else default


def runtime_predicates(solution, problem, problem_type, types, *, stream_k=False):
    """The size predicates library creation attaches to a kernel, evaluated on one size.

    Mirrors ``Contractions.ProblemPredicate.CompoundPredicates`` and the C++ predicates of
    ``ContractionProblemPredicates.hpp`` for a packed GEMM with beta zero and C equal to D:
    leading free sizes against the global read vector widths, the minimum K of a split
    reduction, an exact batch, the 32-bit buffer load and store extents, and the split
    workspace cap. A field the record does not store is not checked here; the written file is
    checked again after TensileLite derives every field (``library.validate``).
    """
    m, n, k, batch = problem["m"], problem["n"], problem["k"], problem["batch"]
    trans_a, trans_b = bool(problem_type.get("TransposeA")), bool(problem_type.get("TransposeB"))
    tlua, tlub = not trans_a, trans_b
    width_a, width_b = _int(solution, "GlobalReadVectorWidthA", 1), _int(
        solution, "GlobalReadVectorWidthB", 1
    )
    if tlua and width_a > 1 and m < width_a:
        return f"LeadingFree0SizesGreaterOrEqual {width_a}"
    if tlub and width_b > 1 and n < width_b:
        return f"LeadingFree1SizesGreaterOrEqual {width_b}"
    equal = _int(solution, "BatchSizeEqual")
    if equal is not None and batch != equal:
        return f"BatchSizeEqual {equal}"
    split = _int(solution, "GlobalSplitU", 1)
    if solution.get("_GlobalAccumulation") not in (None, "None") and not stream_k:
        if split not in (-1, 0, 1) and k < split * MIN_K_FOR_GSU:
            return f"GlobalSplitUCheckMinK {split}x{MIN_K_FOR_GSU}"
    tile0, tile1, depth = (_int(solution, name) for name in ("MacroTile0", "MacroTile1", "DepthU"))
    a_bytes, b_bytes = TYPE_BYTES.get(types.a, 2), TYPE_BYTES.get(types.b, 2)
    d_bytes = TYPE_BYTES.get(types.d, 2)
    if solution.get("BufferLoad") is True and None not in (tile0, tile1, depth):
        shift_a = (
            width_a if tlua and _int(solution, "AssertFree0ElementMultiple", 1) < width_a else 0
        )
        shift_b = (
            width_b if tlub and _int(solution, "AssertFree1ElementMultiple", 1) < width_b else 0
        )
        # (leading dimension, second size, depth or tile) of A and B, as stored column-major.
        a_extent = (m, k, depth) if not trans_a else (k, m, tile0)
        b_extent = (k, n, tile1) if not trans_b else (n, k, depth)
        for name, (lead, size, step), shift, element in (
            ("A", a_extent, shift_a, a_bytes),
            ("B", b_extent, shift_b, b_bytes),
        ):
            if (lead * min(step, size) + shift) * element >= BUFFER_LOAD_LIMIT:
                return f"BufferLoadOffsetLimitCheck {name}"
    if solution.get("BufferStore") is True and tile1 is not None:
        if m * min(tile1, n) * d_bytes >= BUFFER_STORE_LIMIT:
            return "BufferStoreOffsetLimitCheck"
    per_element = solution.get("_WorkspaceSizePerElemC")
    if type(per_element) in (int, float) and per_element > 0 and split > 1:
        if m * n * batch * per_element * split > MAX_GSU_WORKSPACE:
            return "WorkspaceCheck: split workspace above 128 MiB"
    return None


def arithmetic_intensity(problem, types):
    """As ContractionProblemGemm computes it with beta zero: flops over A, B and C bytes."""
    m, n, k, batch = problem["m"], problem["n"], problem["k"], problem["batch"]
    flops = 2 * m * n * k * batch
    size = (
        m * k * batch * TYPE_BYTES.get(types.a, 2)
        + k * n * batch * TYPE_BYTES.get(types.b, 2)
        + m * n * batch * TYPE_BYTES.get(types.d, 2)
    )
    return flops / size


def ideal_us(problem, types, device):
    """The size's own roofline plus launch time, in microseconds: no kernel can be faster."""
    m, n, k, batch = problem["m"], problem["n"], problem["k"], problem["batch"]
    flops = 2 * m * n * k * batch
    size = (
        m * k * batch * TYPE_BYTES.get(types.a, 2)
        + k * n * batch * TYPE_BYTES.get(types.b, 2)
        + m * n * batch * TYPE_BYTES.get(types.d, 2)
    )
    peak = device.peak(types.a, types.b, types.compute) * 1e12
    return max(flops / peak, size / (device.hbm_gbps * 1e9)) * 1e6 + device.launch_us


SPLITS = (1, 2, 4, 8, 16, 32)
OVERLAP_LOSS = 0.05


class Roofline:
    """A first-order latency model: tiles, waves, loop iterations and bytes. Unvalidated."""

    name = "roofline"
    kind = "analytical"

    def __init__(self, device):
        self.device = device

    def describe(self):
        return {
            "name": self.name,
            "kind": self.kind,
            "hardware": {
                key: value
                for key, value in self.device.__dict__.items()
                if key not in ("l2_bytes_per_clock_per_cu",)
            },
            "limits": (
                "First-order model: wave and tile quantization, loop iterations bounded by the "
                "nominal matrix peak and an assumed L2 bandwidth per CU, and the HBM bound. It "
                "ignores scheduling, cache reuse across workgroups, instruction latency and "
                "clocks under load. The shorter of compute and HBM time is taken as 95% hidden. "
                "Not validated against measurements."
            ),
        }

    def latency(self, geometry, problem, types, vector_rate=None):
        """``(microseconds, None)``, or ``(None, reason)`` when no split fits the loop count.

        ``vector_rate``: the fraction of the peak a kernel without a matrix instruction reaches
        (default 1/8, a flat guess); a caller that models the kernel's register blocking passes
        its own.
        """
        device = self.device
        m, n, k, batch = problem["m"], problem["n"], problem["k"], problem["batch"]
        if geometry.swap:
            m, n = n, m
        tiles = math.ceil(m / geometry.tile0) * math.ceil(n / geometry.tile1) * batch
        waves = max(1, geometry.threads // geometry.wave)
        resident = 4 if geometry.lds <= 0 else max(1, min(4, device.lds_bytes // geometry.lds))
        resident = max(1, min(resident, 16 // waves if waves < 16 else 1))
        busy = min(1.0, waves * resident / 4)
        peak = device.peak(types.a, types.b, types.compute) * 1e12
        vector = 0.125 if vector_rate is None else vector_rate
        rate = peak / device.compute_units * busy * (1.0 if geometry.matrix else vector)
        clock = device.clock_ghz * 1e9
        bandwidth = device.l2_bytes_per_clock_per_cu * clock
        a_bytes, b_bytes = TYPE_BYTES.get(types.a, 2), TYPE_BYTES.get(types.b, 2)
        iteration = max(
            2 * geometry.tile0 * geometry.tile1 * geometry.depth / rate,
            (geometry.tile0 * a_bytes + geometry.tile1 * b_bytes) * geometry.depth / bandwidth,
        )
        epilogue = (
            geometry.tile0 * geometry.tile1 * TYPE_BYTES.get(types.d, 2) / bandwidth + 600 / clock
        )
        loops = math.ceil(k / geometry.depth)
        slots = device.compute_units * resident
        if geometry.stream_k:
            work = tiles * loops
            per_cu = math.ceil(work / slots) * resident
            fixup = 0.0
            if tiles % device.compute_units:
                fixup = geometry.tile0 * geometry.tile1 * 8 / bandwidth
            compute = per_cu * iteration + math.ceil(tiles / slots) * resident * epilogue + fixup
        else:
            splits = [geometry.split] if geometry.split > 0 else SPLITS
            compute = math.inf
            for split in splits:
                if split > loops:
                    continue
                units = tiles * split
                rounds = math.ceil(units / slots) * resident
                time_ = rounds * (math.ceil(loops / split) * iteration + epilogue)
                if split > 1:
                    reduction = m * n * batch * 4 * split * 2 / (device.hbm_gbps * 1e9)
                    time_ += reduction + device.launch_us * 1e-6
                compute = min(compute, time_)
            if compute == math.inf:
                return None, "GlobalSplitU exceeds the loop count of this K"
        memory = (
            m * k * batch * a_bytes
            + k * n * batch * b_bytes
            + m * n * batch * TYPE_BYTES.get(types.d, 2)
        ) / (device.hbm_gbps * 1e9)
        # The shorter of the two phases is assumed mostly hidden behind the longer one.
        hidden = max(compute, memory) + OVERLAP_LOSS * min(compute, memory)
        return hidden * 1e6 + device.launch_us, None


@dataclass
class Scores:
    """Latency in microseconds by (kernel row, size column); pairs without one are absent."""

    backend: dict
    latency: dict = field(default_factory=dict)
    reasons: dict = field(default_factory=dict)  # reason -> count of cells without an answer
    complete: bool = True

    def note(self, reason):
        self.reasons[reason] = self.reasons.get(reason, 0) + 1


def _stream_k(kernel):
    return getattr(kernel, "stream_k", None)


def roofline_scores(model, kernels, problems, problem_type, types, deadline=None):
    """Score every (kernel, size) pair the kernel's predicates allow, until ``deadline``."""
    scores = Scores(model.describe())
    geometries = [
        Geometry.of(kernel.solution, problem_type, _stream_k(kernel)) for kernel in kernels
    ]
    for index, kernel in enumerate(kernels):
        if deadline is not None and time.monotonic() > deadline:
            scores.complete = False
            reason = "time budget reached before every kernel was modeled"
            missing = (len(kernels) - index) * len(problems)
            scores.reasons[reason] = scores.reasons.get(reason, 0) + missing
            break
        geometry = geometries[index]
        for column, size in enumerate(problems):
            reason = not_applicable(
                kernel.solution, size, types, problem_type, stream_k=bool(_stream_k(kernel))
            )
            if reason is None and geometry is None:
                reason = "no macro tile in the stored kernel"
            if reason is None:
                value, reason = model.latency(geometry, size, types)
                if value is not None:
                    scores.latency[index, column] = value
                    continue
            scores.note(reason)
    return scores


PROBE_PARAM = "PrefetchGlobalRead"
# The detail an origami-score build without structural (compile_time) edit scoring returns for
# the probe edit. Such a build scores only launch edits (GlobalSplitU, WorkGroupMapping), which
# the analytical model refuses before it computes the incumbent latency.
_STALE_SCORER = "unsupported parameter"


class OrigamiProbe:
    """Origami's models through ``origami-score``, one probe exact row per (kernel, size)."""

    kind = "analytical"

    def __init__(self, model, executable=None, chunk=2000, compute_units=None):
        if model not in ("origami-analytical", "formocast"):
            raise ValueError(f"unknown Origami model {model!r}")
        self.name = model
        self.executable = executable or os.environ.get("KINTSUGI_SCORER", "origami-score")
        self.chunk = chunk
        self.compute_units = compute_units

    def available(self):
        return shutil.which(self.executable) is not None

    @staticmethod
    def refuses(solution, stream_k=None):
        """Why origami-score cannot score a stored kernel at all, if it is known in advance."""
        legacy = type(solution.get("StreamK")) is int and solution["StreamK"] > 0
        if (
            stream_k
            or legacy
            or solution.get("_GlobalAccumulation") == "PartialsBuffer"
            or solution.get("TileProcessingStrategy") == "StreamK"
        ):
            return "origami-score scores grid kernels; this one is a Stream-K kernel"
        if solution.get("ClusterDim", [1, 1]) not in ([1, 1], None):
            return "origami-score scores unclustered kernels"
        return None

    @staticmethod
    def unprobeable(solution):
        """Why the probe edit cannot be laid on a stored kernel, or None if it can."""
        value = solution.get(PROBE_PARAM)
        if type(value) is not int or not 0 <= value <= 16:
            return (
                f"the stored kernel has no {PROBE_PARAM} in 0..16, so origami-score has no "
                "probe edit to score it through"
            )
        return None

    def stale(self):
        return (
            f"{self.executable} predates structural (compile_time) edit scoring and cannot "
            "score a stored kernel; rebuild it from shared/origami "
            "(-DORIGAMI_BUILD_EDIT_DELTA_CLI=ON)"
        )

    def describe(self):
        return {
            "name": self.name,
            "kind": "simulation" if self.name == "formocast" else "analytical",
            "executable": self.executable,
            "limits": (
                "Origami's estimate of each stored kernel at each size, read as the incumbent "
                "latency of a probe edit. A kernel the runtime splits automatically "
                "(GlobalSplitU 0 or less) is scored at split 1. Not a measurement."
            ),
        }

    def scores(self, kernels, cells, header, problems, deadline=None):
        """Score ``cells`` (kernel row, size column) in chunks, until ``deadline``.

        Raises ValueError when the executable is not on ``PATH``.
        """
        from ..scoring import OrigamiScorer

        result = Scores(self.describe())
        if not self.available():
            raise ValueError(
                f"{self.executable} is not on PATH: build origami-score (shared/origami, "
                "-DORIGAMI_BUILD_EDIT_DELTA_CLI=ON) and set KINTSUGI_SCORER, or use the roofline backend"
            )
        probed = []
        for cell in cells:
            reason = self.unprobeable(kernels[cell[0]].solution)
            if reason is None:
                probed.append(cell)
            else:
                result.note(reason)
        cells = probed
        with tempfile.TemporaryDirectory(prefix="kintsugi-probe-") as scratch:
            for start in range(0, len(cells), self.chunk):
                remaining = None if deadline is None else deadline - time.monotonic()
                if remaining is not None and remaining <= 0:
                    result.complete = False
                    reason = "time budget reached before this pair was scored"
                    result.reasons[reason] = result.reasons.get(reason, 0) + len(cells) - start
                    break
                chunk = cells[start : start + self.chunk]
                plan, order = self._probe(Path(scratch), kernels, chunk, header, problems)
                scorer = OrigamiScorer(self.executable, self.name, Path(scratch), timeout=remaining)
                try:
                    response = scorer.predict(plan)
                except subprocess.TimeoutExpired:
                    result.complete = False
                    reason = "time budget reached before this pair was scored"
                    result.reasons[reason] = result.reasons.get(reason, 0) + len(cells) - start
                    break
                rows = {row["edit_id"]: row for row in response["predictions"]}
                for identifier, cell in order:
                    row = rows.get(identifier)
                    if row and row["status"] == "ok" and row["base_us"]:
                        result.latency[cell] = row["base_us"]
                    elif row and row["detail"] == _STALE_SCORER:
                        result.note(self.stale())
                    else:
                        result.note(row["detail"] if row else "no score")
        return result

    def _probe(self, scratch, kernels, cells, header, problems):
        """Write a scratch Equality file, one exact row per cell; return the plan and order.

        ``order`` pairs each probe edit's id with its cell. A kernel the runtime splits
        automatically is stored with GlobalSplitU 1.
        """
        slots, solutions = {}, []
        rows, edits, order = [], [], []
        for kernel_index, _ in cells:
            if kernel_index not in slots:
                solution = dict(kernels[kernel_index].solution)
                if type(solution.get("GlobalSplitU")) is not int or solution["GlobalSplitU"] <= 0:
                    solution["GlobalSplitU"] = 1
                solution["SolutionIndex"] = len(solutions)
                slots[kernel_index] = len(solutions)
                solutions.append(solution)
        for kernel_index, problem_index in cells:
            size = problems[problem_index]
            rows.append(
                [[size["m"], size["n"], size["batch"], size["k"]], [slots[kernel_index], 0.0]]
            )
        logic = {
            "MinimumRequiredVersion": header.get("MinimumRequiredVersion") or "5.0.0",
            "ScheduleName": header.get("ScheduleName"),
            "ArchitectureName": header["ArchitectureName"],
            "CUCount": header.get("CUCount"),
            "DeviceNames": header.get("DeviceNames") or [],
            "ProblemType": header["ProblemType"],
            "Solutions": solutions,
            "IndexOrder": [2, 3, 0, 1],
            "ExactLogic": rows,
            "RangeLogic": None,
            "PerfMetric": "DeviceEfficiency",
            "LibraryType": "Equality",
        }
        import yaml

        data = yaml.safe_dump(logic, sort_keys=False).encode("utf-8")
        name = f"probe-{sha256(data)[:12]}.yaml"
        (scratch / name).write_bytes(data)
        source = dict(
            logic_file=name,
            logic_sha256=sha256(data),
            tensilelite_git="0" * 40,
            edit_id_scheme="logic-row-v1",
        )
        for ordinal, (kernel_index, problem_index) in enumerate(cells):
            solution = solutions[slots[kernel_index]]
            before = solution[PROBE_PARAM]  # scores() drops the kernels unprobeable() refuses
            after = 2 if before == 1 else 1
            size = problems[problem_index]
            edit = {
                "tier": "compile_time",
                "exact_index": ordinal,
                "solution_index": slots[kernel_index],
                "problem": dict(m=size["m"], n=size["n"], k=size["k"], batch=size["batch"]),
                "param": PROBE_PARAM,
                "from": before,
                "to": after,
                # The probe reads only the incumbent endpoint; the edited one is discarded.
                "legal": True,
                "reject_reasons": [],
                "state": {PROBE_PARAM: after},
                "removed": [],
            }
            edit["id"] = edit_id(edit, source)
            edits.append(edit)
            order.append((edit["id"], (kernel_index, problem_index)))
        plan = {
            "arch": header["ArchitectureName"],
            # The scorer refuses to score a device with another CU count than it models.
            "compute_units": self.compute_units,
            "problem_type": header["ProblemType"],
            "source": source,
            "edits": edits,
        }
        encode(plan)  # fail here, not in the scorer, on a value JSON cannot carry
        return plan, order


def backend_names():
    return ("roofline", "origami-analytical", "formocast")


# The devices origami-score models (shared/origami/edit_delta/bindings.cpp), with their CUs.
ORIGAMI_HARDWARE = {"gfx942": 304, "gfx950": 256, "gfx1201": 64}


def origami_unsupported(arch, compute_units=None, executable=None):
    """Why origami-score cannot model this device, or None if it can."""
    probe = OrigamiProbe("origami-analytical", executable)
    if not probe.available():
        return (
            f"{probe.executable} is not installed: build origami-score (shared/origami, "
            "-DORIGAMI_BUILD_EDIT_DELTA_CLI=ON) and set KINTSUGI_SCORER"
        )
    if arch is None:
        return None
    modeled = ORIGAMI_HARDWARE.get(arch)
    if modeled is None:
        return (
            f"origami-score has no hardware model for {arch} (it models "
            f"{', '.join(sorted(ORIGAMI_HARDWARE))})"
        )
    if compute_units is not None and compute_units != modeled:
        return f"origami-score models {arch} with {modeled} CUs, not {compute_units}"
    return None


def resolve(name, arch=None, compute_units=None):
    """The analytical backend to use for a device.

    ``auto`` is Origami's analytical model when origami-score is installed and models the
    device, else the roofline. An explicitly named Origami backend that cannot run for a given
    ``arch`` is an error that says why, never a silent fallback; without ``arch`` it is returned
    unchecked.
    """
    if name in (None, "auto"):
        if origami_unsupported(arch, compute_units) is None:
            return "origami-analytical"
        return "roofline"
    if name not in backend_names():
        raise ValueError(
            f"unknown analytical backend {name!r}; expected one of {', '.join(backend_names())}"
        )
    if name != "roofline":
        reason = origami_unsupported(arch, compute_units)
        if reason is not None and arch is not None:
            raise ValueError(f"The {name} backend cannot run here: {reason}. Use roofline.")
    return name
