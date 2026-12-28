# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""MX block scaling and 4-/6-bit inputs: the catalog, the staged verdicts, generation, the gate.

The catalog tests pin ``mx`` to its sources (TensileLite's validators and tables, the hipBLASLt
API). The staged verdicts and the generation need TensileLite's generator, the ROCm compiler
for gfx950 and gfx1250, and origami-score. CPU only.
"""

import json
import re
from concurrent.futures import Future
from pathlib import Path

import pytest
from kintsugi.advisor.zeroshot import coverage, driver, freeze, mx, provenance, scoring

from . import zeroshot_fakes as fakes
from .advisor_cases import needs_generator
from .test_zeroshot import needs_scorer

HIPBLASLT = Path(__file__).resolve().parents[3]
GENERATOR = HIPBLASLT / "tensilelite/tensilelite"
PRE, PACKED, TILE = "BLK32_UE8M0_32_8_EXT", "VEC32_UE8M0", "BLK32_UE8M0_128_4_EXT"
F8 = "f8->bf16/f32"


def case(label, layout, scale_a=None, scale_b=None, store_a="column", store_b="column"):
    return mx.Case(label, layout, scale_a, scale_b, store_a, store_b)


@pytest.fixture(scope="module")
def ready():
    """Skip the tests of an architecture the local ROCm compiler cannot assemble for."""
    seen = {}

    def check(arch):
        if arch not in seen:
            try:
                coverage.preflight(arch)
                seen[arch] = None
            except coverage.CoverageError as error:
                seen[arch] = str(error)
        if seen[arch]:
            pytest.skip(f"no {arch} toolchain here: {seen[arch]}")

    return check


# --- the catalog is its sources ---------------------------------------------------------------


def test_api_tables_are_the_hipblaslt_sources():
    assert mx.api_tables(HIPBLASLT) == mx.API
    read = {name: (HIPBLASLT / path).read_text() for name, path in mx.SOURCES.items()}
    for rule, (source, quotes) in mx.API_RULES.items():
        for quote in quotes:
            assert quote in read[source], (rule, quote)


def test_no_api_validator_ties_a_narrow_input_to_a_block_scale():
    """The evidence of ``api`` for plain 4- and 6-bit requests: the library's only use of the
    narrow-type predicate checks batch offsets, and the scale-mode switch names no data type."""
    uses = []
    for path in (HIPBLASLT / "library/src").rglob("*"):
        if path.suffix in (".cpp", ".hpp", ".h") and "rocroller" not in path.parts:
            for line in path.read_text(errors="replace").splitlines():
                if "hip_datatype_is_mxtype(" in line and "constexpr" not in line:
                    uses.append(line.strip())
    assert uses and all("batch_offset_" in line for line in uses), uses
    host = (HIPBLASLT / mx.SOURCES["host"]).read_text()
    start = host.index("switch(prob.scaleAType)")
    switch = host[start : host.index("switch(prob.scaleBType)", start)]
    assert "a_type" not in switch and "HIP_R_" not in switch


@needs_generator
def test_every_public_scale_mode_is_an_mx_mode_or_says_why_not():
    classes = {name: mx.mode_class(name) for name in mx.API["modes"]}
    assert {name for name, kind in classes.items() if kind == "mx"} == set(mx.modes())
    assert len(set(classes.values())) == 4 and len(mx.modes()) == 9
    assert {row["scale"] for row in mx.modes().values()} == set(mx.scale_types())
    assert set(mx.API["mx"]) == set(mx.API["needs"])
    # A scale mode the bench cannot request would leave the launch stage without a command.
    assert set(mx.API["mx"]) <= set(mx.API["bench"])


@needs_generator
def test_catalog_is_complete_against_the_generator():
    from tensilelite.Common.DataType import DataType
    from tensilelite.Common.ValidParameters import validParameters
    from tensilelite.Contractions import MX_SCALE_FORMAT_IDS
    from tensilelite.SolutionStructs.Validators import MXScaleFormat as validator

    assert set(mx.matrix_types()) == {DataType(v).toChar() for v in validator._MX_ALL}
    inputs = {t for row in coverage.candidates().values() for t in row["key"][:2]}
    axes = mx.axes()
    # Every input type of the typed-GEMM table is an MX matrix class or excluded with a reason.
    assert inputs == (set(mx.matrix_types()) & inputs) | set(axes["operand_types"]["excluded"])
    assert set(coverage.FAMILY_CAPS) <= set(mx.matrix_types())
    assert set(mx.matrix_types()) <= set(mx.hip_types())  # the API can name each of them
    formats = mx.scale_formats()
    assert list(formats) == validParameters["MXScaleFormat"][1:] and formats == MX_SCALE_FORMAT_IDS
    # Every layout a kernel can declare answers some scale mode: a new one must be classified.
    assert {f for need in mx.API["layouts"].values() for f in need} == set(formats)
    assert set(axes["scale_modes"]["excluded"]) | set(mx.modes()) == set(mx.API["modes"])
    assert axes["free_block"]["values"] == [1] and axes["block_sizes"] == [16, 32, 128]


@needs_generator
def test_rules_and_refusals_quote_the_generator():
    for rule in mx.RULES:
        assert rule.quote in (GENERATOR / rule.source).read_text(), rule.name
    for pattern, kind, source, quote in mx.REFUSALS:
        assert kind in mx.KINDS and quote in (GENERATOR / source).read_text(), pattern
        assert mx._generator_line(source, quote).startswith(f"{source}:"), pattern


@needs_generator
def test_cases_are_the_whole_product_and_round_trip():
    scales = len(mx.modes()) + 1
    wide = list(mx.cases(only=(F8,)))
    narrow = list(mx.cases(only=("fp4->f32/f32",)))
    # 4 layouts x scale pairs x 2 storages per operand; unscaled is a case for narrow types only.
    assert len(wide) == 4 * (scales**2 - 1) * 4 and len(narrow) == 4 * scales**2 * 4
    assert all(mx.parse_id(mx.case_id(c)) == c for c in wide + narrow)
    assert len(mx.labels()) == sum(
        set(row["key"][:2]) <= set(mx.matrix_types()) for row in coverage.candidates().values()
    )
    assert mx.storages("F6")[1] == "tiled" and mx.storages("F4")[1] == "swizzled"
    with pytest.raises(ValueError, match="not an MX case"):
        mx.parse_id("f8->bf16/f32 TN nonsense+none column/column")


# --- stage 1: API and backend routing ---------------------------------------------------------


@needs_generator
@pytest.mark.parametrize(
    "arch, wanted, status, words",
    [
        ("gfx950", case(F8, "TN", PRE, PRE), "pass", "TensileLite library lookup"),
        ("gfx950", case("b8->f32/f32", "TN", PRE, PRE), "conditional", "rocRoller"),
        ("gfx950", case(F8, "TN", PACKED, PACKED), "conditional", "HIPBLASLT_USE_ROCROLLER=0"),
        ("gfx1250", case(F8, "TN", PACKED, PACKED), "pass", "TensileLite library lookup"),
        ("gfx1201", case(F8, "TN", PACKED, PACKED), "conditional", "no block-scaled kernel"),
        ("gfx950", case(F8, "TN", PACKED, PRE), "excluded", "rocblaslt_mx_scale_need_combine"),
        ("gfx950", case(F8, "NN", PRE, PRE, "swizzled"), "excluded", "op(A) = T"),
        ("gfx950", case(F8, "TT", PRE, PRE, "column", "swizzled"), "excluded", "op(B) = N"),
        ("gfx950", case("fp6->f32/f32", "TN", PRE, PRE, "tiled"), "excluded", "128x4"),
        ("gfx950", case("fp6->f32/f32", "TN", TILE, TILE), "excluded", "128x4"),
        ("gfx950", case("fp6->f32/f32", "TN", TILE, TILE, "tiled"), "pass", "TensileLite"),
        ("gfx950", case("fp4->f32/f32", "NN"), "pass", "no rule ties a 4- or 6-bit input"),
    ],
)
def test_api_stage_follows_the_hipblaslt_rules(arch, wanted, status, words):
    found = mx.api(arch, wanted)
    assert found["status"] == status and words in found["reason"], found
    assert found["source"].endswith((".hpp", ".cpp"))


# --- staged verdicts on gfx950 and gfx1250 ----------------------------------------------------


def stages(arch, wanted):
    found = mx.verdict(arch, wanted)
    assert list(found["stages"]) == list(mx.STAGES)
    return found, found["stages"]


@needs_generator
@needs_scorer
def test_gfx950_serves_preswizzled_e8_32_fp8_in_tn(ready):
    ready("gfx950")
    found, stage = stages("gfx950", case(F8, "TN", PRE, PRE))
    assert found["status"] == "served" and found["stage"] is None, found["reason"]
    assert all(stage[name]["status"] == "pass" for name in mx.STAGES[:-1])
    kernel = stage["generation"]["kernel"]
    assert kernel["scale_format"] == "HostPreSwizzle" and kernel["instruction"][2] == 128
    assert [r["rule"] for r in kernel["rules"]] == ["subtile", "no-split"]
    assert kernel["pins"] == {
        "MXScaleFormat": "HostPreSwizzle",
        "UseSubtileImpl": True,
        "GlobalSplitU": 1,
    }
    assert kernel["lattice"]["k"] == 32
    assert stage["launch"]["status"] == "not_run"
    assert "--scaleA 1001 --scaleB 1001" in stage["launch"]["command"]
    assert "--a_type f8_r" in stage["launch"]["command"]


@needs_generator
def test_gfx950_names_the_root_causes_the_old_probe_hid(ready):
    """'requires UseSubtileImpl' and 'Invalid MFMA configuration' were first fallback refusals:
    the subtile rule is met, and what remains is the real limit."""
    ready("gfx950")
    found, stage = stages("gfx950", case("fp6->f32/f32", "TN", PRE, PRE))
    generation = stage["generation"]
    assert found["status"] == "excluded" and found["stage"] == "generation"
    assert generation["kind"] == "writer"
    assert "Unsupported data types for MFMA instruction: A = F6, B = F6" in generation["reason"]
    assert generation["source"].startswith("Components/Subtile/Kernel.py:")
    tried = [a for a in generation["attempts"] if a["instruction"][2] == 128]
    assert "gfx950 MX requires UseSubtileImpl" in tried[0]["refusals"][0]
    assert tried[-1]["rules"] == ["subtile", "no-split"]  # every attempt is kept, repaired
    assert "UseSubtileImpl" not in generation["reason"].split("instruction:")[0]
    assert "Invalid MFMA" not in generation["reason"]
    # fp8 outside TN: the subtile path has no geometry for a free-dimension-contiguous operand.
    found, stage = stages("gfx950", case(F8, "NN", PRE, PRE))
    assert found["status"] == "excluded" and stage["generation"]["kind"] == "rule"
    assert "No TLU=1 subtile geometry for dtype F8" in found["reason"]


@needs_generator
def test_gfx950_packed_scales_and_handwritten_formats_are_excluded_with_evidence(ready):
    ready("gfx950")
    found, stage = stages("gfx950", case(F8, "TN", PACKED, PACKED))
    reason = stage["generation"]["reason"]
    # Packed scales need a NoSwizzle or InMemorySwizzle kernel: both were tried.
    assert found["status"] == "excluded" and found["stage"] == "generation"
    assert "NoSwizzle is not implemented for UseSubtileImpl=1" in reason
    assert "InMemorySwizzle: This arch does not support TDM" in reason
    assert {a["format"] for a in stage["generation"]["attempts"]} == {
        "NoSwizzle",
        "InMemorySwizzle",
    }
    found, stage = stages("gfx950", case("fp6->f32/f32", "TN", TILE, TILE, "tiled"))
    assert found["status"] == "excluded" and stage["generation"]["kind"] == "custom"
    assert "only implemented by handwritten" in found["reason"]
    assert re.fullmatch(
        r"SolutionStructs/Validators/MXScaleFormat\.py:\d+", stage["generation"]["source"]
    )
    found, _ = stages("gfx950", case(F8, "TN", "VEC128_UE8M0_EXT", "VEC128_UE8M0_EXT"))
    assert found["status"] == "excluded"


@needs_generator
def test_gfx950_plain_narrow_inputs_have_verdicts_not_guesses(ready):
    """A plain f8xfp4 kernel assembles; a plain fp4 one needs the subtile path's scaled
    instruction; a plain 6-bit one has no local read in the kernel writer."""
    ready("gfx950")
    found, stage = stages("gfx950", case("f8xfp4->f32/f32", "TN"))
    assert "no rule ties a 4- or 6-bit input" in stage["api"]["reason"]
    assert stage["generation"]["status"] == stage["assembly"]["status"] == "pass"
    assert found["status"] in ("gap", "served")
    if found["status"] == "gap":  # until the scorer binding represents 4-bit operands
        assert found["stage"] == "scoring" and "rank_latency returned" in found["reason"]
        assert stage["loader"]["status"] == stage["publication"]["status"] == "pass"
    found, stage = stages("gfx950", case("fp4->f32/f32", "NN"))
    assert stage["assembly"]["status"] == "pass"
    assert "subtile-instruction" in [r["rule"] for r in stage["generation"]["kernel"]["rules"]]
    found, stage = stages("gfx950", case("fp6->f32/f32", "NN"))
    assert found["status"] == "excluded" and stage["generation"]["kind"] == "writer"
    base = mx.base_probe("gfx950", "fp6->f32/f32", "NN")
    assert base["status"] == "excluded" and not base["served"] and base["stage"] == "generation"


@needs_generator
def test_gfx1250_generates_packed_forms_and_refuses_preswizzled(ready):
    ready("gfx1250")
    found, stage = stages("gfx1250", case(F8, "TN", PACKED, PACKED))
    kernel = stage["generation"]["kernel"]
    assert stage["api"]["status"] == "pass" and stage["api"]["backend"] == "tensilelite"
    assert kernel["scale_format"] == "InMemorySwizzle" and kernel["pins"]["TDMInst"] == 3
    assert stage["assembly"]["status"] == stage["loader"]["status"] == "pass"
    assert stage["publication"]["status"] == "pass"
    assert found["status"] in ("gap", "served")
    if found["status"] == "gap":  # until the scorer has a gfx1250 profile
        assert found["stage"] == "scoring"
    found, stage = stages("gfx1250", case(F8, "TN", PRE, PRE))
    assert found["status"] == "excluded" and "HostPreSwizzle" in found["reason"]
    found, stage = stages("gfx1250", case(F8, "TN", "VEC16_UE5M3_EXT", "VEC16_UE5M3_EXT"))
    assert found["status"] == "excluded"
    assert "matrix A class FP8 does not accept scale format E5M3" in found["reason"]
    # A tile-major operand with scales: the generator clamps the width its own rule asks for.
    found, stage = stages("gfx1250", case(F8, "NN", PACKED, PACKED))
    assert found["status"] == "excluded" and "still refused with" in found["reason"]


FORMS = [
    ("gfx950", case(F8, "TN", PRE, PRE)),
    ("gfx950", case("b8->f32/f32", "TN", PRE, PRE)),
    ("gfx950", case("f8xb8->f32/f32", "TN", PRE, PRE)),
    ("gfx950", case(F8, "TN", PRE, PRE, "swizzled", "swizzled")),
    ("gfx950", case("fp4->f32/f32", "TN", PRE, PRE)),
    ("gfx950", case("fp4->f32/f32", "NT", PRE, PRE)),
    ("gfx950", case("f8xfp4->f32/f32", "TN", PRE, PRE)),
    ("gfx1250", case(F8, "TN", PACKED, PACKED)),
    ("gfx1250", case(F8, "TN", "VEC16_UE8M0_EXT", "VEC16_UE8M0_EXT")),
    ("gfx1250", case(F8, "TN", "VEC128_UE8M0_EXT", "VEC128_UE8M0_EXT")),
    ("gfx1250", case("fp6->f32/f32", "TN", PACKED, PACKED)),
    ("gfx1250", case("fp4->f32/f32", "TN", "VEC16_UE5M3_EXT", "VEC16_UE5M3_EXT")),
    ("gfx1250", case("fp4->f32/f32", "TN", "VEC32_UE5M3_EXT", "VEC32_UE5M3_EXT")),
    ("gfx1250", case("fp4->f32/f32", "TN", "VEC16_UE4M3", "VEC16_UE4M3")),
    ("gfx1250", case("fp4->f32/f32", "TN", "VEC32_UE4M3_EXT", "VEC32_UE4M3_EXT")),
    ("gfx1250", case(F8, "TN", PACKED, None)),
]


@needs_generator
@needs_scorer
@pytest.mark.parametrize("arch, wanted", FORMS, ids=[f"{a} {mx.case_id(c)}" for a, c in FORMS])
def test_every_form_the_generator_supports_loads_and_passes_the_gate(arch, wanted, ready, tmp_path):
    """Each form's kernel loads through TensileLite's loader and passes the artifact gate. Where
    the scorer can rank it, the synthesis path builds its library (a small search); where it
    cannot, the case is a gap at the scoring stage and nothing else."""
    from kintsugi.advisor.zeroshot import synth

    ready(arch)
    found, stage = stages(arch, wanted)
    for name in ("generation", "assembly", "loader", "publication"):
        assert stage[name]["status"] == "pass", (name, stage[name])
    plan = mx.plan(arch, wanted)
    if plan is None:
        assert found["status"] == "gap" and found["stage"] == "scoring", found["reason"]
        return
    record = synth.synthesize(
        arch,
        wanted.label,
        wanted.layout,
        tmp_path,
        progress=lambda _m: None,
        targets={"hole_rounds": 0},
        generations=1,
        offspring=8,
        mx=plan,
    )
    assert record["outcome"] == "accepted", record.get("reason") or record["validation"]
    assert record["build_check"]["status"] == "accepted" and record["mx"]["case"] == plan["case"]
    assert record["certificate"]["uncovered"]["heldout"] == 0  # the sizes are on the lattice
    assert mx.artifact_problem(arch, wanted, record["logic_file"], tmp_path.resolve()) is None
    # The same file is no base library, and no library of another scale mode.
    base = coverage.artifact_problem(
        arch, wanted.label, wanted.layout, record["logic_file"], tmp_path.resolve()
    )
    assert "MXBlock" in base or "Swizzle" in base
    other = wanted._replace(scale_a=PACKED, scale_b=PACKED)
    if other != wanted and wanted.scale_b:
        assert mx.artifact_problem(arch, other, record["logic_file"], tmp_path.resolve())


# --- sizes --------------------------------------------------------------------------------------


def test_snap_moves_sizes_onto_the_lattice_without_repeating_one():
    shapes = [{"m": m, "n": 7, "k": k, "batch": 1} for m, k in ((5, 1), (5, 40), (5, 33), (64, 96))]
    seen = set()
    out = mx.snap(shapes, {"k": 32, "m": 32}, seen)
    assert [(s["m"], s["k"]) for s in out] == [(32, 32), (64, 96)]
    # A size already on the lattice is kept even when seen (a hole fed back to training).
    assert mx.snap([{"m": 64, "n": 7, "k": 96, "batch": 1}], {"k": 32, "m": 32}, seen)
    assert mx.snap([{"m": 60, "n": 7, "k": 96, "batch": 1}], {"k": 32, "m": 32}, seen) == []


# --- the artifact gate --------------------------------------------------------------------------


def write_mx(directory, arch, wanted, solutions=("HostPreSwizzle",), default="Auto", **override):
    """A logic file as Kintsugi writes it for an MX case, with one solution per layout given."""
    from tensilelite.Common.DataType import DataType

    a, b, d, c = coverage.candidates()[wanted.label]["key"][:4]
    ptype = dict(
        MacDataTypeA=DataType(a).value,
        MacDataTypeB=DataType(b).value,
        DataTypeA=DataType(a).value,
        DataTypeB=DataType(b).value,
        DestDataType=DataType(d).value,
        ComputeDataType=DataType(c).value,
        F32XdlMathOp=0,
        TransposeA=wanted.layout[0] != "N",
        TransposeB=wanted.layout[1] != "N",
        UseScaleAB="",
        UseScaleCD=False,
        **mx.artifact_fields(wanted),
    )
    ptype.update(override)
    ptype = {k: v for k, v in ptype.items() if v is not None}
    name = driver._tag(wanted.layout, {"case": mx.case_id(wanted)})
    path = Path(directory) / driver.slug(wanted.label) / f"{arch}_{name}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(f"  {k}: {json.dumps(v)}\n" for k, v in ptype.items())
    rows = "".join(
        "- {SolutionIndex: %d%s}\n" % (i, f", MXScaleFormat: {s}" if s else "")
        for i, s in enumerate(solutions)
    )
    path.write_text(
        f"ArchitectureName: {arch}\nProblemType:\n{body}"
        f"DefaultSolution: {{MXScaleFormat: {default}}}\nSolutions:\n{rows}"
    )
    return str(path)


@needs_generator
def test_gate_checks_mx_header_fields_and_every_solution_layout(tmp_path):
    from tensilelite.Common.DataType import DataType

    wanted = case(F8, "TN", PRE, PRE)
    root = tmp_path.resolve()

    def gate(**fields):
        return mx.artifact_problem(
            "gfx950", wanted, write_mx(root, "gfx950", wanted, **fields), root
        )

    assert gate() is None
    assert "MXBlockA" in gate(MXBlockA=16)
    assert "MXBlockB" in gate(MXBlockB=0)
    assert "DataTypeMXSA" in gate(DataTypeMXSA=DataType("E5M3").value)
    assert "DataTypeMXSB" in gate(DataTypeMXSB=None)  # an MX operand must name its scale type
    assert "MXBlockFreeA" in gate(MXBlockFreeA=128)
    assert "SwizzleTensorA" in gate(SwizzleTensorA=True)
    assert gate(MXBlockFreeA=None, SwizzleTensorA=None) is None  # omitted: TensileLite's defaults
    # Solution level: the header alone cannot tell a packed-scale kernel from a pre-swizzled one.
    assert "MXScaleFormat ['NoSwizzle']" in gate(solutions=("HostPreSwizzle", "NoSwizzle"))
    assert "MXScaleFormat ['Auto']" in gate(solutions=("HostPreSwizzle", None))
    assert gate(solutions=(None, None), default="HostPreSwizzle") is None
    assert "MXScaleFormat nothing" in gate(solutions=())
    packed = case(F8, "TN", PACKED, PACKED)
    assert mx.artifact_problem("gfx1250", packed, write_mx(root, "gfx1250", packed), root)
    logic = write_mx(root, "gfx1250", packed, solutions=("InMemorySwizzle",))
    assert mx.artifact_problem("gfx1250", packed, logic, root) is None
    swizzled = case(F8, "TN", PRE, PRE, "swizzled")
    assert "SwizzleTensorA" in mx.artifact_problem(
        "gfx950", swizzled, write_mx(root, "gfx950", wanted), root
    )
    # A base library still carries no MX block and no swizzled operand.
    base = coverage.artifact_problem("gfx950", F8, "TN", write_mx(root, "gfx950", wanted), root)
    assert "MXBlockA" in base and "MXBlockB" in base


def mx_row(wanted, status="served", stage=None, reason=""):
    kernel = {
        "instruction": [16, 16, 128, 1],
        "pins": {"UseSubtileImpl": True},
        "probe": {"wt0": 4},
        "lattice": {"m": 1, "n": 1, "k": 32},
    }
    passed = {"status": "pass", "reason": ""}
    return {
        "case": mx.case_id(wanted),
        "type": wanted.label,
        "layout": wanted.layout,
        "scale": [wanted.scale_a, wanted.scale_b],
        "storage": [wanted.store_a, wanted.store_b],
        "status": status,
        "stage": stage,
        "reason": reason,
        "stages": {
            "api": dict(passed, backend="tensilelite"),
            "generation": dict(passed, kernel=kernel),
            "scoring": {"status": "blocked", "reason": reason},
        },
    }


@needs_generator
def test_report_and_gate_include_the_mx_cases(tmp_path):
    served, blocked = case(F8, "TN", PRE, PRE), case("fp4->f32/f32", "TN", PRE, PRE)
    found = {
        F8: ([mx_row(served)], {"a swizzled A needs op(A) = T": 3}),
        "fp4->f32/f32": ([mx_row(blocked, "gap", "scoring", "scoring: no 4-bit type")], {}),
    }
    root = tmp_path.resolve()
    rows = [dict(fakes.row(F8), key=coverage.candidates()[F8]["key"])]
    from .test_coverage import every

    libraries = every(root, "gfx950", [F8])
    probe = coverage.report("gfx950", rows, mx_rows=found)
    assert probe["mx"]["counts"]["served"] == 1 and probe["mx"]["counts"]["gap"] == 1
    assert probe["mx"]["counts"]["api_refused"] == 3 and probe["mx"]["cases"] == 5
    # An architecture with an MX gap is not complete, whatever the base matrix says.
    assert not probe["architecture_complete"] and not probe["mx"]["complete"]
    assert any("MX fp4->f32/f32 TN" in why and "scoring" in why for why in probe["reasons"])
    # Scoped to fp8: the gap is out of scope, and the served MX case needs its library.
    gate = coverage.report("gfx950", rows, libraries, types=[F8], out_dir=root, mx_rows=found)
    assert not gate["passes"] and gate["mx"]["required"] == [mx.case_id(served)]
    assert gate["reasons"] == [f"uncovered: MX {mx.case_id(served)}"]
    built = dict(
        type=F8,
        layout="TN",
        mx=mx.case_id(served),
        outcome="accepted",
        logic_file=write_mx(root, "gfx950", served),
    )
    gate = coverage.report(
        "gfx950", rows, libraries + [built], types=[F8], out_dir=root, mx_rows=found
    )
    assert gate["passes"] and gate["mx"]["covered"] == [mx.case_id(served)]
    assert gate["covered"] == [[F8, layout] for layout in coverage.LAYOUTS]  # base pairs only
    wrong = dict(built, logic_file=write_mx(root, "gfx950", served, solutions=("NoSwizzle",)))
    gate = coverage.report(
        "gfx950", rows, libraries + [wrong], types=[F8], out_dir=root, mx_rows=found
    )
    assert not gate["passes"] and "MXScaleFormat" in gate["mx"]["uncovered"][0]["problem"]


@needs_generator
def test_a_job_builds_lists_gates_and_freezes_its_mx_libraries(tmp_path, monkeypatch):
    served = case(F8, "TN", PRE, PRE)
    found = {F8: ([mx_row(served)], {})}
    rows = [dict(fakes.row(F8), key=coverage.candidates()[F8]["key"])]
    monkeypatch.setattr(coverage, "_MATRIX", {"gfx950": rows})
    monkeypatch.setattr(coverage, "_VARIANTS", {"gfx950": []})
    monkeypatch.setattr(coverage, "_MX", {"gfx950": found})
    monkeypatch.setattr(scoring, "probe_native", fakes.probe(True))
    monkeypatch.setattr(provenance, "collect", lambda arch, **_: fakes.complete_provenance(arch))
    seen = []

    def worker(arch, label, layout, out_dir, deny, options):
        plan = options.get("mx")
        seen.append((layout, plan))
        tag = driver._tag(layout, plan)
        audit = Path(out_dir) / "audit" / f"{driver.slug(label)}_{tag}.json"
        audit.parent.mkdir(parents=True, exist_ok=True)
        audit.write_text("{}")
        from .test_coverage import write_logic

        logic = (
            write_mx(out_dir, arch, mx.parse_id(plan["case"]))
            if plan
            else write_logic(out_dir, arch, label, layout)
        )
        record = {
            "type": label,
            "layout": layout,
            "outcome": "accepted",
            "logic_file": logic,
            "validation": {"status": "accepted"},
            "certificate": {"passes": True},
            "library_free_audit": {"file": str(audit), "library_free": True, "violations": 0},
        }
        if plan:
            record.update(mx={"case": plan["case"]}, mx_library=not plan["base"])
        return record

    class Pool:
        def __init__(self, **_):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def submit(self, function, *args):
            future = Future()
            future.set_result(worker(*args))
            return future

    monkeypatch.setattr(driver, "ProcessPoolExecutor", Pool)
    result = driver.build_all("gfx950", tmp_path / "job", types=[F8], progress=lambda _m: None)
    plans = [plan for _, plan in seen if plan]
    assert len(seen) == 5 and len(plans) == 1 and plans[0]["pins"] == {"UseSubtileImpl": True}
    assert [row["mx"] for row in result["mx_libraries"]] == [mx.case_id(served)]
    assert all(row["mx"] is None for row in result["libraries"]) and len(result["libraries"]) == 4
    assert result["coverage"]["mx"]["covered"] == [mx.case_id(served)]
    assert result["verdict"] == {"status": "complete", "reasons": []}, result["verdict"]
    assert result["freeze"]["status"] == "frozen" and result["freeze"]["libraries"] == 5
    listed = (Path(result["out_dir"]) / freeze.LIST).read_text()
    assert Path(result["mx_libraries"][0]["logic_file"]).name in listed
    # The record gates again from disk, MX libraries included.
    record = json.loads((Path(result["out_dir"]) / "zero-shot-job.json").read_text())
    libraries, scope, out_dir, _ = coverage.load_job(record, Path(result["out_dir"]))
    assert len(libraries) == 5 and scope == {F8}
    again = coverage.report("gfx950", rows, libraries, types=scope, out_dir=out_dir, mx_rows=found)
    assert again["passes"] and again["mx"]["covered"] == [mx.case_id(served)]
    # Without its MX library the same job is incomplete.
    seen.clear()
    monkeypatch.setattr(coverage, "_MX", {"gfx950": {F8: ([], {})}})
    plain = driver.build_all("gfx950", tmp_path / "plain", types=[F8], progress=lambda _m: None)
    assert plain["mx_libraries"] == [] and plain["verdict"]["status"] == "complete"
    gate = coverage.report(
        "gfx950", rows, plain["libraries"], types=[F8], out_dir=plain["out_dir"], mx_rows=found
    )
    assert not gate["passes"] and gate["reasons"] == [f"uncovered: MX {mx.case_id(served)}"]
