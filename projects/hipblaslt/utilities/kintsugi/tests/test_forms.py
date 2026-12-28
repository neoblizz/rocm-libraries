# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Zero-shot jobs that build forms: the plan, the worker path, the gate and the MCP surface.

The job tests use the CPU fakes (a pool and a worker that writes each library's header); the
generator tests derive, score, write and check a small library of one form per class. CPU only.
"""

import hashlib
import json
from pathlib import Path

import pytest
from kintsugi.advisor import library as advisor_library
from kintsugi.advisor.zeroshot import axes, coverage, driver, oracle, provenance, scoring, synth
from kintsugi.mcp.server import Server
from kintsugi.mcp.tools import InvalidArguments

from . import zeroshot_fakes as fakes
from .advisor_cases import needs_generator
from .test_axes import form_row
from .test_coverage import row
from .test_zeroshot import needs_scorer

ARCH = "gfx1201"
F16, BF16 = "f16->f16/f32", "bf16->bf16/f32"
# One form of every class the classification lists beside the base types.
ONE_PER_CLASS = (
    "UseScaleAB=Scalar+UseScaleCD",
    "UseScaleAlphaVec=5",
    "DataTypeA=f32+DataTypeB=f32",
    "DataTypeA=i4+ScaleBlockSizesA=32.64.128",
    "SwizzleTensorA",
    "OutputAmaxD",
    "GroupedGemm",
    "UseE",
    "Gradient+BiasSrc=A",
    "OutputPeerD",
    "FusedA2A=GemmA2A",
)

pytestmark = needs_generator


def scoped(label, name, **layouts):
    form = axes.form_of(f"{label}+{name}")
    return form_row(label, form.name, form.cls, **(layouts or {"TN": "scoped"}))


def worker(fail=()):
    """The fake worker, writing the header of each library's own problem type."""
    inner = fakes.worker({pair: {"outcome": "failed", "logic_file": None} for pair in fail})

    def run(arch, label, layout, out_dir, deny, options):
        record = inner(arch, label, layout, out_dir, deny, options)
        if record["logic_file"]:
            header = axes.state(oracle.problem_type(label, layout))
            body = "".join(f"  {k}: {json.dumps(v)}\n" for k, v in header.items())
            Path(record["logic_file"]).write_text(
                f"ArchitectureName: {arch}\nProblemType:\n{body}Solutions: []\n"
            )
        return record

    return run


def install(monkeypatch, forms, labels=(F16,), fail=(), layouts=("NN", "TN")):
    monkeypatch.setattr(
        coverage, "_MATRIX", {ARCH: [row(label, "served", layouts=layouts) for label in labels]}
    )
    monkeypatch.setattr(coverage, "_VARIANTS", {ARCH: forms})
    monkeypatch.setattr(driver, "ProcessPoolExecutor", fakes.Pool)
    fakes.Pool.worker = worker(fail)
    monkeypatch.setattr(scoring, "probe_native", fakes.probe(True))
    monkeypatch.setattr(provenance, "collect", lambda arch, **_: fakes.complete_provenance(arch))


def build(tmp_path, **arguments):
    return driver.build_all(ARCH, tmp_path / "job", progress=lambda _m: None, **arguments)


# --- the job path (fakes) --------------------------------------------------------------------


def test_the_classes_of_the_fixture_are_every_class():
    classes = {axes.form_of(f"{F16}+{name}").cls for name in ONE_PER_CLASS}
    assert classes == set(axes.classes()) - {"mx"}  # MX: the MX stage report's


def test_a_job_builds_one_form_of_every_class(tmp_path, monkeypatch):
    forms = [scoped(F16, name) for name in ONE_PER_CLASS]
    install(monkeypatch, forms)
    result = build(tmp_path, variants="all")
    assert result["verdict"] == {"status": "complete", "reasons": []}, result["verdict"]
    assert result["scope"]["variants"] == {"all": True, "classes": [], "forms": []}
    assert json.loads((tmp_path / "job" / "scope.json").read_text()) == result["scope"]
    built = {(lib["type"], lib["layout"]) for lib in result["libraries"]}
    assert built == {(F16, "NN"), (F16, "TN")} | {(f"{F16}+{n}", "TN") for n in ONE_PER_CLASS}
    gate = result["coverage"]
    assert gate["passes"] and gate["architecture_complete"] and gate["incomplete"] == []
    assert gate["forms"]["required"] == gate["forms"]["covered"] == len(ONE_PER_CLASS)
    assert gate["forms"]["uncovered"] == [] and gate["counts"]["covered_forms"] == 11
    assert gate["variants"]["unserved"]["count"] == 0
    # The probed rows are beside the record, which carries their hash; the job is frozen.
    rows = (tmp_path / "job" / driver.FORMS).read_bytes()
    assert gate["variants"]["rows_sha256"] == hashlib.sha256(rows).hexdigest()
    assert result["freeze"]["status"] == "frozen"
    # Each library is its own form's: the gate refuses it under any other label.
    out = (tmp_path / "job").resolve()
    for lib in result["libraries"]:
        label, layout, logic = lib["type"], lib["layout"], lib["logic_file"]
        assert coverage.artifact_problem(ARCH, label, layout, logic, out) is None, label
        other = F16 if label != F16 else f"{F16}+OutputAmaxD"
        assert coverage.artifact_problem(ARCH, other, layout, logic, out), label


def test_a_form_another_library_admits_is_not_built(tmp_path, monkeypatch):
    names = ("UseScaleAB=Scalar", "UseScaleCD", "UseScaleAB=Scalar+UseScaleCD", "UseBias=1")
    names += ("UseScaleAB=Vector",)
    install(monkeypatch, [scoped(F16, name) for name in names])
    result = build(tmp_path, variants=["scale", "epilogue"])
    built = sorted(lib["type"] for lib in result["libraries"] if lib["type"] != F16)
    assert built == [f"{F16}+UseScaleAB=Scalar+UseScaleCD", f"{F16}+UseScaleAB=Vector"]
    served = {(s["type"], s["library"]) for s in result["coverage"]["forms"]["served_by"]}
    assert served == {
        (f"{F16}+UseScaleAB=Scalar", f"{F16}+UseScaleAB=Scalar+UseScaleCD"),
        (f"{F16}+UseScaleCD", f"{F16}+UseScaleAB=Scalar+UseScaleCD"),
        (f"{F16}+UseBias=1", F16),  # the default epilogue of the type's own library
    }
    gate = result["coverage"]
    assert gate["passes"] and gate["forms"]["required"] == gate["forms"]["covered"] == 5
    assert gate["architecture_complete"]


def test_a_missing_form_library_fails_the_gate(tmp_path, monkeypatch):
    amax = f"{F16}+OutputAmaxD"
    install(
        monkeypatch, [scoped(F16, "OutputAmaxD"), scoped(F16, "GroupedGemm")], fail=[(amax, "TN")]
    )
    result = build(tmp_path, variants="all")
    assert result["verdict"]["status"] == "incomplete" and result["outcome"] == "partial"
    gate = result["coverage"]
    assert gate["forms"]["uncovered"] == [{"type": amax, "layout": "TN", "outcome": "failed"}]
    assert f"uncovered form: {amax} TN: failed; no accepted library admits it" in gate["reasons"]
    assert gate["counts"]["covered_forms"] == 1 and gate["counts"]["uncovered_forms"] == 1
    assert not gate["architecture_complete"]
    # A library of the wrong problem type under the form's label is no library either.
    install(monkeypatch, [scoped(F16, "OutputAmaxD")])
    plain = worker()

    def mislabelled(arch, label, layout, out_dir, deny, options):
        record = plain(arch, label, layout, out_dir, deny, options)
        if label == amax:
            header = axes.state(oracle.problem_type(F16, layout))
            body = "".join(f"  {k}: {json.dumps(v)}\n" for k, v in header.items())
            Path(record["logic_file"]).write_text(
                f"ArchitectureName: {arch}\nProblemType:\n{body}Solutions: []\n"
            )
        return record

    fakes.Pool.worker = mislabelled
    gate = driver.build_all(ARCH, tmp_path / "wrong", progress=lambda _m: None, variants=["amax"])[
        "coverage"
    ]
    assert not gate["passes"] and "OutputAmaxD" in gate["forms"]["uncovered"][0]["problem"]


def test_a_selection_builds_its_forms_only_and_refuses_unknown_names(tmp_path, monkeypatch):
    forms = [scoped(F16, "OutputAmaxD"), scoped(F16, "GroupedGemm"), scoped(BF16, "OutputAmaxD")]
    forms.append(scoped(F16, "SwizzleTensorA", NN="unreachable", TN="unresolved"))
    install(monkeypatch, forms, labels=(F16, BF16))
    result = build(tmp_path, variants=["amax"], types=[F16])
    assert result["scope"] == {
        "all_types": False,
        "types": [F16],
        "variants": {"all": False, "classes": ["amax"], "forms": []},
    }
    assert sorted({lib["type"] for lib in result["libraries"]}) == [F16, f"{F16}+OutputAmaxD"]
    gate = result["coverage"]
    assert gate["passes"] and gate["forms"]["required"] == 1
    # Grouped GEMM and bf16's AmaxD are supported and not in this job: not complete.
    assert not gate["architecture_complete"] and gate["variants"]["unserved"]["count"] == 2
    # A form by name; one no type in scope supports fails the job; an unknown name is refused.
    named = driver.build_all(
        ARCH, tmp_path / "named", progress=lambda _m: None, variants=["GroupedGemm"]
    )
    assert f"{BF16}+GroupedGemm" not in {lib["type"] for lib in named["libraries"]}
    assert f"{F16}+GroupedGemm" in {lib["type"] for lib in named["libraries"]}
    none = driver.build_all(
        ARCH, tmp_path / "none", progress=lambda _m: None, variants=["swizzle", "peer"]
    )
    assert none["verdict"]["status"] == "incomplete"
    assert none["coverage"]["reasons"] == [
        "requested form not supported by any type in scope: peer",
        "requested form not supported by any type in scope: swizzle",
    ]
    for bad in (["warp"], ["UseBeta"], ["UseScaleAB=Tensor"], "amax", [1]):
        with pytest.raises(ValueError):
            build(tmp_path / "bad", variants=bad)
    assert not (tmp_path / "bad").exists()  # refused before anything is written
    assert coverage.form_selection(["UseScaleCD+UseScaleAB=Scalar", "amax"]) == {
        "all": False,
        "classes": ["amax"],
        "forms": ["UseScaleAB=Scalar+UseScaleCD"],
    }
    assert coverage.form_selection(None) is None and coverage.form_selection([]) is None


def test_without_variants_a_job_is_unchanged_and_says_what_it_left(tmp_path, monkeypatch):
    install(monkeypatch, [scoped(F16, "OutputAmaxD")])
    result = build(tmp_path)
    assert result["scope"] == {"all_types": True, "types": [F16]}
    assert {lib["type"] for lib in result["libraries"]} == {F16}
    gate = result["coverage"]
    assert gate["passes"] and "forms" not in gate and not gate["architecture_complete"]
    assert gate["incomplete"] == ["1 supported forms without a library"]
    assert "a job builds the forms its variants name" in gate["variants"]["unserved"]["reason"]


def test_buildable_says_what_a_request_can_name():
    forms = [
        scoped(F16, "UseScaleAB=Scalar", NN="scoped", TN="scoped"),
        scoped(BF16, "UseScaleAB=Scalar", NN="scoped", TN="refused"),
        scoped(F16, "UseScaleAB=Vector+UseScaleCD", NN="unresolved"),
        scoped(F16, "SwizzleTensorA", NN="unreachable", TN="scoped"),
    ]
    found = coverage.buildable(ARCH, variant_list=forms)
    scale = found["classes"]["scale"]
    assert scale["keys"] == ["UseScaleAB"]
    assert scale["forms"]["UseScaleAB=Scalar"] == {
        "fields": {"UseScaleAB": "Scalar"},
        "types": {F16: ["NN", "TN"], BF16: ["NN"]},
    }
    assert "UseScaleAB=Vector+UseScaleCD" not in scale["forms"]
    assert found["classes"]["swizzle"]["forms"]["SwizzleTensorA"]["types"] == {F16: ["TN"]}
    assert found["not_buildable"]["scale"]["UseScaleAB=Vector+UseScaleCD"] == {
        "unresolved": {"reason": "unresolved because", "pairs": 1}
    }
    assert found["not_buildable"]["swizzle"]["SwizzleTensorA"]["unreachable"]["pairs"] == 1
    # Every name it lists is a valid selection; a request narrowed to one type sees only it.
    names = [name for entry in found["classes"].values() for name in entry["forms"]]
    assert coverage.form_selection(names)["forms"] == sorted(names)
    only = coverage.buildable(ARCH, types={BF16}, variant_list=forms)
    assert list(only["classes"]) == ["scale"] and "swizzle" not in only["not_buildable"]
    assert set(coverage.form_selection(list(axes.classes()))["classes"]) == set(axes.classes())
    found = coverage.capabilities()
    assert found["forms_built"] and found["classes"]["scale"] == ["UseScaleAB", "UseScaleCD"]
    assert found["classes"]["swizzle"] == ["SwizzleTensorA", "SwizzleTensorB"]
    assert set(found["classes"]) == set(axes.classes())


def test_mcp_builds_named_forms_and_gates_them_like_the_build(tmp_path, monkeypatch):
    fakes.install(monkeypatch, labels=(F16,))
    monkeypatch.undo()
    install(monkeypatch, [scoped(F16, "OutputAmaxD"), scoped(F16, "GroupedGemm")])
    server = Server(tmp_path, library_free=True)
    request = {"description": f"an Origami library of every data type for {ARCH}"}
    with pytest.raises(InvalidArguments, match="neither a form class"):
        server.handlers.call("kintsugi_build_library", dict(request, variants=["warp"]))
    job = server.handlers.call(
        "kintsugi_build_library", dict(request, variants=["amax"], wait_seconds=60)
    )
    result = job["result"]
    assert result["effective_request"]["variants"]["classes"] == ["amax"]
    assert f"{F16}+OutputAmaxD" in {lib["type"] for lib in result["libraries"]}
    assert result["coverage"]["passes"] and result["coverage"]["forms"]["covered"] == 1
    gated = server.handlers.call("kintsugi_type_coverage", {"job_id": job["job_id"]})
    for key in ("passes", "reasons", "counts", "covered", "architecture_complete"):
        assert gated[key] == result["coverage"][key], key
    assert gated["forms"]["requested"] == result["scope"]["variants"]


# --- generation (generator, assembler, scorer) -----------------------------------------------


def small_library(arch, label, layout, tmp_path, seeds=96, keep=3):
    """Derive, score, write and check a few kernels of a label the way ``synthesize`` does."""
    search = synth.Synthesis(arch, label, layout, progress=lambda _m: None)
    seeding = search.choose_mode()
    search.make_sizes()
    rows = search.add(synth.seed_genomes(search.mode)[:seeds])[:keep]
    assert rows, (label, seeding, search.refusals)
    target, data, logic, _ = search.write(rows, tmp_path)
    target.write_bytes(data)
    return search, rows, target, logic


@needs_scorer
@pytest.mark.parametrize(
    "arch,label,layout,name",
    [
        ("gfx1201", F16, "NN", "UseScaleAB=Scalar+UseScaleCD"),
        ("gfx1201", F16, "NT", "UseScaleAB=Vector"),
        ("gfx1201", F16, "TN", "DataTypeA=f32+DataTypeB=f32"),
        ("gfx1201", "f8->bf16/f32", "NN", "DataTypeB=f16"),
        ("gfx1201", F16, "NN", "OutputAmaxD"),
        ("gfx1201", "f32->f32/f32", "NN", "OutputAmaxD"),  # MAC kernels
        ("gfx1201", BF16, "TT", "GroupedGemm"),
        ("gfx1201", F16, "NN", "UseE"),
        ("gfx1201", F16, "NN", "Gradient+BiasSrc=A"),
        ("gfx1201", F16, "TN", "UseE+Gradient"),
        ("gfx942", BF16, "TN", "SwizzleTensorA"),
        ("gfx942", "f8n->f16/f32", "TN", "DataTypeA=f16+DataTypeB=f16"),
        ("gfx950", BF16, "TN", "FusedA2A=GemmA2A"),  # legal at macro tiles of 128 or 256 only
    ],
)
def test_a_form_goes_through_generation_scoring_the_loader_and_the_gate(
    arch, label, layout, name, tmp_path
):
    full = f"{label}+{name}"
    form = axes.form_of(full, layout)
    seeds = None if "FusedA2A" in name else 96
    search, rows, target, logic = small_library(arch, full, layout, tmp_path, seeds)
    # Generation: the problem type carries the form's fields and every kernel its pins.
    header = logic["ProblemType"]
    for key, value in form.fields.items():
        assert (
            axes.state(header, header=True)[key]
            == axes.state(dict(header, **{key: value}), header=True)[key]
        )
    assert search.pins == form.pins
    for kernel in (search.kernels[k] for k in rows):
        for pin, value in form.pins.items():
            assert scoring.runtime_fields(kernel.state)[pin] == value, pin
        assert search.oracle.assembles(kernel) is None
    # Scoring: every kept kernel has a finite model score at some training size.
    assert search.util[rows].max() > 0
    # The loader and the build's own check accept the file; the gate reads it as the form.
    assert advisor_library.validate(target, None, None)["status"] == "accepted"
    assert oracle.logic_check(target, arch)["status"] == "accepted"
    out = tmp_path.resolve()
    assert coverage.artifact_problem(arch, full, layout, str(target), out) is None
    assert coverage.artifact_problem(arch, label, layout, str(target), out)
    assert target.name == f"{arch}_{search.oracle.problem_name}.yaml"


def test_a_form_the_api_cannot_request_or_a_pin_contradicts_is_not_synthesized():
    with pytest.raises(ValueError, match="validateMatmulSwizzleArgs"):
        synth.Synthesis("gfx942", f"{BF16}+SwizzleTensorA", "NN", progress=lambda _m: None)
    with pytest.raises(ValueError, match="always-on pins set"):
        synth.Synthesis(
            "gfx1201", f"{F16}+OutputAmaxD", "NN", progress=lambda _m: None, pins={"StreamK": 3}
        )
