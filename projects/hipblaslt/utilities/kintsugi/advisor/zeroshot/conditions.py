# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The run-time conditions a frozen zero-shot library must be exercised under.

A *condition* is what a request states beyond its problem type and its sizes: a nonzero beta,
C in the same memory as D or apart from it, a bias vector of some type, an activation, padded
leading dimensions or batch strides, the batch layout, the alpha source, operand scaling, a
small workspace. Exercising one means timing a request that states it and capturing the
kernel that served it; nothing here checks a kernel's output. The batch count is a size:
the challenge sizes draw it, and a condition on a batch is planned at a batched size.

No list of cases is written by hand. Per library the conditions come from:

- the values its ``ProblemType`` header enables (each activation of its whitelist, each bias
  data type, its alpha-vector bits, its scaling and batch layout) and its kernels' fields;
- the request predicates of the runtime: every predicate of
  ``ContractionProblemPredicates.hpp`` that reads a request property (``predicate_reads``), the
  alpha-vector modes of ``ScaleAlphaVec.hpp`` with the modes the host sets, and the stride
  assertions of ``Contractions.py``;
- the benchmark client: its argument table and parser, the activations its epilogue switch
  forwards and the layout it raises leading dimensions and strides to.

Every (library, condition) pair is ``planned`` or ``excluded`` with a reason and its evidence
(``for_library``). ``OTHER_PREDICATES`` and ``OTHER_OPTIONS`` name every runtime predicate and
client option that is not a condition; ``unclassified`` reports any other.

No bench flag is built in. The methodology gives the arguments of a condition; the request a
rendered command makes the client issue is then derived from that command and the client's
own defaults (``request_of``) and must be the condition and nothing else (``check_case``).
The dispatch replay reads the same derived request.
"""

from __future__ import annotations

import ast
import functools
import hashlib
import re
import shlex
from dataclasses import dataclass
from pathlib import Path

SCHEMA = "kintsugi.eval-conditions/2"
PROJECT = Path(__file__).resolve().parents[4]  # the hipBLASLt project
SOURCES = {
    "predicates": "tensilelite/include/Tensile/ContractionProblemPredicates.hpp",
    "task_predicates": "tensilelite/include/Tensile/ContractionTaskPredicates.hpp",
    "alpha_modes": "tensilelite/include/Tensile/ScaleAlphaVec.hpp",
    "assertions": "tensilelite/tensilelite/Contractions.py",
    "bench": "clients/bench/src/client.cpp",
    "bench_parser": "clients/bench/include/program_options.hpp",
    "bench_names": "clients/common/include/hipblaslt_datatype2string.hpp",
    "bench_cases": "clients/common/include/testing_matmul.hpp",
    "bench_layout": "clients/common/src/hipblaslt_arguments.cpp",
}
# What the hipBLASLt host makes of a request, copied from HOST_SOURCE: a library-free session
# is denied that directory, so the catalog cannot read it. ``host_facts`` reads the file where
# it is allowed, and a test pins these copies to it.
HOST_SOURCE = "library/src/amd_detail/rocblaslt/src/tensile_host.cpp"
HOST_VECTOR_MODE = 1  # an alpha vector is requested as mode 1; a device scalar as its own bit
HOST_ACTIVATIONS = {  # the epilogue the client sets: the activation the host requests for it
    "RELU": "relu",
    "GELU": "gelu",
    "SWISH_EXT": "silu",
    "CLAMP_EXT": "clamp",
    "SIGMOID": "sigmoid",
}
# The accessor of ContractionProblemGemm a predicate must call to read a request property.
ACCESSORS = {
    "storage": r"\.strides\(\)",
    "beta": r"\.beta\(\)|betaRestriction\(\)|arithmeticIntensity\(\)",
    "c_equals_d": r"cEqualsD\(\)",
    "alpha": r"alphaRestriction\(\)|useScaleAlphaVec\(\)|deviceScalarAlpha\(\)",
    "bias": r"useBias\(\)|\.bias\(\)|biasSrc\(\)",
    "activation": r"activation(Type|Enum|ComputeType|NoGuard)\(\)",
    "batch_layout": r"stridedBatched\(\)",
    "scaling": r"useScaleAB\(\)|useScaleCD\(\)",
}
# Runtime predicates that read no request property of ACCESSORS, by what they do read.
OTHER_PREDICATES = {
    "sizes: evaluated on M, N, K and batch, which the sampled and challenge sizes cover": (
        "Free0SizeMultiple Free1SizeMultiple BatchSizeMultiple BatchSizeEqual BoundSizeMultiple "
        "SynchronizerSizeCheck ProblemSizeEqual MaxProblemSizeGreaterThan SizeEqual "
        "SizeGreaterThan SizeLessThan SizeMultiple SizeInRange LeadingFree0SizesGreaterOrEqual "
        "LeadingFree1SizesGreaterOrEqual WorkgroupNumberCheck PersistentKernelCheck "
        "GlobalSplitUCheckMinK"
    ),
    "problem type: an equality on the library header, enumerated by the coverage gate": (
        "TypesEqual OperationIdentifierEqual HighPrecisionAccumulate AmaxDCheck PeerDCheck "
        "GroupedGemm UseGradient UseE DataTypeE UseGateResidual GateResidualDataTypeWhiteList "
        "Sparse SwizzleTensorA SwizzleTensorB FusedA2A F32XdlMathOp SupportDeviceUserArguments "
        "MXBlockA MXBlockB MXBlockFreeA MXBlockFreeB DataTypeMXSA DataTypeMXSB "
        "MXScaleFormatEquals MXScalesPreSwizzled ScaleBlockSizeA Int4EncodingA ScaleZeroPointA"
    ),
    "dispatch: the device, the handle's policy or the library's matching table": (
        "KernelLanguageCompatible DeterministicMode CUEfficiency ExperimentalStreamK "
        "ExperimentalMLP WorkgroupMappingXCCCheck EqualityMatching RangeMatching "
        "FreeSizeMatching PredictionMatching GridBasedMatching MeshBasedMatching"
    ),
}
# Client options that qualify a condition: read into the request, never a condition alone.
QUALIFIERS = ("alphai", "betai", "bias_type", "bias_source", "any_stride")
# Client options that state no condition, by what they do state.
OTHER_OPTIONS = {
    "sizes": "sizem sizen sizek",
    "problem type": (
        "function precision a_type b_type c_type d_type compute_type compute_input_typeA "
        "compute_input_typeB scale_type transA transB"
    ),
    "a value of a planned condition that the dispatch does not read": (
        "activation_arg1 activation_arg2 bias_stride"
    ),
    "methodology setting: initialization, verification, iterations, timing, output": (
        "initialization verify verify_strict post_bench_verify_iters ulp uniform_check iters "
        "cold_iters adaptive adaptive_warmup_time adaptive_sample_time adaptive_measure_time "
        "adaptive_max_measure_time adaptive_min_iters adaptive_max_iters "
        "adaptive_noise_threshold adaptive_stability_threshold adaptive_stability_window "
        "adaptive_stability_interval rotating flush icache_rotate use_gpu_timer "
        "print_kernel_info output_json skip_slow_solution_ratio"
    ),
    "kernel selection: how a step picks or forces a kernel": (
        "algo_method solution_index requested_solution api_method"
    ),
    "problem-type variant or device policy, enumerated by the coverage gate and the scorer": (
        "lde stride_e use_e aux_type gradient swizzleA swizzleB int4_encoding amaxScaleA "
        "amaxScaleB amaxD grouped_gemm use_user_args partitions split_dim part_place_a "
        "part_place_b part_place_c part_place_d splitk wgm cotenant-cus cotenant-max-occupancy "
        "sm_count_target streamk_tile_scheduling hybrid_assignment_policy "
        "uniform_summation_order HMM"
    ),
    "tooling": "device log_function_name function_filter dump_matrix help version",
}
OPERANDS = "abcd"
PLACEHOLDERS = (
    {"activation", "bias_type", "bias_source", "workspace_bytes"}
    | {f"ld{operand}" for operand in OPERANDS}
    | {f"stride_{operand}" for operand in OPERANDS}
)
# The layout the client raises a request to (Arguments::raise_to_packed_layout), as its source
# states it; ``client_layout`` refuses a client whose rule is another.
PACKED_LAYOUT = (
    ("lda", "transA == 'N' ? M[i] : K[i]"),
    ("ldb", "transB == 'N' ? K[i] : N[i]"),
    ("ldc", "M[i]"),
    ("ldd", "M[i]"),
    ("lde", "M[i]"),
    ("stride_a", "lda[i] * (transA == 'N' ? K[i] : M[i])"),
    ("stride_b", "ldb[i] * (transB == 'N' ? N[i] : K[i])"),
    ("stride_c", "ldc[i] * N[i]"),
    ("stride_d", "ldd[i] * N[i]"),
    ("stride_e", "lde[i] * N[i]"),
)
# Every field of a request, as ``request_of`` derives it.
FIELDS = (
    ("beta", "alpha", "alpha_source", "c_equals_d", "bias", "bias_type", "bias_source")
    + ("activation", "batch", "batch_layout")
    + tuple(f"ld{operand}" for operand in OPERANDS)
    + tuple(f"stride_{operand}" for operand in OPERANDS)
    + ("scale_ab", "scale_cd", "workspace_bytes")
)
# The request fields the size model reads (models.REQUEST_FIELDS).
MODEL_FIELDS = (
    ("beta", "alpha", "alpha_source", "c_equals_d")
    + tuple(f"ld{operand}" for operand in OPERANDS)
    + tuple(f"stride_{operand}" for operand in OPERANDS)
    + ("workspace_bytes",)
)


class CatalogError(RuntimeError):
    """A source the catalog derives from is absent or no longer has the expected form."""


# --- sources ---------------------------------------------------------------------------------


@functools.lru_cache(maxsize=None)
def _text(name):
    try:
        return (PROJECT / SOURCES[name]).read_text()
    except OSError as error:
        raise CatalogError(f"{SOURCES[name]}: {error.strerror or error}") from None


_LITERAL = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.S)


@functools.lru_cache(maxsize=None)
def _code(name):
    """The source with comments and string literals blanked; every offset is kept."""
    return _LITERAL.sub(lambda match: re.sub(r"[^\n]", " ", match.group()), _text(name))


def _line(text, offset):
    return text.count("\n", 0, offset) + 1


def _need(found, what, name):
    if not found:
        raise CatalogError(f"{SOURCES[name]}: {what} not found")
    return found


def _closing(code, start, name, pair="{}"):
    """Offset of the bracket that closes the one at ``start``."""
    depth = 0
    for offset in range(start, len(code)):
        if code[offset] == pair[0]:
            depth += 1
        elif code[offset] == pair[1]:
            depth -= 1
            if not depth:
                return offset
    raise CatalogError(f"{SOURCES[name]}: unbalanced {pair[0]} at line {_line(code, start)}")


def sources():
    """``{name: {path, sha256}}`` of every file the catalog reads."""
    return {
        name: {"path": path, "sha256": hashlib.sha256(_text(name).encode()).hexdigest()}
        for name, path in SOURCES.items()
    }


@functools.lru_cache(maxsize=None)
def _structs():
    """``[(name, base clause, start, end)]`` of every struct of the predicate header, at any
    depth or indentation, by its matching braces."""
    code = _code("predicates")
    found = []
    for match in re.finditer(r"\bstruct\s+(\w+)\b([^;{]*)\{", code):
        end = _closing(code, match.end() - 1, "predicates")
        found.append((match.group(1), match.group(2), match.start(), end))
    return _need(found, "predicate structs", "predicates")


@functools.lru_cache(maxsize=None)
def runtime_predicates():
    """``{predicate: {line, reads}}``: every problem predicate of the runtime, by the name it
    is serialized under, and the request properties (``ACCESSORS``) its code reads."""
    text, code, structs = _text("predicates"), _code("predicates"), _structs()
    bodies = {name: code[start:end] for name, _, start, end in structs}
    out = {}
    for match in re.finditer(r'static\s+std::string\s+Type\(\)\s*\{\s*return\s+"(\w+)"', text):
        inside = [item for item in structs if item[2] <= match.start() <= item[3]]
        if not inside:
            raise CatalogError(
                f"{SOURCES['predicates']}:{_line(text, match.start())}: a predicate type "
                "outside any struct"
            )
        _, bases, start, end = min(inside, key=lambda item: item[3] - item[2])
        inherited = [body for name, body in bodies.items() if re.search(rf"\b{name}\b", bases)]
        body = code[start:end] + "".join(inherited)
        reads = sorted(key for key, accessor in ACCESSORS.items() if re.search(accessor, body))
        out[match.group(1)] = {"line": _line(text, start), "reads": reads}
    return _need(out, "predicate types", "predicates")


def predicate_reads(prop):
    """The runtime predicates that read request property ``prop``."""
    return sorted(name for name, item in runtime_predicates().items() if prop in item["reads"])


@functools.lru_cache(maxsize=None)
def alpha_modes():
    """``{vector_mask, device_scalar_bit, request_modes, host_modes}``.

    ``request_modes``: what a problem may request (``ScaleAlphaVec.hpp``): 0, each vector bit,
    the device-scalar bit. ``host_modes``: what the hipBLASLt host sets on a problem
    (``HOST_VECTOR_MODE``).
    """
    text = _text("alpha_modes")

    def constant(name):
        found = re.search(rf"{name}\s*=\s*(0x[0-9a-fA-F]+|\d+)", text)
        return int(_need(found, name, "alpha_modes").group(1), 0)

    mask, bit = constant("ScaleAlphaVecVectorMask"), constant("ScaleAlphaVecDeviceScalarBit")
    return {
        "vector_mask": mask,
        "device_scalar_bit": bit,
        "request_modes": [0] + [1 << i for i in range(mask.bit_length()) if mask >> i & 1] + [bit],
        "host_modes": sorted({0, HOST_VECTOR_MODE, bit}),
    }


def host_facts():
    """``{vector_mode, activations}`` as ``HOST_SOURCE`` states them, for the test that pins
    ``HOST_VECTOR_MODE`` and ``HOST_ACTIVATIONS``. Not for a library-free session: it is
    denied the file."""
    try:
        host = (PROJECT / HOST_SOURCE).read_text()
    except OSError as error:
        raise CatalogError(f"{HOST_SOURCE}: {error.strerror or error}") from None
    calls = re.findall(r"setUseScaleAlphaVec\(([^;]*)\);", host)
    modes = set()
    for call in calls:
        unknown = re.sub(
            r"prob\.deviceScalarAlpha|TensileLite::ScaleAlphaVecDeviceScalarBit|"
            r"prob\.scaleAlphaVec != nullptr|[\s?:]",
            "",
            call,
        )
        if unknown or "scaleAlphaVec != nullptr" not in call:
            raise CatalogError(f"{HOST_SOURCE}: unread alpha mode expression {call!r}")
        modes.add(1)  # a bool: the vector is requested as mode 1
    start = host.find("getTensileActivationType(rocblaslt_epilogue")
    body = host[start : host.find("return TensileLite::ActivationType::None", start)]
    activations = {}
    for cases, activation in re.findall(
        r"((?:case ROCBLASLT_EPILOGUE_\w+:\s*)+)return TensileLite::ActivationType::(\w+);", body
    ):
        for case in re.findall(r"ROCBLASLT_EPILOGUE_(\w+)", cases):
            activations[case] = activation.lower()
    if len(modes) != 1 or not activations:
        raise CatalogError(f"{HOST_SOURCE}: the host's alpha modes or activations were not found")
    return {"vector_mode": modes.pop(), "activations": activations}


@functools.lru_cache(maxsize=None)
def stride_assertions():
    """``{kernel field: runtime predicate}`` of the stride assertions a kernel can carry."""
    for node in ast.walk(ast.parse(_text("assertions"))):
        if isinstance(node, ast.Assign) and any(
            getattr(target, "id", None) == "ASSERT_DIM_MAP_PREDICATES" for target in node.targets
        ):
            table = ast.literal_eval(node.value)
            return {key: value for key, value in table.items() if "Stride" in key}
    raise CatalogError(f"{SOURCES['assertions']}: ASSERT_DIM_MAP_PREDICATES not found")


def _literal(raw):
    """A default as the client writes it: a number, a bool or a string; None if an expression."""
    raw = raw.strip()
    if raw in ("true", "false"):
        return raw == "true"
    if re.fullmatch(r'"[^"]*"', raw):
        return raw[1:-1]
    for kind in (lambda text: int(text, 0), float):
        try:
            return kind(raw)
        except ValueError:
            pass
    return None


@functools.lru_cache(maxsize=None)
def bench_options():
    """``{option: {line, flag, list, default, help}}``: every entry of every option group of
    the benchmark client. ``flag``: it takes no value. ``list``: it holds every value it is
    given. ``default``: its literal default, if any."""
    text, code = _text("bench"), _code("bench")
    out = {}
    for group in re.finditer(r"\badd_options\(\)", code):
        position = group.end()
        while True:
            position += len(code[position:]) - len(code[position:].lstrip())
            if code[position : position + 1] != "(":
                break
            end = _closing(code, position, "bench", "()")
            entry, bare = text[position : end + 1], code[position : end + 1]
            name = re.match(r'\(\s*"([\w-]+)(?:,\w)?"', entry)
            if not name:
                raise CatalogError(
                    f"{SOURCES['bench']}:{_line(text, position)}: an option without a name"
                )
            default = re.search(r"default_value\(", bare)
            if default:
                close = _closing(bare, default.end() - 1, "bench", "()")
                default = _literal(entry[default.end() : close])
            out[name.group(1)] = {
                "line": _line(text, position),
                # The client's parser sets a value<bool> without reading a word, and
                # bool_switch is that type (client_parser).
                "flag": bool(re.search(r"\bbool_switch\b|\bvalue\s*<\s*bool\s*>", bare))
                or not re.search(r"\bvalue(Vec)?\s*<", bare),
                "list": bool(re.search(r"\bvalueVec\s*<", bare)),
                "default": default,
                "help": "".join(re.findall(r'"((?:\\.|[^"\\])*)"', entry)[1:]),
            }
            position = end + 1
    return _need(out, "options", "bench")


def _codes(option):
    """``{code: word}`` of an option whose help reads ``0 = None, 1 = scalar, ...``."""
    found = re.findall(r"(\d+)\s*=\s*([A-Za-z]+)", bench_options()[option]["help"])
    return {int(code): word.lower() for code, word in found}


def _listed(option):
    """The values an option's help lists after its last colon."""
    listed = bench_options()[option]["help"].split(":")[-1].split("(")[0]
    return re.findall(r"[A-Za-z0-9_]+", listed)


@functools.lru_cache(maxsize=None)
def bench_activations():
    """``{client name: {activation, forwarded}}`` of every ``--activation_type`` value but none.

    ``forwarded``: the line of the client's epilogue switch that sets an epilogue for the
    name, or None when the client accepts the name and then requests no activation.
    ``activation``: the runtime activation the host requests for that epilogue
    (``HOST_ACTIVATIONS``).
    """
    names = _text("bench_names")
    start = names.find("string_to_hipblaslt_activation_type")
    accepted = re.findall(r'value == "(\w+)"', names[start : names.find("}", start)])
    _need(accepted, "activation names", "bench_names")
    cases, forwarded = _text("bench_cases"), {}
    for match in re.finditer(
        r"case hipblaslt_activation_type::(\w+):\s*epilogue\[i\]\s*=\s*HIPBLASLT_EPILOGUE_(\w+);",
        cases,
    ):
        if "BIAS" not in match.group(2):  # the bias switch repeats the same names
            forwarded.setdefault(match.group(1), (match.group(2), _line(cases, match.start())))
    _need(forwarded, "the epilogue switch on arg.activation_type", "bench_cases")
    out = {}
    for name in accepted:
        if name != "none":
            epilogue, line = forwarded.get(name, (None, None))
            if epilogue is not None and epilogue not in HOST_ACTIVATIONS:
                raise CatalogError(
                    f"{SOURCES['bench_cases']}:{line}: the client sets epilogue {epilogue}, "
                    "whose host activation is not recorded (HOST_ACTIVATIONS)"
                )
            out[name] = {"activation": HOST_ACTIVATIONS.get(epilogue), "forwarded": line}
    return out


@functools.lru_cache(maxsize=None)
def client_layout():
    """The client's layout rule, checked against ``PACKED_LAYOUT``: leading dimensions are
    raised to the stored row count, strides to the matrix size unless ``--any_stride``."""
    text = _text("bench_layout")
    start = text.find("void Arguments::raise_to_packed_layout(bool strides)")
    body = text[start : text.find("\n}", start)] if start >= 0 else ""
    found = tuple(re.findall(r"raise\((\w+)\[i\],\s*(.+?)\);", body))
    guard = body.find("if(!strides)")
    if (
        found != PACKED_LAYOUT
        or not 0 < body.find("raise(lde[i]") < guard < body.find("raise(stride_a[i]")
        or "raise_to_packed_layout(!any_stride)" not in _text("bench")
    ):
        raise CatalogError(f"{SOURCES['bench_layout']}: the client's layout rule changed")
    return {"strides_kept_with": "any_stride", "rule": [list(item) for item in found]}


@functools.lru_cache(maxsize=None)
def client_parser():
    """How the client reads its arguments, checked against its parser's source.

    An argument is an option only by its exact name. A ``value<bool>`` option (``bool_switch``
    is that type) is set without reading a word; any other option with a value reads the next
    word. An option stated again takes the later value, unless it holds a list
    (``valueVec``), which then holds both. CatalogError if the parser's rule is another.
    """
    code = _code("bench_parser")

    def body(name):
        found = re.search(rf"\bclass {name}\s*:\s*public value_base\s*\{{", code)
        return code[found.end() : _closing(code, found.end() - 1, "bench_parser")] if found else ""

    scalar, listed = body("value"), body("valueVec")
    switch = re.search(
        r"dynamic_cast<value<bool>\*>\(m_val\.get\(\)\)\)\s*\{\s*ptr->actual_value\(true\);"
        r"\s*return;",
        code,
    )
    if (
        not switch
        or not re.search(r"\busing bool_switch\s*=\s*value<bool>;", code)
        or "*argv == prefix + tok->str()" not in code
        or "= std::move(val)" not in scalar
        or "push_back" in scalar
        or "push_back(val)" not in listed
    ):
        raise CatalogError(f"{SOURCES['bench_parser']}: the client's argument parser changed")
    return {
        "option": "an exact name; a value is the next word",
        "switch": "value<bool> (bool_switch): set without reading a word",
        "stated_again": {"value": "the later value counts", "valueVec": "both values are held"},
    }


def _type_names():
    """``({type char: client name}, code -> char)``: the launcher's table and the generator's."""
    try:
        from tensilelite.Common.DataType import DataType

        from ...launch import BENCH_TYPES
    except Exception as error:  # noqa: BLE001 - no generator: the types are unknown
        raise CatalogError(f"the generator's data types: {error}") from None
    return BENCH_TYPES, lambda code: DataType(code).toChar()


def library_activations(header):
    """The activations the library's whitelist predicate admits (the generator's own table)."""
    if not header.get("Activation"):
        return []
    kind = str(header.get("ActivationType", "none")).lower()
    if kind not in ("all", "hipblaslt_all"):
        return [] if kind == "none" else [kind]
    try:
        from tensilelite.Activation import ActivationType
        from tensilelite.Common.DataType import DataType

        support = ActivationType.SupportedBy
        names = ActivationType.getEnumStrList(
            DataType(header.get("ActivationComputeDataType", 0)),
            support.ALL if kind == "all" else support.HIPBLASLT,
            includeNone=False,
            exportType=(
                ActivationType.Export.GRADONLY
                if header.get("UseGradient")
                else ActivationType.Export.NORMAL
            ),
        )
    except Exception as error:  # noqa: BLE001 - no generator: the whitelist is unknown
        raise CatalogError(f"the generator's activation table: {error}") from None
    return [str(name).lower() for name in names]


def library_bias_types(header):
    """``[(type, argument)]`` of the bias data types the header enables.

    ``type`` is the client's name of the data type (its type char if the client has none);
    ``argument`` the ``--bias_type`` value that requests it: that name if the client lists
    it, ``default`` if it is the library's D type, else None.
    """
    if not header.get("UseBias"):
        return []
    names, char = _type_names()
    accepted = _listed("bias_type")
    d_type = char(header["DestDataType"]) if "DestDataType" in header else None
    out = []
    for code in header.get("BiasDataTypeList") or []:
        kind = char(code)
        name = names.get(kind, kind)
        argument = name if name in accepted else None
        if argument is None and kind == d_type and "default" in accepted:
            argument = "default"
        out.append((name, argument))
    return out


# --- the request a command makes the client issue --------------------------------------------


def request_options():
    """The client options ``request_of`` reads: those of a condition and the qualifiers."""
    return {name for condition in conditions() for name in condition.options} | set(QUALIFIERS)


def stated(command):
    """``({option: value}, problems)``: the client options a rendered command states, read as
    the client's parser reads them (``client_parser``).

    A switch is True; any other option takes the next word. An option stated again takes the
    later value, so a condition's arguments can restate an option the timing command states.
    A list option (a leading dimension, a stride) stated again would hold both values, which
    is a problem; so is an option without its value, joined to it by ``=`` or abbreviated.
    """
    options, reading = bench_options(), request_options()
    client_parser()
    try:
        tokens = shlex.split(command)
    except ValueError as error:
        return {}, [f"the command does not parse: {error}"]
    found, problems, index = {}, [], 0
    while index < len(tokens):
        token = tokens[index]
        index += 1
        if not token.startswith("--") or token == "--":
            continue
        name, joined, _ = token[2:].partition("=")
        option = options.get(name)
        if option is None:
            short = sorted(full for full in reading if name and full.startswith(name))
            if short:
                problems.append(f"--{name} abbreviates --{short[0]}: state the option in full")
            continue
        if joined:
            problems.append(f"{token}: the client reads the value of an option as the next word")
            continue
        if option["flag"]:
            value = True
        elif index < len(tokens) and not tokens[index].startswith("--"):
            value = tokens[index]
            index += 1
        else:
            problems.append(f"--{name} has no value")
            continue
        if name in found and option["list"]:
            problems.append(f"--{name} is stated twice: the client would hold both values")
        found[name] = value
    return found, problems


def stored(size, layout):
    """``{operand: (rows, columns)}`` as stored column-major; N keeps an operand as it is."""
    from ..models import stored_shape

    return stored_shape(size["m"], size["n"], size["k"], layout[:1] != "N", layout[1:2] != "N")


def request_of(command, size, layout, header=None):
    """``(request, problems)``: the request the client issues for a rendered command.

    Every field of ``FIELDS``, from the options the command states and the client's defaults
    for the rest, in the layout the client raises it to (``client_layout``). ``header``
    resolves the default bias type to the library's D type.
    """
    found, problems = stated(command)
    options = bench_options()
    client_layout()
    truth = {"true": True, "false": False, "1": True, "0": False}

    def value(name, kind, default=None):
        raw = found.get(name, options.get(name, {}).get("default"))
        if raw is None:
            return default
        try:
            return (
                (raw if type(raw) is bool else truth[str(raw).lower()])
                if kind is bool
                else kind(raw)
            )
        except (KeyError, ValueError):
            problems.append(f"--{name} {raw} is not a value of the option")
            return default

    alpha, imaginary = value("alpha", float, 1.0), value("alphai", float, 0.0)
    request = {
        "beta": value("beta", float, 0.0) or value("betai", float, 0.0),
        "alpha": f"{alpha}+{imaginary}i" if imaginary else alpha,
        "c_equals_d": value("c_equal_d", bool, False),
        "bias": value("bias_vector", bool, False),
        "bias_source": value("bias_source", str, "d").lower(),
        "batch": value("batch_count", int, 1),
        "workspace_bytes": value("workspace", int) if "workspace" in found else None,
    }
    device = value("device_scalar_alpha", bool, False)
    vector = value("scaleAlpha_vector", bool, False)
    if device and vector:
        problems.append("--device_scalar_alpha and --scaleAlpha_vector are both stated")
    request["alpha_source"] = "device" if device else "vector" if vector else "host"
    kind = value("bias_type", str, "default")
    if kind == "default" and header is not None and "DestDataType" in header:
        names, char = _type_names()
        d_type = char(header["DestDataType"])
        kind = names.get(d_type, d_type)
    request["bias_type"] = kind
    name, known = value("activation_type", str, "none"), bench_activations()
    request["activation"] = (known.get(name) or {}).get("activation") or "none"
    if name != "none" and name not in known:
        problems.append(f"--activation_type {name} is not a value of the client")
    elif name != "none" and request["activation"] == "none":
        # the client accepts the name and then requests no activation
        problems.append(f"the client does not forward --activation_type {name} to the epilogue")
    mode = value("batch_mode", int, 0)
    request["batch_layout"] = _codes("batch_mode").get(mode, f"mode {mode}")
    keep = value("any_stride", bool, False)
    for operand, (rows, columns) in stored(size, layout).items():
        lead = max(value(f"ld{operand}", int, 0), rows)
        stride = value(f"stride_{operand}", int)
        if keep and stride is None:
            problems.append(f"--any_stride is stated without --stride_{operand}")
        request[f"ld{operand}"] = lead
        request[f"stride_{operand}"] = (
            stride if keep and stride is not None else max(stride or 0, lead * columns)
        )
    scales = {}
    for side in "ABCD":
        code = value(f"scale{side}", int, 0)
        scales[side] = _codes(f"scale{side}").get(code)
        if scales[side] not in ("none", "scalar", "vector"):
            problems.append(f"--scale{side} {code} is not scalar or vector scaling")
    both = {scales["A"], scales["B"]}
    request["scale_ab"] = "vector" if "vector" in both else "scalar" if "scalar" in both else "none"
    request["scale_cd"] = "scalar" if "scalar" in (scales["C"], scales["D"]) else "none"
    return {field: request[field] for field in FIELDS}, problems


def replay_fields(request):
    """The part of a request the dispatch replay reads: the size model's request fields."""
    return {field: request[field] for field in MODEL_FIELDS if request.get(field) is not None}


def header_refuses(request, header):
    """``(reason, evidence)`` if a predicate of the library header refuses the request."""
    modes = alpha_modes()

    def says(key, default=None):
        return {key: header.get(key, default)}

    if request["beta"] and header.get("UseBeta", True) is False:
        return "the header has UseBeta false: BetaZero refuses a nonzero beta", says("UseBeta")
    if request["bias"]:
        if not header.get("UseBias"):
            return "the header has UseBias 0: UseBias refuses a request with a bias", says(
                "UseBias", 0
            )
        enabled = [name for name, _ in library_bias_types(header)]
        if request["bias_type"] not in enabled:
            return (
                f"BiasDataTypeWhiteList refuses a {request['bias_type']} bias: the header "
                f"enables {', '.join(enabled) or 'none'}",
                says("BiasDataTypeList"),
            )
        source = str(header.get("BiasSrc", "D")).lower()
        if request["bias_source"] != source:
            return (
                f"BiasSrcWhiteList refuses bias source {request['bias_source']}: the header "
                f"has {source}",
                says("BiasSrc", "D"),
            )
    if request["activation"] != "none":
        admitted = library_activations(header)
        evidence = {key: header.get(key) for key in ("Activation", "ActivationType")}
        if not admitted:
            return "the header enables no activation", evidence
        if request["activation"] not in admitted:
            return (
                f"{request['activation']} is not in the library's ActivationEnumWhiteList "
                f"({', '.join(admitted)})",
                evidence,
            )
    mode = header.get("UseScaleAlphaVec", 0)
    mode = int(mode) if type(mode) in (int, bool) else 0
    if request["alpha_source"] == "device" and not mode & modes["device_scalar_bit"]:
        return (
            f"the header has UseScaleAlphaVec {mode}: a device-scalar alpha needs the scalar "
            f"bit {modes['device_scalar_bit']:#x}",
            says("UseScaleAlphaVec", 0),
        )
    if request["alpha_source"] == "vector" and not mode & 1:
        return (
            f"the header has UseScaleAlphaVec {mode}: UseScaleAlphaVec refuses request mode 1",
            says("UseScaleAlphaVec", 0),
        )
    if request["batch"] > 1 and not header.get("Batched", True):
        return "the header has Batched false", says("Batched")
    strided = bool(header.get("StridedBatched", True))
    if (request["batch_layout"] == "strided") != strided:
        return (
            f"the header has StridedBatched {str(strided).lower()}: StridedBatched refuses a "
            f"{request['batch_layout']} batch",
            says("StridedBatched", True),
        )
    wanted = str(header.get("UseScaleAB") or "").lower()
    if request["scale_ab"] != "none" and request["scale_ab"] != wanted:
        return (
            f"the header has UseScaleAB {header.get('UseScaleAB') or ''!r}: UseScaleAB refuses "
            f"{request['scale_ab']} scaling",
            says("UseScaleAB", ""),
        )
    if request["scale_cd"] != "none" and not header.get("UseScaleCD"):
        return "the header has UseScaleCD false: UseScaleCD refuses C/D scaling", says(
            "UseScaleCD", False
        )
    return None


def mandatory(header):
    """The request settings a library's header makes mandatory for every case."""
    return {} if header.get("StridedBatched", True) else {"batch_layout": "general"}


def library_base(header, size, layout):
    """The request every case of a library starts from: the client's default request at the
    case's batch, with the settings the header makes mandatory."""
    request, _ = request_of("", size, layout, header)
    return dict(request, batch=size.get("batch", 1), **mandatory(header))


# --- the conditions --------------------------------------------------------------------------

_WANTED = {
    "nonzero": (lambda got: bool(got), 1.0),
    "not 1": (lambda got: got != 1, 2.0),
    "above 1": (lambda got: got >= 2, 2),
    "below the cap": (lambda got: got is not None and got < _cap(), 0),
}


def _cap():
    from ..models import MAX_GSU_WORKSPACE

    return MAX_GSU_WORKSPACE


@dataclass(frozen=True)
class Condition:
    """One condition: the request fields it changes, and what stating it needs."""

    name: str
    reads: str  # the request property (ACCESSORS, or workspace) it varies
    changes: tuple = ()  # (field, value or a key of _WANTED): the condition on the base request
    options: tuple = ()  # client options that state it: all must exist
    parameters: tuple = ()  # values the methodology must give
    setting: str = ""  # the methodology entry, if not the name
    predicates: tuple = ()  # runtime predicates beyond those that read the property
    client: tuple = ()  # (placeholder, value) pairs the catalog itself supplies
    padded: str = ""  # "ld" or "stride": the layout fields that must exceed the base's
    meaning: str = ""

    def varies(self):
        """The request fields a case of this condition may differ from the base in."""
        fields = {field for field, _ in self.changes}
        if self.padded:
            fields |= {f"stride_{operand}" for operand in OPERANDS}
        if self.padded == "ld":  # the client raises a stride with its leading dimension
            fields |= {f"ld{operand}" for operand in OPERANDS}
        return fields

    def batched(self):
        """Whether a case of this condition needs a size whose batch is above 1."""
        return dict(self.changes).get("batch") == "above 1"

    def holds(self, request, base):
        """Why ``request`` is not this condition (empty: it is)."""
        why = []
        for field, wanted in self.changes:
            got = request[field]
            if wanted in _WANTED:
                if not _WANTED[wanted][0](got):
                    why.append(f"{field} is {got}: it must be {wanted}")
            elif got != wanted:
                why.append(f"{field} is {got}: it must be {wanted}")
        if self.padded:
            prefix = "ld" if self.padded == "ld" else "stride_"
            why += [
                f"{prefix}{o} is {request[prefix + o]}: it must exceed the packed "
                f"{base[prefix + o]}"
                for o in OPERANDS
                if request[prefix + o] <= base[prefix + o]
            ]
        return why

    def example(self, base):
        """A request that is this condition on ``base``, for the header's verdict."""
        changed = {field: _WANTED.get(value, (None, value))[1] for field, value in self.changes}
        return dict(base, **changed)


def _fixed():
    modes = alpha_modes()
    strided = (("batch", "above 1"), ("batch_layout", "strided"))
    out = [
        Condition(
            "beta",
            "beta",
            (("beta", "nonzero"), ("c_equals_d", True)),
            ("beta", "c_equal_d"),
            meaning="a nonzero beta, the result overwriting C",
        ),
        Condition(
            "c_differs_from_d",
            "c_equals_d",
            (("beta", "nonzero"), ("c_equals_d", False)),
            ("beta",),
            meaning="a nonzero beta with C and D in separate memory",
        ),
        Condition(
            "c_equals_d",
            "c_equals_d",
            (("c_equals_d", True),),
            ("c_equal_d",),
            meaning="C and D in the same memory with beta zero",
        ),
        Condition(
            "padded_leading_dimensions",
            "storage",
            options=("lda", "ldb", "ldc", "ldd"),
            parameters=("padding",),
            padded="ld",
            meaning="every leading dimension above the stored row count",
        ),
        Condition(
            "padded_batch_strides",
            "storage",
            strided,
            ("stride_a", "stride_b", "stride_c", "stride_d", "batch_count"),
            parameters=("padding",),
            padded="stride",
            meaning="a strided batch whose strides exceed the matrix size",
        ),
        Condition(
            "general_batched",
            "batch_layout",
            (("batch", "above 1"), ("batch_layout", "general")),
            ("batch_mode", "batch_count"),
            meaning="a general (pointer-array) batch of more than one matrix",
        ),
        Condition(
            "alpha_host_scalar",
            "alpha",
            (("alpha", "not 1"),),
            ("alpha",),
            meaning="a host alpha other than 1",
        ),
        Condition(
            "alpha_device_scalar",
            "alpha",
            (("alpha_source", "device"),),
            ("device_scalar_alpha",),
            meaning="alpha read as one scalar from device memory",
        ),
    ]
    for mode in modes["request_modes"]:
        if mode not in (0, modes["device_scalar_bit"]):
            out.append(
                Condition(
                    "alpha_vector" if mode == 1 else f"alpha_vector_mode_{mode}",
                    "alpha",
                    (("alpha_source", "vector"),),
                    ("scaleAlpha_vector",),
                    client=(("alpha_mode", mode),),
                    meaning=f"an alpha vector (request mode {mode})",
                )
            )
    out += [
        Condition(
            f"scale_ab_{kind}",
            "scaling",
            (("scale_ab", kind),),
            ("scaleA", "scaleB"),
            meaning=f"{kind} scaling of A and B",
        )
        for kind in ("scalar", "vector")
    ]
    out += [
        Condition(
            "scale_cd",
            "scaling",
            (("scale_cd", "scalar"),),
            ("scaleC", "scaleD"),
            meaning="scalar scaling of C and D",
        ),
        Condition(
            "workspace",
            "workspace",
            (("workspace_bytes", "below the cap"),),
            ("workspace",),
            parameters=("workspace_bytes",),
            predicates=("WorkspaceCheck",),
            meaning="a caller workspace below the runtime's split-workspace cap",
        ),
    ]
    return out


def _activation(value, client):
    return Condition(
        f"activation_{value}",
        "activation",
        (("activation", value),),
        ("activation_type",),
        setting="activation",
        client=(("activation", client),),
        meaning=f"the {value} activation",
    )


def _bias(name, argument, source="d"):
    return Condition(
        "bias" if name == "default" else f"bias_{name.lower()}",
        "bias",
        (("bias", True), ("bias_type", name), ("bias_source", source)),
        ("bias_vector", "bias_type"),
        setting="bias",
        client=(("bias_type", argument), ("bias_source", source)),
        meaning=f"a bias vector of the {name} type",
    )


def conditions(header=None):
    """Every condition, in a fixed order.

    Without a header: the fixed conditions, an activation per value the client can name and a
    bias of the client's default type. With one, what the library enables is enumerated
    first: an activation for every value of its whitelist and a bias for every data type it
    lists, whether or not the client can request it.
    """
    fixed, known = _fixed(), bench_activations()
    # the client name that requests each runtime activation; an unforwarded name requests none
    names = {item["activation"]: name for name, item in known.items() if item["activation"]}
    unforwarded = [name for name, item in known.items() if not item["activation"]]
    values = list(names) + unforwarded
    if header is None:
        bias = [_bias("default", "default")]
    else:
        values += [value for value in library_activations(header) if value not in values]
        source = str(header.get("BiasSrc", "D")).lower()
        bias = [_bias(name, argument, source) for name, argument in library_bias_types(header)]
        bias = bias or [_bias("default", "default", source)]
    activations = [
        _activation(value, names.get(value, value if value in unforwarded else None))
        for value in values
    ]
    return fixed[:3] + bias + activations + fixed[3:]


def _workspace(kernel):
    per_element, split = kernel.get("_WorkspaceSizePerElemC"), kernel.get("GlobalSplitU", 1)
    return type(per_element) in (int, float) and per_element > 0 and split not in (0, 1)


def _unstatable(condition, header):
    """``(reason, evidence)`` if no request of the client can be this condition."""
    options, modes, placed = bench_options(), alpha_modes(), dict(condition.client)
    if condition.reads == "activation":
        name = placed["activation"]
        if name is None:
            return (
                "the client has no --activation_type value that requests "
                f"{dict(condition.changes)['activation']}",
                {"client": SOURCES["bench_names"]},
            )
        known = bench_activations()[name]
        if known["forwarded"] is None:
            forwarded = sorted(n for n, item in bench_activations().items() if item["forwarded"])
            return (
                f"the client accepts --activation_type {name} and never forwards it: its "
                f"epilogue switch sets only {', '.join(forwarded)}",
                {"client": SOURCES["bench_cases"]},
            )
    if condition.reads == "bias" and header is not None and header.get("UseBias"):
        if not library_bias_types(header):
            return (
                "the header enables a bias and lists no bias data type",
                {"BiasDataTypeList": header.get("BiasDataTypeList")},
            )
        if placed["bias_type"] is None:
            return (
                f"the client's --bias_type accepts {', '.join(_listed('bias_type'))}: none "
                f"requests a {dict(condition.changes)['bias_type']} bias",
                {"client": f"{SOURCES['bench']}:{options['bias_type']['line']}"},
            )
        if placed["bias_source"] not in _listed("bias_source"):
            return (
                f"the client's --bias_source has no value {placed['bias_source']}",
                {"client": f"{SOURCES['bench']}:{options['bias_source']['line']}"},
            )
    mode = placed.get("alpha_mode")
    if mode is not None and mode not in modes["host_modes"]:
        return (
            f"no hipBLASLt request reaches alpha-vector mode {mode}: the host sets only modes "
            f"{modes['host_modes']}",
            {"host_modes": modes["host_modes"], "host": HOST_SOURCE},
        )
    missing = [name for name in condition.options if name not in options]
    if missing:
        return (
            f"the benchmark client has no option {', '.join(missing)} to state it",
            {"client": SOURCES["bench"]},
        )
    return None


def for_library(header, kernels):
    """Every condition of one library: ``[{condition, status, reason, evidence}]``.

    ``header`` is the ``ProblemType`` of the frozen logic file, ``kernels`` its stored
    solutions. A condition is excluded when no client request can be it, when a predicate of
    the header refuses such a request, or (workspace) when no kernel splits. ``planned``
    carries the count of kernels whose own assertions read the condition.
    """
    base = library_base(header, {"m": 1, "n": 1, "k": 1, "batch": 1}, "NN")
    out = []
    for condition in conditions(header):
        row = {"condition": condition.name, "status": "planned"}
        refusal = _unstatable(condition, header) or header_refuses(condition.example(base), header)
        if not refusal and condition.name == "workspace":
            if not any(_workspace(kernel) for kernel in kernels):
                refusal = (
                    "no kernel of the library uses a split workspace",
                    {"kernels": len(kernels), "_WorkspaceSizePerElemC above 0 with a split": 0},
                )
        if refusal:
            row.update(status="excluded", reason=refusal[0], evidence=refusal[1])
        else:
            asserting = _asserting(condition, kernels)
            if asserting:
                row["kernel_assertions"] = asserting
        out.append(row)
    return out


def _asserting(condition, kernels):
    """``{field: kernels}``: how many kernels carry an assertion that reads the condition."""
    fields = ()
    if condition.reads == "storage":
        fields = tuple(stride_assertions())
    elif condition.name == "alpha_host_scalar":
        fields = ("AssertAlphaValue",)
    if "batch" in dict(condition.changes):
        fields += ("BatchSizeEqual",)
    counts = {}
    for field in fields:
        count = sum(1 for kernel in kernels if kernel.get(field) not in (None, -1, {}, []))
        if count:
            counts[field] = count
    return counts


def definitions(header=None):
    """Each condition as data: what it changes, the predicates that read it and the client
    options that state it, with the source line of each."""
    predicates, options = runtime_predicates(), bench_options()
    task = _text("task_predicates")
    out = {}
    for condition in conditions(header):
        names = sorted(set(predicate_reads(condition.reads)) | set(condition.predicates))
        located = []
        for name in names:
            if name in predicates:
                located.append(f"{name} ({SOURCES['predicates']}:{predicates[name]['line']})")
            else:
                found = _need(re.search(rf"struct {name}\b", task), name, "task_predicates")
                located.append(
                    f"{name} ({SOURCES['task_predicates']}:{_line(task, found.start())})"
                )
        out[condition.name] = {
            "meaning": condition.meaning,
            "reads": condition.reads,
            "changes": dict(condition.changes),
            "padded": condition.padded,
            "predicates": located,
            "options": [
                f"--{name} ({SOURCES['bench']}:{options[name]['line']})"
                for name in condition.options
                if name in options
            ],
            "parameters": list(condition.parameters),
            "setting": condition.setting or condition.name,
        }
    return out


# --- one case --------------------------------------------------------------------------------


def case_values(condition, size, layout, parameters):
    """The values of a condition's placeholders at one size: those the catalog supplies and
    those the methodology's parameters compute."""
    values = {key: value for key, value in condition.client if key != "alpha_mode"}
    shape = stored(size, layout)
    if condition.padded == "ld":
        for operand, (rows, _) in shape.items():
            values[f"ld{operand}"] = rows + parameters["padding"]
    if condition.padded == "stride":
        for operand, (rows, columns) in shape.items():
            values[f"stride_{operand}"] = rows * columns + parameters["padding"]
    if condition.name == "workspace":
        values["workspace_bytes"] = parameters["workspace_bytes"]
    return values


def methodology_gaps(condition, entry, command):
    """Why the methodology cannot place ``condition`` (empty: it can).

    ``entry`` is its ``conditions`` entry (``{arguments, parameters, source, status}``),
    ``command`` the timing template the arguments are placed in. What the rendered command
    then requests is ``check_case``'s question.
    """
    key = condition.setting or condition.name
    if not isinstance(entry, dict):
        return [f"no conditions entry {key}"]
    gaps = []
    if "{condition}" not in command:
        gaps.append("the timing command has no {condition} placeholder")
    parameters = entry.get("parameters") or {}
    for name in condition.parameters:
        value = parameters.get(name)
        if type(value) is not int or value < 1:
            gaps.append(f"conditions entry {key} gives no integer parameter {name}")
    return gaps


def check_case(condition, command, size, layout, header):
    """``(request, problems)`` of one rendered case: the request it makes the client issue,
    and why that request is not the condition and nothing else.

    ``condition`` None is a base case: the request must be the library's base request.
    """
    request, problems = request_of(command, size, layout, header)
    base = library_base(header, size, layout)
    if request["batch"] != base["batch"]:
        problems.append(
            f"the command states batch {request['batch']}; the case is planned at batch "
            f"{base['batch']}"
        )
    varies = (condition.varies() if condition else set()) | {"batch"}
    if condition:
        problems += condition.holds(request, base)
    problems += [
        f"{field} is {request[field]}, not the {base[field]} of the library's base request"
        for field in FIELDS
        if field not in varies and request[field] != base[field]
    ]
    refusal = header_refuses(request, header)
    if refusal:
        problems.append(f"the library refuses the request: {refusal[0]}")
    return request, problems


def unclassified():
    """Runtime predicates and client options no table here names: ``{predicates, options}``.

    Empty when every predicate reads a request property of ``ACCESSORS`` or is in
    ``OTHER_PREDICATES``, and every option states or qualifies a condition or is in
    ``OTHER_OPTIONS``.
    """
    other = {name for names in OTHER_PREDICATES.values() for name in names.split()}
    predicates = [
        name
        for name, item in runtime_predicates().items()
        if not item["reads"] and name not in other
    ]
    named = request_options()
    named |= {name for names in OTHER_OPTIONS.values() for name in names.split()}
    return {
        "predicates": sorted(predicates),
        "options": sorted(name for name in bench_options() if name not in named),
    }


def clear_cache():
    for cached in (
        _text,
        _code,
        _structs,
        runtime_predicates,
        alpha_modes,
        stride_assertions,
        bench_options,
        bench_activations,
        client_layout,
        client_parser,
    ):
        getattr(cached, "cache_clear", lambda: None)()


def catalog(libraries):
    """The catalog of a job: ``libraries`` is ``[(type, layout, header, kernels, reason)]``.

    ``reason`` is why a frozen library gets no case at all (it is outside the coverage gate's
    covered set), or None; its conditions are still listed, and every one that would be
    planned is excluded with that reason.
    """
    rows, counts, defined = [], {"planned": 0, "excluded": 0}, {}
    for label, layout, header, kernels, reason in libraries:
        found = for_library(header, kernels)
        for row in found:
            if reason and row["status"] == "planned":
                row.update(status="excluded", reason=reason, evidence={"covered": False})
            counts[row["status"]] += 1
        defined.update(definitions(header))
        rows.append(
            {
                "type": label,
                "layout": layout,
                "covered": not reason,
                "mandatory": mandatory(header),
                "conditions": found,
            }
        )
    return {
        "schema": SCHEMA,
        "sources": sources(),
        "client_layout": client_layout(),
        "client_parser": client_parser(),
        "definitions": defined,
        "libraries": rows,
        "counts": counts,
    }
