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

The MX keys are ``mx``'s, which registers here as their owner: MX block scaling and the types
with a 4- or 6-bit input get one verdict per stage there, a served case is a required library,
and the report and the job gate include them (``report``'s ``mx_rows``).

``report`` gates a zero-shot job: every served (type, layout) in the job's scope needs an
accepted library whose logic file is in the job's directory and which TensileLite reads as
that problem type, key by key. ``architecture_complete`` also needs every form the target
supports to have a library that admits it.

A build of the driver's command line has the logic files of its gate and of its freeze
parsed by check processes beside those loops (``beside``, ``checking``, ``window``). What
that rests on, and what is outside it:

- Python 3.12 or newer, a new pipe that holds 64 KiB, and less than half of that to send a
  new process at its start (the interpreter's path and arguments). Otherwise no check
  process is started and the loops are the plain ones.
- At most ``min(items, the build's workers, 128)`` check processes.
- Only what pickle writes itself is taken from a check process (lists, tuples and dicts of
  text, bytes, integers, booleans, None and floats that are numbers), and only a parse made
  by PyYAML as it is installed: the interpreter, its limit on integer digits, and the code
  and tables of the safe loaders are compared (``_fingerprint``). A process in which PyYAML
  was changed at run time where that comparison sees it (a constructor or resolver added, a
  function or class replaced) takes no parse and parses in place.
- Outside it: a change the comparison cannot see, such as another object under a name that
  a function of PyYAML uses, or code run during a parse that answers differently in another
  process. The gate or the freeze of such a build can then differ from the plain one.
- A check process that dies, or cannot start, leaves the rest to the loop. What the
  interpreter's own process pool does not survive, this does not either: a process stopped,
  or killed while it sends, from outside; a host that cannot start a process or a thread.
"""

from __future__ import annotations

import argparse
import collections
import contextlib
import functools
import hashlib
import json
import os
import re
import sys
import threading
from pathlib import Path

from . import axes
from . import stages as stages_module

# 3: every ProblemType key classified; forms per layout and class
SCHEMA = "kintsugi.type-coverage/3"
ALL_FORMS = "all"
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
    "refuses the problem type, or the target does not compute a storage type's encoding; "
    "'unreachable': the public API cannot request it in that layout; 'unresolved': no kernel "
    "assembled in the probe's search and nothing refused the form, so the architecture is "
    "not complete. A form counts as covered only by an accepted library the runtime's "
    "predicates admit it to"
)
# TensileLite's printExit while it writes a kernel (oracle.Oracle._codegen).
_GENERATOR_REFUSAL = "Tensile::FATAL"
# A zero-shot job builds the forms its scope names (``driver.build_all(variants=...)``).
FORMS_BUILT = True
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


class ProbeDied(CoverageError):
    """A probe process ended before it answered. ``answered``: what the calls of its pool
    that had ended returned, by position (``discovery.each``)."""

    def __init__(self, *args):
        super().__init__(*args)
        self.answered = {}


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


def _foreign_encoding(arch, types):
    """Why ``arch`` does not compute one of the 8-bit float ``types``, or None."""
    foreign = sorted({FP8_ENCODING[t] for t in types if t in FP8_ENCODING} - fp8_encodings(arch))
    if not foreign:
        return None
    return (
        f"{arch} computes 8-bit floats as {'/'.join(sorted(fp8_encodings(arch)))}, "
        f"not {'/'.join(foreign)} (HIP_FP8_TYPE_* of the ROCm toolchain for {arch})"
    )


def _rule(arch, row):
    """A capability rule that excludes the type in every layout, or None."""
    if row["api_unreachable"]:
        return "hipBLASLt API: " + "; ".join(row["api_unreachable"])
    foreign = _foreign_encoding(arch, row["key"][:3])
    if foreign:
        return foreign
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
    rejected = False  # a shape none of whose kernels TensileLite derived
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
        rejected = rejected or not diagnostics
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
    return {"mi": None, "mac": False, "refusals": refusals, "rejected": rejected}


def mx_module():
    from . import mx

    return mx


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
    if mx_module().narrow(row["key"]):
        return mx_module().base_probe(arch, label, layout)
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
        cause = (
            f"choose_mode took {synthesis.instruction}, which does not assemble"
            if synthesis.mode == "mi"
            else "Origami's profile ranks none of the instructions TensileLite derives: "
            + "; ".join(seeding.get("refused") or ["none derived"])
        )
        return out(
            "gap",
            f"TensileLite writes and the {arch} assembler accepts matrix instruction "
            f"{legal_mi}, but Kintsugi cannot synthesize it: {cause}"[:900],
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


def _inherited(label):
    """``_same_kernel`` for a type whose other layouts may take NN's served verdict; None for a
    type with a 4- or 6-bit input: its kernel rules vary by layout, so every layout gets its
    own staged verdict (``mx.base_probe``)."""
    return None if mx_module().narrow(candidates()[label]["key"]) else _same_kernel


def _other_layout(inherit, full, arch, label, layout, nn):
    """One non-NN layout of a type from its NN verdict ``nn``: NN's where ``inherit``
    (``_inherited``) gives it, else the ``full`` probe's. Serial and parallel discovery both
    decide here; the functions are arguments so that a probe process runs the caller's."""
    return (inherit(arch, label, layout, nn) if inherit else None) or full(arch, label, layout)


_RANK = {"error": 0, "inconclusive": 1, "gap": 2, "served": 3, "excluded": 4}


def _row(label, verdicts):
    """A label's row: the details of one layout, per-layout verdicts and the most severe status.

    The details say how the type is served (``origami_scoreable``, ``seeding``): those of the
    first served layout Origami scores, so that the row holds a matrix instruction whenever a
    served layout uses one, else of the first served layout, else NN's. NN is the first layout:
    a row keeps NN's unless NN is not served, or takes MAC kernels where another layout,
    probed on its own, takes a matrix instruction."""
    nn = verdicts["NN"]
    served = [v for v in verdicts.values() if v["served"]]
    scored = [v for v in served if v.get("origami_scoreable")]
    details = (scored or served or [nn])[0]
    statuses = {v["status"] for v in verdicts.values()}
    status = min(statuses, key=_RANK.get)
    first = next((v for v in verdicts.values() if v["status"] == status), nn)
    return dict(
        details,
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


def _variant(arch, row, form, layout, instruction, fixed_kernel=False):
    """One form of a type in one layout: ``(status, reason, pins)``, a ``VARIANT_STATUSES``
    status and, for a kernel that needed one of the form's alternative parameter sets
    (``axes.pin_sets``), those parameters.

    ``instruction``: the matrix instruction the type is served with (tried first), or None
    for a type served by MAC kernels. ``fixed_kernel``: probe with ``MX_KERNEL`` instead."""
    from . import oracle as oracle_module

    if form.unreachable:
        return "unreachable", form.unreachable, None
    foreign = _foreign_encoding(arch, [form.fields.get(key) for key in axes._TYPE_KEYS])
    if foreign:
        return "refused", foreign, None
    label = row["type"]
    ptype = oracle_module.problem_type(label, layout, False)
    ptype.update(form.fields)
    shapes = mi_shapes(candidates()[label]["fields"])
    used = first = None
    try:
        oracle = oracle_module.Oracle(arch, ptype)
        if fixed_kernel:
            found = _mx_kernels(oracle, shapes) or _search(oracle, shapes, False, grid=False)
        else:
            fma = row["key"][0] in VECTOR_FMA_TYPES and row["key"][4:] != ["X"]
            tried = [instruction] + [s for s in shapes if s != instruction] if instruction else []
            for pins in axes.pin_sets(form, asm_caps(arch)):
                found = _search(oracle, tried, fma, grid=False, pins=pins, classify=False)
                if tried and found.get("rejected"):
                    # TensileLite rejected the one kernel per instruction for its parameters
                    # (a tile size the form needs, say): try the type's own instruction with
                    # the grid of tiles and depths.
                    found = _search(oracle, tried[:1], False, grid=True, pins=pins, classify=False)
                if found["mi"] or found["mac"]:
                    used = pins if pins != form.pins else None
                    break
                first = first or found
            else:
                found = first
    except oracle_module.ProblemRefused as error:
        return "refused", str(error)[:240], None
    except oracle_module.ToolError as error:
        return "unresolved", f"toolchain: {error}"[:240], None
    if found["mi"] or found["mac"]:
        return "scoped", f"legal on {arch} ({found['mi'] or 'MAC'} assembles)", used
    why = str(next(iter(found["refusals"].values()), ("", "no kernel tried"))[1])
    # TensileLite ending the generation in its own words refuses the form, not one kernel.
    status = "refused" if _GENERATOR_REFUSAL in why else "unresolved"
    return status, why.split(": {")[0][:240] or "no kernel assembled", None


def variant_pairs(row):
    """``{layout: (status, reason)}`` of a form row."""
    reasons = row.get("reasons") or {}
    return {layout: (status, reasons.get(layout, "")) for layout, status in row["layouts"].items()}


def _forms_of(row):
    """``{layout: [Form]}``: the forms to probe for one matrix row, in the layouts its type
    is served in (``axes.forms``, the registered owners' forms included)."""
    return {
        layout: axes.forms(row["type"], layout)
        for layout, verdict in row["layouts"].items()
        if verdict["status"] == "served"
    }


def _variants_of(arch, row, forms, unowned_mx=False, evidence=True):
    """The form rows of one matrix row: each of ``forms`` (``_forms_of``) with its verdict,
    reason and, where an alternative did it, kernel parameters per layout. A row without a
    ``label`` is evidence only: no job can name or build it. ``unowned_mx``: no MX stage
    report listed its forms, so MX types get one such row from the built-in probe.
    ``evidence``: also the row of the storage pairs the API refuses."""
    label = row["type"]
    out = {}

    def record(form, layout, status, reason, pins=None, named=True):
        entry = out.setdefault(
            form.name,
            {
                "type": label,
                "variant": form.name,
                "class": form.cls,
                **({"label": f"{label}+{form.name}"} if named else {}),
                "layouts": {},
                "reasons": {},
                **({"via": form.via} if form.via else {}),
            },
        )
        entry["layouts"][layout] = status
        entry["reasons"][layout] = reason
        if pins:
            entry.setdefault("pins", {})[layout] = pins

    seeding = row.get("seeding") or {}
    instruction = seeding.get("matrix_instruction") if row.get("origami_scoreable") else None
    for layout, listed in forms.items():
        for form in listed:
            record(form, layout, *_variant(arch, row, form, layout, instruction))
    key = row["key"]
    refused = {}
    if forms and evidence:
        refused = axes.api_refused(key[0], key[1], key[3], key[4:] == ["X"])
    if refused:
        why = "; ".join(f"{count} storage pairs: {rule}" for rule, count in refused.items())
        out["DataTypeA=*+DataTypeB=*"] = {
            "type": label,
            "variant": "DataTypeA=*+DataTypeB=*",
            "class": "conversion",
            "layouts": dict.fromkeys(forms, "unreachable"),
            "reasons": dict.fromkeys(forms, why),
            "count": sum(refused.values()),
        }
    if forms and unowned_mx and all(t in MX_TYPES for t in key[:2]):
        form = axes.Form(axes.name(MX_FORM), "mx", dict(MX_FORM))
        status, reason, _ = _variant(arch, row, form, "TN", None, fixed_kernel=True)
        note = "the mx stage report is not registered: evidence only, with one fixed kernel"
        record(form, "TN", status, f"{reason}; {note}", named=False)
    for entry in out.values():
        entry["status"] = next(s for s in VARIANT_STATUSES if s in entry["layouts"].values())
    return list(out.values())


# TensileLite's native code can end the process on a problem type it does not expect.
_DIED = "TensileLite's generator process died while it probed this form"
# The most probes of one piece of a type's forms (``variants``): few enough that the probe
# processes end within seconds of each other, whatever the probes of a type cost. A type
# with no more is probed whole, in a process of its own.
PIECE_PROBES = 16


def _probes(forms):
    """``[(layout, form)]`` of ``forms`` (``_forms_of``), in the order one process probes them."""
    return [(layout, form) for layout, found in forms.items() for form in found]


def _piece(forms, probes):
    """The part of ``forms`` that holds ``probes`` (a run of ``_probes``), under every layout
    of ``forms``: the rows beside the forms name each layout."""
    return {layout: [form for at, form in probes if at == layout] for layout in forms}


def _pieces(forms, most):
    """``forms`` cut in probe order into the fewest pieces of at most ``most`` probes, of even
    size; ``forms`` itself where one piece holds them all."""
    probes = _probes(forms)
    count = -(-len(probes) // most)
    if count <= 1:
        return [forms]
    cuts = [len(probes) * index // count for index in range(count + 1)]
    return [_piece(forms, probes[start:end]) for start, end in zip(cuts, cuts[1:])]


def _merged(entries):
    """The form rows of one type from the rows of its pieces, in piece order: what
    ``_variants_of`` writes for all their probes in one process. A form probed in several
    pieces is one row, with each layout's verdict in the order probed."""
    merged = {}
    for entry in entries:
        have = merged.setdefault(entry["variant"], entry)
        if have is not entry:
            for part in ("layouts", "reasons", "pins"):
                if part in entry:
                    have.setdefault(part, {}).update(entry[part])
    for entry in merged.values():
        del entry["status"]  # a row's last key, after the pins a later piece added
        entry["status"] = next(s for s in VARIANT_STATUSES if s in entry["layouts"].values())
    return list(merged.values())


def _isolated(arch, row, forms, unowned_mx, evidence=True, watch=None):
    """``_variants_of`` in a probe process of its own (``discovery.Probes``: the session
    guard's rules, refusals journalled, stopped with whatever it started). If the process
    dies, the forms are probed again in halves and without the rows beside them, down to
    the one that kills a process on its own, which is ``unresolved`` with that reason; the
    rows beside the forms are then probed in a process without forms. The rows and their
    order are those of the one process, however the probes were grouped.
    ``watch(label, done)`` is called when a process ends and every
    ``discovery.WAIT_NOTICE_S`` until then; an error it raises stops the process."""
    from . import discovery

    def tick(done, _total):
        if watch is not None:
            watch(row["type"], bool(done))

    try:
        call = (arch, row, forms, unowned_mx, evidence)
        setup = (arch, _SCORER.get(arch))
        return discovery.each(1, _variants_of, [call], discovery.adopt_preflight, setup, tick)[0]
    except ProbeDied:
        pass
    probes = _probes(forms)
    if not probes:
        return []
    beside = unowned_mx or evidence
    if len(probes) == 1 and not beside:
        layout, form = probes[0]
        return [
            {
                "type": row["type"],
                "variant": form.name,
                "class": form.cls,
                "label": f"{row['type']}+{form.name}",
                "layouts": {layout: "unresolved"},
                "reasons": {layout: _DIED},
                "status": "unresolved",
            }
        ]
    middle = len(probes) // 2
    entries = []
    for half in (probes[:middle], probes[middle:]):
        if half:
            entries += _isolated(arch, row, _piece(forms, half), False, False, watch)
    if beside:
        entries += _isolated(arch, row, _piece(forms, []), unowned_mx, evidence, watch)
    return _merged(entries)


def variants(arch, rows, workers=1, progress=None):
    """The forms of every type the target computes, probed per served layout.

    The forms are listed here and handed to the probes, so a worker process needs no owner
    registered. A type's probes are cut in order into pieces of at most ``PIECE_PROBES``
    (``_pieces``), and one pool of ``workers`` probe processes takes the pieces as its
    processes come free, every type's next piece before any type's one after: the
    processes end together instead of waiting for the type with the most to probe. A piece
    the pool did not answer because a probe process died, and a type that is one piece, is
    probed in a process of its own (``_isolated``), ``workers`` of them at a time. Every
    process is guarded. A type's rows are merged in probe order (``_merged``): the rows are
    those of one process per type, for any worker count.

    A form of a served type is tried with the type's own kernel first; MX blocks, until the
    MX stage report registers its forms, in TN with every matrix instruction of the types.
    ``progress`` hears of the pool every 30 s and at its end, and of each process of its
    own as it ends and every 30 s until then, which is where a cancelled job stops the
    processes.
    """
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor

    from . import discovery

    unowned = "mx" not in axes.OWNERS
    tasks = [(row, forms) for row in rows for forms in [_forms_of(row)] if forms]
    if not tasks:
        return []
    workers = max(1, workers or 1)
    calls, types = [], []  # the ``_variants_of`` call of each piece; the calls of each type
    for row, forms in tasks:
        pieces = _pieces(forms, PIECE_PROBES)
        types.append(range(len(calls), len(calls) + len(pieces)))
        for piece in pieces:
            # Only the last piece writes the rows beside the forms: they are a type's last.
            last = piece is pieces[-1]
            calls.append((arch, row, piece, unowned and last, last))
    answers = {}  # the rows of each call
    # Every type's first piece, then every type's second, and so on: the types with the
    # most to probe keep the pool busy to its end, with the pieces of their last forms.
    shared = sorted((at - mine.start, at) for mine in types if len(mine) > 1 for at in mine)
    shared = [at for _, at in shared]
    if shared:
        heard = [float("-inf")]

        def tick(done, total):
            now = time.monotonic()
            if progress and (done == total or now - heard[0] >= discovery.WAIT_NOTICE_S):
                heard[0] = now
                progress(f"probing the forms on {arch}: {done} of {total} pieces done")

        setup = (arch, _SCORER.get(arch))
        queued = [calls[at] for at in shared]
        try:
            answers = dict(
                zip(
                    shared,
                    discovery.each(
                        workers, _variants_of, queued, discovery.adopt_preflight, setup, tick
                    ),
                )
            )
        except ProbeDied as died:
            # A probe ended its process, and the pool with it. What the pool had answered
            # stands; the rest is probed again below, which finds the form.
            answers = {shared[at]: entries for at, entries in died.answered.items()}
    alone = [at for at in range(len(calls)) if at not in answers]
    if alone:
        stopped = threading.Event()

        def watch(label, done):
            if stopped.is_set():
                raise CoverageError(
                    f"the forms of {label} were not probed: the enumeration stopped"
                )
            if progress:
                progress(f"{'probed' if done else 'probing'} the forms of {label} on {arch}")

        pool = ThreadPoolExecutor(max_workers=min(workers, len(alone)))
        try:
            futures = [pool.submit(_isolated, *calls[at], watch) for at in alone]
            answers.update(zip(alone, [future.result() for future in futures]))
        finally:
            # After an error or a cancelled job the processes not started are dropped, and
            # the running ones stop at their next report.
            stopped.set()
            pool.shutdown(wait=True, cancel_futures=True)
    found = []
    for mine in types:
        entries = [entry for at in mine for entry in answers[at]]
        found += _merged(entries) if len(mine) > 1 else entries
    return found


def form_selection(spec):
    """The forms a job builds, normalized: ``{"all", "classes", "forms"}`` or None for none.

    ``spec`` is None, ``"all"`` or a list of class names (``axes.classes``) and form names
    (``UseScaleAB=Scalar``, ``axes.name`` of the form's fields). ValueError for anything else.
    """
    if isinstance(spec, dict) and set(spec) == {"all", "classes", "forms"}:
        return spec if spec["all"] or spec["classes"] or spec["forms"] else None
    if spec is None or spec == [] or spec == ():
        return None
    if spec == ALL_FORMS or spec == [ALL_FORMS]:
        return {"all": True, "classes": [], "forms": []}
    if not isinstance(spec, (list, tuple)) or not all(isinstance(item, str) for item in spec):
        raise ValueError(f"variants is '{ALL_FORMS}' or a list of class and form names")
    known, classes, names = axes.classes(), set(), set()
    for item in spec:
        if item in known:
            classes.add(item)
            continue
        try:
            names.add(axes.name(axes.split(f"+{item}")[1]))
        except ValueError as error:
            raise ValueError(
                f"{item!r} is neither a form class ({', '.join(known)}) nor a form: {error}"
            ) from None
    return {"all": False, "classes": sorted(classes), "forms": sorted(names)}


def selected(selection, row):
    """Whether a form row is in a job's ``form_selection``."""
    if not selection or "label" not in row:
        return False
    return (
        selection["all"]
        or row.get("class") in selection["classes"]
        or row["variant"] in selection["forms"]
    )


def plan_forms(variant_list, selection, types=None, built=None):
    """``(tasks, served_by)``: the form libraries a job builds for ``selection``.

    Every selected form with a kernel (``scoped``) in a layout needs a library that admits
    it. Before synthesis (``built`` None) a form the type's own library with the default
    epilogue would admit is left to it, and so is one a form already planned admits (a
    library scaled in A/B and C/D also serves each alone). Synthesis can drop the epilogue,
    so the job plans again afterwards with ``built``, the headers of its accepted libraries
    (``accepted_headers``): a form is then left only to a library that does admit it, and a
    planned library is taken to hold its own fields alone. ``served_by`` maps the
    ``(label, layout)`` left to another library to that library's label.
    """
    from . import oracle as oracle_module

    def state(label, layout, epilogue):
        return axes.state(oracle_module.problem_type(label, layout, epilogue))

    groups = {}
    for row in variant_list:
        if selected(selection, row) and (types is None or row["type"] in types):
            for layout, (status, _) in variant_pairs(row).items():
                if status == "scoped":
                    groups.setdefault((row["type"], layout), []).append(row["label"])
    tasks, served_by = [], {}
    for (label, layout), wanted in groups.items():
        request = {name: state(name, layout, False) for name in wanted}
        planned = {name: state(name, layout, built is None) for name in wanted}
        reach = {
            name: sum(axes.admits(planned[name], other) for other in request.values())
            for name in wanted
        }
        if built is None:
            libraries = {label: state(label, layout, True)}
        else:
            found = built.get((label, layout), {})
            libraries = dict(sorted(found.items(), key=lambda item: item[0] != label))
        for name in sorted(wanted, key=lambda n: -reach[n]):
            server = next((k for k, v in libraries.items() if axes.admits(v, request[name])), None)
            if server is None:
                libraries[name] = planned[name]
                tasks.append((name, layout))
            elif server != name:
                served_by[(name, layout)] = server
    return tasks, served_by


def accepted_headers(libraries):
    """``{(type, layout): {library label: header state}}`` of a job's accepted libraries, as
    TensileLite reads each logic file's header; a form's library is under its type."""
    out = {}
    for lib in libraries:
        if lib.get("outcome") != "accepted" or not lib.get("logic_file"):
            continue
        try:
            state = axes.state(_header(lib["logic_file"])[1], header=True)
        except (OSError, ValueError, TypeError, KeyError):
            continue
        out.setdefault((base(lib["type"]), lib["layout"]), {})[lib["type"]] = state
    return out


def task_form(variant_list, label, layout):
    """What a worker needs to build the form ``label`` in ``layout`` without resolving the
    label itself: its fields and the kernel parameters its probe assembled with."""
    form = axes.form_of(label, layout)
    row = next((row for row in variant_list if row.get("label") == label), {})
    pins = (row.get("pins") or {}).get(layout) or form.pins
    return {"name": form.name, "cls": form.cls, "fields": form.fields, "pins": pins}


def capabilities():
    """What this module builds beside base types, for whoever turns a request into a job:
    whether forms are built, the classes with their ProblemType keys, and how to name them."""
    table = axes.classification()
    return {
        "forms_built": FORMS_BUILT,
        "classes": {
            cls: sorted(key for key, axis in table.items() if axis.group == cls)
            for cls in axes.classes()
        },
        "select": "driver.build_all(variants=...): 'all', class names or form names",
        "buildable": "coverage.buildable(arch, types): the forms with a kernel on the target",
        "label": "type+Key=value (axes.name(fields)); a set flag is the bare key",
    }


def buildable(arch, types=None, variant_list=None):
    """What a job on ``arch`` can build beside the base types, for whoever turns a request
    into ``build_all(variants=...)``.

    ``classes``: per class, its ProblemType keys and each form with a kernel, as
    ``{form name: {"fields", "types": {type: {"layouts", "fields"}}}}``: the fields the name
    sets, and per type the layouts with a kernel and the full fields there (the MAC types a
    converted input implies differ by type). Pass class or form names as ``variants``.
    ``not_buildable``: per class, the forms without one, by status with the first reason. A
    request for a form or class that is not under ``classes`` has no library.
    """
    rows = variant_rows(arch) if variant_list is None else variant_list
    out = {"arch": arch, "variants": ALL_FORMS, "classes": {}, "not_buildable": {}}
    for row in rows:
        if "label" not in row or (types is not None and row["type"] not in types):
            continue
        layouts_ = variant_pairs(row)
        scoped = [layout for layout, (status, _) in layouts_.items() if status == "scoped"]
        if scoped:
            entry = out["classes"].setdefault(row["class"], {"keys": [], "forms": {}})
            form = axes.form_of(row["label"])
            entry["keys"] = sorted(set(entry["keys"]) | set(axes.split(row["label"])[1]))
            explicit = axes.split(row["label"])[1]
            item = entry["forms"].setdefault(row["variant"], {"fields": explicit, "types": {}})
            item["types"][row["type"]] = {"layouts": scoped, "fields": form.fields}
        for layout, (status, reason) in layouts_.items():
            if status != "scoped":
                per = (
                    out["not_buildable"].setdefault(row["class"], {}).setdefault(row["variant"], {})
                )
                per.setdefault(status, {"reason": reason, "pairs": 0})["pairs"] += 1
    return out


_MATRIX = {}
_MX = {}
_VARIANTS = {}
_VARIANT_OWNERS = {}  # arch -> axes.providers() the rows of _VARIANTS were listed with

# --- on-disk cache of the matrix and variant rows -------------------------------------------

# 2: the generator in the key, a payload digest, and shape checks before a hit is used.
CACHE_SCHEMA = "kintsugi.coverage-cache/2"
CACHE_ENV = "KINTSUGI_COVERAGE_CACHE"
# None disables the cache, unless CACHE_ENV names a directory and set_cache_dir was not called.
CACHE_DIR = None
_CACHE_DIR_SET = False
# True: the entries of the cache are read and none is created or replaced (``set_cache_dir``).
CACHE_READ_ONLY = False
_VERDICT_KEYS = {"status", "reason", "origami_scoreable"}
_VARIANT_KEYS = {"type", "variant", "class", "layouts", "reasons", "status"}
_VARIANT_OPTIONAL = {"label", "via", "pins", "count"}


def set_cache_dir(path, read_only=False):
    """Cache the matrix and variant rows under ``path`` (None disables, overriding CACHE_ENV).

    ``read_only``: this process reads the entries that are there (``prepare`` writes them)
    and never creates or replaces one, nor the directory: what the cache does not hold is
    probed and not kept. The MX cases follow the same switch (``mx.matrix``)."""
    global CACHE_DIR, _CACHE_DIR_SET, CACHE_READ_ONLY
    CACHE_DIR = Path(path) if path else None
    _CACHE_DIR_SET = True
    CACHE_READ_ONLY = bool(read_only)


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


def profile_digest(arch):
    """sha256 of what the scorer probe says of ``arch``: whether it has a profile, and the
    device record and launch policy the verdicts were scored on."""
    from .scoring import probe_native

    probe = probe_native(arch=arch)
    report = probe.get("runtime_profile") or {}
    facts = {
        "available": probe.get("available"),
        "detail": probe.get("detail"),
        "status": report.get("status"),
        "device": report.get("device"),
        "policy": report.get("policy"),
    }
    return hashlib.sha256(_canonical(facts).encode()).hexdigest()


def _cache_key(arch):
    """Everything the rows of ``arch`` are computed from, or None when a part has no digest."""
    key = {
        "arch": arch,
        "toolchain": toolchain_digest(arch),
        "generator": generator_digest(),
        "source": source_digest(),
        "scorer": scorer_digest(arch),
        "profile": profile_digest(arch),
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
    """Whether ``rows`` are form rows as ``_variants_of`` writes them: of candidate types and
    their layouts, a status and a reason per layout, none listed twice. That every expected
    form is among them is the report's check (``_missing_forms``)."""
    table = candidates()
    if not isinstance(rows, list):
        return False
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or not (
            _VARIANT_KEYS <= set(row) <= _VARIANT_KEYS | _VARIANT_OPTIONAL
        ):
            return False
        name = (row["type"], row["variant"])
        verdicts, reasons = row["layouts"], row["reasons"]
        if (
            row["type"] not in table
            or name in seen
            or not isinstance(verdicts, dict)
            or not isinstance(reasons, dict)
            or not verdicts
            or not set(verdicts) <= set(layouts(row["type"]))
            or set(reasons) != set(verdicts)
            or not all(status in VARIANT_STATUSES for status in verdicts.values())
            or not all(isinstance(reason, str) and reason for reason in reasons.values())
            or row["status"] != next(s for s in VARIANT_STATUSES if s in verdicts.values())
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
    """Publish ``rows`` atomically; skip (never fail the caller) when they do not round-trip,
    and always in a cache that is only read."""
    from ...schema import atomic_write

    if CACHE_READ_ONLY:
        return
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


@stages_module.producer
def _cached(kind, arch, compute, extra=None):
    """``compute()``, or its rows from the cache directory under the key of ``arch`` with
    ``extra`` (what else the rows depend on)."""
    directory = _cache_dir()
    key = _cache_key(arch) if directory is not None else None
    if key is None:
        return compute()
    key = dict(key, **(extra or {}))
    path = _cache_path(directory, kind, arch, key)
    rows = _cache_load(path, kind, key)
    if rows is None:
        rows = compute()
        _cache_store(path, kind, key, rows)
    return rows


def _compute_matrix(arch, progress, workers=1):
    preflight(arch)
    if workers and workers > 1:
        from . import discovery

        return discovery.matrix_rows(arch, workers, _SCORER.get(arch), progress)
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
                else _other_layout(_inherited(label), probe, arch, label, layout, nn)
            )
        rows.append(_row(label, verdicts))
    return rows


def _shared(kind, memo, arch, compute, progress, extra=None):
    """``memo[arch]``, enumerated once for all callers that ask meanwhile (``discovery.once``)
    and read from or written to the on-disk cache under the key of ``arch`` with ``extra``.

    A CoverageError is every waiting caller's answer too. An enumeration during which the
    library-free guard refused a read ends in one (``discovery.unrefused``): a probe turns the
    refusal into a verdict, and such rows are neither kept nor cached."""
    from . import discovery

    def produce():
        def clean():
            if CACHE_READ_ONLY and progress and _cache_dir() is not None:
                progress(f"the cache that is only read holds no {kind} of {arch}: probing")
            return discovery.unrefused(compute, f"{kind} of {arch}")

        return _cached(kind, arch, clean, extra)

    return discovery.once(kind, memo, arch, produce, progress, CoverageError)


def matrix(arch, progress=None, workers=1):
    """The problem-type matrix of ``arch``: every candidate with its verdicts, in table order.

    ``workers`` above 1 probes in that many processes; the rows are the same for any count.
    It may be a function instead (``discovery.held``), called only if probes have to run."""

    def compute():
        from . import discovery

        with discovery.held(workers) as count:
            return _compute_matrix(arch, progress, count)

    return _shared("matrix", _MATRIX, arch, compute, progress)


def mx_matrix(arch, progress=None, workers=None):
    """The MX cases of ``arch`` with their staged verdicts (``mx.matrix``), probed once."""
    if arch not in _MX:
        _MX[arch] = mx_module().matrix(arch, progress=progress, workers=workers)
    return _MX[arch]


def variant_rows(arch, progress=None, workers=1):
    """The form rows of ``arch`` (``variants`` of its matrix), computed once for the owners
    registered now. ``workers``: as for ``matrix``."""
    owners = axes.providers()
    if _VARIANT_OWNERS.get(arch, owners) != owners:
        _VARIANTS.pop(arch, None)  # listed for other owners

    def compute():
        from . import discovery

        if progress:
            progress(f"probing the forms of every served type on {arch}")
        rows = matrix(arch, progress, workers)
        with discovery.held(workers) as count:
            if count and count > 1:
                return variants(arch, rows, count, progress)
            return variants(arch, rows)

    rows = _shared("variants", _VARIANTS, arch, compute, progress, {"owners": owners})
    _VARIANT_OWNERS[arch] = owners
    return rows


# --- a prepared cache ------------------------------------------------------------------------


def _held(arch, labels):
    """``{name: (file, rows)}`` of what the cache directory holds of ``arch`` for a later
    process to read: ``matrix``, ``variants`` (of the owners registered now) and ``mx
    <label>`` for each of ``labels``. ``rows`` is None for an entry that is not there or
    that a reader would not use."""
    directory, key = _cache_dir(), _cache_key(arch)
    found = {}
    for kind, extra in (("matrix", {}), ("variants", {"owners": axes.providers()})):
        full = dict(key, **extra)
        path = _cache_path(directory, kind, arch, full)
        found[kind] = (path, _cache_load(path, kind, full))
    mx = mx_module()
    for label in labels:
        found[f"mx {label}"] = (mx._cache_file(arch, label)[0], mx._load(arch, label))
    return found


def _read_back(probed, read):
    """Whether ``read``, an entry as a later process reads it, is ``probed``: equal in the
    cache's own encoding, where a tuple is no list, with every object's keys in one order."""
    try:
        return read is not None and json.dumps(_encode(read)) == json.dumps(_encode(probed))
    except TypeError:
        return False


def prepare(arch, workers=1, progress=None):
    """Probe ``arch`` into the cache directory for the builds that will read it: the matrix,
    the form rows and the MX cases, each only if the cache does not hold it yet.

    Returns ``{"arch", "directory", "entries", "complete"}``. An entry is ``{"name", "file",
    "rows", "state"}``; its state is ``kept`` (the cache held it), ``written``, ``missing``
    (nothing a build would use is there: rows that do not survive the encoding, a tool
    failure among the MX cases, a directory that cannot be written) or ``differs`` (what
    read back was not what was probed: the file is removed). ``complete``: every entry reads
    back as it was probed, so a build that reads this cache probes none of them and plans
    from the same rows. ``workers``: as for ``matrix``. What this process already held in
    memory is not probed again and not written.

    CoverageError without a cache directory this process may write, without a key for
    ``arch``, and when the guard active here refused a read meanwhile: a probe turns a
    refusal into a verdict, so no entry this call wrote is kept then.
    """
    from . import guard as guard_module
    from .provenance import sha256_file

    directory = _cache_dir()
    if directory is None or CACHE_READ_ONLY:
        raise CoverageError("prepare needs a cache directory that this process may write")
    if _cache_key(arch) is None:
        raise CoverageError(
            f"no cache key for {arch}: the generator, the Kintsugi sources or the scorer "
            "module cannot be read"
        )

    def files():
        try:
            return {path.name: sha256_file(path) for path in sorted(directory.glob("*.json"))}
        except OSError:
            return {}

    def drop(name):
        try:
            (directory / name).unlink()
        except OSError:
            pass

    active = guard_module.active()
    clean = len(active.violations) if active is not None else 0
    before = files()
    try:
        probed = {"matrix": matrix(arch, progress, workers)}
        probed["variants"] = variant_rows(arch, progress, workers)
        for label, found in mx_matrix(arch, progress, workers).items():
            probed[f"mx {label}"] = found
    finally:
        refused = active.violations[clean:] if active is not None else []
        if refused:
            for name, sha256 in files().items():
                if before.get(name) != sha256:
                    drop(name)
    if refused:
        raise CoverageError(
            f"the library-free guard refused a read while {arch} was probed "
            f"({refused[0].get('path')}): no entry of this call is kept"
        )
    held, after = _held(arch, [name[3:] for name in probed if name.startswith("mx ")]), files()
    entries = []
    for name, rows in probed.items():
        path, read = held[name]
        if read is None:
            state = "missing"
        elif not _read_back(rows, read):
            state = "differs"
            drop(path.name)  # no build may plan from rows that were not probed
        elif path.name in before and before[path.name] == after.get(path.name):
            state = "kept"
        else:
            state = "written"
        count = len(rows[0] if name.startswith("mx ") else rows)
        entries.append({"name": name, "file": path.name, "rows": count, "state": state})
    return {
        "arch": arch,
        "directory": str(directory),
        "entries": entries,
        "complete": all(entry["state"] in ("kept", "written") for entry in entries),
    }


# --- jobs ----------------------------------------------------------------------------------


def load_job(record, job_dir=None):
    """``(libraries, scope, out_dir, notes)`` of a zero-shot job record; JobError if malformed.

    ``scope`` is None for an architecture-wide job, else its requested labels. Schema 1 labels
    are translated to problem types (``LEGACY_LABELS``); schema 1 has no scope, so it is gated
    against the whole architecture. The job's MX libraries (``mx_libraries``: rows that name
    their ``mx`` case) follow the base ones.
    """
    job = record.get("result", record) if isinstance(record, dict) else None
    if not isinstance(job, dict) or job.get("source") != "zero-shot":
        raise JobError("not a zero-shot job record")
    schema = job.get("schema")
    if schema not in JOB_SCHEMAS:
        raise JobError(f"unknown job schema {schema!r}; expected one of {JOB_SCHEMAS}")
    libraries = job.get("libraries")
    extra = job.get("mx_libraries") or []
    if not isinstance(libraries, list) or not all(
        isinstance(r, dict) and isinstance(r.get("type"), str) and isinstance(r.get("layout"), str)
        for r in [*libraries, *(extra if isinstance(extra, list) else [None])]
    ):
        raise JobError("'libraries' must be a list of {type, layout, outcome, logic_file} records")
    if not all(isinstance(r.get("mx"), str) for r in extra) or any(r.get("mx") for r in libraries):
        raise JobError("'mx_libraries' rows name their MX case; 'libraries' rows name none")
    notes = []
    if schema == JOB_SCHEMAS[0]:
        unknown = sorted({r["type"] for r in libraries} - set(LEGACY_LABELS))
        if unknown:
            raise JobError(f"schema 1 labels without a translation: {unknown}")
        libraries = [dict(r, type=LEGACY_LABELS[r["type"]]) for r in libraries]
        extra = []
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
    return libraries + list(extra), scope, out_dir, notes


def job_forms(record):
    """The ``form_selection`` a job record's scope names, or None."""
    job = record.get("result", record) if isinstance(record, dict) else None
    scope = job.get("scope") if isinstance(job, dict) else None
    return form_selection(scope.get("variants")) if isinstance(scope, dict) else None


def job_mx_cases(record):
    """The MX restriction a job record's scope names (``mx.scope_cases``), or None; JobError
    if it is not two lists of case ids, or not the one its effective request records."""
    absent = object()  # a key that is there and null is not a key that is not there
    job = record.get("result", record) if isinstance(record, dict) else None
    scope = job.get("scope") if isinstance(job, dict) else None
    found = scope.get("mx_cases", absent) if isinstance(scope, dict) else absent
    stated = isinstance(job, dict) and "effective_request" in job
    effective = job["effective_request"] if stated else None
    if stated and not isinstance(effective, dict):
        raise JobError("effective_request must be an object")
    # A job built from a request records the restriction in both, or in neither.
    if stated and effective.get("mx_cases", absent) != found:
        raise JobError("scope.mx_cases is not the effective request's mx_cases")
    if found is absent:
        return None
    if (
        not isinstance(found, dict)
        or set(found) != {"required", "excluded"}
        or not all(isinstance(names, list) for names in found.values())
        or not all(isinstance(name, str) for names in found.values() for name in names)
    ):
        raise JobError("scope.mx_cases must be {required: [case ids], excluded: [case ids]}")
    return found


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


def _attached(arch, label, layout, attached, requested):
    """``(fields, why)``: the always-on fields a library record claims, each of a pattern the
    job requested and with the value the target's shipped evidence gives that pattern for
    the library's types; ``why`` names the first that is not."""
    from . import always_on
    from . import oracle as oracle_module

    if not attached:
        return {}, None
    try:
        request = axes.state(oracle_module.problem_type(label, layout, False))
    except (KeyError, ValueError) as error:
        return {}, f"unknown problem type {label}: {error}"
    requested = [name for name in always_on.PATTERNS if name in (requested or ())]
    planned = always_on.plan(arch, always_on.type_key(request), requested)
    allowed = {f: v for fields in planned["fields"].values() for f, v in fields.items()}
    for name, value in attached.items():
        pattern = next((p for p, fields in always_on.PATTERNS.items() if name in fields), None)
        if pattern is None:
            return {}, f"{name} is not a field an always-on pattern sets"
        if pattern not in requested:
            return {}, f"{name} attached but not requested by the job's always_on"
        if name not in allowed or allowed[name] != value:
            why = planned["refused"].get(pattern) or f"shipped evidence sets {planned['fields']}"
            return {}, f"{name}={value!r} attached against the evidence: {why}"
    return dict(attached), None


def artifact_problem(arch, label, layout, path, out_dir, attached=None, requested=()):
    """None if ``path`` is a logic file in ``out_dir`` of (arch, label, layout), else why not.

    The header must read, to TensileLite, as the problem type of the label and layout in
    every key (``axes.header_problem``); ``label`` may name a form. ``attached``: the
    ProblemType fields an always-on post-selection pass wrote on the library. Each must be a
    field of a pattern the job ``requested``, with the value the target's shipped evidence
    carries for the library's types (``_attached``); scaling there is then the type's
    epilogue, not a scaled form."""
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
    try:
        fields, why = _attached(arch, label, layout, attached, requested)
        if why:
            return f"logic file {path.name}: {why}"[:300]
        wrong = axes.header_problem(label, layout, ptype, fields)
    except axes.Unclassified as error:
        return str(error)[:300]
    if found_arch != arch or wrong:
        return f"logic file {path.name} is not {arch} {label} {layout}: arch {found_arch}, {wrong}"[
            :300
        ]
    return None


# --- parses made beside a loop -------------------------------------------------------------
#
# The gate and the freeze of a job spend nearly all their time parsing the libraries' logic
# files, one after the other: each of those loops reads a file and parses what it read. In
# a build of the driver's command line (``beside``, ``checking``) such a loop reads up to a
# bounded number of items ahead of the item it judges (``window``), and what it read for
# each is parsed meanwhile by a check process. Every file is read by the loop itself, as
# often and in the order it always was; every item is judged in its turn, with the parse of
# what was read for it; an error of a read is raised at its item's turn and nothing is read
# after it. Anywhere else the loops are the statements they always were.

# What a loop reads itself before check processes are asked of a budget: they take about
# as long to start as that much parsing takes (a logic file of a real library is larger).
POOLED_BYTES = 1 << 18
# The first Python whose process pool cannot wait for ever on what it was sending a process
# that died; on an older one no check process is started.
POOLED_PYTHON = (3, 12)
# Frames of recursion kept back from a check process: its parse has no more depth than the
# loop has left where its body would parse the same data itself, a few frames from where
# the data is handed out and the parse taken.
RESERVE = 32
# What a pipe usually holds. A pool is started only where a new pipe holds that much and
# what a new process is sent at its start (the interpreter's path and arguments) takes less
# than half of it: that is written to a pipe before the process can be known to read it.
PIPE_BYTES = 1 << 16
# What a process's last message to its pool takes in the pool's pipe, at most. A pool has no
# more processes than the smallest pipe (one page) holds such messages: none waits to send
# its own while the pool waits for it to exit.
EXIT_BYTES = 32
MOST = 4096 // EXIT_BYTES
_STATED = threading.local()  # ``beside``, ``checking`` and an open ``window`` of this thread


@contextlib.contextmanager
def beside():
    """Within the block, on this thread, a build may have the logic files of its gate and
    its freeze parsed beside those loops (``checking``). The driver's command line says so
    for its build; a build an MCP server runs does not, and parses in place."""
    before = getattr(_STATED, "beside", False)
    _STATED.beside = True
    try:
        yield
    finally:
        _STATED.beside = before


@contextlib.contextmanager
def checking(workers, cancelled=None):
    """Within the block, on this thread and where ``beside`` allows it: the check processes
    of a loop that reads ahead (``window``). ``workers``: how many (used at once), or a
    budget's ``slots`` (any ``claim(most)`` that returns such a claim): processes on the
    slots it grants, asked for once the loop has read ``POOLED_BYTES`` bytes or characters;
    None: none. ``cancelled``: the job's flag, read at each item; once it is true the
    processes are let go and every parse is made in place."""
    before = getattr(_STATED, "stated", None)
    allowed = workers is not None and getattr(_STATED, "beside", False)
    _STATED.stated = (workers, cancelled) if allowed else None
    try:
        yield
    finally:
        _STATED.stated = before


def stated():
    """Whether check processes are stated on this thread (``beside`` and ``checking``)."""
    return getattr(_STATED, "stated", None) is not None


@contextlib.contextmanager
def window(parse, most):
    """Within the block: the ``_Window`` of a loop that reads ahead of the item it judges,
    for the generator that does the loop's reading. ``parse``: what the loop makes of the
    data it reads, a function of that data alone; ``most``: how many items it may read.

    The generator reads an item with the loop's own statements, tells the window what it
    read (``reading``, ``add``; an error of the read: ``hold``, after which it reads no
    more), yields ``next()`` while the window is ``full``, and at the end what is left. An
    item is ``(state, made)``: ``made`` is ``()``, and the loop's body parses the data
    itself, or ``(parse(data),)`` as a check process made it. The window holds one item
    without check processes, so the loop reads and judges item by item; with them (stated
    on this thread by ``checking``) one item per process, so the reading runs that far
    ahead, in the items' order.

    A check process (spawned, CPU only) is guarded with the rules of the guard active here
    while it parses, and what its guard checked comes back with the parse and is counted
    here; it opens no file of the job. Its parse is used only if it is the one this process
    would make: not if it raised, is not plain (``_plain``), was made by another parser
    (``_fingerprint``) or with more recursion depth than is left here, if its guard
    refused anything, if its process died or the job is cancelled. Leaving the block asks
    nothing more of the processes and waits for the parses being made; none is ended.
    """
    found = _Window(parse, most)
    try:
        yield found
    finally:
        found.close()


def _depth():
    """The number of frames on this thread's stack."""
    frame, depth = sys._getframe(), 0
    while frame is not None:
        frame, depth = frame.f_back, depth + 1
    return depth


def _pipe_bytes():
    """The bytes a new pipe of this process holds (4096 where that cannot be asked)."""
    import fcntl

    try:
        reader, writer = os.pipe()
    except OSError:
        return 0
    try:
        return fcntl.fcntl(writer, fcntl.F_GETPIPE_SZ)
    except (AttributeError, OSError):
        return 4096
    finally:
        os.close(reader)
        os.close(writer)


class _Unverifiable(Exception):
    """Something of a YAML loader is not PyYAML's own: no parse is compared with it."""


_CODES = {}  # the id of a code object -> (the code object, the digest of what it does)


def _described(value, seen=(), native=False):
    """``value``, a part of a YAML loader, as text that is the same in every process that
    has the same part, in its order; ``_Unverifiable`` for what cannot be told apart that
    way: a function that is not a function of a PyYAML module (with that module's names,
    and with what it closes over), a class that is not PyYAML's or a builtin, a container
    of another type than the builtin ones, an object of another kind. ``native``: ``value``
    is held by a class itself, where what the interpreter or libyaml provides is told by
    its name."""
    import types

    kind = type(value)
    if value is None or kind in (str, bytes, int, float, bool):
        return repr(value)
    if id(value) in seen:
        raise _Unverifiable(kind.__name__)
    seen = (*seen, id(value))
    if kind in (staticmethod, classmethod):
        return f"{kind.__name__} {_described(value.__func__, seen)}"
    if kind is types.FunctionType:
        module = sys.modules.get(value.__module__ or "")
        own = str(value.__module__).split(".")[0] == "yaml"
        if not own or module is None or value.__globals__ is not vars(module):
            raise _Unverifiable(value.__qualname__)
        code = value.__code__
        if id(code) not in _CODES:
            _CODES[id(code)] = code, hashlib.sha256(_coded(code).encode()).hexdigest()
        cells = tuple(cell.cell_contents for cell in value.__closure__ or ())
        bound = _described((value.__defaults__, value.__kwdefaults__, cells), seen)
        return f"function {value.__module__}.{value.__qualname__} {_CODES[id(code)][1]} {bound}"
    if kind in (list, tuple):
        return f"{kind.__name__} [{', '.join(_described(item, seen) for item in value)}]"
    if kind is dict:
        items = ((_described(key, seen), _described(item, seen)) for key, item in value.items())
        return f"dict [{', '.join(f'{key}: {item}' for key, item in items)}]"
    if kind in (set, frozenset):
        return f"{kind.__name__} {sorted(_described(item, seen) for item in value)}"
    if kind is re.Pattern:
        return f"pattern {value.pattern!r} {value.flags}"
    if isinstance(value, type):
        # A class of PyYAML or a builtin one, as its module holds it under its name.
        found = sys.modules.get(str(value.__module__))
        for name in str(value.__qualname__).split("."):
            found = getattr(found, name, None)
        if found is not value or str(value.__module__).split(".")[0] not in ("yaml", "builtins"):
            raise _Unverifiable(f"{value.__module__}.{value.__qualname__}")
        return f"class {value.__module__}.{value.__qualname__}"
    if kind is property:
        return f"property {_described((value.fget, value.fset, value.fdel), seen)}"
    provided = (
        types.BuiltinFunctionType,
        types.MethodDescriptorType,
        types.WrapperDescriptorType,
        types.GetSetDescriptorType,
        types.MemberDescriptorType,
        types.ClassMethodDescriptorType,
    )
    if native and (kind in provided or kind.__name__ in ("cython_function_or_method", "PyCapsule")):
        return f"native {kind.__name__} {getattr(value, '__name__', '')}"
    raise _Unverifiable(kind.__name__)


def _coded(code):
    """What a code object does, as text: its instructions, names and constants, with the
    code it nests."""
    consts = [
        (
            _coded(const)
            if hasattr(const, "co_code")
            else str(sorted(map(repr, const))) if isinstance(const, frozenset) else repr(const)
        )
        for const in code.co_consts
    ]
    names = code.co_names, code.co_varnames, code.co_freevars, code.co_argcount
    return f"{code.co_code.hex()} {names} {consts}"


def _parser():
    """What a parse depends on besides its data: the interpreter, its limit on the digits
    of an integer and its text mode, PyYAML and libyaml, ``yaml.load`` and
    ``yaml.safe_load``, and the safe loaders, each as every class it is made of holds it:
    the code of each function and each table with its entries, in their order.
    ``_Unverifiable`` for a loader that holds anything but PyYAML's own functions and
    classes and plain data, with the name of what it is. What a function of PyYAML finds
    under the names it uses is not told."""
    import yaml

    parts = [_described(yaml.load), _described(yaml.safe_load)]
    for loader in (yaml.SafeLoader, getattr(yaml, "CSafeLoader", None)):
        for owner in loader.__mro__[:-1] if loader is not None else ():
            parts.append(_described(owner))
            for name, value in vars(owner).items():
                try:
                    parts.append(f"{name} {_described(value, native=True)}")
                except _Unverifiable as error:
                    raise _Unverifiable(f"{owner.__qualname__}.{name}: {error}") from None
        parts.append("-")
    native = getattr(sys.modules.get("yaml._yaml"), "get_version_string", None)
    digits = getattr(sys, "get_int_max_str_digits", None)
    return (
        sys.version,
        sys.flags.utf8_mode,
        digits() if digits else None,
        yaml.__version__,
        native() if native else None,
        hashlib.sha256("\n".join(parts).encode()).hexdigest(),
    )


def _fingerprint():
    """``_parser()``, or None where the parser cannot be told. A parse made under another
    fingerprint, or under none, is not used."""
    try:
        return _parser()
    except Exception:  # noqa: BLE001 - what cannot be inspected cannot be compared
        return None


def _plain(value):
    """Whether pickling gives ``value`` back as it is, to every reader: lists, tuples and
    dicts of text, bytes, integers, booleans, None and floats that are numbers, which
    pickle writes itself. A set comes back in another order, a NaN as another object, and
    anything else (a date) as whatever is registered to reduce it: such a parse is made in
    place."""
    scalars = (str, bytes, int, bool, type(None))
    seen, left = set(), [value]
    while left:
        item = left.pop()
        kind = type(item)
        if kind is float:
            if item != item:
                return False
        elif kind in (list, tuple, dict):
            if id(item) not in seen:
                seen.add(id(item))
                left.extend(item)
                if kind is dict:
                    left.extend(item.values())
        elif kind not in scalars:
            return False
    return True


def _begin():
    """A check process's first call: CPU only, one thread for each math library, and ended
    by the signal a pool ends its processes with, whatever this process inherited."""
    import signal

    from . import budget

    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    os.environ.setdefault("HIP_VISIBLE_DEVICES", "-1")
    budget.limit_threads()


def _answer(rules, parse, data, room):
    """In a check process: ``(answer, audit)`` of one parse. ``answer`` is ``(fingerprint,
    pickled parse)`` of ``data``, parsed with at most ``room`` frames of recursion, or None:
    this process's parser cannot be told or is another one after the parse than before it
    (``_fingerprint``), or the parse raised or is not plain (``_plain``), and the loop
    parses in place. ``audit`` is what this process's guard, on for the parse under
    ``rules``, checked meanwhile."""
    import pickle

    from . import guard

    active = guard.LibraryFree.recorded(*rules) if rules else guard.LibraryFree()
    answer, limit = None, sys.getrecursionlimit()
    with active:
        try:
            before = _fingerprint()
            if before is not None:
                sys.setrecursionlimit(_depth() + room)
                try:
                    value = parse(data)
                finally:
                    sys.setrecursionlimit(limit)
                if _fingerprint() == before and _plain(value):
                    answer = before, pickle.dumps(value)
        except (Exception, SystemExit):  # noqa: BLE001 - raised where the loop parses
            answer = None
    audit = {
        "pid": os.getpid(),
        "events": active.events,
        "paths": sorted(active.accessed),
        "violations": list(active.violations),
    }
    return answer, audit


def _nothing():
    """In a check process: nothing. Handing it out makes the pool look at its processes."""


def _sent_at_start():
    """The bytes of the interpreter's path and arguments, which every new process is sent
    when it starts."""
    return sum(len(os.fsencode(os.fspath(item))) for item in (*sys.path, *sys.argv))


class _Window:
    """What a loop has read and not yet judged, in its order, and the check processes that
    parse it meanwhile on the slots stated on this thread (``window``)."""

    def __init__(self, parse, most):
        workers, cancelled = getattr(_STATED, "stated", None) or (None, None)
        self.parse, self.workers, self.cancelled = parse, workers, cancelled
        self.left = most  # items the loop may still read
        self.nested = getattr(_STATED, "running", False)
        _STATED.running = True
        self.items = collections.deque()  # (state, future, error) of the items read
        self.read = 0  # bytes or characters the loop has read so far
        # Processes are asked for once; never by a loop inside a loop, or with none stated.
        self.asked = workers is None or self.nested
        self.over = False  # the job is cancelled or a process died: nothing more is taken
        self.pool, self.count = None, 0  # the processes, while parses are made beside
        self.guard, self.rules = None, None  # the guard active here, and its rules
        self.held = contextlib.ExitStack()  # the budget's claim
        self.pending = {}  # future -> (room, fingerprint) of its parse (None: nothing to do)
        self.answers = {}  # future -> (room, fingerprint, answer's fingerprint, pickled parse)
        self.started = {}  # pid -> process, of the processes that are in the session's audit

    def __len__(self):
        return len(self.items)

    def pooled(self):
        """Whether what the loop reads now is parsed beside it: check processes run, and
        this process's parser can be told (``_fingerprint``), so a parse can be taken."""
        return self.pool is not None and not self.stopped() and _fingerprint() is not None

    def full(self):
        """Whether the oldest item is to be judged before another is read."""
        return len(self.items) >= (self.count if self.pool is not None else 1)

    def reading(self, size):
        """The loop reads ``size`` bytes or characters for its next item. Check processes
        are asked for once it has read ``POOLED_BYTES`` (a stated count: at once)."""
        self.read += size
        if not callable(self.workers) or self.read >= POOLED_BYTES:
            self.ask()

    def ask(self):
        """Ask for the check processes now, if they have not been asked for."""
        if not self.asked:
            self.asked = True
            if not self.stopped():
                self.start()

    def add(self, state, data=None):
        """The loop has read an item: ``state`` for its judgement, and ``data``, what a
        check process parses of it meanwhile (None: nothing)."""
        self.left -= 1
        self.items.append((state, self.hand(data), None))

    def hold(self, error):
        """A read failed: ``error`` is raised when its item's turn comes."""
        self.items.append((None, None, error))

    def next(self):
        """``(state, made)`` of the oldest item read; an error held for it is raised."""
        state, future, error = self.items.popleft()
        if error is not None:
            raise error
        return state, self.made(future)

    def start(self):
        """Claim slots and start the processes. A claim that fails is raised; a host that
        cannot give what a pool needs leaves the loop without one."""
        import multiprocessing
        from concurrent.futures import ProcessPoolExecutor

        from . import guard

        most = self.left
        fits = _pipe_bytes() >= PIPE_BYTES and _sent_at_start() < PIPE_BYTES // 2
        if most < 2 or sys.version_info < POOLED_PYTHON or not fits:
            return
        workers = self.workers
        if callable(workers):
            workers = self.held.enter_context(workers(min(most, MOST)))
        count = min(int(workers or 0), most, MOST)
        if count > 1 and not self.stopped():  # the job may be cancelled while a claim waits
            active = guard.active()
            try:
                self.pool = ProcessPoolExecutor(
                    max_workers=count,
                    mp_context=multiprocessing.get_context("spawn"),
                    initializer=_begin,
                )
            except Exception:  # noqa: BLE001 - the host cannot give what a pool needs
                self.pool = None
            else:
                self.count, self.guard = count, active
                self.rules = (active.denied, active.allowed) if active is not None else None
        if self.pool is None:
            self.held.close()

    def stopped(self):
        """Whether nothing more is handed out or taken: a process died, or the job's flag
        is set, on which the processes are let go."""
        if not self.over and self.cancelled is not None and self.cancelled():
            self.over = True
            self.end()
        return self.over

    def hand(self, data):
        """Hand ``data`` to a check process: the future of its parse, or None (the loop's
        body parses it in place)."""
        if data is None or self.pool is None or self.stopped():
            return None
        room, parser = sys.getrecursionlimit() - _depth() - RESERVE, _fingerprint()
        if room < 1 or parser is None:
            return None
        try:
            future = self.pool.submit(_answer, self.rules, self.parse, data, room)
        except Exception as error:  # noqa: BLE001 - no process could start, or one died
            self.fail(error)
            return None
        self.pending[future] = room, parser
        self.note()
        return future

    def note(self):
        """Have every process the pool has started in the session's audit: not complete,
        until the pool has ended in order and the process with it."""
        for pid, process in dict(getattr(self.pool, "_processes", None) or {}).items():
            if pid not in self.started:
                self.started[pid] = process
                if self.guard is not None:
                    self.guard.absorb(pid, 0, [], [], complete=False)

    def audited(self, future):
        """Count what the guard of a parse that is done checked; its answer, or None."""
        answer, audit = future.result()
        if self.guard is not None:
            self.guard.absorb(**audit)
        return None if audit["violations"] else answer

    def collect(self):
        """Keep the answers of the parses that are done, each with its process's audit."""
        from concurrent.futures.process import BrokenProcessPool

        for future in [future for future in self.pending if future.done()]:
            if self.pool is None:
                return
            if not future.cancelled() and isinstance(future.exception(), BrokenProcessPool):
                self.fail(future.exception())
                return
            asked = self.pending.pop(future)
            if not future.cancelled() and future.exception() is None and asked is not None:
                answer = self.audited(future)
                if answer is not None:
                    self.answers[future] = (*asked, *answer)

    def poke(self):
        """Hand the pool nothing to do, unless that is under way: it looks at its processes
        only when something reaches it, and may not be watching the one it started last."""
        if None in self.pending.values():
            return
        try:
            self.pending[self.pool.submit(_nothing)] = None
        except Exception as error:  # noqa: BLE001 - a process died
            self.fail(error)
        else:
            self.note()

    def wait(self):
        """Wait up to a second for a parse being made, and collect what is done."""
        from concurrent.futures import FIRST_COMPLETED, wait

        if not wait(self.pending, 1.0, FIRST_COMPLETED).done:
            self.poke()
        self.collect()

    def made(self, future):
        """``(parse,)`` where a check process made the parse of ``future`` and it is the
        one this process would make now; else ``()``."""
        import pickle

        if future is None or self.stopped():
            return ()
        self.collect()
        while self.pool is not None and future in self.pending and not self.stopped():
            self.wait()
        answer = self.answers.pop(future, None)
        if answer is None or self.stopped():
            return ()
        room, parser, fingerprint, pickled = answer
        # The parser is the one it was when the data was handed out, in the check process
        # and here; ``RESERVE`` covers the frames from here to where the body would parse.
        if not parser == fingerprint == _fingerprint() or room > sys.getrecursionlimit() - _depth():
            return ()
        try:
            return (pickle.loads(pickled),)  # nosec B301 - made by a process of this loop
        except Exception:  # noqa: BLE001 - no parse here: it is made in place
            return ()

    def fail(self, error):
        """A process died, or none could start: nothing more is asked or taken of the
        pool. What the parses that are done checked is still counted; the processes stay
        not complete in the session's audit. What the pool's own end raises changes
        nothing for the loop."""
        pool, self.pool, self.over = self.pool, None, True
        for future, asked in self.pending.items():
            try:
                if asked is not None and future.done() and not future.cancelled():
                    if future.exception() is None:
                        self.audited(future)
            except Exception:  # noqa: BLE001 - nothing of it can be counted
                pass
        self.pending.clear()
        self.answers.clear()
        try:
            pool.shutdown(wait=True, cancel_futures=True)
        except Exception:  # noqa: BLE001 - the host is out of something
            pass
        finally:
            self.held.close()

    def end(self):
        """Let the processes go: ask nothing more of them, wait for the parses they are
        making, give the slots back. A process that has ended in order is then complete in
        the session's audit."""
        if self.pool is None:
            return
        for future in [future for future in self.pending if future.cancel()]:
            del self.pending[future]
        self.collect()
        while self.pool is not None and self.pending:
            self.wait()
        if self.over:  # a cancelled job takes nothing more
            self.answers.clear()
        if self.pool is None:  # a process died meanwhile: ``fail`` has ended the pool
            return
        pool, self.pool = self.pool, None
        try:
            pool.shutdown(wait=True)
            for pid, process in self.started.items():
                if self.guard is not None and process.exitcode == 0:
                    self.guard.absorb(pid, 0, [], [], complete=True)
        finally:
            self.held.close()

    def close(self):
        """The loop is left: its processes are let go and its slots given back."""
        _STATED.running = self.nested
        self.end()
        self.held.close()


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


def _missing_forms(rows, variant_list):
    """The ``{type, variant, layout, class}`` of every expected form (``axes.forms`` of each
    served layout of ``rows``) that ``variant_list`` has no verdict for."""
    table = candidates()
    have = {(row["type"], row["variant"]): row["layouts"] for row in variant_list}
    return [
        {"type": row["type"], "variant": form.name, "layout": layout, "class": form.cls}
        for row in rows
        if row["type"] in table
        for layout, verdict in row["layouts"].items()
        if verdict["status"] == "served"
        for form in axes.forms(row["type"], layout)
        if layout not in have.get((row["type"], form.name), ())
    ]


def _admitted(accepted):
    """``admitted(row, layout)``: the label of a library the gate accepted (``{(type, layout):
    logic file}``), of the form's own type and layout, that admits the form under the
    runtime's predicates, or None."""
    from . import oracle as oracle_module

    headers = accepted_headers(
        {"type": label, "layout": layout, "outcome": "accepted", "logic_file": logic}
        for (label, layout), logic in accepted.items()
    )

    def admitted(row, layout):
        candidates_ = headers.get((row["type"], layout))
        if not candidates_ or "label" not in row:
            return None
        try:
            request = axes.state(oracle_module.problem_type(row["label"], layout, False))
        except (KeyError, ValueError):
            return None
        return next((k for k, v in candidates_.items() if axes.admits(v, request)), None)

    return admitted


# Why what a row leaves out is listed as unverified when the row states no verdict on its
# floor as a job writes one: a row written before rows stated it, or one that holds
# something else in the place of the verdict or of its reasons.
UNJUDGED_FLOOR = (
    "size domain: the row states no verdict on its floor as a job writes one (floor_verified "
    "true and no floor_failures, or floor_failures as a list of reasons): what the floor "
    "leaves out is not established"
)


def _floor_reasons(lib):
    """None for a row that states its floor verified exactly as ``driver._summary`` writes
    it: ``floor_verified`` true and no ``floor_failures`` at all. Else why it is not: the
    row's failures where they are a list of reasons that is not empty, or that the row
    states no verdict."""
    if lib.get("floor_verified") is True and "floor_failures" not in lib:
        return None
    failures = lib.get("floor_failures")
    if type(failures) is list and failures and all(type(why) is str for why in failures):
        return failures
    return [UNJUDGED_FLOOR]


def no_kernel(libraries, verified=True):
    """Per accepted library of a job (its summary rows), the sizes the hipBLASLt API accepts
    and no kernel serves: what its size domain leaves out, each with the predicate every
    kernel TensileLite derives for the library fails there and the generator's reason.

    Only the libraries whose row states that the floor of the domain is verified are listed,
    in the one form ``driver._summary`` writes that (``_floor_reasons``): what they leave out
    is established. ``verified`` false lists every other library with such sizes instead,
    each with its ``reasons``: the row's ``floor_failures`` (a kernel derived below the
    floor, a published type the floor was not asked of, a record that does not vouch for the
    floor), or that the row states no verdict. What such a domain leaves out may have a
    kernel."""
    listed = []
    for lib in libraries:
        if lib.get("outcome") != "accepted" or not lib.get("no_kernel"):
            continue
        reasons = _floor_reasons(lib)
        if (reasons is None) == verified:
            listed.append(
                {
                    "type": lib.get("type"),
                    "layout": lib.get("layout"),
                    **({"mx": lib["mx"]} if lib.get("mx") else {}),
                    "sizes": lib["no_kernel"],
                    **({} if verified else {"reasons": reasons}),
                }
            )
    return listed


def report(
    arch,
    rows=None,
    libraries=None,
    types=None,
    out_dir=None,
    notes=(),
    variant_list=None,
    always_on=None,
    forms=None,
    mx_rows=None,
    mx_cases=None,
):
    """The coverage report of ``arch``; with a job's ``libraries``, the gate verdict too.

    ``types`` narrows the scope to some labels: its failing verdicts and required libraries are
    those of the scope, and ``architecture_complete`` still says whether the whole matrix is.
    With ``libraries``, ``out_dir`` is the job's directory: every accepted logic file must be
    in it and record its (arch, type, layout). ``variant_list`` (``variant_rows``) adds the
    forms: without it they are not probed and the architecture is not complete. ``forms``
    (``form_selection``) are those the job's scope names: each one with a kernel, of a type
    in scope, needs an accepted library that admits it. ``mx_rows`` (``mx_matrix``): the MX
    cases, which the report and the gate always include; probed here when omitted, as ``rows``
    are. ``mx_cases``: the MX restriction of the job's scope (``mx.scope_cases``); the cases
    it excludes are outside the gate, and the architecture is then not complete.
    """
    mx_rows = mx_matrix(arch) if mx_rows is None else mx_rows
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
        # A restriction that leaves MX cases out is a subset of the architecture too.
        "scope": (
            "architecture" if types is None and not (mx_cases or {}).get("excluded") else "subset"
        ),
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
    accepted, problems, outcomes = {}, {}, {}
    selection = form_selection(forms)
    if libraries is not None:
        for lib in libraries:
            if lib.get("outcome") != "accepted" or lib.get("mx"):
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
        outcomes.update(
            {
                (r.get("type"), r.get("layout")): r.get("outcome")
                for r in libraries
                if not r.get("mx")
            }
        )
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
        without = no_kernel(libraries)
        if without:  # information: a size TensileLite has no kernel for fails nothing
            result["no_kernel"] = without
        # Kept apart: a floor that is not verified establishes nothing. Its failed
        # certificate fails the job's verdict, not the gate: the pair has its library.
        unverified = no_kernel(libraries, verified=False)
        if unverified:
            result["no_kernel_unverified"] = unverified
    if "unclassified" in result["axes"]:
        reasons.append(result["axes"]["unclassified"])
    incomplete = [f"{v['status']}: {row['type']} {layout}" for row, layout, v in failing]
    incomplete += [
        result["axes"][k] for k in ("unclassified", "unavailable") if k in result["axes"]
    ]
    if variant_list is None:
        incomplete.append("forms not probed: ask for the variants")
        if selection:
            reasons.append("the job's scope names forms, and the forms were not probed")
    else:
        chosen = [v for v in variant_list if types is None or v["type"] in types]
        result["variants"] = {
            "scope": VARIANT_SCOPE,
            "combinations": axes.COMBINATIONS,
            "rows": chosen,
            **_variant_counts(chosen),
        }
        admitted = _admitted(accepted)
        if selection:
            wanted = [
                (row, layout)
                for row in chosen
                for layout, (status, _) in variant_pairs(row).items()
                if status == "scoped" and selected(selection, row)
            ]
            named = {row["class"] for row, _ in wanted} | {row["variant"] for row, _ in wanted}
            unsupported = [
                name for name in selection["classes"] + selection["forms"] if name not in named
            ]
            reasons += [
                f"requested form not supported by any type in scope: {name}" for name in unsupported
            ]
            result["forms"] = {"requested": selection, "required": len(wanted)}
            if libraries is not None:
                # The libraries that serve the forms: timed like the base ones.
                serving = {}
                for row, layout in wanted:
                    server = admitted(row, layout)
                    if server:
                        serving.setdefault((server, layout), []).append(row["label"])
                result["forms"]["libraries"] = [
                    {"type": label, "layout": layout, "serves": served}
                    for (label, layout), served in serving.items()
                ]
                result["covered"] += [
                    [label, layout]
                    for label, layout in serving
                    if [label, layout] not in result["covered"]
                ]
                missing = [
                    {
                        "type": row["label"],
                        "layout": layout,
                        "outcome": outcomes.get((row["label"], layout), "not built"),
                        **(
                            {"problem": problems[(row["label"], layout)]}
                            if (row["label"], layout) in problems
                            else {}
                        ),
                    }
                    for row, layout in wanted
                    if not admitted(row, layout)
                ]
                result["forms"].update(covered=len(wanted) - len(missing), uncovered=missing)
                reasons += [
                    f"uncovered form: {u['type']} {u['layout']}: "
                    + u.get("problem", f"{u['outcome']}; no accepted library admits it")
                    for u in missing
                ]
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
            + ("; a job builds the forms its variants name" if FORMS_BUILT else ""),
        }
        if unserved:
            incomplete.append(f"{len(unserved)} supported forms without a library")
        # The rows are evidence only if they are every expected form, each with a reason.
        triples = [
            ({"type": row["type"], "variant": row["variant"], "layout": layout}, *verdict)
            for row in variant_list
            for layout, verdict in variant_pairs(row).items()
        ]
        classes = {(row["type"], row["variant"]): row.get("class") for row in variant_list}
        try:
            missing = _missing_forms(rows, variant_list)
            for item in missing:
                classes[(item["type"], item["variant"])] = item.pop("class")
        except (ImportError, axes.Unclassified) as error:
            missing = []
            incomplete.append(f"forms not reconciled with the classification: {error}"[:300])
            if selection:
                reasons.append("the job's forms were not reconciled with the classification")
        for name, found, why in (
            ("missing", missing, "expected forms without a probe verdict"),
            (
                "unreasoned",
                [item for item, _, reason in triples if not reason],
                "form verdicts without a reason",
            ),
            (
                "unresolved",
                [item for item, status, _ in triples if status == "unresolved"],
                "forms unresolved: no kernel assembled in the probe's search and nothing "
                "refused them",
            ),
        ):
            result["variants"][name] = {"count": len(found), "examples": found[:20]}
            if found:
                incomplete.append(f"{len(found)} {why}")
            if selection:
                # The job's own forms: without a verdict or a reason there is no evidence
                # that the job built what it could; an unresolved one is reported.
                mine = [
                    item
                    for item in found
                    if (types is None or item["type"] in types)
                    and (
                        selection["all"]
                        or item["variant"] in selection["forms"]
                        or classes.get((item["type"], item["variant"])) in selection["classes"]
                    )
                ]
                result["forms"][name] = len(mine)
                if mine and name != "unresolved":
                    shown = ", ".join(f"{i['type']}+{i['variant']} {i['layout']}" for i in mine[:3])
                    reasons.append(f"{len(mine)} selected {why}: {shown}"[:400])
    result["mx"] = mx_module().section(
        arch, mx_rows, libraries, types, out_dir, always_on, cases=mx_cases
    )
    reasons += result["mx"].pop("reasons")
    if mx_cases is not None:
        # A recorded restriction is the job's only if it is that of the cases gated now.
        try:
            mx_module().scope_cases(mx_rows, types, mx_cases)
        except ValueError as error:
            reasons.append(
                f"MX scope: the job's recorded MX cases are not those of the MX matrix: {error}"
            )
        excluded = mx_cases.get("excluded") if isinstance(mx_cases, dict) else None
        incomplete.append(
            f"the job's scope restricts its MX cases ({len(excluded or ())} excluded)"
        )
    if not result["mx"]["complete"]:
        failing = sum(result["mx"]["counts"][status] for status in FAILING)
        incomplete.append(f"{failing} MX cases are gaps, inconclusive or errors (see mx)")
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
    if "forms" in result:
        result["counts"]["required_forms"] = result["forms"]["required"]
        if "uncovered" in result["forms"]:
            result["counts"]["covered_forms"] = result["forms"]["covered"]
            result["counts"]["uncovered_forms"] = len(result["forms"]["uncovered"])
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
    parser.add_argument(
        "--workers", type=int, default=1, help="processes probing the types and the forms"
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="print every verdict")
    parser.add_argument(
        "--coverage-cache", metavar="DIR", help=f"cache the probed matrix here (env {CACHE_ENV})"
    )
    args = parser.parse_args(argv)
    if args.coverage_cache:
        set_cache_dir(args.coverage_cache)
    libraries = scope = out_dir = forms = mx_cases = None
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
            forms = job_forms(record)
            mx_cases = job_mx_cases(record)
        probed = args.variants or forms
        matrix(args.arch, workers=args.workers)  # memoized for the report and the listing
        result = report(
            args.arch,
            libraries=libraries,
            types=scope,
            out_dir=out_dir,
            notes=notes,
            variant_list=variant_rows(args.arch, workers=args.workers) if probed else None,
            forms=forms,
            always_on=job.get("always_on") if args.job else None,
            mx_cases=mx_cases,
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
    if "mx" in result:
        print("  MX: " + ", ".join(f"{k} {v}" for k, v in result["mx"]["counts"].items()))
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


def _mx_forms(label, layout):
    """The forms the MX stage report hands to the generic form probe (``mx.forms``)."""
    return mx_module().forms(label, layout)


axes.register_owner("mx", _mx_forms)


if __name__ == "__main__":
    # Run the importable module, not this copy of it: discovery and its probe processes use
    # that one, and its preflight answer and error types must be the ones they see.
    from kintsugi.advisor.zeroshot import coverage as importable

    sys.exit(importable.main())
