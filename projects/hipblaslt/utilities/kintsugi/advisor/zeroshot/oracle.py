# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""TensileLite as the certificate oracle of a zero-shot library: kernels from parameters alone.

A kernel is a set of tuning parameters (a *genome*). The oracle derives it exactly as a
TensileLite benchmark step derives one fork permutation (``BenchmarkProcess`` for the problem
type, then ``_build_and_validate_solution``) against the target's ISA capabilities, probed with
the ROCm compiler: no GPU and no logic file are involved. A genome the generator accepts gets a
*certificate*: its derived state, the generator's verdict and a digest. A refused genome keeps
the generator's own reasons.

The problem type of each data type is written from the API's types and TensileLite's defaults
(``FIRST_PRINCIPLES_TYPES``), never read from a logic file.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
from copy import deepcopy
from dataclasses import dataclass, field

from ..corpus import _GENERATOR_LOCK

# Input type label -> ProblemType fields. Outputs follow one rule, stated per entry: 16-, 32- and
# 64-bit floats keep their type, int8 accumulates and writes int32 (an int8 result needs a scale
# the plain GEMM API does not carry), and 8-bit floats write bf8 (e5m2: the 8-bit output whose
# exponent range holds a K-long accumulation; e4m3 overflows first).
FIRST_PRINCIPLES_TYPES = {
    "fp32": dict(DataType="s", DestDataType="s", ComputeDataType="s"),
    "fp64": dict(DataType="d", DestDataType="d", ComputeDataType="d"),
    "tf32": dict(DataType="s", DestDataType="s", ComputeDataType="s", F32XdlMathOp="x"),
    "fp16": dict(DataType="h", DestDataType="h", ComputeDataType="s", HighPrecisionAccumulate=True),
    "bf16": dict(DataType="b", DestDataType="b", ComputeDataType="s", HighPrecisionAccumulate=True),
    "int8": dict(
        DataType="i8", DestDataType="i", ComputeDataType="i", HighPrecisionAccumulate=True
    ),
    "fp8": dict(
        DataType="f8", DestDataType="b8", ComputeDataType="s", HighPrecisionAccumulate=True
    ),
    "bf8": dict(
        DataType="b8", DestDataType="b8", ComputeDataType="s", HighPrecisionAccumulate=True
    ),
    "fp8 x bf8": dict(
        DataType="f8b8", DestDataType="b8", ComputeDataType="s", HighPrecisionAccumulate=True
    ),
    "bf8 x fp8": dict(
        DataType="b8f8", DestDataType="b8", ComputeDataType="s", HighPrecisionAccumulate=True
    ),
    "fp6": dict(DataType="f6", DestDataType="s", ComputeDataType="s", HighPrecisionAccumulate=True),
    "bf6": dict(DataType="b6", DestDataType="s", ComputeDataType="s", HighPrecisionAccumulate=True),
    "fp4": dict(DataType="f4", DestDataType="s", ComputeDataType="s", HighPrecisionAccumulate=True),
}
# The epilogue of the hipBLASLt API a library serves out of the box: a bias vector, the fused
# activations and a per-row alpha vector, with the user-argument (grouped) entry. Each is a
# runtime switch of the kernel; a feature the generator refuses for a type is dropped for it.
EPILOGUE = dict(UseBias=1, Activation=True, ActivationType="hipblaslt_all", UseScaleAlphaVec=1)
LAYOUTS = {"NN": (False, False), "NT": (False, True), "TN": (True, False), "TT": (True, True)}


def problem_type(label, layout, epilogue=True):
    """The ProblemType mapping of one input type and layout, before TensileLite expands it."""
    trans_a, trans_b = LAYOUTS[layout]
    fields = dict(
        OperationType="GEMM",
        TransposeA=trans_a,
        TransposeB=trans_b,
        UseBeta=True,
        Batched=True,
        **FIRST_PRINCIPLES_TYPES[label],
    )
    if epilogue:
        fields.update(EPILOGUE)
    return fields


def genome_key(genome):
    return json.dumps(genome, sort_keys=True, separators=(",", ":"))


@dataclass
class Certificate:
    """The generator's verdict on one genome."""

    genome: dict
    legal: bool
    reasons: list = field(default_factory=list)
    state: dict | None = None  # the derived state, serialized as a logic file stores it
    solution: object = None  # the derived TensileLite Solution (only while in memory)
    digest: str = ""


class Oracle:
    """Derive genomes for one (architecture, problem type) with TensileLite, on the CPU."""

    def __init__(self, arch, ptype):
        self.arch = arch
        self.requested_type = deepcopy(ptype)
        self.cache = {}
        self.derived = 0
        self.codegens = 0
        self._writer = None
        try:
            with self._generator():
                self._setup()
        except SystemExit as error:  # TensileLite's printExit
            raise ValueError(
                f"TensileLite refused the problem type {ptype}: exit {error}"
            ) from None

    @contextlib.contextmanager
    def _generator(self):
        from tensilelite.Kintsugi.space.config import _generator_state

        with _GENERATOR_LOCK, contextlib.redirect_stdout(io.StringIO()), _generator_state():
            if getattr(self, "_settings", None) is not None:
                import rocisa
                from tensilelite.Common.GlobalParameters import assignGlobalParameters

                rocisa.rocIsa.getInstance().setData(self._isa_data)
                assignGlobalParameters({}, self.capabilities)
            yield

    def _setup(self):
        import rocisa
        from tensilelite.BenchmarkStructs import BenchmarkProcess
        from tensilelite.Common.GlobalParameters import assignGlobalParameters
        from tensilelite.Common.Types import makeDebugConfig
        from tensilelite.Kintsugi.logic_loader import _toolchain

        self.assembler, self.capabilities = _toolchain(self.arch)
        assignGlobalParameters({}, self.capabilities)
        self._isa_data = rocisa.rocIsa.getInstance().getData()
        self._settings = {}
        self.debug = makeDebugConfig({})
        self.isa = next(iter(self.capabilities))
        size = {
            "BenchmarkCommonParameters": [{"KernelLanguage": ["Assembly"]}],
            "ForkParameters": [{"DepthU": [32]}],
            "BenchmarkFinalParameters": [
                {"ProblemSizes": [{"Exact": [128, 128, 1, 128]}]},
                # Client-only arguments a benchmark config must name for these features.
                {"BiasTypeArgs": ["s"]},
                {"ActivationArgs": [[{"Enum": "relu"}]]},
            ],
        }
        process = BenchmarkProcess(
            deepcopy(self.requested_type),
            size,
            False,
            keyPathPrefix="zero-shot",
            srcFile="zero-shot.yaml",
            gfxName=self.arch,
        )
        self.problem = process.problemType
        self.problem_name = str(process.problemType)
        self.constants = dict(process[0].constantParams)
        self.constants.pop("DepthU", None)
        caps = self.capabilities[self.isa]
        self.facts = {
            "isa": list(self.isa),
            "wave32": bool(caps.archCaps.get("HasWave32")),
            "wmma": bool(caps.asmCaps.get("HasWMMA") or caps.asmCaps.get("HasWMMA_V1")),
            "mfma": bool(caps.asmCaps.get("HasMFMA")),
            "lds_bytes": int(caps.archCaps.get("DeviceLDS", 65536) or 65536),
        }

    def derive(self, genome):
        """The certificate of ``genome`` (a dict of tuning parameters); cached by content."""
        return self.derive_many([genome])[0]

    def derive_many(self, genomes):
        """Certificates of ``genomes``, derived in one generator session; cached by content."""
        keys = [genome_key(genome) for genome in genomes]
        missing = [(key, genome) for key, genome in zip(keys, genomes) if key not in self.cache]
        if missing:
            with self._generator():
                for key, genome in missing:
                    if key not in self.cache:
                        self.cache[key] = self._derive(genome)
        return [self.cache[key] for key in keys]

    def _derive(self, genome):
        from tensilelite.BenchmarkProblems import _build_and_validate_solution
        from tensilelite.Common.TypeValidationErrors import ConfigTypeError
        from tensilelite.Kintsugi.space.config import _rejections

        self.derived += 1
        request = {"ProblemType": deepcopy(self.problem.state), "ISA": self.isa}
        request.update(self.constants)
        request.update(deepcopy(genome))
        outcome = {}
        with _rejections() as reasons:
            try:
                solution = _build_and_validate_solution(
                    request,
                    self.assembler,
                    self.debug,
                    self.capabilities,
                    silent=True,
                    outcome=outcome,
                )
            except ConfigTypeError as error:
                return Certificate(genome, False, [f"type refused: {error}"])
            except SystemExit:
                return Certificate(
                    genome, False, list(dict.fromkeys(reasons))[:3] + ["TensileLite exited"]
                )
        if solution is None:
            found = list(dict.fromkeys(reasons)) or [
                outcome.get("error") or outcome.get("check") or "refused without a reason"
            ]
            return Certificate(genome, False, found[:4])
        failure = self._codegen(solution)
        if failure is not None:
            return Certificate(genome, False, [f"codegen: {failure}"])
        state = solution_state(solution)
        digest = hashlib.sha256(json.dumps(state, sort_keys=True, default=str).encode()).hexdigest()
        return Certificate(genome, True, [], state, solution, digest)

    def _codegen(self, solution):
        """None if TensileLite's kernel writer generates every kernel of ``solution``, else why.

        Deriving a solution checks its parameters, not its code: register allocation (a kernel
        whose VGPRs overflow) and epilogue support are only known when the assembly is written.
        This runs the hipBLASLt build's own per-kernel step (``processKernelSource`` of
        ``tensilelite create-library``) on the CPU, without assembling.
        """
        import rocisa
        from tensilelite.create_library.run import processKernelSource
        from tensilelite.KernelWriterAssembly import KernelWriterAssembly

        self.codegens += 1
        if self._writer is None:
            self._writer = KernelWriterAssembly(self.assembler, self.debug)
        isa = rocisa.rocIsa.getInstance()
        data, options = isa.getData(), isa.getOutputOptions()
        options.outputNoComment = True
        for kernel in solution.getKernels():
            text = io.StringIO()
            try:
                with contextlib.redirect_stdout(text):
                    result = processKernelSource(self._writer, data, options, False, kernel)
            except SystemExit as error:  # TensileLite's printExit
                lines = [line for line in text.getvalue().splitlines() if line.strip()]
                return f"TensileLite exited ({error}): {lines[-1] if lines else ''}"[:300]
            except Exception as error:  # the writer's own assertion or lookup failures
                return f"{type(error).__name__}: {error}"[:300]
            if result.err:
                lines = [line for line in text.getvalue().splitlines() if line.strip()]
                why = next((line for line in lines if "overflowed" in line), None)
                why = why or next((line for line in lines if "Failed to generate" in line), "")
                return (why.split(": ", 2)[-1] if why else f"error {result.err}")[:300]
        return None


def solution_state(solution):
    """A derived Solution as ``createLibraryLogic`` stores it (without its problem type)."""
    state = solution.getAttributes()
    state = {key: value for key, value in state.items() if key != "ProblemType"}
    from tensilelite.Common.Utilities import state as serialize

    plain = {}
    for key, value in state.items():
        if key == "ISA":
            plain[key] = [value[0], value[1], value[2]]
            continue
        try:
            plain[key] = serialize(value)
        except Exception:  # an object the logic file stores by its own name
            plain[key] = str(value)
    return plain


def logic(arch, oracle, certificates, *, library_type="Prediction", taken_uids=()):
    """The logic mapping of ``certificates`` as TensileLite's ``createLibraryLogic`` writes it.

    Solutions store only what differs from TensileLite's ``defaultSolution``, which the file
    carries as ``DefaultSolution``. Each solution gets a fresh SolutionUID.
    """
    from tensilelite.Common.GlobalParameters import defaultSolution
    from tensilelite.LibraryIO import dropKernArgsVersion, reorderSolutionDictForDictMerge

    from ..library import _fresh_uids

    with _GENERATOR_LOCK:
        defaults = dict(sorted(deepcopy(defaultSolution).items()))
        state = deepcopy(oracle.problem.state)
        for name in (
            "DataType",
            "MacDataTypeA",
            "MacDataTypeB",
            "DataTypeA",
            "DataTypeB",
            "DataTypeE",
            "DataTypeAmaxD",
            "DestDataType",
            "ComputeDataType",
            "ActivationComputeDataType",
            "ActivationType",
            "F32XdlMathOp",
        ):
            state[name] = state[name].value
        state["BiasDataTypeList"] = [item.value for item in state["BiasDataTypeList"]]
        if "GateResidualDataTypeList" in state:
            state["GateResidualDataTypeList"] = [
                item.value for item in state["GateResidualDataTypeList"]
            ]
        for name in ("DataTypeMetadata", "DataTypeMXSA", "DataTypeMXSB"):
            if name in state:
                state[name] = state[name].value
        uids = _fresh_uids(len(certificates), taken_uids)
        solutions = []
        for slot, (certificate, uid) in enumerate(zip(certificates, uids)):
            stored = {
                key: value
                for key, value in deepcopy(certificate.state).items()
                if not (key in defaults and value == defaults[key])
            }
            stored["SolutionIndex"] = slot
            if uid is not None:
                stored["SolutionUID"] = uid
            solutions.append(reorderSolutionDictForDictMerge(dropKernArgsVersion(stored)))
    return {
        "MinimumRequiredVersion": _version(),
        "ScheduleName": arch,
        "ArchitectureName": arch,
        "CUCount": None,
        "DeviceNames": device_names(arch),
        "ProblemType": dict(sorted(state.items())),
        "DefaultSolution": defaults,
        "Solutions": solutions,
        "IndexOrder": None,
        "ExactLogic": None,
        "RangeLogic": None,
        "TileSelectionIndices": None,
        "PerfMetric": "DeviceEfficiency",
        "LibraryType": library_type,
    }, uids


def device_names(arch):
    """The header's DeviceNames: the arch's chip IDs where TensileLite predicates on them, else
    the placeholder TensileLite's own converter writes (the build's chip-ID check refuses an
    empty list)."""
    from tensilelite.Common.Architectures import GFX_CHIP_IDS, supportsChipIdPredicate

    if supportsChipIdPredicate(arch):
        return [f"Device {chip}" for chip in GFX_CHIP_IDS[arch]]
    return ["Device 0000"]


def logic_check(path, arch):
    """TensileLite's build-time logic check (``tensilelite logic --check-all``) of one file.

    The hipBLASLt build runs this on every logic file before it generates kernels; it adds the
    header's chip-ID validation and the per-solution validators to what the loader checks.
    Returns ``{"status", "keep", "reject", "chip_id_failures", "exit", "tail"}``.
    """
    import re
    import subprocess  # nosec B404: runs TensileLite's own checker on a file we wrote
    import sys

    command = [
        sys.executable,
        "-m",
        "tensilelite",
        "logic",
        str(path),
        "--architecture",
        arch,
        "--use-bundled-known-bugs",
        "--check-all",
    ]
    done = subprocess.run(  # nosec B603
        command, capture_output=True, text=True, timeout=900, check=False
    )
    text = done.stdout + done.stderr

    def count(pattern):
        found = re.search(pattern, text)
        return int(found.group(1)) if found else None

    result = {
        "command": "python -m tensilelite logic FILE --architecture "
        f"{arch} --use-bundled-known-bugs --check-all",
        "exit": done.returncode,
        "keep": count(r"Keep\s+(\d+) solutions"),
        "reject": count(r"Reject\s+(\d+) solutions"),
        "chip_id_failures": count(r"Chip-ID failures\s+(\d+) files") or 0,
        "tail": text.strip().splitlines()[-6:],
    }
    result["status"] = (
        "accepted"
        if done.returncode == 0
        and result["reject"] == 0
        and not result["chip_id_failures"]
        and result["keep"]
        else "rejected"
    )
    return result


def _version():
    try:
        from tensilelite import __version__

        return __version__
    except ImportError:
        return "5.0.0"


def stored_solution(logic_map, slot):
    """A solution as Origami's scorer and the runtime read it: file defaults under the record."""
    solution = {**logic_map["DefaultSolution"], **logic_map["Solutions"][slot]}
    solution["CUCount"] = logic_map.get("CUCount")
    return solution
