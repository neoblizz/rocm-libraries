# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Check a zero-shot request at parse, job submission and the frozen job record."""

import importlib
import re
from dataclasses import fields
from pathlib import Path

import pytest
from kintsugi.advisor import problem_words, spec
from kintsugi.advisor.zeroshot import coverage, driver, shapes
from kintsugi.mcp import tools
from kintsugi.mcp.server import Server

from . import zeroshot_fakes as fakes
from .advisor_cases import HIPBLASLT, make_root, needs_generator


def test_batch_limit_matches_the_matrix_layout_and_bench():
    handle = HIPBLASLT / "library/src/amd_detail/rocblaslt/src/include/handle.h"
    bench = HIPBLASLT / "clients/bench/src/client.cpp"
    bits = re.search(r"\bint(\d+)_t\s+batch_count\s*=", handle.read_text())[1]
    bench_bits = re.search(r"value<int(\d+)_t>\(&arg\.batch_count\)", bench.read_text())[1]
    assert bits == bench_bits
    maximum = (1 << (int(bits) - 1)) - 1
    for batch in (1, 65537, maximum):
        size = dict(m=1, n=1, k=1, batch=batch)
        tools.check(tools.ZERO_SHOT_PROPERTIES["batch"], batch)
        tools.check(tools.REQUEST_PROPERTIES["problems"], [size])
        assert spec.problems_from([size, f"1x1x1x{batch}"]) == [size, size]
        assert spec.parse_text(f"fp16 batch_count={batch}").batch == batch
    for batch in (-1, 0, maximum + 1):
        with pytest.raises(ValueError, match=f"batch.*{maximum}"):
            spec.parse_text(f"fp16 batch {batch}")
        with pytest.raises(ValueError, match="batch"):
            tools.check(tools.REQUEST_PROPERTIES["problems"], [dict(size, batch=batch)])
        with pytest.raises(tools.InvalidArguments, match="batch"):
            tools.check(tools.TOOL_SCHEMAS["kintsugi_build_library"], {"batch": batch})


ARCH = "gfx1201"
FP16 = "f16->f16/f32"
BF16 = "bf16->bf16/f32"
MIXED = "f8->bf16/f32"
KEYS = {
    FP16: ["H", "H", "H", "S"],
    BF16: ["B", "B", "B", "S"],
    MIXED: ["F8", "F8", "B", "S"],
    "f16->f16/f16": ["H", "H", "H", "H"],
}


def sampler(monkeypatch, box):
    """Answer the request's query for a label. A worker asking by types keeps its own domain."""
    current = getattr(shapes, "domain", None)

    def domain(arch, label, **options):
        if not isinstance(label, str):
            return current(arch, label, **options)
        assert arch == ARCH
        return {"box": box(label)}

    monkeypatch.setattr(shapes, "domain", domain, raising=False)


@pytest.fixture
def server(tmp_path, monkeypatch):
    fakes.install(monkeypatch, labels=KEYS)
    for row in coverage.matrix(ARCH):
        row["key"] = KEYS[row["type"]]
        row["fields"] = {"DataType": row["key"][0]}
    # Simulate a sampler without a batch axis and a driver serving only plain labels.
    sampler(monkeypatch, lambda label: {"m": [1, 64]})
    monkeypatch.setattr(coverage, "FORMS_BUILT", False, raising=False)
    return Server(tmp_path, library_free=True)


def submit(server, **arguments):
    args = {"description": "library", "arch": ARCH, **arguments}
    parsed = server.handlers.call("kintsugi_parse_request", dict(args, mode="library"))
    job = server.handlers.call("kintsugi_build_library", dict(args, wait_seconds=30))
    return parsed, job


def refused(server, field, **arguments):
    parsed, job = submit(server, **arguments)
    assert not parsed["ready"] and not server.jobs.jobs
    assert parsed["next_tool"] is None
    assert parsed["questions"] == job["needs_input"]
    assert any(field in question for question in job["needs_input"]), job
    return job["needs_input"]


def built(server, labels, **arguments):
    parsed, job = submit(server, **arguments)
    assert parsed["ready"] and job["state"] == "succeeded", (parsed, job)
    result = job["result"]
    directory = Path(result["out_dir"])
    scope = fakes.load(directory / "scope.json")
    saved = fakes.load(directory / "zero-shot-job.json")
    assert set(parsed["data_types"]["served"]) == set(labels)
    assert {lib["type"] for lib in result["libraries"]} == set(labels)
    assert scope["types"] == sorted(labels)
    assert scope == result["scope"] == saved["scope"]
    assert fakes.load(directory / "freeze.json")["scope"] == scope
    effective = result["effective_request"]
    assert parsed["effective_request"] == effective == saved["effective_request"]
    assert effective["types"] == scope["types"]
    assert effective["constraints"] == scope["constraints"]
    return result


@pytest.mark.parametrize(
    "field,arguments",
    [
        ("scale_ab", {"all_types": True, "scale_ab": True}),
        ("scale_ab", {"description": "all types with A/B scaling"}),
        ("batch", {"a_type": "fp16", "batch": 32}),
        ("batch", {"description": "fp16 batch 32"}),
        ("grouped_gemm", {"a_type": "fp16", "grouped_gemm": True}),
        ("grouped_gemm", {"description": "fp16 grouped GEMM"}),
        ("amax_d", {"a_type": "fp16", "amax_d": True}),
        ("amax_d", {"description": "fp16 with AmaxD"}),
        ("scale_cd", {"a_type": "fp16", "scale_cd": True}),
        ("scale_cd", {"description": "fp16 with scale_cd"}),
    ],
)
def test_cannot_substitute_a_plain_library(server, field, arguments):
    refused(server, field, **arguments)


@pytest.mark.parametrize(
    "arguments",
    [
        {"all_types": True, "d_type": "bf16", "compute_type": "fp32"},
        {"description": "all types with bf16 output and fp32 compute"},
    ],
)
def test_all_types_with_output_and_compute_is_a_subset(server, arguments):
    result = built(server, [BF16, MIXED], **arguments)
    assert result["scope"]["all_types"] is False
    assert result["coverage"]["scope"] == "subset"
    constraints = result["scope"]["constraints"]
    assert constraints["d_type"] == "B" and constraints["compute_type"] == "S"
    assert constraints["all_types"] is True
    gate = server.handlers.call("kintsugi_type_coverage", {"job_id": next(iter(server.jobs.jobs))})
    assert gate["scope"] == "subset"


def test_every_parsed_field_has_an_input_or_is_parser_metadata():
    # The containers are traversed separately. A new scalar cannot hide in either dataclass.
    names = {f.name for f in fields(spec.Request)}
    metadata = {"assumptions", "questions", "stated"}
    nested = {"spec", "problem_fields"}
    schema = tools.TOOL_SCHEMAS["kintsugi_parse_request"]["properties"]
    assert names - metadata - nested - {"text"} == spec.REQUEST_FIELDS
    assert spec.REQUEST_FIELDS - {"no_gpu"} <= schema.keys()
    assert "description" in schema
    assert {f.name for f in fields(spec.GemmSpec)} == set(spec.SPEC_FIELDS.values())
    assert spec.SPEC_FIELDS.keys() <= tools.REQUEST_PROPERTIES.keys()


def _example(name, rule):
    examples = {
        "description": "fp16 library",
        "arch": ARCH,
        "target_efficiency": 0.8,
        "time_budget_s": 600,
        "problems": ["2x3x4"],
        "hardware": {"clock_ghz": 1},
        "always_on": {"in_process": {"StreamK": 3}, "post_selection": []},
        "batch": 32,
        "compute_type": "fp32",
        "variants": ["amax"],
    }
    if name in examples:
        return examples[name]
    if "enum" in rule:
        return rule["enum"][0]
    if rule["type"] == "integer":
        return 1
    if rule["type"] == "boolean":
        return True
    return "E8" if "mx_" in name else "fp16"


@pytest.mark.parametrize("name", [*tools.REQUEST_PROPERTIES, *tools.LIBRARY_PROPERTIES])
def test_every_request_property_is_effective_or_gets_a_question(server, name):
    rule = tools.TOOL_SCHEMAS["kintsugi_build_library"]["properties"][name]
    value = _example(name, rule)
    arguments = {"a_type": "fp16"} if name != "all_types" else {}
    arguments[name] = value
    parsed, job = submit(server, **arguments)
    if "needs_input" in job:
        assert not parsed["ready"] and not server.jobs.jobs
        assert parsed["questions"] == job["needs_input"]
        assert any(name in question for question in job["needs_input"]), job
        return
    assert parsed["ready"] and job["state"] == "succeeded", job
    result = job["result"]
    expected = spec.type_char(value) if name in spec.TYPE_FIELDS else value
    assert parsed["effective_request"] == result["effective_request"]
    assert result["effective_request"]["constraints"][name] == expected
    assert result["scope"]["constraints"][name] == expected
    assert result["scope"]["types"] == sorted({row["type"] for row in result["libraries"]})
    for row in result["libraries"]:
        assert KEYS[row["type"]][0] == "H" or name == "all_types"
        if name in spec.TYPE_FIELDS:
            assert KEYS[row["type"]][list(spec.TYPE_FIELDS).index(name)] == expected
    if name == "always_on":
        assert result["options"]["always_on"] == value


@needs_generator
def test_every_problem_type_key_is_recognized_and_checked(server):
    problem = importlib.import_module("tensilelite.SolutionStructs.Problem")
    assert problem_words.WORDS.keys() == problem._defaultProblemType.keys()
    aliases = {v: k for k, v in {**problem_words.SPEC_FLAGS, **problem_words.PROBLEM_FLAGS}.items()}
    for key in problem._defaultProblemType:
        name = aliases.get(key, key)
        words = f"fp16 with {key}"
        request = spec.parse_text(words)
        assert name in request.stated, key
        refused(server, name, description=words)


@pytest.mark.parametrize(
    "words, field",
    [
        ("A/B scaling", "scale_ab"),
        ("scale A and B", "scale_ab"),
        ("scaleA", "scale_ab"),
        ("scaleB", "scale_ab"),
        ("amaxScaleA", "amaxScaleA"),
        ("amaxScaleB", "amaxScaleB"),
        ("device_scalar_alpha", "device_scalar_alpha"),
        ("scale_type", "scale_type"),
        ("C/D scaling", "scale_cd"),
        ("scaleC", "scale_cd"),
        ("scaleD", "scale_cd"),
        ("alpha vector", "scale_alpha_vector"),
        ("per-row alpha", "scale_alpha_vector"),
        ("scaleAlpha_vector", "scale_alpha_vector"),
        ("swizzled inputs", "swizzle"),
        ("swizzled A", "swizzle_a"),
        ("swizzleB", "swizzle_b"),
        ("MX block 32", "mx_block_a"),
        ("MX8", "mx"),
        ("B32E4M3", "mx_scale_type_a"),
        ("MX scale type E5M3", "mx_scale_type_b"),
        ("UE8M0", "mx_scale_type_a"),
        ("MXScaleFormat=3", "MXScaleFormat"),
        ("bias", "bias"),
        ("activation", "activation"),
        ("auxiliary output", "aux"),
        ("gradient", "gradient"),
        ("grouped_gemm", "grouped_gemm"),
        ("hipblasLtGroupedMatrixLayoutCreate", "grouped_gemm"),
        ("amax_d", "amax_d"),
        ("gate residual", "UseGateResidual"),
        ("GemmA2A", "FusedA2A"),
        ("structured sparsity", "Sparse"),
        ("w4a16", "ScaleBlockSizesA"),
        ("compute_input_typeA", "MacDataTypeA"),
        ("stochastic rounding", "StochasticRounding"),
        ("pointer array", "StridedBatched"),
    ],
)
def test_public_problem_names_do_not_build_plain_fp16(server, words, field):
    refused(server, field, description=f"fp16 with {words}")


def test_public_descriptor_and_epilogue_names_are_never_plain_gemms(server):
    header = HIPBLASLT / "library/include/hipblaslt/hipblaslt.h"
    names = re.findall(
        r"^\s*(HIPBLASLT_(?:MATMUL_DESC|MATMUL_MATRIX_SCALE|EPILOGUE|BATCH_MODE|ORDER)_\w+)\s*[,=]",
        header.read_text(),
        re.M,
    )
    assert "HIPBLASLT_MATMUL_DESC_AMAX_D_POINTER" in names
    for name in names:
        refused(server, name.lower(), description=f"fp16 with {name}")


def test_extra_bench_selectors_come_from_the_argument_table(server):
    bench = HIPBLASLT / "clients/bench/src/client.cpp"
    options = re.findall(r'^\s*\("(\w+)(?:,\w+)?"', bench.read_text(), re.M)
    assert problem_words.BENCH_WORDS.keys() <= set(options)
    for name in problem_words.BENCH_WORDS:
        refused(server, name, description=f"fp16 with {name}")


def test_batch_membership_is_checked_per_label(server, monkeypatch):
    sampler(monkeypatch, lambda label: {"batch": [1, 32 if label == MIXED else 16]})
    result = built(server, [MIXED], description="all types batch 32")
    assert result["scope"]["constraints"]["batch"] == 32
    assert not result["scope"]["all_types"]


def test_batch_outside_the_advertised_range_is_refused(server, monkeypatch):
    sampler(monkeypatch, lambda label: {"batch": [1, 8]})
    questions = refused(server, "batch", a_type="fp16", batch=32)
    assert "1 through 8" in questions[0]


def test_the_count_a_sampler_without_a_batch_axis_draws_is_accepted(server, monkeypatch):
    monkeypatch.setattr(shapes, "sobol", lambda count, seed: [{"batch": 1}] * count)
    questions = refused(server, "batch", a_type="fp16", batch=2)
    assert "draws batch 1 only" in questions[0]
    result = built(server, [FP16, "f16->f16/f16"], description="fp16 with batch count 1")
    assert result["scope"]["constraints"]["batch"] == 1


def test_a_sampler_that_describes_no_domain_has_no_batch_axis(server, monkeypatch):
    monkeypatch.delattr(shapes, "domain")
    questions = refused(server, "batch", a_type="fp16", batch=32)
    assert "no batch axis" in questions[0]


def test_no_gpu_and_mode_are_recorded_without_library_defaults(server):
    result = built(server, KEYS, description="library for all types, CPU only")
    constraints = result["scope"]["constraints"]
    assert constraints["no_gpu"] and constraints["mode"] == "library"
    assert result["scope"]["all_types"]
    assert not {"basis", "time_budget_s", "target_efficiency"}.intersection(constraints)


@pytest.mark.parametrize(
    "field, args",
    [
        ("transpose", {"transpose": "NT"}),
        ("trans_b", {"trans_b": False}),
        ("trans_a", {"transpose": "NN", "trans_a": True}),
        ("bias", {"bias": False}),
        ("activation", {"description": "fp16 without activation"}),
        ("scale_ab", {"description": "fp16 with A/B scaling", "scale_ab": False}),
        ("mx", {"a_type": "mxfp8", "mx": False}),
        ("mx", {"all_types": True, "mx_scale_type_b": "E8"}),
        ("a_type", {"description": "bf16", "a_type": "fp16"}),
        ("batch", {"description": "fp16 batch 32", "batch": 1}),
        ("batch", {"description": "fp16 batch 1, batch 32"}),
        ("batch", {"description": "fp16, 32 batches"}),
        ("problems", {"description": "fp16 with K=4096"}),
        ("mode", {"description": "fp16, mode=gpu"}),
        ("mode", {"description": "fp16, analytical"}),
        ("time_budget_s", {"description": "fp16, 10 minutes"}),
        ("max_kernels", {"description": "fp16 with 16 kernels"}),
        ("max_kernels", {"description": "fp16 as an 8-kernel library"}),
        ("max_kernels", {"description": "fp16 with a kernel limit of 12"}),
        ("time_budget_s", {"description": "bf16 for half an hour"}),
        ("grouped_gemm", {"description": "fp16 grouped GEMM, without grouped GEMM"}),
        ("grouped_gemm", {"description": "fp16 grouped_gemm=true, grouped_gemm=false"}),
        ("d_type", {"description": "fp8 d_type=bf16 d_type=fp8"}),
        ("d_type", {"description": "fp16 d_type=unknown"}),
        ("max_kernels", {"description": "fp16 max_kernels=10"}),
        ("scale_ab", {"scale_ab": True, "always_on": {"post_selection": ["UseScaleAB"]}}),
    ],
)
def test_false_or_conflicting_fields_never_disappear(server, field, args):
    if not ("description" in args or "all_types" in args):
        args = {"a_type": "fp16", **args}
    refused(server, field, **args)


def test_all_types_applies_compute_even_when_the_output_matches(server):
    result = built(server, [FP16], all_types=True, d_type="fp16", compute_type="fp32")
    assert result["scope"]["all_types"] is False
    assert {row["type"] for row in result["libraries"]} == {FP16}


@needs_generator
@pytest.mark.parametrize("description", ["fp16 without MX", "fp16 mx=false"])
def test_no_mx_does_not_request_mx(server, description):
    generated = FP16 + "+mx"
    coverage.matrix(ARCH).append(
        dict(fakes.row(generated), key=KEYS[FP16], fields={"MXBlockA": 32})
    )
    result = built(server, [FP16, "f16->f16/f16"], description=description)
    assert result["scope"]["constraints"]["mx"] is False


def test_mx_block_and_scale_type_cannot_become_a_size_or_an_input_type(server):
    generated = FP16 + "+mx"
    fields = {"MXBlockA": 32, "MXBlockB": 32, "DataTypeMXSA": "F8", "DataTypeMXSB": "F8"}
    coverage.matrix(ARCH).append(dict(fakes.row(generated), key=KEYS[FP16], fields=fields))
    for description in ("all types with MX scale type E4M3", "all types B32E4M3"):
        result = built(server, [generated], description=description)
        assert result["scope"]["constraints"]["mx_scale_type_b"] == "F8"
    built(server, [generated], all_types=True, mx_scale_type_a="UE4M3", mx_block_b=32)


def test_cpu_only_intent_allows_a_library(server):
    result = built(server, KEYS, description="all types without a GPU")
    assert result["scope"]["constraints"]["no_gpu"] is True


def test_variant_must_have_a_generation_path_not_just_a_legal_probe(server, monkeypatch):
    probe = {"type": MIXED, "variant": "scaleAB=Scalar", "status": "scoped"}
    monkeypatch.setitem(coverage._VARIANTS, ARCH, [probe])
    refused(server, "scale_ab", all_types=True, scale_ab=True)


@pytest.fixture
def forms(server, monkeypatch):
    catalog = {
        "UseScaleAB=Scalar": {"fields": {"UseScaleAB": "Scalar"}, "types": {MIXED: ["NT"]}},
        "UseScaleAB=Vector": {"fields": {"UseScaleAB": "Vector"}, "types": {FP16: ["NN"]}},
        "UseScaleCD": {"fields": {"UseScaleCD": True}, "types": {FP16: ["NN"]}},
        "OutputAmaxD": {"fields": {"OutputAmaxD": True}, "types": {BF16: ["TN"]}},
        "GroupedGemm": {"fields": {"GroupedGemm": True}, "types": {FP16: ["NN", "TN"]}},
        "OutputPeerD": {
            "fields": {"OutputPeerD": True, "StridedBatched": True},
            "types": {FP16: ["NN"]},
        },
    }

    def buildable(arch, types):
        assert arch == ARCH and set(types) <= KEYS.keys()
        kept = {}
        for name, form in catalog.items():
            scoped = {label: layouts for label, layouts in form["types"].items() if label in types}
            if scoped:
                kept[name] = dict(form, types=scoped)
        missing = {
            name: {"gap": {"reason": "no kernel assembles it", "pairs": 4}}
            for name in catalog.keys() - kept.keys()
        }
        return {
            "classes": {"example": {"forms": kept}} if kept else {},
            "not_buildable": {"example": missing} if missing else {},
        }

    def form_selection(names):
        if names is None or isinstance(names, dict):
            return names
        if names == "all":
            return {"all": True, "classes": [], "forms": []}
        unknown = set(names) - catalog.keys() - {"example"}
        if unknown:
            raise ValueError(f"{min(unknown)!r} is neither a form class nor a form")
        chosen = set(names)
        return {
            "all": False,
            "classes": sorted(chosen - catalog.keys()),
            "forms": sorted(chosen & catalog.keys()),
        }

    calls = []
    base = driver.build_all

    def build(arch, directory, *, variants, **kwargs):
        calls.append((kwargs["types"], variants))
        return base(arch, directory, **kwargs)

    monkeypatch.setattr(coverage, "FORMS_BUILT", True)
    monkeypatch.setattr(coverage, "buildable", buildable, raising=False)
    monkeypatch.setattr(coverage, "form_selection", form_selection, raising=False)
    monkeypatch.setattr(
        coverage, "job_forms", lambda job: job["scope"].get("variants"), raising=False
    )
    monkeypatch.setattr(driver, "build_all", build)
    return calls


@pytest.mark.parametrize(
    "arguments,labels,expected",
    [
        (
            {"description": "all types with A/B scaling"},
            [FP16, MIXED],
            ["UseScaleAB=Scalar", "UseScaleAB=Vector"],
        ),
        ({"all_types": True, "scale_ab": True, "d_type": "bf16"}, [MIXED], ["UseScaleAB=Scalar"]),
        ({"description": "fp16 with scale_cd"}, [FP16], ["UseScaleCD"]),
        ({"description": "fp16 grouped GEMM"}, [FP16], ["GroupedGemm"]),
        ({"all_types": True, "amax_d": True}, [BF16], ["OutputAmaxD"]),
    ],
)
def test_named_forms_reach_the_driver_for_only_matching_types(
    server, forms, arguments, labels, expected
):
    result = built(server, labels, **arguments)
    selection = {"all": False, "classes": [], "forms": expected}
    assert forms == [(sorted(labels), selection)]
    assert result["effective_request"]["variants"] == selection
    assert result["coverage"]["scope"] == "subset"


def test_unrelated_forms_cannot_be_combined_to_answer_one_request(server, forms):
    refused(server, "scale_cd", all_types=True, scale_ab=True, scale_cd=True)
    assert not forms


def test_named_variants_are_added_to_the_selected_types(server, forms):
    labels = [FP16, "f16->f16/f16"]
    selection = {"all": False, "classes": ["example"], "forms": ["GroupedGemm"]}
    result = built(server, labels, a_type="fp16", variants=["example", "GroupedGemm"])
    assert forms == [(sorted(labels), selection)]
    assert result["effective_request"]["variants"] == selection
    assert result["scope"]["constraints"]["variants"] == ["example", "GroupedGemm"]


def test_all_variants_keep_an_unrestricted_request_at_architecture_scope(server, forms):
    result = built(server, KEYS, all_types=True, variants="all")
    selection = {"all": True, "classes": [], "forms": []}
    assert forms == [(None, selection)]
    assert result["scope"]["all_types"] and result["effective_request"]["variants"] == selection


def test_a_named_variant_needs_a_kernel_for_a_selected_type(server, forms):
    questions = refused(server, "variants", a_type="bf16", variants=["GroupedGemm"])
    assert "no kernel assembles it" in questions[0]
    assert not forms


def test_an_unknown_variant_name_is_invalid(server, forms):
    arguments = {"description": "fp16 library", "arch": ARCH, "variants": ["no"]}
    for tool in ("kintsugi_parse_request", "kintsugi_build_library"):
        with pytest.raises(tools.InvalidArguments, match="Invalid variants.*'no'"):
            server.handlers.call(tool, arguments)
    assert not forms and not server.jobs.jobs


def test_a_problem_type_key_without_a_flag_selects_a_form_that_sets_it(server, forms):
    result = built(server, [FP16], description="fp16 with peer D")
    assert forms == [([FP16], {"all": False, "classes": [], "forms": ["OutputPeerD"]})]
    assert result["scope"]["constraints"]["OutputPeerD"] is True


@needs_generator
def test_a_restated_default_is_no_evidence_of_a_problem_type_key(server, forms):
    refused(server, "StridedBatched", description="fp16 with pointer array")
    assert not forms


@needs_generator
def test_a_disabled_problem_type_key_matches_labels_without_it(server):
    labels = [FP16, "f16->f16/f16"]
    result = built(server, labels, description="fp16 without gate residual")
    assert result["scope"]["constraints"]["UseGateResidual"] is False


def test_coverage_replays_the_jobs_required_forms_without_an_extra_option(
    server, forms, monkeypatch
):
    name = "GroupedGemm"
    selection = {"all": False, "classes": [], "forms": [name]}
    rows = [{"type": FP16, "variant": name, "layouts": {"NN": "scoped"}}]
    monkeypatch.setitem(coverage._VARIANTS, ARCH, rows)
    report = coverage.report

    def gate(*args, forms=None, variant_list=None, **kwargs):
        result = report(*args, **kwargs)
        if forms:
            assert variant_list == rows
            result["forms"] = {"requested": forms}
        return result

    monkeypatch.setattr(coverage, "report", gate)
    parsed, job = submit(server, description="fp16 grouped GEMM")
    assert parsed["coverage"]["forms"]["requested"] == selection
    # A driver supporting named forms writes their normalized selection into the scope.
    result = job["result"]
    recorded = dict(result, scope=dict(result["scope"], variants=selection))
    monkeypatch.setattr(
        server.jobs.get(job["job_id"]), "describe", lambda: dict(job, result=recorded)
    )
    checked = server.handlers.call("kintsugi_type_coverage", {"job_id": job["job_id"]})
    assert checked["forms"]["requested"] == selection


@pytest.mark.parametrize(
    "words,fields",
    [
        ("grouped GEMM", {"GroupedGemm": True}),
        ("AmaxD", {"OutputAmaxD": True}),
        ("swizzled A and B", {"SwizzleTensorA": True, "SwizzleTensorB": True}),
        ("C/D scaling", {"UseScaleCD": True}),
        ("aux", {"UseE": True}),
        (
            "MX block 32 with E8 scales",
            {"MXBlockA": 32, "MXBlockB": 32, "DataTypeMXSA": "E8", "DataTypeMXSB": "E8"},
        ),
    ],
)
def test_generated_fields_can_satisfy_problem_requests(server, words, fields):
    generated = FP16 + "+variant"
    coverage.matrix(ARCH).append(dict(fakes.row(generated), key=KEYS[FP16], fields=fields))
    result = built(server, [generated], description=f"fp16 with {words}")
    assert not result["scope"]["all_types"]


def test_converted_label_matches_storage_types_and_its_own_accumulator(server, monkeypatch):
    generated = FP16 + "+DataTypeA=f8"
    coverage.matrix(ARCH).append(dict(fakes.row(generated), key=KEYS[FP16]))
    monkeypatch.setattr(
        coverage,
        "fields",
        lambda label: {
            "DataType": "H",
            "DataTypeA": "F8",
            "MacDataTypeA": "H",
            "DestDataType": "H",
            "ComputeDataType": "S",
        },
    )
    built(server, [FP16], a_type="fp16", compute_type="fp32")
    built(server, [generated], a_type="fp8", b_type="fp16", compute_type="fp32")


def test_generated_epilogue_is_a_requirement_even_if_default_epilogue_is_optional(server):
    generated = FP16 + "+Gradient+BiasSrc=A"
    fields = {"Gradient": True, "UseBias": 1, "BiasSrc": "A"}
    coverage.matrix(ARCH).append(dict(fakes.row(generated), key=KEYS[FP16], fields=fields))
    built(server, [generated], a_type="fp16", gradient=True, bias=True, bias_source="a")
    built(server, [generated], description="fp16 gradient with bias source A")


def test_a_default_bias_source_is_no_evidence_of_a_generated_bias_label(server):
    refused(server, "bias_source", a_type="fp16", bias_source="d", scale_ab=False)


@needs_generator
def test_negative_flags_match_only_labels_without_the_feature(server):
    generated = FP16 + "+scale"
    coverage.matrix(ARCH).append(
        dict(fakes.row(generated), key=KEYS[FP16], fields={"UseScaleAB": "Vector"})
    )
    result = built(server, [FP16], a_type="fp16", compute_type="fp32", scale_ab=False)
    assert result["scope"]["constraints"]["scale_ab"] is False


def test_a_stated_name_without_a_field_cannot_start_a_job(server, monkeypatch):
    read = spec._read

    def reader(text, request, **options):
        read(text, request, **options).stated.append("duration")
        return request

    monkeypatch.setattr(spec, "_read", reader)
    questions = refused(server, "duration", description="fp16 library")
    assert "no selector" in questions[0]


def test_a_new_argument_without_a_consumer_cannot_start_a_job(server, monkeypatch):
    for schema in (
        tools.REQUEST_PROPERTIES,
        tools.TOOL_SCHEMAS["kintsugi_parse_request"]["properties"],
        tools.TOOL_SCHEMAS["kintsugi_build_library"]["properties"],
    ):
        monkeypatch.setitem(schema, "future_option", {"type": "boolean"})
    questions = refused(server, "future_option", a_type="fp16", future_option=False)
    assert "no selector" in questions[0]


# --- the shipped-library tools take none of this ---------------------------------------------------


def test_zero_shot_fields_are_not_arguments_of_the_shipped_library_tools(tmp_path):
    shared = ("kintsugi_find_logic", "kintsugi_rank_kernels", "kintsugi_optimize_gemm")
    for tool in shared:
        properties = tools.TOOL_SCHEMAS[tool]["properties"]
        assert not tools.ZERO_SHOT_PROPERTIES.keys() & properties.keys()
    server = Server(tmp_path)
    for name, rule in tools.ZERO_SHOT_PROPERTIES.items():
        arguments = {"description": "fp16 library", "arch": "gfx942", name: _example(name, rule)}
        for tool in shared:
            with pytest.raises(tools.InvalidArguments, match=f"{name} is not a known field"):
                server.handlers.call(tool, arguments)
        for tool in ("kintsugi_parse_request", "kintsugi_build_library"):
            with pytest.raises(tools.InvalidArguments, match=f"{name} applies to zero-shot"):
                server.handlers.call(tool, arguments)
    assert not server.jobs.jobs


def test_a_problem_class_in_prose_stops_the_shipped_library_tools(tmp_path):
    root = make_root(tmp_path / "logic")
    server = Server(tmp_path / "work", logic_root=root)
    plain = {"description": "fp16 on gfx942"}
    assert server.handlers.call("kintsugi_find_logic", plain)["exact"] > 0
    for words in ("grouped GEMM", "AmaxD", "HIPBLASLT_EPILOGUE_BGRADA", "amaxScaleA"):
        arguments = {"description": f"fp16 on gfx942 with {words}", "problems": ["64x64x64"]}
        for tool in ("kintsugi_find_logic", "kintsugi_rank_kernels"):
            answer = server.handlers.call(tool, arguments)
            assert answer["needs_input"][0].startswith(tools.NO_SELECTOR), (tool, answer)
