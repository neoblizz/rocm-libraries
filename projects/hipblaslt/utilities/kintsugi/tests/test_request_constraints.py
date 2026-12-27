# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Check a zero-shot request at parse, job submission and the frozen job record."""

import importlib
import re
from dataclasses import fields
from pathlib import Path

import pytest
from kintsugi.advisor import problem_words, spec
from kintsugi.advisor.zeroshot import coverage, shapes
from kintsugi.mcp import tools
from kintsugi.mcp.server import Server

from . import zeroshot_fakes as fakes
from .advisor_cases import HIPBLASLT, needs_generator


def test_batch_limit_matches_the_matrix_layout_and_bench():
    handle = HIPBLASLT / "library/src/amd_detail/rocblaslt/src/include/handle.h"
    bench = HIPBLASLT / "clients/bench/src/client.cpp"
    bits = re.search(r"\bint(\d+)_t\s+batch_count\s*=", handle.read_text())[1]
    bench_bits = re.search(r"value<int(\d+)_t>\(&arg\.batch_count\)", bench.read_text())[1]
    assert bits == bench_bits
    maximum = (1 << (int(bits) - 1)) - 1
    for batch in (1, 65537, maximum):
        size = dict(m=1, n=1, k=1, batch=batch)
        tools.check(tools.REQUEST_PROPERTIES["batch"], batch)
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


@pytest.fixture
def server(tmp_path, monkeypatch):
    fakes.install(monkeypatch, labels=KEYS)
    for row in coverage.matrix(ARCH):
        row["key"] = KEYS[row["type"]]
        row["fields"] = {"DataType": row["key"][0]}
    # Simulate a sampler without a batch axis and a driver serving only plain labels.
    monkeypatch.setattr(shapes, "domain", None, raising=False)
    monkeypatch.setattr(shapes, "BOX", {"m": (1, 64)}, raising=False)
    monkeypatch.setattr(coverage, "buildable_variants", None, raising=False)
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
    def domain(arch, label):
        assert arch == ARCH
        return {"box": {"batch": [1, 32 if label == MIXED else 16]}}

    monkeypatch.setattr(shapes, "domain", domain)
    result = built(server, [MIXED], description="all types batch 32")
    assert result["scope"]["constraints"]["batch"] == 32
    assert not result["scope"]["all_types"]


def test_batch_outside_the_advertised_range_is_refused(server, monkeypatch):
    monkeypatch.setattr(shapes, "domain", lambda *_: {"box": {"batch": [1, 8]}})
    questions = refused(server, "batch", a_type="fp16", batch=32)
    assert "1 through 8" in questions[0]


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


def test_variant_must_be_a_generated_label_not_just_a_legal_probe(server, monkeypatch):
    probe = {"type": MIXED, "variant": "scaleAB=Scalar", "status": "scoped"}
    monkeypatch.setitem(coverage._VARIANTS, ARCH, [probe])
    refused(server, "scale_ab", all_types=True, scale_ab=True)
    generated = MIXED + "+scaled"
    row = dict(fakes.row(generated), key=KEYS[MIXED])
    coverage.matrix(ARCH).append(row)
    monkeypatch.setattr(
        coverage, "buildable_variants", lambda arch: {generated: {"UseScaleAB": "Scalar"}}
    )
    result = built(server, [generated], all_types=True, scale_ab=True, d_type="bf16")
    assert result["scope"]["constraints"]["scale_ab"] is True
    assert result["coverage"]["scope"] == "subset"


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


def test_a_new_argument_without_a_consumer_cannot_start_a_job(server, monkeypatch):
    for schema in (
        tools.REQUEST_PROPERTIES,
        tools.TOOL_SCHEMAS["kintsugi_parse_request"]["properties"],
        tools.TOOL_SCHEMAS["kintsugi_build_library"]["properties"],
    ):
        monkeypatch.setitem(schema, "future_option", {"type": "boolean"})
    questions = refused(server, "future_option", a_type="fp16", future_option=False)
    assert "no selector" in questions[0]
