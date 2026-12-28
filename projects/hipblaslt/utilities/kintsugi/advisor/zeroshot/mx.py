# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""MX block scaling and 4-/6-bit inputs: every case of an architecture, one verdict per stage.

A *case* is one request class hipBLASLt can receive: a problem type of TensileLite's typed-GEMM
table whose inputs are MX matrix classes, a layout, a block scale mode (or none) on A and on B,
and a storage order on A and on B. The axes come from their owners:

- operand types, scale types: ``SolutionStructs/Validators/MXScaleFormat.py`` and the typed-GEMM
  table (``coverage.candidates``);
- scale formats (the layout a kernel reads): ``ValidParameters["MXScaleFormat"]`` with the ids
  of ``Contractions.MX_SCALE_FORMAT_IDS``;
- scale modes (scale type, block size, layout need), storage orders and the type map: the
  hipBLASLt API sources, copied in ``API`` and pinned to them by ``api_tables`` in the tests
  (the server may run without the sources);
- the free block: hipBLASLt never passes one, so a 2D scale tile is no request (``FREE_BLOCK``).

``verdict`` gives a case one verdict per stage (``STAGES``): API and backend routing, generation
(TensileLite derives a kernel whose scale layout the scale modes can use), assembly, scoring
(the scorer build ranks the kernel: a probe), loader, publication (the artifact gate accepts
the file as this case) and launch (a GPU stage: never run here, reported with its command).
The generation stage keeps every recipe it tried and the generator's words for each refusal.
A kernel constraint is a ``RULES`` entry the generator itself demanded for the probe kernel.

A case whose CPU stages all pass is ``served``: ``plan`` turns it into the problem type, pins,
probe kernel and size lattice ``synth.synthesize`` builds its library from. ``section`` is the
MX part of the coverage report and job gate.
"""

from __future__ import annotations

import argparse
import collections
import functools
import hashlib
import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from . import coverage

SCHEMA = "kintsugi.mx-coverage/1"
STAGES = ("api", "generation", "assembly", "scoring", "loader", "publication", "launch")
CPU_STAGES = STAGES[1:-1]
ENUM = "HIPBLASLT_MATMUL_MATRIX_SCALE_"
COLUMN = "column"
REFERENCE_SIZE = {"m": 1024, "n": 1024, "k": 1024, "batch": 1}
WORKERS_ENV = "KINTSUGI_MX_WORKERS"  # processes ``matrix`` probes the labels in

Case = collections.namedtuple("Case", "label layout scale_a scale_b store_a store_b")

# --- the hipBLASLt API, as its sources define it ---------------------------------------------

# Files under projects/hipblaslt that ``API`` copies and ``API_RULES`` quotes.
SOURCES = {
    "header": "library/include/hipblaslt/hipblaslt.h",
    "modes": "library/src/amd_detail/rocblaslt/src/rocblaslt_auxiliary.cpp",
    "host": "library/src/amd_detail/rocblaslt/src/tensile_host.cpp",
    "need": "library/src/amd_detail/rocblaslt/src/include/mx_scale_format.hpp",
    "setup": "library/src/amd_detail/rocblaslt/src/include/mx_scale_setup.hpp",
    "matmul": "library/src/amd_detail/rocblaslt/src/include/rocblaslt_mat_utils.hpp",
    "order": "library/src/amd_detail/rocblaslt/src/rocblaslt_mat.cpp",
    "types": "library/src/amd_detail/rocblaslt/src/include/tensile_type_map.hpp",
    "utility": "library/src/amd_detail/rocblaslt/src/include/utility.hpp",
    "handle": "library/src/amd_detail/rocblaslt/src/handle.cpp",
    "bench": "clients/bench/src/client.cpp",
    "names": "library/src/amd_detail/include/hipblaslt_type_strings.hpp",
}
# ``api_tables`` of the sources (the tests fail when they differ).
API = {
    # hipblasLtMatmulMatrixScale_t: [value, ScalingFormat the A scale-mode switch stores]
    "modes": {
        "SCALAR_32F": [0, "Scalar"],
        "VEC16_UE4M3": [1, "Block_16_UE4M3"],
        "VEC32_UE8M0": [2, "Block_32_UE8M0"],
        "OUTER_VEC_32F": [3, "Vector"],
        "VEC128_32F": [4, None],
        "BLK128x128_32F": [5, None],
        "BLK32_UE8M0_32_8_EXT": [1001, "Block_32_UE8M0_32_8_EXT"],
        "VEC16_UE8M0_EXT": [1002, "Block_16_UE8M0"],
        "VEC32_UE4M3_EXT": [1003, "Block_32_UE4M3"],
        "VEC16_UE5M3_EXT": [1004, "Block_16_UE5M3"],
        "VEC32_UE5M3_EXT": [1005, "Block_32_UE5M3"],
        "VEC32_16BF_EXT": [1006, "Block_32_BF16"],
        "VEC64_16BF_EXT": [1007, "Block_64_BF16"],
        "VEC128_16BF_EXT": [1008, "Block_128_BF16"],
        "VEC32_16BF_ZP_EXT": [1009, "Block_32_BF16_ZP"],
        "VEC64_16BF_ZP_EXT": [1010, "Block_64_BF16_ZP"],
        "VEC128_16BF_ZP_EXT": [1011, "Block_128_BF16_ZP"],
        "VEC32_16F_EXT": [1012, "Block_32_F16"],
        "VEC64_16F_EXT": [1013, "Block_64_F16"],
        "VEC128_16F_EXT": [1014, "Block_128_F16"],
        "VEC32_16F_ZP_EXT": [1015, "Block_32_F16_ZP"],
        "VEC64_16F_ZP_EXT": [1016, "Block_64_F16_ZP"],
        "VEC128_16F_ZP_EXT": [1017, "Block_128_F16_ZP"],
        "BLK32_UE8M0_128_4_EXT": [1018, "Block_32_UE8M0_128_4_EXT"],
        "VEC128_UE8M0_EXT": [1019, "Block_128_UE8M0"],
    },
    # ScalingFormat: [rocisa scale type, MX block] the host attaches (setHostMXScaleA)
    "mx": {
        "Block_32_UE8M0": ["E8", 32],
        "Block_32_UE8M0_32_8_EXT": ["E8", 32],
        "Block_32_UE8M0_128_4_EXT": ["E8", 32],
        "Block_16_UE8M0": ["E8", 16],
        "Block_128_UE8M0": ["E8", 128],
        "Block_32_UE4M3": ["Float8", 32],
        "Block_16_UE4M3": ["Float8", 16],
        "Block_32_UE5M3": ["E5M3", 32],
        "Block_16_UE5M3": ["E5M3", 16],
    },
    # ScalingFormat: what it requires of a kernel's scale layout (rocblaslt_mx_scale_need_for)
    "needs": {
        "Block_32_UE8M0": "Natural",
        "Block_16_UE8M0": "Natural",
        "Block_32_UE4M3": "Natural",
        "Block_16_UE4M3": "Natural",
        "Block_32_UE5M3": "Natural",
        "Block_16_UE5M3": "Natural",
        "Block_128_UE8M0": "Natural",
        "Block_32_UE8M0_32_8_EXT": "PreSwizzled",
        "Block_32_UE8M0_128_4_EXT": "PreSwizzled128x4",
    },
    # need: the kernel MXScaleFormat values that satisfy it (rocblaslt_mx_scale_layout_ok)
    "layouts": {
        "Any": [],
        "Natural": ["NoSwizzle", "InMemorySwizzle"],
        "PreSwizzled": ["HostPreSwizzle"],
        "Conflict": [],
        "PreSwizzled128x4": ["HostPreSwizzle128x4"],
    },
    # ScalingFormat: hipblaslt-bench's --scaleA/--scaleB value (scaleInt2Enum)
    "bench": {
        "none": 0,
        "Scalar": 1,
        "Vector": 2,
        "Block_32_UE8M0": 3,
        "Block_16_UE8M0": 4,
        "Block_32_UE4M3": 5,
        "Block_16_UE4M3": 6,
        "Block_32_UE5M3": 7,
        "Block_16_UE5M3": 8,
        "Block_32_UE8M0_32_8_EXT": 1001,
        "Block_32_UE8M0_128_4_EXT": 1018,
        "Block_128_UE8M0": 1019,
    },
    "orders": {
        "COL": 0,
        "ROW": 1,
        "COL16_4R32": 99,
        "COL16_4R16": 100,
        "COL16_4R8": 101,
        "COL16_4R4": 102,
        "COL16_4R2": 103,
        "COL256_R128_EXT": 104,
    },
    # hipDataType: the one swizzled order isValidOrderForDatatype accepts for it
    "swizzle_order": {
        "HIP_R_16F": "COL16_4R8",
        "HIP_R_16BF": "COL16_4R8",
        "HIP_R_8F_E4M3": "COL16_4R16",
        "HIP_R_8F_E4M3_FNUZ": "COL16_4R16",
        "HIP_R_4F_E2M1": "COL16_4R32",
        "HIP_R_6F_E2M3": "COL256_R128_EXT",
        "HIP_R_6F_E3M2": "COL256_R128_EXT",
    },
    # hipDataType: rocisa DataType (hipDataType_to_tensile_type)
    "types": {
        "HIP_R_16F": "Half",
        "HIP_R_32F": "Float",
        "HIP_R_64F": "Double",
        "HIP_R_16BF": "BFloat16",
        "HIP_R_8F_E4M3_FNUZ": "Float8_fnuz",
        "HIP_R_8F_E5M2_FNUZ": "BFloat8_fnuz",
        "HIP_R_8F_E4M3": "Float8",
        "HIP_R_8F_E5M2": "BFloat8",
        "HIP_R_8I": "Int8",
        "HIP_R_32I": "Int32",
        "HIP_C_32F": "ComplexFloat",
        "HIP_C_64F": "ComplexDouble",
        "HIP_R_6F_E2M3": "Float6",
        "HIP_R_6F_E3M2": "BFloat6",
        "HIP_R_4F_E2M1": "Float4",
        "HIP_R_4I": "Int4",
    },
    # hipDataType: its hipblaslt-bench type name (string_to_hip_datatype)
    "bench_types": {
        "HIP_R_32F": "f32_r",
        "HIP_R_64F": "f64_r",
        "HIP_R_16F": "f16_r",
        "HIP_R_16BF": "bf16_r",
        "HIP_R_8I": "i8_r",
        "HIP_C_32F": "f32_c",
        "HIP_C_64F": "f64_c",
        "HIP_R_6F_E2M3": "f6_r",
        "HIP_R_6F_E3M2": "bf6_r",
        "HIP_R_4F_E2M1": "f4_r",
        "HIP_R_32I": "i32_r",
        "HIP_R_8F_E4M3_FNUZ": "f8_fnuz_r",
        "HIP_R_8F_E5M2_FNUZ": "bf8_fnuz_r",
        "HIP_R_8F_E4M3": "f8_r",
        "HIP_R_8F_E5M2": "bf8_r",
        "HIP_R_8F_UE8M0": "e8_r",
        "HIP_R_8F_E5M3_EXT": "e5m3_r",
        "HIP_R_4I": "i4_r",
    },
    # isBlockScaling: the formats useRocRoller routes to rocRoller by default
    "block_scaling": ["Block_32_UE8M0", "Block_32_UE8M0_32_8_EXT"],
    # never: architectures whose handle turns rocRoller off; tensilelite_pairs: input types
    # that stay on TensileLite with pre-swizzled scales on both operands; block_scaled:
    # architectures rocRoller has block-scaled kernels for
    "rocroller": {
        "never": ["gfx1250"],
        "tensilelite_pairs": ["HIP_R_4F_E2M1", "HIP_R_8F_E4M3"],
        "block_scaled": ["gfx950"],
    },
}
# API rules ``api`` applies in code: the source file and the lines that state each (pinned).
API_RULES = {
    "swizzle": (
        "order",
        [
            "bool swizzleA = matA->order != HIPBLASLT_ORDER_COL && matA->order != HIPBLASLT_ORDER_ROW;"
        ],
    ),
    "swizzle_ops": (
        "matmul",
        [
            "if(swizzleA && matmul_descr->op_A != HIPBLAS_OP_T)",
            "if(swizzleB && matmul_descr->op_B != HIPBLAS_OP_N)",
        ],
    ),
    "tile128x4": (
        "matmul",
        [
            "if(!(tiledA && (tiledB || orderB == HIPBLASLT_ORDER_COL) && scaleA && scaleB))",
            "if(!isFp6Datatype(typeA) || !isFp6Datatype(typeB))",
            "if(opA != HIPBLAS_OP_T || opB != HIPBLAS_OP_N)",
            "if(m % 256 != 0 || k % 128 != 0 || n % (tiledB ? 256 : 128) != 0 || lda != k || ldb != k)",
        ],
    ),
    "conflict": ("need", ["return rocblaslt_mx_scale_need::Conflict;"]),
    "layout": ("host", ["|| rocblaslt_mx_scale_layout_ok(need, s.problemType.mxScaleFormat);"]),
    "free_block": (
        "setup",
        [
            "problem.setMXScaleA(mxType, mxBlock, {}, padScaleTensorFreeDim);",
            "problem.setMXScaleB(mxType, mxBlock, {}, padScaleTensorFreeDim);",
        ],
    ),
    "rocroller": (
        "host",
        [
            "if(isFp4A && isFp4B && isShuffledScale)",
            "if(isFp8A && isFp8B && isShuffledScale)",
            "&& (isBlockScaling(prob.scaleAType) || isBlockScaling(prob.scaleBType)));",
        ],
    ),
    "rocroller_default": ("handle", ["useRocRoller = -1;"]),
    # No validator ties a 4- or 6-bit input to a block scale mode: this check of the batch
    # offsets is the only use of hip_datatype_is_mxtype in the library.
    "narrow_unscaled": ("matmul", ["if((batch_offset_a != 0 && hip_datatype_is_mxtype(type_a))"]),
}
FREE_BLOCK = (
    "hipBLASLt attaches MX scales without a free block (mx_scale_setup.hpp: setMXScaleA(mxType, "
    "mxBlock, {}, padScaleTensorFreeDim)), so MXBlockFreeA/B stay 1: a 2D scale tile exists only "
    "in TensileLite's own client"
)


def _between(text, start, end):
    begin = text.index(start)
    return text[begin : text.index(end, begin)]


def _grouped(text, label, value):
    """``{label: fields}`` of a switch: each run of case labels takes the next value's named
    groups, or None when the run ends at a break or default."""
    out, pending = {}, []
    for found in re.finditer(f"{label}|{value}|(?P<stop>default:|break;)", text):
        fields = {k: v for k, v in found.groupdict().items() if v is not None}
        if "stop" in fields:
            out.update(dict.fromkeys(pending))
            pending = []
        elif "label" in fields:
            pending.append(fields["label"])
        else:
            out.update(dict.fromkeys(pending, fields))
            pending = []
    return out


def api_tables(root):
    """``API`` as the hipBLASLt sources under ``root`` (projects/hipblaslt) define it."""
    read = {name: (Path(root) / path).read_text() for name, path in SOURCES.items()}
    header, host = read["header"], read["host"]

    def enum(name):
        text = header[: header.index(f"}} {name};")]
        return text[text.rindex("typedef enum") :]

    values = {
        m[1]: int(m[2])
        for m in re.finditer(ENUM + r"(\w+) = (\d+),", enum("hipblasLtMatmulMatrixScale_t"))
    }
    switch = _between(
        read["modes"],
        "case ROCBLASLT_MATMUL_DESC_A_SCALE_MODE:",
        "case ROCBLASLT_MATMUL_DESC_B_SCALE_POINTER:",
    )
    formats = _grouped(
        switch,
        rf"case {ENUM}(?P<label>\w+):",
        r"scaleAType\s*=\s*RocblasltContractionProblem::ScalingFormat::(?P<format>\w+);",
    )
    copies = []
    for start in (m.start() for m in re.finditer(r"switch\(prob\.scaleAType\)", host)):
        found = _grouped(
            host[start : host.index("switch(prob.scaleBType)", start)],
            r"case RocblasltContractionProblem::ScalingFormat::(?P<label>\w+):",
            r"setHostMXScaleA\(\s*tensileProblem,\s*rocisa::DataType::(?P<scale>\w+),\s*"
            r"(?P<block>\d+)",
        )
        copies.append({k: [v["scale"], int(v["block"])] for k, v in found.items() if v})
    if not copies or any(copy != copies[0] for copy in copies):
        raise ValueError("tensile_host.cpp attaches MX scales differently in its setup paths")
    needs = _grouped(
        _between(
            read["need"],
            "rocblaslt_mx_scale_need_for(RocblasltContractionProblem::ScalingFormat scale)",
            "rocblaslt_mx_scale_need_combine",
        ),
        r"case Scale::(?P<label>\w+):",
        r"return rocblaslt_mx_scale_need::(?P<need>\w+);",
    )
    fits = _between(read["need"], "rocblaslt_mx_scale_layout_ok", "rocblaslt_mx_scale_mismatch")
    valid = _between(read["matmul"], "inline bool isValidOrderForDatatype", "return true;")
    swizzle = {
        m[1]: m[2]
        for m in re.finditer(r"datatype == (HIP_\w+) && order != HIPBLASLT_ORDER_(\w+)", valid)
    }
    tiled = re.search(r"isFp6Datatype\(datatype\) && order != HIPBLASLT_ORDER_(\w+)", valid)[1]
    six = re.findall(r"HIP_R_6F_\w+", _between(read["matmul"], "inline bool isFp6Datatype", "}"))
    swizzle.update(dict.fromkeys(six, tiled))
    route = _between(host, "bool useRocRoller(", "namespace")
    return {
        "modes": {
            name: [value, (formats.get(name) or {}).get("format")] for name, value in values.items()
        },
        "mx": copies[0],
        "needs": {name: found["need"] for name, found in needs.items() if found},
        "layouts": {
            m[1]: re.findall(r"Layout::(\w+)", m[2])
            for m in re.finditer(r"case rocblaslt_mx_scale_need::(\w+):\s*return ([^;]*);", fits)
        },
        "bench": {
            m[2]: int(m[1])
            for m in re.finditer(
                r"if\(s == (\d+)\)\s*return hipblaslt_scaling_format::(\w+);", read["bench"]
            )
        },
        "orders": {
            m[1]: int(m[2])
            for m in re.finditer(r"HIPBLASLT_ORDER_(\w+) = (\d+)", enum("hipblasLtOrder_t"))
        },
        "swizzle_order": swizzle,
        "types": {
            m[1]: m[2]
            for m in re.finditer(
                r"case (HIP_\w+):\s*return rocisa::DataType::(\w+);",
                _between(read["types"], "hipDataType_to_tensile_type", "default:"),
            )
        },
        "bench_types": {
            m[2]: m[1]
            for m in re.finditer(
                r'value == "(\w+)"[^?\n]*\? (?:static_cast<hipDataType>\()?(HIP_\w+)\)?\s*:',
                read["names"],
            )
        },
        "block_scaling": re.findall(
            r"ScalingFormat::(\w+):",
            _between(read["utility"], "inline bool isBlockScaling", "return true;"),
        ),
        "rocroller": {
            "never": re.findall(
                r'gcnArchName\)\.find\("(gfx\w+)"\) != std::string::npos\)\)\s*\{\s*'
                r"useRocRoller = 0;",
                read["handle"],
            ),
            "tensilelite_pairs": re.findall(
                r"bool isF\w+A\s*= \(prob\.a_type == static_cast<hipDataType>\((HIP_\w+)\)\);",
                route,
            ),
            "block_scaled": re.findall(
                r"isBlockScaling\(prob\.scaleBType\)\)\s*&& std::string\("
                r'handle->properties\.gcnArchName\)\.find\("(gfx\w+)"\) == std::string::npos',
                host,
            ),
        },
    }


# --- the catalog -----------------------------------------------------------------------------


def _char(enum_name):
    from rocisa.enum import DataTypeEnum
    from tensilelite.Common.DataType import DataType

    return DataType(getattr(DataTypeEnum, enum_name).value).toChar()


@functools.lru_cache(maxsize=None)
def matrix_types():
    """Type chars of the MX matrix classes, from TensileLite's scale-format validator."""
    from tensilelite.Common.DataType import DataType
    from tensilelite.SolutionStructs.Validators import MXScaleFormat as validator

    return tuple(sorted(DataType(value).toChar() for value in validator._MX_ALL))


@functools.lru_cache(maxsize=None)
def scale_types():
    """Type chars of the MX scale types the validator names."""
    from tensilelite.Common.DataType import DataType
    from tensilelite.SolutionStructs.Validators import MXScaleFormat as validator

    return tuple(sorted(DataType(v).toChar() for v in validator._E8_ONLY | validator._FP4_SCALES))


@functools.lru_cache(maxsize=None)
def scale_formats():
    """``{MXScaleFormat: id}`` of the layouts a kernel can declare (``Auto`` resolves to one)."""
    from tensilelite.Common.ValidParameters import validParameters
    from tensilelite.Contractions import MX_SCALE_FORMAT_IDS

    return {name: MX_SCALE_FORMAT_IDS[name] for name in validParameters["MXScaleFormat"][1:]}


@functools.lru_cache(maxsize=None)
def hip_types():
    """``{type char: hipDataType}`` of the types the API maps."""
    return {_char(enum_name): hip for hip, enum_name in API["types"].items()}


@functools.lru_cache(maxsize=None)
def modes():
    """The block scale modes that attach an MX scale: ``{mode: {format, scale, block, need}}``."""
    out = {}
    for name, (value, fmt) in API["modes"].items():
        if fmt in API["mx"]:
            scale, block = API["mx"][fmt]
            out[name] = {
                "value": value,
                "format": fmt,
                "scale": _char(scale),
                "block": block,
                "need": API["needs"][fmt],
            }
    return out


def mode_class(name):
    """What a public scale mode is: an MX mode, or why it is no MX case."""
    fmt = API["modes"][name][1]
    if fmt is None:
        return "refused by the API (invalid scale mode)"
    if fmt in API["mx"]:
        return "mx"
    if fmt in ("Scalar", "Vector"):
        return "tensor-wide scaling (UseScaleAB): a scaled variant, not an MX block"
    return "a block scale the host attaches no MX block for (int4 group scales)"


@functools.lru_cache(maxsize=None)
def labels():
    """The problem types whose inputs are both MX matrix classes, in table order."""
    classes = set(matrix_types())
    return tuple(
        label for label, row in coverage.candidates().items() if set(row["key"][:2]) <= classes
    )


def narrow(key):
    """Whether a typed-GEMM key has an input below 8 bits (the f8f6f4 instruction family)."""
    return any(t in coverage.FAMILY_CAPS for t in key[:2])


@functools.lru_cache(maxsize=None)
def _tiled_order():
    return API["swizzle_order"][next(h for h in API["swizzle_order"] if "_6F_" in h)]


def storages(char):
    """The storage orders of an operand type: column, and its swizzled (or tiled) order."""
    order = API["swizzle_order"].get(hip_types().get(char))
    return (COLUMN, "tiled" if order == _tiled_order() else "swizzled")


def cases(only=None):
    """Every case: (type, layout, scale mode of A and of B, storage of A and of B).

    A request without a block scale is a case only for a type with a 4- or 6-bit input: for
    the other types it is the base type (``coverage.matrix``) or its swizzled variant.
    """
    scales = (None, *modes())
    for label in only or labels():
        key = coverage.candidates()[label]["key"]
        for layout in coverage.LAYOUTS:
            for scale_a in scales:
                for scale_b in scales:
                    if not (scale_a or scale_b or narrow(key)):
                        continue
                    for store_a in storages(key[0]):
                        for store_b in storages(key[1]):
                            yield Case(label, layout, scale_a, scale_b, store_a, store_b)


def case_id(case):
    return (
        f"{case.label} {case.layout} {case.scale_a or 'none'}+{case.scale_b or 'none'} "
        f"{case.store_a}/{case.store_b}"
    )


def parse_id(text):
    """The case of a ``case_id``; ValueError for anything else."""
    try:
        label, layout, scales, stores = text.split(" ")
        scale_a, scale_b = (None if s == "none" else s for s in scales.split("+"))
        store_a, store_b = stores.split("/")
    except ValueError:
        raise ValueError(f"not an MX case: {text!r}") from None
    case = Case(label, layout, scale_a, scale_b, store_a, store_b)
    known = set(modes()) | {None}
    if label not in coverage.candidates() or layout not in coverage.LAYOUTS:
        raise ValueError(f"not an MX case: {text!r}")
    if {scale_a, scale_b} - known or {store_a, store_b} - {COLUMN, "swizzled", "tiled"}:
        raise ValueError(f"not an MX case: {text!r}")
    return case


def tag(layout, case=None):
    """The file tag of a library's record and audit: its layout, and for an MX library the
    scale modes and storage of its case id (``case``) too."""
    if not case:
        return layout
    tail = re.sub(r"[^a-z0-9]+", "_", case.split(" ", 2)[2].lower()).strip("_")
    return f"{layout}_{tail}"


def plain(case):
    """A request without a block scale and in column order: the base problem type."""
    return case[2:] == (None, None, COLUMN, COLUMN)


def plain_case(label, layout):
    return Case(label, layout, None, None, COLUMN, COLUMN)


def need(case):
    """What the scale modes require of a kernel's scale layout (the host's combine rule)."""
    found = [modes()[s]["need"] for s in (case.scale_a, case.scale_b) if s]
    if not found:
        return "Any"
    return found[0] if len(set(found)) == 1 else "Conflict"


def problem(case):
    """The ProblemType fields a case adds to its base type."""
    fields = {}
    for side, scale, store in zip("AB", case[2:4], case[4:6]):
        if scale:
            fields[f"MXBlock{side}"] = modes()[scale]["block"]
            fields[f"DataTypeMXS{side}"] = modes()[scale]["scale"]
        if store != COLUMN:
            fields[f"SwizzleTensor{side}"] = True
    return fields


def axes():
    """The catalog and where each axis comes from."""
    excluded = sorted(
        {t for row in coverage.candidates().values() for t in row["key"][:2]} - set(matrix_types())
    )
    return {
        "operand_types": {
            "values": list(matrix_types()),
            "source": "SolutionStructs/Validators/MXScaleFormat.py (_MX_ALL) x TensileLite's "
            "typed-GEMM table",
            "excluded": {
                t: "the scale-format validator treats it as a non-MX matrix class, and the "
                "f8f6f4 instruction family has no operand format for it"
                for t in excluded
            },
        },
        "scale_types": {
            "values": list(scale_types()),
            "source": "SolutionStructs/Validators/MXScaleFormat.py (_E8_ONLY, _FP4_SCALES)",
        },
        "scale_modes": {
            "values": {
                name: {k: row[k] for k in ("scale", "block", "need")}
                for name, row in modes().items()
            },
            "source": "hipblasLtMatmulMatrixScale_t, as rocblaslt_auxiliary.cpp and "
            "tensile_host.cpp map it",
            "excluded": {
                name: mode_class(name) for name in API["modes"] if mode_class(name) != "mx"
            },
        },
        "block_sizes": sorted({row["block"] for row in modes().values()}),
        "free_block": {"values": [1], "excluded": {"above 1": FREE_BLOCK}},
        "scale_formats": {
            "values": scale_formats(),
            "source": "ValidParameters['MXScaleFormat'], Contractions.MX_SCALE_FORMAT_IDS",
            "needs": {k: v for k, v in API["layouts"].items() if v},
        },
        "storage": {
            "values": [COLUMN, "swizzled", "tiled"],
            "source": "hipblasLtOrder_t, isValidOrderForDatatype",
            "orders": {
                char: API["swizzle_order"].get(hip, "any swizzled order")
                for char, hip in hip_types().items()
                if char in matrix_types()
            },
        },
        "layouts": list(coverage.LAYOUTS),
    }


# --- stage 1: API and backend routing --------------------------------------------------------


def _where(name):
    return SOURCES[name].rsplit("/", 1)[-1]


def api(arch, case):
    """Whether hipBLASLt accepts the request, and which backend answers it."""

    def out(status, reason, source, **extra):
        return dict(status=status, reason=reason, source=source, **extra)

    row = coverage.candidates()[case.label]
    types = row["key"][:2]
    tiled = [store == "tiled" for store in case[4:6]]
    for side, char, store, op, wanted in zip("AB", types, case[4:6], case.layout, "TN"):
        if store == COLUMN:
            continue
        if store != storages(char)[1]:
            return out(
                "excluded",
                f"{char} has no {store} order (isValidOrderForDatatype)",
                _where("matmul"),
            )
        if op != wanted:
            return out(
                "excluded",
                f"a swizzled {side} needs op({side}) = {wanted} (validateMatmulSwizzleArgs)",
                _where("matmul"),
            )
    tile_modes = [bool(s) and modes()[s]["need"] == "PreSwizzled128x4" for s in case[2:4]]
    if any(tiled) or any(tile_modes):
        six = [storages(char)[1] == "tiled" for char in types]
        if not (tiled[0] and all(tile_modes)) or not all(six) or case.layout != "TN":
            return out(
                "excluded",
                "the tiled order and the 128x4 scale mode are one input layout: accepted only "
                "together, on 6-bit A and B in TN, with B tiled or in column order "
                "(validateFp6Tile128x4Args)",
                _where("matmul"),
            )
    wanted = need(case)
    if wanted == "Conflict":
        return out(
            "excluded",
            "packed scales on one operand and pre-swizzled on the other: no kernel layout "
            "serves both (rocblaslt_mx_scale_need_combine)",
            _where("need"),
        )
    formats = [modes()[s]["format"] if s else None for s in case[2:4]]
    route = API["rocroller"]
    reason = (
        "no rule ties a 4- or 6-bit input to a block scale mode: the type map names it and the "
        "scale-mode switch leaves the MX block 0"
        if plain(case) and narrow(row["key"])
        else "accepted; the TensileLite library lookup answers it"
    )
    if any(name in arch for name in route["never"]) or not any(
        f in API["block_scaling"] for f in formats
    ):
        return out("pass", reason, _where("host"), backend="tensilelite", need=wanted)
    pre = [f for f in API["needs"] if API["needs"][f] == "PreSwizzled"]
    hip = [hip_types()[char] for char in types]
    if all(f in pre for f in formats) and any(hip == [t, t] for t in route["tensilelite_pairs"]):
        return out("pass", reason, _where("host"), backend="tensilelite", need=wanted)
    served = any(name in arch for name in route["block_scaled"])
    return out(
        "conditional",
        "by default hipBLASLt answers this request from rocRoller, not from a TensileLite "
        "library (useRocRoller)"
        + ("" if served else f", and rocRoller has no block-scaled kernel for {arch}")
        + "; a library is consulted only with HIPBLASLT_USE_ROCROLLER=0",
        _where("host"),
        backend="rocroller",
        need=wanted,
    )


# --- stage 2 and 3: generation and assembly --------------------------------------------------


@dataclass(frozen=True)
class Rule:
    """A parameter the generator (or the assembler) demands of a probe kernel."""

    name: str
    trigger: str  # the refusal that states the requirement
    pins: object  # the parameters that meet it: a dict, or a function of the match
    source: str  # the generator file, under tensilelite/tensilelite
    quote: str  # its words there (pinned by the tests)


RULES = (
    Rule(
        "subtile",
        r"gfx950 MX requires UseSubtileImpl",
        {"UseSubtileImpl": True},
        "SolutionStructs/Solution.py",
        "gfx950 MX requires UseSubtileImpl",
    ),
    Rule(
        # The subtile writer selects the scaled f8f6f4 instruction for 4-bit operands.
        "subtile-instruction",
        r"invalid instruction: v_mfma_f32_\d+x\d+x\d+_f4\b",
        {"UseSubtileImpl": True},
        "Components/Subtile/Kernel.py",
        "return InstType.INST_F4",
    ),
    Rule(
        "no-split",
        r"UseSubtileImpl=1 without persistence requires GlobalSplitU=1",
        {"GlobalSplitU": 1},
        "SolutionStructs/Solution.py",
        "UseSubtileImpl=1 without persistence requires GlobalSplitU=1",
    ),
    Rule(
        "tdm",
        r"MXScaleFormat=InMemorySwizzle requires MXLoadInst=TDM",
        {"TDMInst": 3},
        "SolutionStructs/Solution.py",
        "MXScaleFormat=InMemorySwizzle requires MXLoadInst=TDM ",
    ),
    Rule(
        "lds-transpose",
        r"TileMajor[AB] with TDM requires LDSTrInst=True",
        {"LDSTrInst": True},
        "SolutionStructs/Solution.py",
        "TileMajor%s with TDM requires LDSTrInst=True",
    ),
    Rule(
        "scale-read-width",
        r"M-major MX-scale local read for ([AB]) requires VectorWidth[AB] >= "
        r"MatrixInstK // MXBlock[AB] \((\d+)\)",
        lambda found: {f"VectorWidth{found[1]}": int(found[2])},
        "SolutionStructs/Solution.py",
        "M-major MX-scale local read for {tc} requires ",
    ),
    Rule(
        "lds-buffer",
        r"LDSTrInst implementation does not support 1LDSBuffer=0",
        {"1LDSBuffer": 1},
        "SolutionStructs/Solution.py",
        "Current LDSTrInst implementation does not support 1LDSBuffer=0",
    ),
    Rule(
        "pointer-swap",
        r"LDSTrInst \+ ExpandPointerSwap not supported",
        {"ExpandPointerSwap": 0},
        "SolutionStructs/Solution.py",
        "LDSTrInst + ExpandPointerSwap not supported",
    ),
    Rule(
        "swizzle-direct",
        r"Tensor ([AB]) swizzling requires DirectToVgpr[AB]",
        lambda found: {f"DirectToVgpr{found[1]}": True},
        "SolutionStructs/Solution.py",
        "swizzling requires DirectToVgpr",
    ),
    Rule(
        "narrow-lds-transpose",
        r"FP4 requires LDSTrInst == True",
        {"LDSTrInst": True},
        "SolutionStructs/Solution.py",
        "Currently FP4 requires LDSTrInst == True for UnrolledMajorLDSA == False",
    ),
    Rule(
        "lds-pad",
        r"TDM requires LdsBlockSizePerPad([AB]) != 0 when LdsPad[AB] != 0",
        lambda found: {f"LdsPad{found[1]}": 0},
        "SolutionStructs/Solution.py",
        "TDM requires LdsBlockSizePerPad",
    ),
    Rule(
        "transposed-read-width",
        r"requires lrvw[AB] == (\d+) for",
        lambda found: {"LocalReadVectorWidth": int(found[1])},
        "SolutionStructs/Solution.py",
        "gfx1250 requires lrvwA == {maxLRVWA} for datatype",
    ),
    Rule(
        "local-read-width",
        r"LocalReadVectorWidth < MIInputPerThread (\d+)",
        lambda found: {"LocalReadVectorWidth": int(found[1])},
        "SolutionStructs/Solution.py",
        "LocalReadVectorWidth < MIInputPerThread %d",
    ),
    Rule(
        "read-width",
        r"MatrixInst[MN] (\d+) % GlobalReadVectorWidth([AB]) \d+ must be 0",
        lambda found: {f"GlobalReadVectorWidth{found[2]}": int(found[1])},
        "SolutionStructs/Solution.py",
        "GlobalReadVectorWidthB %u must be 0",
    ),
)

# Refusals that are a fact about the problem type, not about the probe kernel:
# (pattern, kind, generator file, its words there). ``custom``: the generator says only a
# handwritten custom kernel implements it; ``writer``: its kernel writer has no path for the
# operands; ``rule``: a stated limit of the problem type; ``instruction``: a stated limit of
# one matrix instruction (``table``: the instruction tables say so).
REFUSALS = (
    (
        r"UseSubtileImpl=1 requires MatrixInst 16x16",
        "instruction",
        "SolutionStructs/Solution.py",
        "UseSubtileImpl=1 requires MatrixInst 16x16",
    ),
    (
        r"HostPreSwizzle128x4 is only implemented by handwritten",
        "custom",
        "SolutionStructs/Validators/MXScaleFormat.py",
        "MXScaleFormat=HostPreSwizzle128x4 is only implemented by handwritten ",
    ),
    (
        r"Unsupported data types for MFMA instruction",
        "writer",
        "Components/Subtile/Kernel.py",
        "Unsupported data types for MFMA instruction",
    ),
    (
        r"Could not find valid memory instruction for operation=\w+, width=",
        "writer",
        "KernelWriterAssembly.py",
        "Could not find valid memory instruction for operation=%s, width=%f",
    ),
    (
        r"Compoment \w+ Not Found",
        "writer",
        "KernelWriterAssembly.py",
        "Compoment lraTileAssignment Not Found",
    ),
    (
        r"localReadMX: unsupported MX-scale local read",
        "writer",
        "Components/LocalRead.py",
        "localReadMX: unsupported MX-scale local read for tc=%s ",
    ),
    (
        r"LocalReadVectorWidth[AB] \d+ is less than MIInput",
        "writer",
        "SolutionStructs/Solution.py",
        "is less than MIInputA",
    ),
    (
        r"No TLU=1 subtile geometry for dtype",
        "rule",
        "SolutionStructs/Solution.py",
        "No TLU=1 subtile geometry for dtype",
    ),
    (
        r"UseSubtileImpl=1 TLU=1 is not implemented for dtype",
        "rule",
        "SolutionStructs/Solution.py",
        "UseSubtileImpl=1 TLU=1 is not implemented for dtype",
    ),
    (
        r"fp8 LR offsets are not wired for mixed TLU layouts",
        "rule",
        "Components/Subtile/SubtileLREmit.py",
        "fp8 LR offsets are not wired for mixed TLU layouts",
    ),
    (
        r"128 and 2D MX scales require WMMA_V3",
        "rule",
        "SolutionStructs/Solution.py",
        "128 and 2D MX scales require WMMA_V3 (gfx1250)",
    ),
    (
        r"Invalid MX scale-format combination",
        "rule",
        "SolutionStructs/Validators/MXScaleFormat.py",
        "Invalid MX scale-format combination %s: %s; ",
    ),
    (
        r"MX scales on one tensor only",
        "rule",
        "SolutionStructs/Solution.py",
        "MX scales on one tensor only (MXBlockA=%d, MXBlockB=%d)",
    ),
    (
        r"MXScaleFormat=HostPreSwizzle is only implemented on the gfx950 host pipeline",
        "rule",
        "SolutionStructs/Solution.py",
        "MXScaleFormat=HostPreSwizzle is only implemented on the gfx950 host pipeline",
    ),
    (
        r"MXScaleFormat=HostPreSwizzle requires MXLoadInst=BufferLoad",
        "rule",
        "SolutionStructs/Solution.py",
        "MXScaleFormat=HostPreSwizzle requires MXLoadInst=BufferLoad",
    ),
    (
        r"MXScaleFormat=NoSwizzle is not implemented for UseSubtileImpl=1",
        "rule",
        "SolutionStructs/Solution.py",
        "MXScaleFormat=NoSwizzle is not implemented for UseSubtileImpl=1 ",
    ),
    (
        r"MXScaleFormat=NoSwizzle is not supported on gfx1250",
        "rule",
        "SolutionStructs/Solution.py",
        "MXScaleFormat=NoSwizzle is not supported on gfx1250",
    ),
    (
        r"MXScaleFormat=\w+ requires archCaps.HasMXScaleSwizzle",
        "rule",
        "SolutionStructs/Solution.py",
        "MXScaleFormat=%s requires archCaps.HasMXScaleSwizzle",
    ),
    (
        r"MXLoadInst=TDM requires asmCaps.HasTDM",
        "rule",
        "SolutionStructs/Solution.py",
        "MXLoadInst=TDM requires asmCaps.HasTDM",
    ),
    (
        r"This arch does not support TDM",
        "rule",
        "SolutionStructs/Solution.py",
        "This arch does not support TDM",
    ),
    (
        r"Tensor [AB] swizzling supports",
        "rule",
        "SolutionStructs/Solution.py",
        "Tensor A swizzling supports TN or TT only",
    ),
    (
        r"SwizzleTensor[AB] with TDM (supports|requires|does not support)",
        "rule",
        "SolutionStructs/Solution.py",
        "with TDM supports TN only",
    ),
    (
        r"unsupport mx block \d+",
        "writer",
        "KernelWriterAssembly.py",
        "unsupport mx block {block}",
    ),
    (
        r"SwizzleTensor with UseSubtileImpl is validated on gfx950 only",
        "rule",
        "SolutionStructs/Solution.py",
        "SwizzleTensor with UseSubtileImpl is validated on gfx950 only",
    ),
    (
        r"no DirectToVgpr support for this input data type",
        "rule",
        "SolutionStructs/Solution.py",
        "no DirectToVgpr support for this input data type",
    ),
    (
        r"expecting MFMA for MX datatypes",
        "rule",
        "SolutionStructs/Solution.py",
        "expecting MFMA for MX datatypes",
    ),
)
KINDS = {
    "custom": "TensileLite generates no kernel for it: only a handwritten custom kernel "
    "implements it",
    "writer": "TensileLite's kernel writer has no path for these operands",
    "rule": "TensileLite's rule",
    "persisting": "TensileLite's rule, still refused once the parameter it asks for is set",
    "instruction": "TensileLite's rule for the matrix instruction",
    "table": "TensileLite's instruction tables",
    "isa": "the assembler rejects the matrix instruction itself",
    "capability": "the architecture cannot compute these types",
}


@functools.lru_cache(maxsize=None)
def _generator_line(source, quote):
    """``file:line`` of ``quote`` in the generator, or the file when it moved."""
    import tensilelite

    path = Path(tensilelite.__file__).resolve().parent / source
    try:
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if quote in line:
                return f"{source}:{number}"
    except OSError:
        pass
    return source


# The assembler refusing the matrix instruction or the operand formats written for it.
_ASSEMBLER_REFUSAL = re.compile(r"^invalid operand for instruction: v_(s?mfma|s?wmma)")
# Kinds that hold for every kernel of a (format, instruction): no other probe kernel is tried.
_CLOSING = ("custom", "writer", "rule", "instruction", "table")


def _classify(text):
    """``(kind, source)`` of a refusal that is a fact about the problem type, else (None, None)."""
    if coverage._TABLE_REFUSAL.search(text):
        return "table", "SolutionStructs/Validators/MatrixInstruction.py"
    if coverage._ISA_REFUSAL.search(text) or _ASSEMBLER_REFUSAL.search(text):
        return "isa", "the ROCm assembler"
    for pattern, kind, source, quote in REFUSALS:
        if re.search(pattern, text):
            return kind, _generator_line(source, quote)
    return None, None


def _short(reason):
    text = str(reason).replace("codegen: ", "", 1).split(": {")[0]
    return re.sub(r",? kernel=\S+", "", text).strip()[:300]


def _genomes(shape):
    """Small kernels of one instruction: wave tiles, depth in units of its K, and prefetch."""
    depth = max(32, shape[2])
    return [
        dict(wt0=t, wt1=t, wg0=2, wg1=2, du=d * depth, pgr=p, lds1=0, sk=0)
        for t, d, p in ((4, 2, 1), (2, 1, 2), (2, 2, 2), (4, 1, 2), (2, 2, 1), (1, 2, 1), (1, 1, 2))
    ]


def _pinned(pins):
    return ", ".join(f"{name}={value}" for name, value in pins.items()) or "no parameter"


def _describe(genome):
    return (
        f"wave tile {genome['wt0']}x{genome['wt1']}, wave group {genome['wg0']}x{genome['wg1']}, "
        f"DepthU {genome['du']}, PrefetchGlobalRead {genome['pgr']}"
    )


def _search(oracle, shapes, formats):
    """The first kernel the generator derives and the assembler accepts, and everything tried.

    Each probe kernel is repaired with the ``RULES`` its refusals trigger, then derived again.
    A refusal that holds for every kernel (``_CLOSING``) ends its (format, instruction); any
    other moves on to the next probe kernel, and the search then closes with the assembler's
    refusal of the instruction, a requirement that persists once met, or nothing that
    explains it. Returns ``{"found", "generated", "attempts", "closed"}``.
    """
    from . import synth

    attempts, closed, generated = [], [], None
    for fmt in formats:
        for shape in shapes:
            finals = []
            for genome in _genomes(shape):
                pins, applied, final = ({"MXScaleFormat": fmt} if fmt else {}), [], None
                owners = {}  # parameter -> the rule that set it
                for _ in range(len(RULES) + 1):
                    certificate = oracle.derive(dict(synth.mi_params(genome, shape), **pins))
                    at, reasons = "generator", [_short(r) for r in certificate.reasons]
                    if certificate.legal:
                        generated = generated or {"instruction": shape, "format": fmt}
                        why = oracle.assembles(certificate)
                        at, reasons = "assembler", [why] if why else []
                    attempts.append(
                        {
                            "format": fmt,
                            "instruction": shape,
                            "kernel": _describe(genome),
                            "rules": list(applied),
                            "at": at,
                            "refusals": reasons,
                        }
                    )
                    if not reasons:
                        found = dict(
                            certificate=certificate,
                            instruction=shape,
                            genome=genome,
                            pins=pins,
                            rules=applied,
                            format=fmt,
                        )
                        return dict(found=found, generated=generated, attempts=attempts)
                    final, repair = (at, reasons), {}
                    for rule in RULES:
                        hit = next(filter(None, (re.search(rule.trigger, r) for r in reasons)), 0)
                        if hit and rule.name not in applied:
                            wanted = rule.pins(hit) if callable(rule.pins) else rule.pins
                            repair.update(wanted)
                            owners.update(dict.fromkeys(wanted, rule))
                            applied.append(rule.name)
                    if not repair:
                        break
                    pins.update(repair)
                kinds = [(_classify(r), r) for r in final[1]]
                (kind, source), refusal = next((k for k in kinds if k[0][0]), kinds[0])
                if kind is None:
                    kind, source, refusal = _persisting(final[1], owners, pins) or (
                        kind,
                        source,
                        refusal,
                    )
                finals.append(
                    dict(
                        format=fmt,
                        instruction=shape,
                        at=final[0],
                        kind=kind,
                        source=source,
                        refusal=refusal,
                    )
                )
                same = [f for f in finals if (f["kind"], f["refusal"]) == (kind, refusal)]
                if kind in _CLOSING or (kind and len(same) > 1):
                    break  # a second probe kernel met the same classified refusal
            # A closing refusal, else the assembler's, else a persisting requirement when
            # every probe kernel ends on one, else whatever stays unexplained.
            if finals[-1]["kind"] in _CLOSING:
                closed.append(finals[-1])
            elif any(f["kind"] == "isa" for f in finals):
                closed.append(next(f for f in finals if f["kind"] == "isa"))
            elif all(f["kind"] == "persisting" for f in finals):
                closed.append(finals[0])
            else:
                closed.append(next(f for f in finals if f["kind"] is None))
    return dict(found=None, generated=generated, attempts=attempts, closed=closed)


def _persisting(reasons, owners, pins):
    """``(kind, source, refusal)`` of a refusal the generator keeps after a rule met it: it
    repeats the rule's requirement, or now refuses the very parameter the rule set."""
    rules = {rule.name: rule for rule in owners.values()}.values()
    stuck = [(rule, r) for rule in rules for r in reasons if re.search(rule.trigger, r)] or [
        (rule, r)
        for name, rule in owners.items()
        for r in reasons
        if re.search(rf"\b{re.escape(name)}\b", r)
    ]
    if not stuck:
        return None
    rule, refusal = stuck[0]
    source = _generator_line(rule.source, rule.quote)
    return "persisting", source, f"{refusal} (still refused with {_pinned(pins)})"


def _root_cause(closed):
    """``(status, kind, reason, source)`` of a search that found no kernel: of the
    (format, instruction) searches that reached the assembler if any did, else of all."""
    closed = [c for c in closed if c["at"] == "assembler"] or closed
    unknown = [c for c in closed if c["kind"] is None]
    if unknown:
        first = unknown[0]
        return (
            "unexplained",
            None,
            f"no kernel in {len(closed)} (format, instruction) searches, and nothing explains "
            f"{len(unknown)} of them; {first['format'] or 'no MX'} {first['instruction']}: "
            f"{first['refusal']}",
            None,
        )
    stated = [c for c in closed if c["kind"] not in ("table", "instruction")] or closed
    if not stated:
        return "excluded", "table", "TensileLite's tables list no matrix instruction", None
    order = dict(custom=0, writer=1, rule=2, persisting=3, isa=4, instruction=5, table=6)
    first = min(stated, key=lambda c: order[c["kind"]])
    seen = list(dict.fromkeys((c["format"], c["refusal"]) for c in stated))
    text = "; ".join(f"{fmt + ': ' if fmt else ''}{refusal}" for fmt, refusal in seen[:4])
    return "excluded", first["kind"], f"{KINDS[first['kind']]}: {text}", first["source"]


_SCALED = {}


def _unscaled(arch, row, blocks, oracle):
    """``{instruction: refusal}``: the instructions of the tables whose scaled form (for an MX
    block of each of ``blocks``) the target's assembler does not know. ``oracle`` makes one."""
    key = (arch, tuple(row["key"]), blocks)
    if key not in _SCALED:
        refusals = {}
        for shape in coverage.mi_shapes(row["fields"]):
            for block in blocks:
                mnemonic, refused = oracle().instruction(shape, mx_block=block)
                if refused:
                    refusals[str(shape)] = f"{refused}: {mnemonic or shape}"
                    break
        _SCALED[key] = refusals
    return _SCALED[key]


_LIVE = {}


def _live_shapes(arch, oracle, key, shapes):
    """``(live, refused)``: the instructions TensileLite's tables allow for these MAC types
    and MX operands, and its words for the first one they do not."""
    if key not in _LIVE:
        from . import synth

        live, refused = [], None
        for shape, certificate in zip(
            shapes, oracle.derive_many([synth.mi_probe(shape) for shape in shapes])
        ):
            table = [r for r in map(str, certificate.reasons) if coverage._TABLE_REFUSAL.search(r)]
            if table:
                refused = refused or f"{shape}: {_short(table[0])}"
            else:
                live.append(shape)
        _LIVE[key] = (live, refused)
    return _LIVE[key]


def _lattice(state):
    return {
        axis: int(state.get(name) or 1)
        for axis, name in (
            ("m", "AssertFree0ElementMultiple"),
            ("n", "AssertFree1ElementMultiple"),
            ("k", "AssertSummationElementMultiple"),
        )
    }


def snap(shapes, lattice, seen):
    """``shapes`` moved onto ``lattice`` (the element multiples every kernel of the variant
    asserts); a moved size that lands on a size of ``seen`` or of this list is dropped."""
    out = []
    for shape in shapes:
        moved = {
            axis: max(step, round(shape[axis] / step) * step) for axis, step in lattice.items()
        }
        fresh = dict(shape, **moved)
        key = (fresh["m"], fresh["n"], fresh["k"], fresh.get("batch", 1))
        if key in seen and any(fresh[axis] != shape[axis] for axis in lattice):
            continue
        seen.add(key)
        out.append(fresh)
    return out


# --- stages 4 to 7 ---------------------------------------------------------------------------

_NATIVE = {}


def _scoring(arch, case, oracle, found, plan_):
    """Whether the scorer build ranks the kernel, and synthesis starts from it: a probe."""
    from .. import models
    from . import oracle as oracle_module
    from . import scoring, synth

    if arch not in _NATIVE:
        _NATIVE[arch] = coverage._SCORER.get(arch) or scoring.probe_native(arch=arch)
    native = _NATIVE[arch]
    if not native["available"]:
        return dict(status="blocked", reason=f"origami-score cannot rank: {native['detail']}")
    try:
        models.hardware(arch, None, None)
    except Exception as error:  # noqa: BLE001 - the profile table's own refusal
        return dict(status="blocked", reason=f"no device profile for {arch}: {error}"[:300])
    logic_type = oracle_module.logic(arch, oracle, [])[0]["ProblemType"]
    stored = {**found["certificate"].state, "CUCount": None, "SolutionIndex": 0}
    try:
        answer = scoring.RuntimeScorer(arch, logic_type).probe(
            scoring.runtime_fields(stored), REFERENCE_SIZE
        )
    except Exception as error:  # noqa: BLE001 - the binding refusing its inputs
        answer = {"status": "error", "detail": f"{type(error).__name__}: {error}"[:200]}
    probe = {key: answer.get(key) for key in ("status", "mi_known", "detail")}
    if not (answer.get("status") == "ok" and answer.get("mi_known")):
        return dict(
            status="blocked",
            reason="the scorer binding cannot score the kernel: rank_latency returned "
            f"{probe} for {found['instruction']} at {REFERENCE_SIZE}",
            probe=probe,
        )
    try:
        synthesis = synth.Synthesis(
            arch, case.label, case.layout, progress=lambda _m: None, mx=plan_
        )
        seeding = synthesis.choose_mode()
    except oracle_module.ToolError as error:
        return dict(status="error", reason=f"toolchain: {error}"[:300], probe=probe)
    except Exception as error:  # noqa: BLE001 - Kintsugi's own limit on a legal kernel
        return dict(
            status="blocked",
            reason=f"synthesis cannot start: {type(error).__name__}: {error}"[:300],
            probe=probe,
        )
    if synthesis.mode != "mi":
        return dict(
            status="blocked",
            reason="synthesis found no kernel it can score: " + "; ".join(seeding["refused"])[:300],
            probe=probe,
        )
    return dict(
        status="pass",
        reason="",
        probe=probe,
        details=dict(
            problem_type=synthesis.oracle.problem_name,
            epilogue=synthesis.epilogue,
            notes=synthesis.notes,
            seeding=seeding,
        ),
    )


def _written(arch, case, oracle, found):
    """Loader and publication verdicts of a one-kernel library of the case."""
    from .. import library as advisor_library
    from . import oracle as oracle_module

    logic, _ = oracle_module.logic(arch, oracle, [found["certificate"]])
    data = advisor_library.render(logic, "Kintsugi MX stage probe: one kernel, not a library.")
    with tempfile.TemporaryDirectory(prefix="kintsugi-mx-") as scratch:
        path = Path(scratch).resolve() / f"{arch}_{oracle.problem_name}.yaml"
        path.write_bytes(data.encode("utf-8"))
        loaded = advisor_library.validate(path, None, None)
        gate = artifact_problem(arch, case, path, path.parent)
    if loaded["status"] == "accepted":
        loader = dict(status="pass", reason="")
    else:
        why = loaded.get("detail") or loaded.get("reason") or loaded.get("refused") or loaded
        loader = dict(
            status="fail", reason=f"TensileLite's loader: {loaded['status']}: {why}"[:300]
        )
    publication = (
        dict(status="pass", reason="")
        if gate is None
        else dict(status="fail", reason=f"the artifact gate: {gate}"[:300])
    )
    return loader, publication


def launch_command(case, lattice=None):
    """hipblaslt-bench's problem arguments of a case, from its argument table."""
    a, b, d, c = coverage.candidates()[case.label]["key"][:4]
    names = {char: API["bench_types"].get(hip) for char, hip in hip_types().items()}
    size = {axis: REFERENCE_SIZE[axis] for axis in "mnk"}
    size.update({axis: max(size[axis], step) for axis, step in (lattice or {}).items()})
    command = ["hipblaslt-bench", "-m", size["m"], "-n", size["n"], "-k", size["k"]]
    command += ["--transA", case.layout[0], "--transB", case.layout[1]]
    command += ["--a_type", names[a], "--b_type", names[b], "--c_type", names[d]]
    command += ["--d_type", names[d], "--compute_type", names[c]]
    for side, scale, store in zip("AB", case[2:4], case[4:6]):
        if scale:
            command += [f"--scale{side}", API["bench"][modes()[scale]["format"]]]
        if store != COLUMN:
            command += [f"--swizzle{side}", "true"]
    return " ".join(str(part) for part in command)


def _launch(case, api_verdict, lattice):
    backend = "HIPBLASLT_USE_ROCROLLER=0 " if api_verdict.get("backend") == "rocroller" else ""
    return dict(
        status="not_run",
        reason="a GPU stage: Kintsugi's CPU checks cannot establish that the kernel launches "
        "and verifies",
        command=backend + launch_command(case, lattice),
        establishes="run it against a hipBLASLt build that carries the case's logic file, with "
        "the verification and timing options of the job's evaluation methodology: the "
        "launched solution is the library's kernel and the result verifies",
    )


# --- the verdict of a case -------------------------------------------------------------------

_SKIPPED = dict(status="skipped", reason="an earlier stage did not pass")
_LIBRARY = {}


def _stages(arch, case, api_verdict):
    """Generation to launch of a case the API accepts (memoized per problem type and need)."""
    from . import oracle as oracle_module

    fields, wanted = problem(case), api_verdict["need"]
    key = (arch, case.label, case.layout, json.dumps(fields, sort_keys=True), wanted)
    if key in _LIBRARY:
        return _LIBRARY[key]
    stages = dict.fromkeys(CPU_STAGES, _SKIPPED)
    stages["launch"] = dict(_SKIPPED)
    _LIBRARY[key] = stages
    row = coverage.candidates()[case.label]
    capability = coverage._rule(arch, row)
    if capability:  # the target cannot compute the types at all: nothing to derive
        stages["generation"] = dict(
            status="excluded", kind="capability", reason=capability, source=None, attempts=[]
        )
        return stages
    ptype = oracle_module.problem_type(case.label, case.layout, False)
    ptype.update(fields)
    formats = [f for f in API["layouts"][wanted] if f in scale_formats()] or [None]
    mx_sides = tuple(bool(fields.get(f"MXBlock{side}")) for side in "AB")
    blocks = tuple(sorted({fields[f"MXBlock{s}"] for s in "AB" if fields.get(f"MXBlock{s}")}))

    @functools.lru_cache(maxsize=1)
    def make():
        return oracle_module.Oracle(arch, ptype, toolchain=oracle_module.toolchain(arch))

    try:
        shapes = coverage.mi_shapes(row["fields"])
        refused = _unscaled(arch, row, blocks, make) if blocks else {}
        shapes = [shape for shape in shapes if str(shape) not in refused]
        if not shapes:
            # No scaled matrix instruction on the target: nothing to derive a kernel for.
            stages["generation"] = dict(
                _SKIPPED, reason="no scaled matrix instruction: see assembly"
            )
            stages["assembly"] = dict(
                status="excluded",
                kind="isa",
                reason=f"{KINDS['isa']}: " + "; ".join(list(dict.fromkeys(refused.values()))[:3]),
                source="the ROCm assembler",
            )
            return stages
        oracle = make()
        shapes, table = _live_shapes(arch, oracle, (arch, *row["key"][:2], blocks), shapes)
        if not shapes:
            quote = "Invalid MFMA configuration" if "MFMA" in str(table) else "Invalid WMMA"
            stages["generation"] = dict(
                status="excluded",
                kind="table",
                reason=f"{KINDS['table']} list no matrix instruction for these MAC types on "
                f"{arch}; {table}",
                source=_generator_line("SolutionStructs/Validators/MatrixInstruction.py", quote),
                attempts=[],
            )
            return stages
        result = _search(oracle, shapes, formats)
    except oracle_module.ProblemRefused as error:
        stages["generation"] = dict(
            status="excluded",
            kind="rule",
            reason=str(error)[:300],
            source="ProblemType",
            attempts=[],
        )
        return stages
    except oracle_module.ToolError as error:
        stages["generation"] = dict(status="error", reason=f"toolchain: {error}"[:300])
        return stages
    found, attempts = result["found"], result["attempts"]
    if found is None:
        status, kind, reason, source = _root_cause(result["closed"])
        failed = dict(status=status, kind=kind, reason=reason, source=source, attempts=attempts)
        if result["generated"] is None:
            stages["generation"] = failed
        else:
            # The generator derived a kernel; what failed is the assembler.
            stages["generation"] = dict(status="pass", reason="", attempts=attempts)
            stages["assembly"] = {k: v for k, v in failed.items() if k != "attempts"}
        return stages
    state = found["certificate"].state
    kernel = {
        "instruction": found["instruction"],
        "scale_format": state.get("MXScaleFormat") if any(mx_sides) else None,
        "rules": [
            {"rule": rule.name, "requires": rule.quote.strip(), "source": rule.source}
            for rule in RULES
            if rule.name in found["rules"]
        ],
        "pins": found["pins"],
        "probe": found["genome"],
        "lattice": _lattice(state),
        "solution": state.get("SolutionNameMin"),
    }
    stages["generation"] = dict(status="pass", reason="", attempts=attempts, kernel=kernel)
    stages["assembly"] = dict(status="pass", reason="")
    plan_ = _plan(case, kernel)
    stages["scoring"] = _scoring(arch, case, oracle, found, plan_)
    stages["loader"], stages["publication"] = _written(arch, case, oracle, found)
    stages["launch"] = _launch(case, api_verdict, kernel["lattice"])
    return stages


def _plan(case, kernel):
    return {
        "case": case_id(case),
        "base": plain(case),  # the base library of its type, not an MX library
        "problem": problem(case),
        "pins": dict(kernel["pins"]),
        "instruction": list(kernel["instruction"]),
        "probe": dict(kernel["probe"]),
        "lattice": dict(kernel["lattice"]),
    }


# stage status -> the case's status when that stage is the first that did not pass
_CASE_STATUS = {
    "excluded": "excluded",
    "unexplained": "inconclusive",
    "blocked": "gap",
    "fail": "gap",
    "error": "error",
}


def verdict(arch, case):
    """One verdict per stage of ``case`` on ``arch``, and the case's status.

    ``served``: every CPU stage passes; ``gap``: a kernel assembles but Kintsugi cannot
    synthesize or publish it; ``excluded``: the API, the generator's rules or tables, or the
    assembler rule it out; ``inconclusive``: no kernel and nothing that explains it; ``error``.
    """
    first = api(arch, case)
    out = {
        "case": case_id(case),
        "type": case.label,
        "layout": case.layout,
        "scale": [case.scale_a, case.scale_b],
        "storage": [case.store_a, case.store_b],
        "problem": problem(case),
    }
    if first["status"] == "excluded":
        stages = {"api": first, **dict.fromkeys(STAGES[1:], _SKIPPED)}
        return dict(out, status="excluded", stage="api", reason=first["reason"], stages=stages)
    stages = {"api": first, **_stages(arch, case, first)}
    failed = next(
        (name for name in CPU_STAGES if stages[name]["status"] not in ("pass", "skipped")), None
    )
    if failed is None:
        note = first["reason"] if first["status"] == "conditional" else ""
        return dict(out, status="served", stage=None, reason=note, stages=stages)
    return dict(
        out,
        status=_CASE_STATUS[stages[failed]["status"]],
        stage=failed,
        reason=f"{failed}: {stages[failed]['reason']}",
        stages=stages,
    )


def plan(arch, case):
    """What ``synth.synthesize`` builds the library of a served case from, else None."""
    found = verdict(arch, case)
    kernel = found["stages"]["generation"].get("kernel") if found["status"] == "served" else None
    return _plan(case, kernel) if kernel else None


def base_probe(arch, label, layout):
    """The base (unscaled, column-order) verdict of a type with a 4- or 6-bit input, in the
    shape ``coverage.probe`` returns."""
    found = verdict(arch, plain_case(label, layout))
    stages = found["stages"]
    kernel = stages["generation"].get("kernel") or {}
    out = {
        "type": label,
        "layout": layout,
        "key": coverage.candidates()[label]["key"],
        "status": found["status"],
        "served": found["status"] == "served",
        "reason": found["reason"],
        "api": stages["api"]["reason"],
        "stage": found["stage"],
    }
    if kernel:
        out["legal_matrix_instruction"] = kernel["instruction"]
    if found["status"] == "served":
        out.update(stages["scoring"]["details"], origami_scoreable=True, reason="")
    elif found["status"] == "gap":
        out["reason"] = (
            f"legal on {arch} ({kernel.get('instruction')} assembles), but {found['reason']}"
        )
    elif found["stage"] == "api":
        out["layout_independent"] = True
    return out


# --- the matrix of an architecture ------------------------------------------------------------

_MATRIX = {}


def _label_rows(arch, label):
    """Verdicts of every case of ``label`` the API accepts, and why it refuses the others."""
    rows, refused = [], collections.Counter()
    for case in cases(only=(label,)):
        first = api(arch, case)
        if first["status"] == "excluded":
            refused[first["reason"]] += 1
        else:
            rows.append(verdict(arch, case))
    return rows, dict(refused)


def _pack(rows, refused):
    """Rows with their stage evidence interned: equal evidence is stored once."""
    table, index, packed = [], {}, []
    for row in rows:
        text = json.dumps(row["stages"], sort_keys=True)
        if text not in index:
            index[text] = len(table)
            table.append(row["stages"])
        packed.append([row["case"], row["status"], row["stage"], row["reason"], index[text]])
    return {"evidence": table, "rows": packed, "api_refused": refused}


def _unpack(record):
    rows = []
    for name, status, stage, reason, where in record["rows"]:
        case = parse_id(name)
        rows.append(
            {
                "case": name,
                "type": case.label,
                "layout": case.layout,
                "scale": [case.scale_a, case.scale_b],
                "storage": [case.store_a, case.store_b],
                "problem": problem(case),
                "status": status,
                "stage": stage,
                "reason": reason,
                "stages": record["evidence"][where],
            }
        )
    return rows, record["api_refused"]


def _cache_file(arch, label):
    directory = coverage._cache_dir()
    if directory is None:
        return None, None
    key = coverage._cache_key(arch)
    tag = hashlib.sha256(label.encode()).hexdigest()[:12]
    return coverage._cache_path(directory, f"mx-{tag}", arch, key), key


def _load(arch, label):
    path, key = _cache_file(arch, label)
    if path is None:
        return None
    try:
        record = json.loads(path.read_text())
        if record.get("schema") != SCHEMA or record.get("key") != key:
            return None
        if record.get("label") != label:
            return None
        return _unpack(record)
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        return None


def _store(arch, label, rows, refused):
    path, key = _cache_file(arch, label)
    if path is None or any(row["status"] == "error" for row in rows):
        return  # a tool failure is no fact about the architecture
    record = dict(_pack(rows, refused), schema=SCHEMA, key=key, label=label)
    tmp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
        with os.fdopen(handle, "w") as out:
            json.dump(record, out)
        os.replace(tmp, path)
    except (OSError, TypeError, ValueError):
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)


def _compute(arch, label):
    found = _label_rows(arch, label)
    _store(arch, label, *found)
    return found


def _pooled(arch, label, cache_dir):
    os.environ.setdefault("HIP_VISIBLE_DEVICES", "-1")
    coverage.set_cache_dir(cache_dir)
    return _compute(arch, label)


def matrix(arch, only=None, progress=None, workers=None):
    """``{label: (rows, api_refused)}`` of ``arch``: the verdict of every case the API accepts,
    and per label how many cases each API rule refuses. Cached per label. More than two
    unprobed labels are probed in ``workers`` spawned processes (``WORKERS_ENV``, else a third
    of the CPUs), so a script that calls this needs the ``__main__`` guard."""
    wanted = [label for label in labels() if only is None or label in set(only)]
    known = _MATRIX.setdefault(arch, {})
    for label in wanted:
        if label not in known:
            cached = _load(arch, label)
            if cached is not None:
                known[label] = cached
    missing = [label for label in wanted if label not in known]
    workers = workers or int(os.environ.get(WORKERS_ENV) or (os.cpu_count() or 2) // 3)
    if len(missing) > 2 and workers > 1:
        import multiprocessing
        from concurrent.futures import ProcessPoolExecutor

        context = multiprocessing.get_context("spawn")
        cache_dir = coverage._cache_dir()
        with ProcessPoolExecutor(min(workers, len(missing)), mp_context=context) as pool:
            jobs = {label: pool.submit(_pooled, arch, label, cache_dir) for label in missing}
            for done, (label, job) in enumerate(jobs.items(), 1):
                known[label] = job.result()
                if progress:
                    progress(f"MX cases of {label} on {arch} ({done}/{len(missing)})")
    else:
        for label in missing:
            if progress:
                progress(f"probing the MX cases of {label} on {arch}")
            known[label] = _compute(arch, label)
    return {label: known[label] for label in wanted}


# --- the artifact gate -----------------------------------------------------------------------


def artifact_fields(case):
    """The ProblemType header fields an artifact of ``case`` must carry."""
    from tensilelite.Common.DataType import DataType

    fields = {"SwizzleTensorA": False, "SwizzleTensorB": False}
    for side, scale, store in zip("AB", case[2:4], case[4:6]):
        row = modes().get(scale) or {"block": 0}
        fields[f"MXBlock{side}"] = row["block"]
        fields[f"MXBlockFree{side}"] = 1
        if scale:
            fields[f"DataTypeMXS{side}"] = DataType(row["scale"]).value
        fields[f"SwizzleTensor{side}"] = store != COLUMN
    return fields


def solutions_problem(path, case):
    """None if every solution of the logic file reads a scale layout the case's scale modes
    can use (``MXScaleFormat``, resolved over the file's defaults), else why not."""
    import yaml

    allowed = API["layouts"][need(case)]
    if not allowed:
        return None
    try:
        with open(path) as handle:
            logic = yaml.safe_load(handle)
        default = (logic.get("DefaultSolution") or {}).get("MXScaleFormat")
        found = [s.get("MXScaleFormat", default) for s in logic.get("Solutions") or []]
    except Exception as error:  # noqa: BLE001 - an unreadable file is not a library
        return f"unreadable solutions: {error}"[:200]
    wrong = sorted({str(value) for value in found if value not in allowed})
    if wrong or not found:
        return (
            f"solutions declare MXScaleFormat {wrong or 'nothing'}; the scale modes "
            f"{[case.scale_a, case.scale_b]} need one of {allowed}"
        )
    return None


def artifact_problem(arch, case, path, out_dir):
    """None if ``path`` is a logic file in ``out_dir`` of ``case`` on ``arch``, else why not:
    the base type's header, the case's MX header fields, and every solution's scale layout."""
    why = coverage.artifact_problem(
        arch, case.label, case.layout, path, out_dir, variant=artifact_fields(case)
    )
    return why or solutions_problem(path, case)


# --- the report and the job gate --------------------------------------------------------------


def _entry(row):
    return {"case": row["case"], "stage": row["stage"], "reason": row["reason"]}


def section(arch, found, libraries=None, types=None, out_dir=None):
    """The MX part of the coverage report of ``arch`` from ``matrix`` output; with a job's
    ``libraries`` (rows that name an ``mx`` case), its gate too."""
    scoped = {label: v for label, v in found.items() if types is None or label in types}
    rows = [row for label in found for row in found[label][0]]
    in_scope = [row for label in scoped for row in scoped[label][0]]
    by_status = collections.Counter(row["status"] for row in rows)
    refused = collections.Counter()
    for _, api_refused in found.values():
        refused.update(api_refused)
    excluded = collections.defaultdict(lambda: {"cases": 0, "examples": []})
    for row in rows:
        if row["status"] == "excluded":
            stage = row["stages"][row["stage"]]
            group = excluded[(row["stage"], stage.get("kind") or "rule", stage["reason"])]
            group["cases"] += 1
            if len(group["examples"]) < 3:
                group["examples"].append(row["case"])
            if stage.get("source"):
                group["source"] = stage["source"]
    failing = [row for row in rows if row["status"] in coverage.FAILING]
    # A served plain case is its base (type, layout) pair, which the base gate requires.
    required = [
        row["case"]
        for row in in_scope
        if row["status"] == "served" and not plain(parse_id(row["case"]))
    ]
    result = {
        "schema": SCHEMA,
        "arch": arch,
        "source": "the MX catalog (mx.axes) x TensileLite's typed-GEMM table, staged per case",
        "stages": list(STAGES),
        "labels": len(found),
        "cases": sum(by_status.values()) + sum(refused.values()),
        "counts": {
            "api_refused": sum(refused.values()),
            **{
                status: by_status.get(status, 0)
                for status in ("served", *coverage.FAILING, "excluded")
            },
            "conditional": sum(row["stages"]["api"]["status"] == "conditional" for row in rows),
            "custom_kernel": sum(g["cases"] for k, g in excluded.items() if k[1] == "custom"),
        },
        "served": [row["case"] for row in rows if row["status"] == "served"],
        "gaps": [_entry(row) for row in rows if row["status"] == "gap"],
        "inconclusive": [_entry(row) for row in rows if row["status"] == "inconclusive"],
        "errors": [_entry(row) for row in rows if row["status"] == "error"],
        "excluded": [
            dict(stage=stage, kind=kind, reason=reason, **group)
            for (stage, kind, reason), group in sorted(
                excluded.items(), key=lambda i: -i[1]["cases"]
            )
        ],
        "api_refused": dict(refused.most_common()),
        "launch": "not run for any case: a GPU stage (each served case carries its command)",
        "required": required,
        "complete": not failing,
    }
    # A failing plain case is its base (type, layout) pair: the base gate names it.
    reasons = [
        f"{row['status']}: MX {row['case']}: {row['reason']}"[:400]
        for row in in_scope
        if row["status"] in coverage.FAILING and not plain(parse_id(row["case"]))
    ]
    if libraries is not None:
        by_case = {row["case"]: row for row in in_scope}
        accepted, problems = {}, {}
        for lib in libraries:
            name = lib.get("mx")
            if not name or lib.get("outcome") != "accepted":
                continue
            if name not in by_case:
                problems[name] = "not an MX case of the job's scope"
            elif out_dir is None:
                problems[name] = "no job directory to check the logic file in"
            else:
                why = artifact_problem(arch, parse_id(name), lib.get("logic_file"), out_dir)
                if why is None and lib.get("logic_file") in accepted.values():
                    why = f"logic file shared with another library: {lib.get('logic_file')}"
                if why is None:
                    accepted[name] = lib.get("logic_file")
                else:
                    problems[name] = why
        outcomes = {lib.get("mx"): lib.get("outcome") for lib in libraries if lib.get("mx")}
        result["covered"] = [name for name in required if name in accepted]
        result["uncovered"] = [
            {
                "case": name,
                "outcome": outcomes.get(name, "not built"),
                **({"problem": problems[name]} if name in problems else {}),
            }
            for name in required
            if name not in accepted
        ]
        reasons += [
            f"uncovered: MX {u['case']}" + (f": {u['problem']}" if "problem" in u else "")
            for u in result["uncovered"]
        ]
        reasons += [
            f"MX library {name}: {why}" for name, why in problems.items() if name not in required
        ]
    result["reasons"] = reasons
    return result


def report(arch, types=None, libraries=None, out_dir=None, progress=None):
    """``section`` of ``arch`` over ``matrix`` (every label, so ``complete`` is the
    architecture's; ``types`` narrows the gate)."""
    return section(arch, matrix(arch, progress=progress), libraries, types, out_dir)


def plans(found, types=None):
    """The plans of the served MX cases of ``types`` in ``matrix`` output: the MX libraries a
    job must build."""
    out = []
    for label, (rows, _) in found.items():
        if types is not None and label not in types:
            continue
        for row in rows:
            case = parse_id(row["case"])
            if row["status"] == "served" and not plain(case):
                out.append(_plan(case, row["stages"]["generation"]["kernel"]))
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m kintsugi.advisor.zeroshot.mx",
        description="Staged verdicts of an architecture's MX and 4-/6-bit cases. Exit 0 when no "
        "case is a gap, inconclusive or an error, 1 otherwise, 2 when the probe cannot run.",
    )
    parser.add_argument("--arch", required=True)
    parser.add_argument("--type", action="append", dest="types", help="label (repeatable)")
    parser.add_argument("--case", help="print the full verdict of one case id")
    parser.add_argument("--output", help="write the report as JSON here")
    parser.add_argument("--coverage-cache", metavar="DIR")
    parser.add_argument("--workers", type=int)
    args = parser.parse_args(argv)
    if args.coverage_cache:
        coverage.set_cache_dir(args.coverage_cache)
    try:
        coverage.preflight(args.arch)
        if args.case:
            print(json.dumps(verdict(args.arch, parse_id(args.case)), indent=1, default=str))
            return 0
        found = matrix(args.arch, only=args.types, workers=args.workers)
        result = section(args.arch, found)
    except (coverage.CoverageError, ValueError) as error:
        print(f"mx: {error}", file=sys.stderr)
        return 2
    result["axes"] = axes()
    if args.output:
        Path(args.output).write_text(json.dumps(result, indent=1, default=str) + "\n")
    print(
        f"{args.arch} MX: {result['cases']} cases of {result['labels']} types, "
        + ", ".join(f"{k} {v}" for k, v in result["counts"].items())
    )
    for group in result["excluded"][:12]:
        print(f"  excluded x{group['cases']} at {group['stage']}: {group['reason']}"[:240])
    for name in ("gaps", "inconclusive", "errors"):
        for item in result[name][:20]:
            print(f"  {name}: {item['case']}: {item['reason']}"[:240])
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
