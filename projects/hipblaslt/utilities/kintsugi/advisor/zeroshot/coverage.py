# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Every GEMM problem type of an architecture, from TensileLite's own tables, and a coverage gate.

The candidates are TensileLite's typed-GEMM table (``Problem._validGEMMTypes``: MAC types of A
and B, output, compute), plus fp32 with TF32 math, each in every layout (complex types also in
the conjugate layouts). Nothing is listed by hand. Each (type, layout) gets one verdict:

- ``served``: Kintsugi synthesizes it (a matrix instruction Origami models, or vector FMA);
- ``gap``: a kernel TensileLite writes for it assembles for the target, but Kintsugi cannot
  synthesize it. Fails the gate;
- ``inconclusive``: no kernel assembled in the bounded search, and no capability fact explains
  why. Fails the gate;
- ``excluded``: a capability fact rules it out: hipBLASLt's API never requests it, the target
  computes the other fp8 encoding, TensileLite refuses the problem type or has no matrix
  instruction for the types on the target (its MI tables, its asmCaps, or the assembler
  rejecting the instruction itself). The reason is the rule or the tool's own words;
- ``error``: the probe itself failed (toolchain, scorer). Fails the gate.

Every other key of TensileLite's ProblemType is classified in ``axes``: enumerated, fixed,
excluded or delegated, each with its evidence. The enumerated ones give the *forms* a request
can carry on top of a type (scaled, converted input, swizzled input, AmaxD, grouped, aux,
gradient and the rest of ``axes.forms``). ``variants`` probes each form of each served type in
each layout: ``scoped`` (a kernel assembles), ``refused`` (TensileLite's words), ``unreachable``
(the public API cannot request it there) or ``unresolved``.

``report`` gates a zero-shot job: every served (type, layout) in the job's scope needs an
accepted library whose logic file is in the job's directory and which TensileLite reads as
that problem type, key by key. ``architecture_complete`` also needs every form the target
supports to have a library that admits it.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
import re
import sys
from pathlib import Path

from . import axes

# 3: every ProblemType key classified; forms per layout and class
SCHEMA = "kintsugi.type-coverage/3"
JOB_SCHEMAS = ("kintsugi.zero-shot-job/1", "kintsugi.zero-shot-job/2", "kintsugi.zero-shot-job/3")
LAYOUTS = ("NN", "NT", "TN", "TT")
CONJUGATE_LAYOUTS = ("NC", "CN", "TC", "CT", "CC")  # C: transposed and conjugated
FAILING = ("gap", "inconclusive", "error")
# What hipBLASLt's API can request, from rocblaslt/src/include/tensile_type_map.hpp (checked
# against that file by the tests; the library-free server may not read it).
API_UNREACHABLE_STORAGE = {
    "4xi8": "no hipDataType maps to TensileLite's Int8x4 (hipDataType_to_tensile_type)",
}
API_UNREACHABLE_COMPUTE = {
    "H": "hipBLASLt computes HIPBLAS_COMPUTE_16F in fp32 "
    "(rocComputeType_to_tensile_type maps rocblaslt_compute_f16 to Float)",
}
VECTOR_FMA_TYPES = ("S", "D", "C", "Z")  # inputs with native vector fused multiply-add
FP8_ENCODING = {"F8": "OCP", "B8": "OCP", "F8N": "FNUZ", "B8N": "FNUZ"}
MX_TYPES = ("F8", "B8", "F6", "B6", "F4")
# TensileLite's asmCaps of the instruction family a MAC type needs.
FAMILY_CAPS = {t: ("HasMFMA_f8f6f4", "HasWMMA_f8f6f4") for t in ("F6", "B6", "F4")}
# TensileLite's MI tables refusing the instruction for the types on the target.
_TABLE_REFUSAL = re.compile(
    r"Invalid S?(MFMA|WMMA)|WMMA only support|MatrixInstruction not supported for"
)
# The assembler rejecting a matrix instruction itself (not its operands or the kernel).
_ISA_REFUSAL = re.compile(
    r"^(invalid instruction|instruction not supported on this GPU)[^:]*: v_(s?mfma|s?wmma)"
)
VARIANT_STATUSES = ("scoped", "unresolved", "refused", "unreachable")
VARIANT_SCOPE = (
    "a form is a set of non-base ProblemType fields on top of a type, named by the fields "
    "(type+Key=value). 'scoped': a kernel assembles for the target; 'refused': TensileLite "
    "refuses the problem type; 'unreachable': the public API cannot request it in that "
    "layout; 'unresolved': no kernel assembled in a small search. A form counts as covered "
    "only by an accepted library the runtime's predicates admit it to"
)
# TensileLite's printExit while it writes a kernel (oracle.Oracle._codegen).
_GENERATOR_REFUSAL = "Tensile::FATAL"
# A zero-shot job builds base types only: a supported form has no library of its own.
FORMS_BUILT = False
MX_FORM = {"MXBlockA": 32, "MXBlockB": 32}
# Run 8's job labels (schema 1) as problem types, from FIRST_PRINCIPLES_TYPES at d3bc923.
LEGACY_LABELS = {
    "fp32": "f32->f32/f32",
    "fp64": "f64->f64/f64",
    "tf32": "f32->f32/xf32",
    "fp16": "f16->f16/f32",
    "bf16": "bf16->bf16/f32",
    "int8": "i8->i32/i32",
    "fp8": "f8->b8/f32",
    "bf8": "b8->b8/f32",
    "fp8 x bf8": "f8xb8->b8/f32",
    "bf8 x fp8": "b8xf8->b8/f32",
    "fp6": "fp6->f32/f32",
    "bf6": "bf6->f32/f32",
    "fp4": "fp4->f32/f32",
}


class CoverageError(RuntimeError):
    """The enumeration cannot run here: its verdicts would not be TensileLite's."""


class JobError(CoverageError):
    """The job cannot be gated: malformed, unscoped or of an unknown schema."""


def _tables():
    import importlib

    problem = importlib.import_module("tensilelite.SolutionStructs.Problem")
    return problem._validGEMMTypes, set(problem._HPATypes)


@functools.lru_cache(maxsize=None)
def _type_name(char):
    """TensileLite's short name of a type, or its char where two types share the name."""
    from tensilelite.Common.DataType import DataType

    abbrev = DataType(char).toNameAbbrev()
    clash = {row["char"] for row in DataType.properties if row["nameAbbrev"] == abbrev}
    return abbrev if len(clash) == 1 else char.lower()


@functools.lru_cache(maxsize=None)
def candidates():
    """``{label: {"key", "fields", "api_unreachable"}}`` in TensileLite's table order."""
    valid, hpa = _tables()
    out = {}
    for key in valid:
        a, b, d, c = key
        variants = [False, True] if a == b == "S" and d == c == "S" else [False]
        for xdl in variants:
            inputs = _type_name(a) if a == b else f"{_type_name(a)}x{_type_name(b)}"
            label = f"{inputs}->{_type_name(d)}/{'xf32' if xdl else _type_name(c)}"
            fields = dict(
                DataType=a,
                DestDataType=d,
                ComputeDataType=c,
                HighPrecisionAccumulate=key in hpa or c != a,
            )
            if b != a:
                fields["DataTypeB"] = b
            if xdl:
                fields["F32XdlMathOp"] = "x"
            unreachable = [
                API_UNREACHABLE_STORAGE[t] for t in (a, b) if t in API_UNREACHABLE_STORAGE
            ]
            if c in API_UNREACHABLE_COMPUTE:
                unreachable.append(API_UNREACHABLE_COMPUTE[c])
            out[label] = {
                "key": list(key) + (["X"] if xdl else []),
                "fields": fields,
                "api_unreachable": sorted(set(unreachable)),
            }
    return out


def base(label):
    """The type of a label: the label itself unless it names a form (``type+Key=value``)."""
    return label.split("+", 1)[0]


def known(label):
    """Whether ``label`` is a candidate type, or one with a form the classification accepts."""
    try:
        return base(label) in candidates() and (label == base(label) or bool(fields(label)))
    except (ValueError, axes.Unclassified):
        return False


def fields(label):
    """The ProblemType fields of a label: its type's, then its form's (KeyError or
    ValueError for an unknown one)."""
    if label == base(label):
        return dict(candidates()[label]["fields"])
    return axes.fields(label)


def layouts(label):
    """The layouts of a label: complex types add the conjugate ones."""
    complex_ = any(t in ("C", "Z") for t in candidates()[base(label)]["key"][:2])
    return LAYOUTS + CONJUGATE_LAYOUTS if complex_ else LAYOUTS


def labels_for(a, b=None, d=None, compute=None):
    """Candidate labels of these type chars (``X``: TF32 math); None leaves a field open."""
    b = b or a
    tf32 = a == "X" or b == "X"
    a, b = ("S" if t == "X" else t for t in (a, b))
    return [
        label
        for label, row in candidates().items()
        if row["key"][:2] == [a, b]
        and (row["key"][4:] == ["X"]) == tf32
        and d in (None, row["key"][2])
        and compute in (None, row["key"][3])
    ]


def mi_shapes(fields_):
    """Every matrix instruction TensileLite's tables list for the MAC types (MFMA, bf16-1k, WMMA)."""
    from tensilelite.Common.ValidParameters import makeValidMFMA, makeValidWMMA

    mfma = makeValidMFMA()
    mac_a = fields_.get("MacDataTypeA", fields_["DataType"])
    pair = mac_a + fields_.get("MacDataTypeB", fields_.get("DataTypeB", fields_["DataType"]))
    shapes = mfma.get(pair, []) + (mfma["B1k"] if pair == "BB" else []) + makeValidWMMA()
    if fields_.get("F32XdlMathOp"):
        shapes = mfma["XX"] + shapes
    seen, out = set(), []
    for shape in shapes:
        if len(shape) == 4 and tuple(shape) not in seen:
            seen.add(tuple(shape))
            out.append(list(shape))
    return out


@functools.lru_cache(maxsize=None)
def fp8_encodings(arch):
    """The 8-bit float encodings ``arch`` computes natively, as HIP's headers define them.

    The fp8 instruction mnemonics are the same for OCP and FNUZ, so the assembler accepts
    either; the hardware reads one. ``HIP_FP8_TYPE_OCP``/``HIP_FP8_TYPE_FNUZ`` of the ROCm
    toolchain for the target say which.
    """
    import subprocess

    from tensilelite.Toolchain.Validators import ToolchainDefaults, validateToolchain

    command = [
        validateToolchain(ToolchainDefaults.CXX_COMPILER),
        *("-x hip --cuda-device-only -nogpulib -E -dM -".split()),
        f"--offload-arch={arch}",
    ]
    try:
        defines = subprocess.run(
            command,
            input="#include <hip/hip_fp8.h>\n",
            capture_output=True,
            text=True,
            timeout=120,
            check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError) as error:
        raise CoverageError(f"cannot read HIP's fp8 encoding for {arch}: {error}") from None
    found = {name for name in ("OCP", "FNUZ") if f"#define HIP_FP8_TYPE_{name} 1" in defines}
    if not found:
        raise CoverageError(f"HIP's headers define no fp8 encoding for {arch}")
    return frozenset(found)


@functools.lru_cache(maxsize=None)
def asm_caps(arch):
    """TensileLite's assembler capabilities of ``arch`` (probed with the ROCm assembler)."""
    from tensilelite.Common.Architectures import gfxToIsa
    from tensilelite.Kintsugi.logic_loader import _toolchain

    try:
        _, capabilities = _toolchain(arch)
    except Exception as error:  # noqa: BLE001 - reported as the reason the gate cannot run
        raise CoverageError(f"TensileLite cannot probe {arch}: {error}") from None
    return dict(capabilities[gfxToIsa(arch)].asmCaps)


_SCORER = {}


def preflight(arch):
    """Raise CoverageError unless the toolchain answers for ``arch`` and assembles a kernel.

    The scorer is checked but not required: without it the legal types are listed as gaps.
    """
    from . import oracle as oracle_module
    from . import synth
    from .scoring import probe_native

    asm_caps(arch)
    fp8_encodings(arch)
    fp32 = next(label for label, row in candidates().items() if row["key"] == ["S"] * 4)
    try:
        oracle = oracle_module.Oracle(arch, oracle_module.problem_type(fp32, "NN", False))
        legal = [
            c
            for c in oracle.derive_many(
                [synth.mac_params(g) for g in synth.seed_genomes("mac")[:24]]
            )
            if c.legal
        ]
        why = oracle.assembles(legal[0]) if legal else "no fp32 MAC kernel derived"
    except (oracle_module.ToolError, oracle_module.ProblemRefused) as error:
        raise CoverageError(f"TensileLite cannot assemble for {arch}: {error}") from None
    if why is not None:
        raise CoverageError(f"the {arch} assembler refused TensileLite's fp32 MAC kernel: {why}")
    _SCORER[arch] = probe_native(arch=arch)


def _rule(arch, row):
    """A capability rule that excludes the type in every layout, or None."""
    if row["api_unreachable"]:
        return "hipBLASLt API: " + "; ".join(row["api_unreachable"])
    foreign = sorted(
        {FP8_ENCODING[t] for t in row["key"][:3] if t in FP8_ENCODING} - fp8_encodings(arch)
    )
    if foreign:
        return (
            f"{arch} computes 8-bit floats as {'/'.join(sorted(fp8_encodings(arch)))}, "
            f"not {'/'.join(foreign)} (HIP_FP8_TYPE_* of the ROCm toolchain for {arch})"
        )
    caps = asm_caps(arch)
    for t in row["key"][:2]:
        if t in FAMILY_CAPS and not any(caps.get(name) for name in FAMILY_CAPS[t]):
            return (
                f"{arch} has no f8f6f4 matrix instructions (TensileLite asmCaps "
                f"{' and '.join(FAMILY_CAPS[t])} are false), and the vector ALU has no "
                f"arithmetic for {_type_name(t)}"
            )
    return None


def _search(oracle, shapes, fma, grid=True, pins=None, classify=True):
    """The first matrix instruction (or MAC kernel) of ``oracle`` that assembles, and why not.

    ``refusals`` maps each refused shape to ``(kind, why)``: ``tensilelite`` (its MI tables),
    ``isa`` (the assembler rejects the instruction itself) or ``inconclusive``. ``pins`` are
    set on every kernel tried; ``classify`` asks the assembler about each unexplained shape.
    """
    from . import synth

    pins = pins or {}
    refusals = {}
    for shape in shapes:
        depth = max(32, shape[2])
        genomes = (
            [
                dict(wt0=t, wt1=t, wg0=2, wg1=2, du=du, pgr=2, lds1=0, sk=0)
                for t in (2, 1, 4)
                for du in (depth, 2 * depth)
            ]
            if grid
            else [None]
        )
        certificates = oracle.derive_many(
            [
                dict(synth.mi_params(g, shape) if g else synth.mi_probe(shape), **pins)
                for g in genomes
            ]
        )
        diagnostics = []
        for certificate in certificates:
            if certificate.legal:
                why = oracle.assembles(certificate)
                if why is None:
                    return {"mi": shape, "mac": False, "refusals": refusals}
                diagnostics.append(why)
        if diagnostics:
            kind = "isa" if all(_ISA_REFUSAL.search(d) for d in diagnostics) else "inconclusive"
            refusals[str(shape)] = (kind, diagnostics[0])
        else:
            reasons = [str(r) for c in certificates for r in c.reasons]
            table = next((r for r in reasons if _TABLE_REFUSAL.search(r)), None)
            refusals[str(shape)] = (
                ("tensilelite", table) if table else ("inconclusive", (reasons or ["?"])[0])
            )
    for shape, (kind, why) in list(refusals.items()) if classify else ():
        if kind == "inconclusive":
            mnemonic, refused = oracle.instruction(json.loads(shape))
            if mnemonic and refused:
                refusals[shape] = ("isa", f"{refused}: {mnemonic} (bare mnemonic)")
    if fma:
        seeds = synth.seed_genomes("mac")[: 96 if grid else 12]
        first = None
        for start in range(0, len(seeds), 12):
            for certificate in oracle.derive_many(
                [dict(synth.mac_params(g), **pins) for g in seeds[start : start + 12]]
            ):
                if not certificate.legal:
                    first = first or str(certificate.reasons[:1])
                    continue
                why = oracle.assembles(certificate)
                if why is None:
                    return {"mi": None, "mac": True, "refusals": refusals}
                first = first or why
        refusals["MAC"] = ("inconclusive", f"no MAC kernel of {len(seeds)} seeds: {first}")
    return {"mi": None, "mac": False, "refusals": refusals}


def probe(arch, label, layout="NN"):
    """One candidate's verdict on ``arch`` in one layout."""
    from . import oracle as oracle_module
    from . import synth

    row = candidates()[label]
    verdict = {"type": label, "layout": layout, "key": row["key"]}

    def out(status, reason, **extra):
        return dict(verdict, status=status, served=status == "served", reason=reason, **extra)

    rule = _rule(arch, row)
    if rule:
        return out("excluded", rule, layout_independent=True)
    xdl = bool(row["fields"].get("F32XdlMathOp"))
    fma = row["fields"]["DataType"] in VECTOR_FMA_TYPES and not xdl
    try:
        plain = oracle_module.Oracle(arch, oracle_module.problem_type(label, layout, False))
        found = _search(plain, mi_shapes(candidates()[label]["fields"]), fma)
    except oracle_module.ProblemRefused as error:
        return out("excluded", str(error), layout_independent=True)
    except oracle_module.ToolError as error:
        return out("error", f"toolchain: {error}")
    legal_mi = found["mi"]
    if legal_mi or found["mac"]:
        scorer = _SCORER.get(arch) or {"available": True}
        if not scorer["available"]:
            return out(
                "gap",
                f"legal on {arch} (kernel assembles), but origami-score cannot rank for it: "
                f"{scorer.get('detail')}",
                legal_matrix_instruction=legal_mi,
            )
        try:
            synthesis = synth.Synthesis(arch, label, layout, progress=lambda _m: None)
            seeding = synthesis.choose_mode()
            mi_ok = synthesis.mode == "mi" and (
                synthesis.oracle.assembles(
                    synthesis.oracle.derive(synth.mi_probe(synthesis.instruction))
                )
                is None
            )
        except oracle_module.ToolError as error:
            return out("error", f"toolchain: {error}")
        except Exception as error:  # noqa: BLE001 - Kintsugi's own limit on a legal type
            return out(
                "gap",
                f"legal on {arch}, but Kintsugi cannot synthesize it: "
                f"{type(error).__name__}: {error}"[:600],
                legal_matrix_instruction=legal_mi,
            )
        details = dict(
            problem_type=synthesis.oracle.problem_name,
            epilogue=synthesis.epilogue,
            notes=synthesis.notes,
            seeding=seeding,
            legal_matrix_instruction=legal_mi,
        )
        if mi_ok:
            return out("served", "", origami_scoreable=True, **details)
        if fma and not found["mac"]:  # the search stopped at an instruction Kintsugi cannot use
            try:
                found["mac"] = _search(plain, [], True)["mac"]
            except oracle_module.ToolError as error:
                return out("error", f"toolchain: {error}")
        if found["mac"]:
            return out(
                "served",
                "no matrix instruction on the target that Origami models for this type; MAC "
                "kernels, chosen under the runtime's fallback order",
                origami_scoreable=False,
                **details,
            )
        return out(
            "gap",
            f"TensileLite writes and the {arch} assembler accepts matrix instruction "
            f"{legal_mi}, but Kintsugi cannot synthesize it (Origami's profile does not model "
            "it, or choose_mode's kernel did not assemble)",
            **details,
        )
    refusals = found["refusals"]
    unknown = {shape: why for shape, (kind, why) in refusals.items() if kind == "inconclusive"}
    if unknown:
        shape, why = next(iter(unknown.items()))
        return out(
            "inconclusive",
            f"no kernel assembled for {len(refusals)} instruction(s) and no capability rule "
            f"explains {len(unknown)} of them; {shape}: {why}"[:600],
            refusals=refusals,
        )
    ordered = sorted(refusals.items(), key=lambda item: item[1][0] != "isa")
    first = ordered[0] if ordered else ("", ("", ""))
    by = {"tensilelite": "TensileLite's MI tables", "isa": f"the {arch} assembler"}
    reason = (
        f"{arch} has no XF32 matrix instruction TensileLite certifies; tf32 is then fp32"
        if xdl
        else f"no matrix instruction for these MAC types on {arch}, and the vector ALU has no "
        "arithmetic for them"
    )
    return out(
        "excluded",
        f"{reason}; {by.get(first[1][0], '')} refused {first[0]}: "
        f"{first[1][1].split(': {')[0]}"[:600],
        refusals=refusals,
        layout_independent=True,
    )


def _same_kernel(arch, label, layout, nn):
    """NN's served verdict for ``layout`` if NN's kind of kernel assembles there, else None.

    Synthesis choices depend on the types, not the layout; legality is checked per layout.
    """
    from . import oracle as oracle_module

    if nn["status"] != "served":
        return None
    instruction = (
        (nn.get("seeding") or {}).get("matrix_instruction") if nn["origami_scoreable"] else None
    )
    try:
        plain = oracle_module.Oracle(arch, oracle_module.problem_type(label, layout, False))
        found = _search(plain, [instruction] if instruction else [], not instruction)
    except (oracle_module.ProblemRefused, oracle_module.ToolError):
        return None  # the full probe reports it
    if not (found["mi"] or found["mac"]):
        return None
    return dict(
        nn, layout=layout, reason=nn["reason"] or f"NN's {instruction} assembles in {layout}"
    )


_RANK = {"error": 0, "inconclusive": 1, "gap": 2, "served": 3, "excluded": 4}


def _row(label, verdicts):
    """A label's row: its NN details, per-layout verdicts and the most severe status."""
    nn = verdicts["NN"]
    statuses = {v["status"] for v in verdicts.values()}
    status = min(statuses, key=_RANK.get)
    first = next((v for v in verdicts.values() if v["status"] == status), nn)
    return dict(
        nn,
        layout=None,
        status=status,
        served=any(v["served"] for v in verdicts.values()),
        reason=first["reason"],
        layouts={
            layout: {
                key: v[key]
                for key in ("status", "reason", "origami_scoreable")
                if v.get(key) is not None
            }
            for layout, v in verdicts.items()
        },
    )


# MX kernels need TensileLite's subtile path: the kernel of its MXFP8 subtile smoke test
# (Tests/common/gemm/<arch>/subtile_mxfp8_tail_loop_smoke.yaml), in TN, per K>=128 instruction.
MX_KERNEL = dict(
    UseSubtileImpl=True,
    PrefetchGlobalRead=1,
    PrefetchLocalRead=1,
    DepthU=256,
    ScheduleIterAlg=3,
    DirectToLds=1,
    TileProcessingStrategy="StreamK",
    WorkAssignment="StaticGrid",
    StaggerU=0,
    WorkGroupMapping=1,
)


def _mx_kernels(oracle, shapes):
    """The first subtile MX kernel that assembles, as ``_search`` reports it, or None."""
    from . import synth

    for shape in (s for s in shapes if s[2] >= 128):
        params = synth.mi_params(
            dict(wt0=4, wt1=4, wg0=2, wg1=2, du=256, pgr=1, lds1=0, sk=0), shape
        )
        certificate = oracle.derive(dict(params, **MX_KERNEL))
        if certificate.legal and oracle.assembles(certificate) is None:
            return {"mi": shape, "mac": False, "refusals": {}}
    return None


def _variant(arch, row, form, layout, instruction):
    """One form of a type in one layout: ``(status, reason)``, a ``VARIANT_STATUSES`` status.

    ``instruction``: the matrix instruction the type is served with (tried first), or None
    for a type served by MAC kernels."""
    from . import oracle as oracle_module

    if form.unreachable:
        return "unreachable", form.unreachable
    label = row["type"]
    mx = "MXBlockA" in form.fields
    ptype = oracle_module.problem_type(label, layout, False)
    ptype.update(form.fields)
    shapes = mi_shapes(candidates()[label]["fields"])
    try:
        oracle = oracle_module.Oracle(arch, ptype)
        if mx:
            found = _mx_kernels(oracle, shapes) or _search(oracle, shapes, False, grid=False)
        else:
            fma = row["key"][0] in VECTOR_FMA_TYPES and row["key"][4:] != ["X"]
            tried = [instruction] + [s for s in shapes if s != instruction] if instruction else []
            found = _search(oracle, tried, fma, grid=False, pins=form.pins, classify=False)
    except oracle_module.ProblemRefused as error:
        return "refused", str(error)[:240]
    except oracle_module.ToolError as error:
        return "unresolved", f"toolchain: {error}"[:240]
    if found["mi"] or found["mac"]:
        return "scoped", f"legal on {arch} ({found['mi'] or 'MAC'} assembles)"
    why = str(next(iter(found["refusals"].values()), ("", "no kernel tried"))[1])
    # TensileLite ending the generation in its own words refuses the form, not one kernel.
    status = "refused" if _GENERATOR_REFUSAL in why else "unresolved"
    return status, why.split(": {")[0][:240]


def variant_pairs(row):
    """``{layout: (status, reason)}`` of a form row (a row without layouts is one pair)."""
    reasons = row.get("reasons") or {}
    if "layouts" not in row:
        return {row.get("layout") or "": (row["status"], row.get("reason", ""))}
    return {layout: (status, reasons.get(status, "")) for layout, status in row["layouts"].items()}


def _native_storage(arch):
    """The storage types a request can name whose 8-bit encoding the target computes."""
    native = fp8_encodings(arch)
    return tuple(t for t in axes.API_STORAGE if FP8_ENCODING.get(t, next(iter(native))) in native)


def _variants_of(arch, row, storage):
    """The form rows of one matrix row: each form of ``axes.forms`` in each served layout."""
    label = row["type"]
    if _rule(arch, candidates()[label]):
        return []
    out = {}

    def record(form, layout, status, reason):
        entry = out.setdefault(
            form.name,
            {
                "type": label,
                "variant": form.name,
                "class": form.cls,
                "label": f"{label}+{form.name}",
                "layouts": {},
                "reasons": {},
                **({"via": form.via} if form.via else {}),
            },
        )
        entry["layouts"][layout] = status
        entry["reasons"].setdefault(status, reason)
        return status

    seeding = row.get("seeding") or {}
    instruction = seeding.get("matrix_instruction") if row.get("origami_scoreable") else None
    skipped = {}
    for layout, verdict in row["layouts"].items():
        if verdict["status"] != "served":
            continue
        scoped = {
            form.name
            for form in axes.forms(label, layout, storage)
            if record(form, layout, *_variant(arch, row, form, layout, instruction)) == "scoped"
        }
        pairs = axes.conversions(label, layout, storage, pairs_of=scoped)
        for form in pairs:
            record(form, layout, *_variant(arch, row, form, layout, instruction))
        every = len(axes.conversions(label, layout, storage, pairs_of=None, both=True))
        if every > len(pairs):
            skipped[layout] = every - len(pairs)
    if skipped:
        out["DataTypeA+DataTypeB"] = {
            "type": label,
            "variant": "DataTypeA=*+DataTypeB=*",
            "class": "conversion",
            "layouts": {layout: "refused" for layout in skipped},
            "reasons": {
                "refused": "storage pairs not probed: converting both operands needs a kernel "
                "for each operand's conversion alone, and one of them has none (see its row)"
            },
            "count": skipped,
        }
    if all(t in MX_TYPES for t in row["key"][:2]) and "mx" not in axes.OWNERS:
        form = axes.Form(axes.name(MX_FORM), "mx", dict(MX_FORM))
        record(form, "TN", *_variant(arch, row, form, "TN", None))
    for entry in out.values():
        entry["status"] = next(s for s in VARIANT_STATUSES if s in entry["layouts"].values())
    return list(out.values())


def _variants_task(arch, row, storage):
    """``_variants_of`` in a worker process, under its own library-free guard."""
    from . import guard

    with guard.LibraryFree() as active:
        found = _variants_of(arch, row, storage)
    if active.violations:
        raise CoverageError(f"a form probe read a logic tree: {active.violations[:2]}")
    return found


def variants(arch, rows, workers=1):
    """The forms of every type the target computes, probed per served layout.

    A form of a served type is tried with the type's own kernel first; MX blocks, until the
    MX stage report registers its forms, in TN with every matrix instruction of the types.
    ``workers`` above 1 probes the types in that many processes, each under a guard.
    """
    storage = _native_storage(arch)
    if workers and workers > 1 and len(rows) > 1:
        import multiprocessing
        from concurrent.futures import ProcessPoolExecutor

        context = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=min(workers, len(rows)), mp_context=context) as pool:
            chunks = pool.map(_variants_task, [arch] * len(rows), rows, [storage] * len(rows))
            return [entry for chunk in chunks for entry in chunk]
    return [entry for row in rows for entry in _variants_of(arch, row, storage)]


_MATRIX = {}
_VARIANTS = {}

# --- on-disk cache of the matrix and variant rows -------------------------------------------

# 2: the generator in the key, a payload digest, and shape checks before a hit is used.
CACHE_SCHEMA = "kintsugi.coverage-cache/2"
CACHE_ENV = "KINTSUGI_COVERAGE_CACHE"
# None disables the cache, unless CACHE_ENV names a directory and set_cache_dir was not called.
CACHE_DIR = None
_CACHE_DIR_SET = False
_VERDICT_KEYS = {"status", "reason", "origami_scoreable"}
_VARIANT_KEYS = {"type", "variant", "layout", "status", "reason"}
_VARIANT_STATUSES = ("scoped", "refused", "unresolved")


def set_cache_dir(path):
    """Cache the matrix and variant rows under ``path`` (None disables, overriding CACHE_ENV)."""
    global CACHE_DIR, _CACHE_DIR_SET
    CACHE_DIR = Path(path) if path else None
    _CACHE_DIR_SET = True


def _cache_dir():
    if CACHE_DIR is not None or _CACHE_DIR_SET:
        return CACHE_DIR
    env = os.environ.get(CACHE_ENV)
    return Path(env) if env else None


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


@functools.lru_cache(maxsize=None)
def source_digest():
    """sha256 of the Kintsugi package sources (``provenance.sources``), or None if unreadable."""
    from . import provenance

    found = provenance.sources()
    return found["sha256"] if found.get("status") == "ok" else None


def _tree_digest(root, patterns):
    """sha256 over the relative name and content hash of each file of ``root`` matching
    ``patterns``, tests and bytecode aside."""
    from .provenance import sha256_file

    skipped = {"tests", "Tests", "__pycache__"}
    digest = hashlib.sha256()
    for path in sorted({found for pattern in patterns for found in Path(root).rglob(pattern)}):
        relative = path.relative_to(root)
        if skipped.isdisjoint(relative.parts):
            digest.update(f"{relative.as_posix()}\0{sha256_file(path)}\0".encode())
    return digest.hexdigest()


@functools.lru_cache(maxsize=None)
def generator_digest():
    """sha256 of what derives a kernel: TensileLite's generator sources (the typed-GEMM table
    among them), its Kintsugi helpers and the rocisa module. None if any of it cannot be read."""
    import importlib.util

    try:
        from tensilelite.Kintsugi.space import catalog

        rocisa = importlib.util.find_spec("rocisa")  # located, not imported
        parts = {
            "generator": catalog.generator_fingerprint(),
            "helpers": _tree_digest(catalog.GENERATOR / "Kintsugi", ("*.py", "*.json")),
            "rocisa": _tree_digest(Path(rocisa.origin).parent, ("*.py", "*.so")),
        }
    except Exception:  # noqa: BLE001 - no fingerprint means no cache, never an error
        return None
    return hashlib.sha256(_canonical(parts).encode()).hexdigest()


def toolchain_digest(arch):
    """sha256 over the assembler capabilities and native fp8 encodings of ``arch``."""
    facts = {"asm_caps": asm_caps(arch), "fp8_encodings": sorted(fp8_encodings(arch))}
    return hashlib.sha256(_canonical(facts).encode()).hexdigest()


def scorer_digest(arch):
    """sha256 of the scorer module the verdicts of ``arch`` depend on; 'unavailable' without a
    scorer (the legal types are then gaps), None if its module cannot be read."""
    from .provenance import sha256_file
    from .scoring import probe_native

    module = probe_native(arch=arch).get("module")
    if not module:
        return "unavailable"
    try:
        return sha256_file(module)
    except OSError:
        return None


def _cache_key(arch):
    """Everything the rows of ``arch`` are computed from, or None when a part has no digest."""
    key = {
        "arch": arch,
        "toolchain": toolchain_digest(arch),
        "generator": generator_digest(),
        "source": source_digest(),
        "scorer": scorer_digest(arch),
    }
    return key if all(key.values()) else None


def _cache_path(directory, kind, arch, key):
    digest = hashlib.sha256(_canonical(key).encode()).hexdigest()
    return directory / f"{kind}-{re.sub(r'[^A-Za-z0-9_.+-]', '_', arch)}-{digest[:16]}.json"


# Rows hold tuples (refusal verdicts); tag them so a cache hit equals the computed rows.
def _encode(value):
    if isinstance(value, tuple):
        return {"__tuple__": [_encode(v) for v in value]}
    if isinstance(value, list):
        return [_encode(v) for v in value]
    if isinstance(value, dict):
        if all(isinstance(k, str) and not k.startswith("__") for k in value):
            return {k: _encode(v) for k, v in value.items()}
        return {"__items__": [[_encode(k), _encode(v)] for k, v in value.items()]}
    if value is None or isinstance(value, (str, int, float)):
        return value
    raise TypeError(f"cannot cache a {type(value).__name__}")


def _decode(value):
    if isinstance(value, list):
        return [_decode(v) for v in value]
    if isinstance(value, dict):
        if list(value) == ["__tuple__"]:
            return tuple(_decode(v) for v in value["__tuple__"])
        if list(value) == ["__items__"]:
            return {_decode(k): _decode(v) for k, v in value["__items__"]}
        return {k: _decode(v) for k, v in value.items()}
    return value


def _payload_digest(encoded):
    return hashlib.sha256(_canonical(encoded).encode()).hexdigest()


def _valid_verdict(verdict):
    return (
        isinstance(verdict, dict)
        and set(verdict) <= _VERDICT_KEYS
        and verdict.get("status") in _RANK
        and isinstance(verdict.get("reason"), str)
        and isinstance(verdict.get("origami_scoreable", False), bool)
    )


def _valid_matrix(rows):
    """Whether ``rows`` is a full enumeration: every candidate in table order, every layout of
    each, and a row summary that follows from its layout verdicts as ``_row`` writes it."""
    table = candidates()
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        return False
    if [row.get("type") for row in rows] != list(table):
        return False
    for row in rows:
        label, verdicts = row["type"], row.get("layouts")
        if not isinstance(verdicts, dict) or tuple(verdicts) != tuple(layouts(label)):
            return False
        if not all(_valid_verdict(verdict) for verdict in verdicts.values()):
            return False
        statuses = [verdict["status"] for verdict in verdicts.values()]
        status = min(statuses, key=_RANK.get)
        first = next(verdict for verdict in verdicts.values() if verdict["status"] == status)
        if (
            row.get("key") != table[label]["key"]
            or row.get("layout") is not None
            or row.get("status") != status
            or row.get("served") is not ("served" in statuses)
            or row.get("reason") != first["reason"]
        ):
            return False
    return True


def _valid_variants(rows):
    """Whether ``rows`` are variant verdicts as ``_variant`` writes them, of candidate types and
    their layouts, none listed twice. The set of variants itself is not re-derived here."""
    table = candidates()
    if not isinstance(rows, list):
        return False
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != _VARIANT_KEYS:
            return False
        name = (row["type"], row["variant"])
        if (
            not all(isinstance(row[key], str) for key in _VARIANT_KEYS)
            or row["type"] not in table
            or row["layout"] not in layouts(row["type"])
            or row["status"] not in _VARIANT_STATUSES
            or name in seen
        ):
            return False
        seen.add(name)
    return True


_VALID = {"matrix": _valid_matrix, "variants": _valid_variants}


def _cache_load(path, kind, key):
    """The cached rows at ``path`` for ``key``, or None: absent, stale, altered, or not the full
    answer a fresh enumeration would give."""
    try:
        record = json.loads(path.read_text())
        if (
            record.get("schema") != CACHE_SCHEMA
            or record.get("kind") != kind
            or record.get("key") != key
            or record.get("rows_sha256") != _payload_digest(record["rows"])
        ):
            return None
        rows = _decode(record["rows"])
        return rows if _VALID[kind](rows) else None
    except (OSError, ValueError, TypeError, LookupError, AttributeError):
        return None


def _cache_store(path, kind, key, rows):
    """Publish ``rows`` atomically; skip (never fail the caller) when they do not round-trip."""
    from ...schema import atomic_write

    try:
        encoded = _encode(rows)
        if _decode(json.loads(json.dumps(encoded))) != rows:
            return
        record = {
            "schema": CACHE_SCHEMA,
            "kind": kind,
            "key": key,
            "rows_sha256": _payload_digest(encoded),
            "rows": encoded,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(path, (json.dumps(record) + "\n").encode(), overwrite=True)
    except (OSError, TypeError, ValueError):
        pass


def _cached(kind, arch, compute):
    directory = _cache_dir()
    key = _cache_key(arch) if directory is not None else None
    if key is None:
        return compute()
    path = _cache_path(directory, kind, arch, key)
    rows = _cache_load(path, kind, key)
    if rows is None:
        rows = compute()
        _cache_store(path, kind, key, rows)
    return rows


def _compute_matrix(arch, progress):
    preflight(arch)
    rows = []
    for label in candidates():
        if progress:
            progress(f"probing {label} on {arch}")
        nn = probe(arch, label, "NN")
        verdicts = {"NN": nn}
        for layout in layouts(label)[1:]:
            verdicts[layout] = (
                dict(nn, layout=layout)
                if nn.get("layout_independent")
                else _same_kernel(arch, label, layout, nn) or probe(arch, label, layout)
            )
        rows.append(_row(label, verdicts))
    return rows


def matrix(arch, progress=None):
    """The problem-type matrix of ``arch``: every candidate with its verdicts, in table order."""
    if arch not in _MATRIX:
        _MATRIX[arch] = _cached("matrix", arch, lambda: _compute_matrix(arch, progress))
    return _MATRIX[arch]


def variant_rows(arch, progress=None, workers=1):
    if arch not in _VARIANTS:

        def compute():
            if progress:
                progress(f"probing the forms of every served type on {arch}")
            rows = matrix(arch)
            return (
                variants(arch, rows, workers) if workers and workers > 1 else variants(arch, rows)
            )

        _VARIANTS[arch] = _cached("variants", arch, compute)
    return _VARIANTS[arch]


# --- jobs ----------------------------------------------------------------------------------


def load_job(record, job_dir=None):
    """``(libraries, scope, out_dir, notes)`` of a zero-shot job record; JobError if malformed.

    ``scope`` is None for an architecture-wide job, else its requested labels. Schema 1 labels
    are translated to problem types (``LEGACY_LABELS``); schema 1 has no scope, so it is gated
    against the whole architecture.
    """
    job = record.get("result", record) if isinstance(record, dict) else None
    if not isinstance(job, dict) or job.get("source") != "zero-shot":
        raise JobError("not a zero-shot job record")
    schema = job.get("schema")
    if schema not in JOB_SCHEMAS:
        raise JobError(f"unknown job schema {schema!r}; expected one of {JOB_SCHEMAS}")
    libraries = job.get("libraries")
    if not isinstance(libraries, list) or not all(
        isinstance(r, dict) and isinstance(r.get("type"), str) and isinstance(r.get("layout"), str)
        for r in libraries
    ):
        raise JobError("'libraries' must be a list of {type, layout, outcome, logic_file} records")
    notes = []
    if schema == JOB_SCHEMAS[0]:
        unknown = sorted({r["type"] for r in libraries} - set(LEGACY_LABELS))
        if unknown:
            raise JobError(f"schema 1 labels without a translation: {unknown}")
        libraries = [dict(r, type=LEGACY_LABELS[r["type"]]) for r in libraries]
        notes.append(
            "schema 1 job: labels translated by LEGACY_LABELS; no scope recorded, so it is gated against the whole architecture"
        )
        scope = None
        audit = (job.get("library_free") or {}).get("audit_dir")
        out_dir = str(Path(audit).parent) if audit else None
    else:
        recorded = job.get("scope")
        if (
            not isinstance(recorded, dict)
            or not recorded.get("types")
            or not all(isinstance(t, str) for t in recorded["types"])
        ):
            raise JobError("the job records no scope (scope.types): cannot tell what it must cover")
        scope = None if recorded.get("all_types") else set(recorded["types"])
        out_dir = job.get("out_dir")
    if not out_dir:
        raise JobError("the job records no output directory")
    out_dir = Path(out_dir).resolve()
    if job_dir is not None and not out_dir.is_relative_to(Path(job_dir).resolve()):
        raise JobError(f"the job's output directory {out_dir} is outside {job_dir}")
    return libraries, scope, out_dir, notes


def _header(path):
    """``(ArchitectureName, ProblemType)`` of a logic YAML, reading only its header."""
    import yaml

    lines = []
    with open(path) as handle:
        for line in handle:
            if line.startswith(("DefaultSolution:", "Solutions:")):
                break
            lines.append(line)
    head = yaml.safe_load("".join(lines)) or {}
    return head.get("ArchitectureName"), head.get("ProblemType") or {}


def _attached_scaling(arch, key, attached, requested):
    """``(fields, why)``: the scaling fields of ``attached`` that the job requested and the
    target's shipped evidence sets to exactly that value; ``why`` names the first that is not."""
    from . import always_on

    claimed = {k: v for k, v in (attached or {}).items() if k in ("UseScaleAB", "UseScaleCD")}
    if not claimed:
        return {}, None
    planned = always_on.plan(arch, key, [k for k in claimed if k in (requested or ())])
    for name, value in claimed.items():
        if name not in (requested or ()):
            return {}, f"{name} attached but not requested by the job's always_on"
        if planned["fields"].get(name, {}).get(name) != value:
            why = planned["refused"].get(name) or f"shipped evidence sets {planned['fields']}"
            return {}, f"{name}={value!r} attached against the evidence: {why}"
    return claimed, None


def artifact_problem(arch, label, layout, path, out_dir, attached=None, requested=()):
    """None if ``path`` is a logic file in ``out_dir`` of (arch, label, layout), else why not.

    The header must read, to TensileLite, as the problem type of the label and layout in
    every key (``axes.header_problem``); ``label`` may name a form. ``attached``: the
    ProblemType fields an always-on post-selection pass wrote on the library; scaling there
    is the type's epilogue, not a scaled form, if the job ``requested`` that pattern and the
    target's shipped evidence carries that value."""
    from tensilelite.Common.DataType import DataType

    if not path:
        return "no logic file"
    path = Path(path).resolve()
    if not path.is_relative_to(out_dir):
        return f"logic file outside the job's directory: {path}"
    if not path.is_file():
        return f"logic file missing: {path}"
    try:
        found_arch, ptype = _header(path)
    except Exception as error:  # noqa: BLE001 - an unreadable file is not a library
        return f"unreadable logic file {path}: {error}"[:300]
    key = ",".join(DataType(t).toChar() for t in candidates()[base(label)]["key"][:4])
    scaling, why = _attached_scaling(arch, key, attached, requested)
    if why:
        return f"logic file {path.name}: {why}"[:300]
    kept = {k: v for k, v in (attached or {}).items() if k not in ("UseScaleAB", "UseScaleCD")}
    try:
        wrong = axes.header_problem(label, layout, ptype, {**kept, **scaling})
    except axes.Unclassified as error:
        return str(error)[:300]
    if found_arch != arch or wrong:
        return f"logic file {path.name} is not {arch} {label} {layout}: arch {found_arch}, {wrong}"[
            :300
        ]
    return None


# --- the report ----------------------------------------------------------------------------


def _count(rows, status):
    return sum(row["status"] == status for row in rows)


def _axes_report():
    """The classification of every ProblemType key: counts, and each key that is not
    enumerated with its reason and evidence."""
    try:
        table = axes.summary()
    except axes.Unclassified as error:
        return {"unclassified": str(error)}
    except ImportError as error:  # no generator here: nothing can be gated either
        return {"unavailable": f"TensileLite is not importable: {error}"}
    return {
        "source": "TensileLite Problem._defaultProblemType, classified in zeroshot/axes.py",
        "counts": {kind: len(keys) for kind, keys in table.items()},
        "enumerated": {key: entry["group"] for key, entry in table["enumerated"].items()},
        **{kind: table[kind] for kind in ("fixed", "excluded", "delegated")},
    }


def _variant_counts(rows):
    """Pairs of ``rows`` per status, and per class and status."""
    counts = dict.fromkeys(VARIANT_STATUSES, 0)
    classes = {}
    for row in rows:
        for status, _ in variant_pairs(row).values():
            counts[status] = counts.get(status, 0) + 1
            per = classes.setdefault(row.get("class", "unclassified"), {})
            per[status] = per.get(status, 0) + 1
    return {"counts": counts, "classes": classes}


def _admitted(accepted):
    """``admitted(row, layout)``: whether a library the gate accepted (``{(type, layout):
    logic file}``), of the form's own type and layout, admits the form under the runtime's
    predicates."""
    from . import oracle as oracle_module

    headers = {}
    for (label, layout), logic in accepted.items():
        try:
            state = axes.state(_header(logic)[1], header=True)
        except (OSError, ValueError, TypeError, KeyError):
            continue
        headers.setdefault((base(label), layout), []).append(state)

    def admitted(row, layout):
        candidates_ = headers.get((row["type"], layout))
        if not candidates_ or "label" not in row:
            return False
        try:
            request = axes.state(oracle_module.problem_type(row["label"], layout, False))
        except (KeyError, ValueError):
            return False
        return any(axes.admits(state, request) for state in candidates_)

    return admitted


def report(
    arch,
    rows=None,
    libraries=None,
    types=None,
    out_dir=None,
    notes=(),
    variant_list=None,
    always_on=None,
):
    """The coverage report of ``arch``; with a job's ``libraries``, the gate verdict too.

    ``types`` narrows the scope to some labels: its failing verdicts and required libraries are
    those of the scope, and ``architecture_complete`` still says whether the whole matrix is.
    With ``libraries``, ``out_dir`` is the job's directory: every accepted logic file must be
    in it and record its (arch, type, layout). ``variant_list`` (``variant_rows``) adds the
    forms: without it they are not probed and the architecture is not complete.
    """
    rows = matrix(arch) if rows is None else rows
    if types is not None:
        types = set(types)
    pairs = [(row, layout, v) for row in rows for layout, v in row["layouts"].items()]
    scoped_pairs = [p for p in pairs if types is None or p[0]["type"] in types]

    def listed(status, source):
        return [
            {"type": row["type"], "layout": layout, "reason": v.get("reason", "")}
            for row, layout, v in source
            if v["status"] == status
        ]

    served = [row["type"] for row in rows if row["served"]]
    result = {
        "schema": SCHEMA,
        "arch": arch,
        "kind": "probe" if libraries is None else "gate",
        "scope": "architecture" if types is None else "subset",
        "source": "TensileLite Problem._validGEMMTypes x layouts, probed on the target",
        "candidates": len(rows),
        "pairs": len(pairs),
        "served": served,
        "gaps": listed("gap", pairs),
        "inconclusive": listed("inconclusive", pairs),
        "errors": listed("error", pairs),
        "excluded": [
            {
                "type": row["type"],
                "key": row["key"],
                "layouts": sorted(row["layouts"]),
                "reason": row["reason"],
            }
            for row in rows
            if row["status"] == "excluded"
        ],
        "axes": _axes_report(),
        "required": [
            [row["type"], layout] for row, layout, v in scoped_pairs if v["status"] == "served"
        ],
    }
    if types is not None:
        result["requested"] = sorted(types)
    failing = [p for p in pairs if p[2]["status"] in FAILING]
    reasons = [
        f"{v['status']}: {row['type']} {layout}: {v.get('reason', '')}"[:400]
        for row, layout, v in scoped_pairs
        if v["status"] in FAILING
    ]
    if types is not None:
        by_type = {row["type"]: row for row in rows}
        for label in sorted(types):
            row = by_type.get(label)
            if row is None or not row["served"]:
                why = row["reason"] if row else "not a candidate problem type"
                reasons.append(f"requested but not served: {label}: {why}"[:400])
    accepted = {}
    if libraries is not None:
        problems = {}
        for lib in libraries:
            if lib.get("outcome") != "accepted":
                continue
            pair = (lib.get("type"), lib.get("layout"))
            why = (
                artifact_problem(
                    arch,
                    pair[0],
                    pair[1],
                    lib.get("logic_file"),
                    out_dir,
                    (lib.get("always_on") or {}).get("fields"),
                    (always_on or {}).get("post_selection") or (),
                )
                if out_dir is not None and known(pair[0])
                else (
                    "no job directory to check the logic file in"
                    if out_dir is None
                    else f"unknown problem type {pair[0]}"
                )
            )
            if why is None and lib.get("logic_file") in accepted.values():
                why = f"logic file shared with another library: {lib.get('logic_file')}"
            if why is None:
                accepted[pair] = lib.get("logic_file")
            else:
                problems[pair] = why
        outcomes = {(r.get("type"), r.get("layout")): r.get("outcome") for r in libraries}
        result["covered"] = [pair for pair in result["required"] if tuple(pair) in accepted]
        result["uncovered"] = [
            {
                "type": t,
                "layout": l,
                "outcome": outcomes.get((t, l), "not built"),
                **({"problem": problems[(t, l)]} if (t, l) in problems else {}),
            }
            for t, l in result["required"]
            if (t, l) not in accepted
        ]
        reasons += [
            f"uncovered: {u['type']} {u['layout']}"
            + (f": {u['problem']}" if "problem" in u else "")
            for u in result["uncovered"]
        ]
        if not result["required"]:
            reasons.append("the job's scope requires no library: nothing was gated")
    if "unclassified" in result["axes"]:
        reasons.append(result["axes"]["unclassified"])
    incomplete = [f"{v['status']}: {row['type']} {layout}" for row, layout, v in failing]
    incomplete += [
        result["axes"][k] for k in ("unclassified", "unavailable") if k in result["axes"]
    ]
    if variant_list is None:
        incomplete.append("forms not probed: ask for the variants")
    else:
        chosen = [v for v in variant_list if types is None or v["type"] in types]
        result["variants"] = {
            "scope": VARIANT_SCOPE,
            "combinations": axes.COMBINATIONS,
            "rows": chosen,
            **_variant_counts(chosen),
        }
        admitted = _admitted(accepted)
        unserved = [
            {"type": row["type"], "variant": row.get("variant", ""), "layout": layout}
            for row in variant_list
            for layout, (status, _) in variant_pairs(row).items()
            if status == "scoped" and not admitted(row, layout)
        ]
        result["variants"]["unserved"] = {
            "count": len(unserved),
            "examples": unserved[:20],
            "reason": (
                "a kernel assembles for the form, and no accepted library of the job admits it"
                if libraries is not None
                else "a kernel assembles for the form; a probe has no library to admit it"
            )
            + ("" if FORMS_BUILT else "; zero-shot jobs build base types only"),
        }
        if unserved:
            incomplete.append(f"{len(unserved)} supported forms without a library")
    result["architecture_complete"] = not incomplete
    result["incomplete"] = incomplete
    result["notes"] = list(notes)
    result["passes"] = not reasons
    result["reasons"] = reasons
    result["counts"] = {
        "served": len(served),
        **{status: _count(rows, status) for status in ("gap", "inconclusive", "excluded", "error")},
        "required_libraries": len(result["required"]),
        **(
            {"covered": len(result["covered"]), "uncovered": len(result["uncovered"])}
            if libraries is not None
            else {}
        ),
    }
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m kintsugi.advisor.zeroshot.coverage",
        description="Enumerate an architecture's GEMM problem types and gate a zero-shot job's "
        "coverage. Exit 0 when complete, 1 when a type is uncovered, a gap, inconclusive or an "
        "error, 2 when the enumeration cannot run or the job is malformed.",
    )
    parser.add_argument("--arch", required=True)
    parser.add_argument("--job", help="zero-shot-job.json or build-result.json of a job to gate")
    parser.add_argument("--output", help="write the report as JSON here")
    parser.add_argument(
        "--variants", action="store_true", help="probe the forms of every served type (slow)"
    )
    parser.add_argument("--workers", type=int, default=1, help="processes probing the forms")
    parser.add_argument("-v", "--verbose", action="store_true", help="print every verdict")
    parser.add_argument(
        "--coverage-cache", metavar="DIR", help=f"cache the probed matrix here (env {CACHE_ENV})"
    )
    args = parser.parse_args(argv)
    if args.coverage_cache:
        set_cache_dir(args.coverage_cache)
    libraries = scope = out_dir = None
    notes = []
    try:
        if args.job:
            with open(args.job) as handle:
                record = json.load(handle)
            job = record.get("result", record) if isinstance(record, dict) else {}
            if not isinstance(job, dict) or job.get("arch") != args.arch:
                raise JobError(
                    f"--job is for {job.get('arch') if isinstance(job, dict) else None}, not {args.arch}"
                )
            libraries, scope, out_dir, notes = load_job(record, Path(args.job).parent)
        result = report(
            args.arch,
            libraries=libraries,
            types=scope,
            out_dir=out_dir,
            notes=notes,
            variant_list=(variant_rows(args.arch, workers=args.workers) if args.variants else None),
            always_on=job.get("always_on") if args.job else None,
        )
    except (CoverageError, OSError, ValueError) as error:
        print(f"coverage: {error}", file=sys.stderr)
        return 2
    text = json.dumps(result, indent=1)
    if args.output:
        with open(args.output, "w") as handle:
            handle.write(text + "\n")
    counts = result["counts"]
    kind = "probe (no job gated)" if result["kind"] == "probe" else f"gate ({result['scope']})"
    print(
        f"{args.arch} {kind}: {result['candidates']} candidates, "
        + ", ".join(f"{k} {v}" for k, v in counts.items())
        + f": {'PASS' if result['passes'] else 'FAIL'}"
    )
    for note in result["notes"]:
        print(f"  note: {note}")
    if args.verbose:
        for row in matrix(args.arch):
            for layout, v in row["layouts"].items():
                print(f"  {v['status']:12} {row['type']} {layout}: {v.get('reason', '')}"[:300])
        for v in (result.get("variants") or {}).get("rows", []):
            for layout, (status, reason) in variant_pairs(v).items():
                print(f"  form {status:11} {v['type']}+{v['variant']} {layout}: {reason}"[:300])
    for item in result["incomplete"]:
        print(f"  architecture incomplete: {item}")
    for reason in result["reasons"]:
        print(f"  {reason}")
    return 0 if result["passes"] else 1


if __name__ == "__main__":
    sys.exit(main())
