# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The advisor on the CPU: requests, the corpus, the models, the selection and written files."""

import json
import math
import os
import shutil
import sys
import time

import pytest

from ..advisor import corpus, engine, gpu, library, models, select
from ..advisor.spec import Request, from_arguments, parse_text, problems_from, type_char
from .advisor_cases import (
    A2A,
    BBS_TN,
    HANDWRITTEN,
    HHS,
    SHIPPED,
    STREAM_K,
    WIDE,
    calls,
    fake_bench,
    fake_gpu,
    isolate_cache,
    make_root,
    needs_generator,
)


@pytest.fixture
def root(tmp_path, monkeypatch):
    isolate_cache(monkeypatch, tmp_path)
    return make_root(tmp_path / "logic")


def quiet(*_):
    pass


# --- requests -------------------------------------------------------------------------------


def test_reads_a_library_request_in_plain_english():
    request = parse_text(
        "Build me a complete Origami library for bf16 GEMM with bias enabled, gradient enabled, "
        "fp32 compute, NT layout on MI355X with 85% or above performance without using any GPUs, "
        "within 20 minutes, at most 24 kernels"
    )
    spec = request.spec
    assert (spec.a, spec.compute, spec.bias, spec.gradient) == ("B", "S", True, True)
    assert (spec.trans_a, spec.trans_b) == (False, True)
    assert request.arch == "gfx950"
    assert request.mode == "library"
    assert request.target_efficiency == pytest.approx(0.85)
    assert request.time_budget_s == 1200
    assert request.max_kernels == 24
    assert not request.questions
    assert any("output type bf16" in note for note in request.assumptions)


def test_reads_a_request_for_every_data_type():
    request = parse_text(
        "Build me a complete Origami library for all data types on gfx1201, without any GPU."
    )
    assert request.all_types and request.mode == "library" and request.arch == "gfx1201"
    assert request.spec.a is None and request.spec.b is None
    assert not request.questions
    assert request.time_budget_s is None  # each data type gets the one-type default
    assert "time budget: 600 seconds per data type (default)" in request.assumptions
    assert any(note.startswith("data types: every input type") for note in request.assumptions)
    for text in (
        "library of every supported data type for gfx942",
        "an Origami library for each precision on gfx950",
        "build a library for all the dtypes, gfx942",
    ):
        assert parse_text(text).all_types, text
    # Sizes, kernels and a single named type are not "all data types".
    for text in (
        "library for fp16 on gfx942 covering all sizes",
        "fp16 library on gfx942 that keeps all kernels",
    ):
        assert not parse_text(text).all_types, text
    # A type named beside "all data types", and a one-type mode, get a question.
    both = parse_text("library for fp16 and all data types on gfx942")
    assert both.all_types and any("fp16 and all data types" in q for q in both.questions)
    analytical = parse_text("all data types on gfx942 for 64x64x64, cpu only")
    assert analytical.mode == "analytical"
    assert any("applies to a library build" in q for q in analytical.questions)
    # A stated budget stays the whole request's; the structured field works alike.
    budgeted = parse_text("library for all data types on gfx942 within 20 minutes, no GPU")
    assert budgeted.time_budget_s == 1200 and not budgeted.questions
    structured = from_arguments({"arch": "gfx942", "mode": "library", "all_types": True})
    assert structured.all_types and not structured.questions
    named = from_arguments(
        {"arch": "gfx942", "mode": "library", "all_types": True, "a_type": "bf16"}
    )
    assert any("bf16 and all data types" in q for q in named.questions)
    with pytest.raises(ValueError, match="all_types must be true or false"):
        from_arguments({"arch": "gfx942", "all_types": "yes"})
    # Without "all data types" the type question stays.
    assert any(
        q.startswith("Which input data type") for q in parse_text("library on gfx942").questions
    )


def test_reads_sizes_modes_and_backends():
    gpu_request = parse_text(
        "most optimized fp16 kernel for M=4096 N=1024 K=512 on my MI300X, I have the GPU"
    )
    assert gpu_request.mode == "gpu" and gpu_request.backend == "gpu"
    assert gpu_request.problems == [dict(m=4096, n=1024, k=512, batch=1)]
    cpu = parse_text(
        "fp8 inputs, bf16 output, no bias, 8192x1024x4096 batch 4 on gfx942, cpu only, roofline"
    )
    assert cpu.mode == "analytical" and cpu.backend == "roofline"
    assert cpu.problems == [dict(m=8192, n=1024, k=4096, batch=4)]
    assert cpu.spec.bias is False and cpu.spec.d == "B"
    # gfx942 uses the FNUZ 8-bit floats.
    assert cpu.spec.resolved("gfx942").a == "F8N"
    assert parse_text("fp8 on gfx950 4kx4kx4k").spec.resolved("gfx950").a == "F8"
    assert parse_text("fp8 on gfx950 4kx4kx4k").problems == [dict(m=4096, n=4096, k=4096, batch=1)]


def test_asks_instead_of_guessing():
    request = parse_text("GEMM 4096x4096x4096")
    assert any("architecture" in question for question in request.questions)
    assert any("data type" in question for question in request.questions)
    assert any("Which mode" in question for question in request.questions)
    with pytest.raises(engine.NeedsInput) as error:
        engine.rank(request, progress=quiet)
    assert any("architecture" in question for question in error.value.questions)


def test_structured_fields_override_the_description():
    request = from_arguments(
        {
            "description": "fp16 NN on gfx942, analytical",
            "a_type": "bf16_r",
            "transpose": "TN",
            "problems": ["128x256x512", {"m": 1, "n": 2, "k": 3, "batch": 4}],
        }
    )
    assert request.spec.a == "B" and request.spec.trans_a and not request.spec.trans_b
    assert request.problems[1] == dict(m=1, n=2, k=3, batch=4)
    assert request.mode == "analytical" and not request.questions
    with pytest.raises(ValueError):
        problems_from(["12x34"])
    with pytest.raises(ValueError):
        type_char("fp17")
    with pytest.raises(ValueError):
        from_arguments({"arch": "gfx942", "a_type": "fp16", "backend": "magic"})


@pytest.mark.parametrize(
    "text",
    [
        "fp16 NN gfx942 64x64x64 without using a GPU",
        "I do not have a GPU, 64x64x64 fp16 on gfx942",
        "do not benchmark on GPU, fp16 64x64x64 gfx942",
        "fp16 64x64x64 gfx942, no GPU please",
        "fp16 64x64x64 gfx942, I don't have access to a GPU",
    ],
)
def test_a_refused_gpu_is_never_read_as_permission(text):
    request = parse_text(text)
    assert request.no_gpu and request.mode == "analytical" and request.backend != "gpu"


def test_contradictory_gpu_instructions_are_asked_about():
    request = parse_text("I have a GPU but don't benchmark, fp16 gfx942 64x64x64")
    assert request.mode is None and request.questions
    assert "rules out a GPU" in request.questions[0]
    forced = from_arguments({"description": "fp16 gfx942 64x64x64 without a GPU", "mode": "gpu"})
    assert any("rules out a GPU" in question for question in forced.questions)


def test_sizes_with_commas_lists_and_batches():
    assert parse_text("M=128,N=64,K=32 fp16").problems == [dict(m=128, n=64, k=32, batch=1)]
    assert parse_text("1024x1024x1024,2048x2048x2048 fp16").problems == [
        dict(m=1024, n=1024, k=1024, batch=1),
        dict(m=2048, n=2048, k=2048, batch=1),
    ]
    assert parse_text("1,024x2kx512 fp16").problems == [dict(m=1024, n=2048, k=512, batch=1)]
    library_request = parse_text("library fp16 gfx942 batch 8")
    assert library_request.batch == 8 and not library_request.problems
    with pytest.raises(ValueError):
        parse_text("fp16 99999999999x2x2")


def test_type_roles_negations_layout_and_architectures():
    request = parse_text("int8 inputs int32 output gfx942 cpu only 64x64x64")
    assert (request.spec.a, request.spec.d) == ("I8", "I")
    accumulate = parse_text("fp32 accumulation only gfx942")
    assert accumulate.spec.compute == "S" and accumulate.spec.a is None
    assert any("input data type" in question for question in accumulate.questions)
    flags = parse_text("bias disabled, gradient off fp16 gfx942 library")
    assert flags.spec.bias is False and flags.spec.gradient is False
    assert parse_text("with bias and no gradient fp16").spec.bias is True
    assert parse_text("no transpose A fp16").spec.trans_a is False
    assert parse_text("A transposed fp16").spec.trans_a is True
    assert parse_text("fp16 on gfx90a").arch == "gfx90a"
    assert parse_text("fp16 on gfx1250-strict").arch == "gfx1250-strict"
    # TF32 is FP32 storage: its output defaults to FP32.
    assert parse_text("tf32 gfx942").spec.resolved("gfx942").d == "S"


def test_budgets_targets_and_backends():
    twenty = parse_text("Origami library for bf16 gfx950, no GPU, in twenty minutes")
    assert twenty.time_budget_s == 1200
    assert parse_text("library fp16 gfx942 within 1 hour 30 minutes").time_budget_s == 5400
    roofline = parse_text("library fp16 gfx942 80% of roofline")
    assert roofline.basis == "roofline" and roofline.backend == "auto"
    assert parse_text("library fp16 gfx942 not formocast, use roofline").backend == "roofline"
    origami = parse_text("build an Origami library with the origami model, fp16 gfx942")
    assert origami.backend == "origami-analytical"
    assert parse_text("an Origami library for fp16 on gfx942").backend == "auto"
    several = parse_text("library fp16 gfx942 with roofline and formocast")
    assert any("several analytical backends" in question for question in several.questions)
    assert any("not between 0 and 100" in q for q in parse_text("library fp16 150%").questions)


# --- corpus ---------------------------------------------------------------------------------


def test_finds_the_exact_problem_type_and_its_pool(root):
    entries = corpus.scan(root)
    assert len(entries) == 3 and {entry.arch for entry in entries} == {"gfx942"}
    spec = parse_text("fp16 NN gfx942").spec.resolved("gfx942")
    matches = corpus.match(spec, "gfx942", root)
    assert matches[0].exact and matches[0].entry.path == root / HHS
    family = corpus.problem_family(matches)
    assert {item.entry.library_type for item in family} == {"Equality", "FreeSize"}
    kernels, _ = corpus.pool([item.entry for item in family])
    assert len({kernel.key for kernel in kernels}) == len(kernels) > 10
    assert any(kernel.exact_rows for kernel in kernels)
    # A second scan reads the cache file instead of the headers.
    assert list(root.parent.joinpath("cache").rglob("logic-index-*.json"))
    assert corpus.scan(root) == entries


def test_a_missing_problem_type_names_the_nearest_files(root):
    request = from_arguments(
        {
            "arch": "gfx942",
            "a_type": "fp16",
            "bias": True,
            "mode": "analytical",
            "problems": ["64x64x64"],
        }
    )
    with pytest.raises(engine.NeedsInput) as error:
        engine.context(request, root)
    assert "nearest differ in" in error.value.questions[0]
    assert "bias" in error.value.questions[0]
    unknown = from_arguments(
        {"arch": "gfx90a", "a_type": "fp16", "mode": "analytical", "problems": ["64x64x64"]}
    )
    with pytest.raises(engine.NeedsInput, match="No logic file targets gfx90a"):
        engine.context(unknown, root)


def test_headers_are_read_in_any_order_and_devices_by_folder(tmp_path, monkeypatch):
    isolate_cache(monkeypatch, tmp_path)
    root = tmp_path / "logic"
    late = root / "gfx950/Origami/Origami_nta4/gfx950_Cijk_Ailk_Bljk_HHS_BH_UserArgs.yaml"
    late.parent.mkdir(parents=True)
    late.write_text(
        "ArchitectureName: gfx950\nCUCount: null\nDefaultSolution:\n  DepthU: 64\n"
        "Solutions:\n- {SolutionIndex: 0}\nProblemType:\n  DataType: 4\n  TransposeA: false\n"
        "  TransposeB: false\nExactLogic: null\nLibraryType: Prediction\n",
        encoding="utf-8",
    )
    (root / "gfx950/Origami/broken.yaml").write_text("not: [logic\n", encoding="utf-8")
    (root / "gfx950/Origami/link.yaml").symlink_to(late)
    entries = corpus.scan(root)
    assert len(entries) == 1
    entry = entries[0]
    assert (entry.arch, entry.device, entry.variant) == ("gfx950", "gfx950", "Origami_nta4")
    assert entry.library_type == "Prediction" and entry.problem_type["DataType"] == 4
    assert corpus.scan_failures(root) == ["gfx950/Origami/broken.yaml"]


@needs_generator
def test_families_keep_fused_operations_and_handwritten_kernels_out(tmp_path, monkeypatch):
    isolate_cache(monkeypatch, tmp_path)
    root = make_root(tmp_path / "logic", WIDE)
    # A plain bf16 TN request never pools the fused all-to-all GEMM with the plain one.
    request = from_arguments(
        {"arch": "gfx950", "a_type": "bf16", "transpose": "TN", "mode": "analytical"}
    )
    ctx = engine.context(request, root)
    assert [item.entry.path for item in ctx.family] == [root / BBS_TN]
    assert all(kernel.source != root / A2A for kernel in ctx.kernels)
    # Handwritten kernels (CustomKernel with generated: false) never enter a pool.
    handwritten = corpus.read_logic(root / HANDWRITTEN)
    assert handwritten["Solutions"] and all(
        corpus.unchecked({**(handwritten.get("DefaultSolution") or {}), **solution})
        for solution in handwritten["Solutions"]
    )
    fp16 = from_arguments({"arch": "gfx950", "a_type": "fp16", "transpose": "TN"})
    with pytest.raises(engine.Failed, match="handwritten"):
        engine.context(fp16, root)
    # The Stream-K file of the HHS family is classified by the normalized execution policy.
    hhs = engine.context(
        from_arguments({"arch": "gfx942", "a_type": "fp16", "transpose": "NN"}), root
    )
    by_source = {}
    for kernel in hhs.kernels:
        by_source.setdefault(kernel.source.name, set()).add(kernel.stream_k)
    stream = [kernel for kernel in hhs.kernels if kernel.source == root / STREAM_K]
    assert stream and all(kernel.stream_k for kernel in stream)
    assert models.OrigamiProbe.refuses(stream[0].solution, stream[0].stream_k)


# --- models ---------------------------------------------------------------------------------


def geometry(**changes):
    values = dict(
        tile0=256,
        tile1=256,
        depth=64,
        split=1,
        stream_k=False,
        threads=256,
        wave=64,
        lds=32768,
        matrix=True,
        swap=False,
    )
    values.update(changes)
    return models.Geometry(**values)


def test_the_roofline_counts_tiles_waves_and_bytes():
    device = models.hardware("gfx942")
    model = models.Roofline(device)
    types = models.Types("H", "H", "H", "S")
    small = dict(m=1024, n=1024, k=1024, batch=1)
    large = dict(m=8192, n=8192, k=8192, batch=1)
    for size in (small, large):
        value, reason = model.latency(geometry(), size, types)
        assert reason is None and value >= models.ideal_us(size, types, device) - 1e-9
    assert model.latency(geometry(), large, types)[0] > model.latency(geometry(), small, types)[0]
    # A big tile wastes most of a small problem; a smaller one does not.
    tiny = dict(m=64, n=64, k=8192, batch=1)
    assert (
        model.latency(geometry(tile0=64, tile1=64), tiny, types)[0]
        < model.latency(geometry(), tiny, types)[0]
    )
    # The runtime's automatic split helps a long, narrow K, and is bounded by the loop count.
    narrow = dict(m=256, n=256, k=65536, batch=1)
    assert (
        model.latency(geometry(split=0), narrow, types)[0]
        < model.latency(geometry(split=1), narrow, types)[0]
    )
    assert (
        model.latency(geometry(split=64, depth=64), dict(m=64, n=64, k=64, batch=1), types)[0]
        is None
    )
    assert models.hardware("gfx942", 80).compute_units == 80
    with pytest.raises(ValueError, match="no nominal limits"):
        models.hardware("gfx9999")
    custom = models.hardware(
        "gfx9999",
        override=dict(compute_units=8, clock_ghz=1.0, hbm_gbps=100.0, peak_tflops={"f16": 10.0}),
    )
    assert custom.source == "nominal, with overrides" and custom.peak("H", "H", "S") == 10.0


def test_kernel_predicates_decide_applicability():
    types = models.Types("H", "H", "H", "S")
    size = dict(m=100, n=64, k=80, batch=1)
    assert (
        models.not_applicable({"AssertFree0ElementMultiple": 8}, size, types)
        == "AssertFree0ElementMultiple 8"
    )
    assert models.not_applicable({"AssertSummationElementMultiple": 32}, size, types) is not None
    assert models.not_applicable({"AssertSizeLessThan": [{3: 64}]}, size, types) is not None
    assert models.not_applicable({"AssertSizeGreaterThan": {1: 8}}, size, types) is None
    assert models.not_applicable({"AssertAIGreaterThanEqual": 1e6}, size, types) is not None
    assert models.not_applicable({}, size, types) is None


def test_runtime_predicates_of_the_generator_are_checked():
    types = models.Types("H", "H", "H", "S")
    nn = {"TransposeA": False, "TransposeB": False}
    wide = {"GlobalReadVectorWidthA": 8, "GlobalReadVectorWidthB": 8}
    tiny = dict(m=1, n=64, k=128, batch=1)
    assert models.not_applicable(wide, tiny, types, nn) == "LeadingFree0SizesGreaterOrEqual 8"
    assert models.not_applicable(wide, dict(tiny, m=8), types, nn) is None
    tn = {"TransposeA": True, "TransposeB": True}
    assert models.not_applicable(wide, dict(tiny, n=4), types, tn) is not None
    split = {"GlobalSplitU": 4, "_GlobalAccumulation": "MultipleBuffer"}
    short = dict(tiny, m=64, k=64)
    assert "GlobalSplitUCheckMinK" in models.not_applicable(split, short, types, nn)
    assert models.not_applicable(split, dict(short, k=128), types, nn) is None
    assert models.not_applicable(split, short, types, nn, stream_k=True) is None
    assert models.not_applicable({"BatchSizeEqual": 2}, tiny, types, nn) == "BatchSizeEqual 2"
    store = {"BufferStore": True, "MacroTile1": 256}
    huge = dict(m=1 << 24, n=512, k=64, batch=1)
    assert models.not_applicable(store, huge, types, nn) == "BufferStoreOffsetLimitCheck"


def test_backends_are_checked_against_the_device(tmp_path, monkeypatch):
    scorer = tmp_path / "origami-score"
    scorer.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    scorer.chmod(0o755)
    monkeypatch.setenv("KINTSUGI_SCORER", str(scorer))
    assert models.resolve("auto", "gfx942", 304) == "origami-analytical"
    assert models.resolve("auto", "gfx90a") == "roofline"
    assert models.resolve("auto", "gfx942", 80) == "roofline"
    with pytest.raises(ValueError, match="no hardware model for gfx90a"):
        models.resolve("formocast", "gfx90a")
    with pytest.raises(ValueError, match="304 CUs, not 80"):
        models.resolve("origami-analytical", "gfx942", 80)
    kernel = _Kernel("k")
    kernel.solution = {"PrefetchGlobalRead": 1}
    plan, _ = models.OrigamiProbe("formocast", compute_units=80)._probe(
        tmp_path, [kernel], [(0, 0)], _HEADER, [dict(m=64, n=64, k=64, batch=1)]
    )
    assert plan["compute_units"] == 80


def test_the_probe_says_why_a_kernel_or_a_scorer_cannot_be_probed(tmp_path, monkeypatch):
    from .. import scoring

    sent = []

    def predict(self, plan):  # what an origami-score built before structural edits answers
        sent.extend(plan["edits"])
        rows = [
            dict(edit_id=edit["id"], status="unsupported", detail="unsupported parameter")
            for edit in plan["edits"]
        ]
        return {"predictions": rows}

    monkeypatch.setattr(scoring.OrigamiScorer, "predict", predict)
    kernels = [_Kernel("probed"), _Kernel("no-pgr"), _Kernel("bool-pgr")]
    kernels[0].solution = {"PrefetchGlobalRead": 1}
    kernels[2].solution = {"PrefetchGlobalRead": True}
    probe = models.OrigamiProbe("formocast", sys.executable)
    size = [dict(m=64, n=64, k=64, batch=1)]
    scores = probe.scores(kernels, [(0, 0), (1, 0), (2, 0)], _HEADER, size)
    assert not scores.latency and [edit["solution_index"] for edit in sent] == [0]
    assert sent[0]["tier"] == "compile_time" and sent[0]["param"] == models.PROBE_PARAM
    assert scores.reasons == {
        probe.stale(): 1,
        models.OrigamiProbe.unprobeable(kernels[1].solution): 2,
    }
    assert "predates structural" in probe.stale()
    assert "no PrefetchGlobalRead" in models.OrigamiProbe.unprobeable({})


_HEADER = {
    "ArchitectureName": "gfx942",
    "ProblemType": {"DataType": 4, "TransposeA": False, "TransposeB": False},
}


# --- selection ------------------------------------------------------------------------------


class _Kernel:
    def __init__(self, name):
        self.name = self.key = name
        self.solution = {}
        self.stream_k = False


def synthetic(latencies):
    """A matrix from rows of latencies (None: no answer)."""
    kernels = [_Kernel(f"k{row}") for row in range(len(latencies))]
    problems = [
        dict(m=64 * (column + 1), n=64, k=64, batch=1) for column in range(len(latencies[0]))
    ]
    scores = models.Scores({"name": "test"})
    for row, values in enumerate(latencies):
        for column, value in enumerate(values):
            if value is not None:
                scores.latency[row, column] = value
    return select.Matrix(
        kernels, problems, models.Types("H", "H", "H", "S"), models.hardware("gfx942"), scores
    )


def test_the_cover_is_greedy_then_refined():
    matrix = synthetic(
        [
            [1.0, 1.0, 9.0, 9.0],  # fast on the first half
            [9.0, 9.0, 1.0, 1.0],  # fast on the second half
            [1.1, 1.1, 1.1, 1.1],  # within 10% everywhere
            [2.0, None, 2.0, 2.0],
        ]
    )
    loose = select.cover(matrix, 0.8)
    report = loose.report()
    # Kernel 2 alone covers every size; the refinement then adds the two specialists.
    assert loose.chosen == [2, 0, 1] and report["first_covering_kernels"] == 1
    assert report["refinement_kernels"] == 2 and report["all_sizes_at_target"]
    assert loose.stopped == "refinement gain below threshold"
    exact = select.cover(matrix, 1.0)
    assert sorted(exact.chosen[:2]) == [0, 1] and exact.covering == 2
    assert exact.report()["sizes_at_target"] == 4 and exact.report()["min_efficiency"] == 1.0
    capped = select.cover(matrix, 1.0, max_kernels=1)
    assert capped.stopped == "kernel limit" and capped.report()["fraction_at_target"] == 0.5
    # A spent deadline still chooses one kernel, and says what stopped it.
    late = select.cover(matrix, 1.0, deadline=time.monotonic() - 1)
    assert len(late.chosen) == 1 and late.stopped == "time budget"
    matrix.drop({0, 1})
    assert matrix.best == [1.1, 1.1, 1.1, 1.1]


def test_coverage_counts_unserved_sizes_exactly():
    matrix = synthetic([[1.0, None], [None, 1.0]])
    report = select.cover(matrix, 0.8, max_kernels=1).report()
    assert report["sizes_served"] == 1 and report["sizes_unserved"] == 1
    assert not report["all_sizes_at_target"] and report["fraction_at_target"] == 0.5
    assert report["statistics_over"] == "served sizes" and report["min_efficiency"] == 1.0
    assert report["unserved"][0]["problem"] == matrix.problems[1]
    many = synthetic([[1.0] * 20000 + [None]])
    big = select.cover(many, 0.8).report()
    assert not big["all_sizes_at_target"] and big["fraction_at_target"] < 1.0


def test_the_modeled_matrix_is_bounded(monkeypatch):
    monkeypatch.setattr(select, "MAX_CELLS", 100)
    with pytest.raises(ValueError, match="exceed 100 modeled pairs"):
        select.evaluate(
            [_Kernel("k")] * 11,
            [dict(m=64, n=64, k=64, batch=1)] * 10,
            {},
            models.Types("H", "H", "H", "S"),
            models.hardware("gfx942"),
            "roofline",
        )
    tuned = [dict(m=3 + index, n=3, k=3, batch=1) for index in range(50)]
    problems, notes = select.fit_coverage(1, 60, tuned)
    assert len(problems) == 100 and notes


# --- end to end on the CPU ------------------------------------------------------------------


def request_for(**changes):
    fields = dict(arch="gfx942", a_type="fp16", transpose="NN", backend="roofline")
    fields.update(changes)
    return from_arguments(fields)


@needs_generator
def test_analytical_mode_writes_an_equality_file_the_loader_accepts(root, tmp_path):
    sizes = ["4096x4096x1024", "128x8192x2048", "1000x300x5000x4"]
    request = request_for(mode="analytical", problems=sizes)
    result = engine.analytical(request, tmp_path / "out", logic_root=root, progress=quiet)
    assert result["validation"]["status"] == "accepted"
    assert result["validation"]["exact_rows"] == 3
    path = result["logic_file"]
    data = corpus.read_logic(path)
    assert data["LibraryType"] == "Equality" and data["IndexOrder"] == [2, 3, 0, 1]
    assert [row[0][:4] for row in data["ExactLogic"]] == [
        [4096, 4096, 1, 1024],
        [128, 8192, 1, 2048],
        [1000, 300, 4, 5000],
    ]
    # Each size names the kernel the model ranks first.
    ranked = engine.rank(request, logic_root=root, top=1, progress=quiet)["ranking"]
    for size, best in zip(result["sizes"], ranked):
        assert size["kernel"] == best["candidates"][0]["kernel"]
        assert size["predicted_us"] >= size["ideal_us"] - 1e-6
    # Copies get new UIDs that no source kernel uses.
    sources = {
        kernel.solution.get("SolutionUID") for kernel in engine.context(request, root).kernels
    }
    uids = [solution["SolutionUID"] for solution in data["Solutions"]]
    assert len(set(uids)) == len(uids) and not set(uids) & sources
    assert result["evidence"] == "analytical" and result["backend"]["name"] == "roofline"
    assert result["outcome"] == "accepted"
    assert open(path, encoding="utf-8").read().startswith("# Generated by hipBLASLt Kintsugi")
    # The install hint keeps the tree's device directory and gives argument lists.
    assert result["install"]["logic_tree_path"] == (
        f"aquavanjaram/gfx942/Equality/{os.path.basename(path)}"
    )
    assert result["install"]["copy_argv"][-1] == str(root / result["install"]["logic_tree_path"])
    # A second run into the same directory never replaces the file.
    with pytest.raises(FileExistsError):
        engine.analytical(request, tmp_path / "out", logic_root=root, progress=quiet)


@needs_generator
def test_a_tiny_size_gets_a_kernel_whose_predicates_admit_it(tmp_path, monkeypatch):
    isolate_cache(monkeypatch, tmp_path)
    root = make_root(tmp_path / "logic", WIDE)
    request = request_for(mode="analytical", problems=["1x64x128"])
    result = engine.analytical(request, tmp_path / "out", logic_root=root, progress=quiet)
    assert result["validation"]["status"] == "accepted"
    ctx = engine.context(request, root)
    chosen = next(k for k in ctx.kernels if k.name == result["sizes"][0]["kernel"])
    types = models.Types("H", "H", "H", "S")
    assert (
        models.runtime_predicates(
            chosen.solution, request.problems[0], ctx.header["ProblemType"], types
        )
        is None
    )
    # Kernels whose leading-free-size predicate rejects M=1 were left out, and counted.
    assert any(reason.startswith("LeadingFree0") for reason in result["unscored"])


def test_file_names_never_leave_the_output_directory(tmp_path):
    name = "gfx942_Cijk_Ailk_Bljk_HHS_BH_UserArgs.yaml"
    assert library.file_name(name, "gfx942", "aquavanjaram") == "aquavanjaram" + name[6:]
    for schedule in ("../../sibling/override", "a/b", ".hidden", "x\x00"):
        with pytest.raises(ValueError):
            library.file_name(name, "gfx942", schedule)
    target = tmp_path / "out" / "x.yaml"
    library.publish(target, b"one")
    with pytest.raises(FileExistsError):
        library.publish(target, b"two")
    assert target.read_bytes() == b"one"


@needs_generator
def test_library_mode_covers_every_size_within_the_budget(root, tmp_path):
    request = parse_text(
        "Build me a complete Origami library for fp16 NN GEMM on gfx942 with 80% or above "
        "performance without using any GPUs, within 1 minute, use roofline"
    )
    started = time.monotonic()
    result = engine.build_library(request, tmp_path / "lib", logic_root=root, progress=quiet)
    assert time.monotonic() - started < 60
    assert result["target_met"] and result["budget"]["within_budget"]
    assert result["outcome"] == "accepted"
    coverage = result["coverage"]
    assert coverage["all_sizes_at_target"] and coverage["min_efficiency"] >= 0.8
    assert coverage["sizes"] == result["coverage_sizes"]["count"] >= 64
    assert len(result["kernels"]) == coverage["kernels"] == result["validation"]["solutions"]
    assert sum(kernel["sizes_won"] for kernel in result["kernels"]) == coverage["sizes"]
    data = corpus.read_logic(result["logic_file"])
    assert data["LibraryType"] == "Prediction" and data["ExactLogic"] is None
    assert result["install"]["logic_tree_path"].endswith(
        f"Origami/{os.path.basename(result['logic_file'])}"
    )
    # A stricter target takes at least as many kernels.
    strict = engine.build_library(
        request_for(mode="library", target_efficiency=0.99, time_budget_s=60),
        tmp_path / "strict",
        logic_root=root,
        progress=quiet,
    )
    assert strict["coverage"]["kernels"] >= coverage["kernels"]
    # The roofline basis reports sizes no kernel of the pool can reach.
    roofline = engine.build_library(
        request_for(mode="library", target_efficiency=0.99, time_budget_s=60),
        tmp_path / "roofline",
        logic_root=root,
        basis="roofline",
        progress=quiet,
    )
    assert roofline["coverage"]["basis"] == "roofline"
    report = roofline["coverage"]
    assert (
        report["sizes_at_target"] + report["sizes_unreachable_by_pool"]
        >= report["sizes"] - len(report["below_target"]) - 1
    )


@needs_generator
def test_a_kernel_the_loader_refuses_is_replaced(root, tmp_path, monkeypatch):
    real = library.validate
    seen = []

    def validate(path, rows=None):
        seen.append(path)
        if len(seen) == 1:
            return {"status": "refused", "detail": "test", "invalid_slots": [0]}
        return real(path, rows)

    monkeypatch.setattr(library, "validate", validate)
    request = request_for(mode="analytical", problems=["4096x4096x1024"])
    result = engine.analytical(request, tmp_path / "out", logic_root=root, progress=quiet)
    assert len(seen) == 2 and result["validation"]["status"] == "accepted"
    assert len(result["validation"]["refused_kernels"]) == 1
    assert result["sizes"][0]["kernel"] != result["validation"]["refused_kernels"][0]
    # Refused files are loaded in a scratch directory and never published.
    assert seen[0].parent != tmp_path / "out"


@needs_generator
def test_a_refused_file_is_not_published_and_fails(root, tmp_path, monkeypatch):
    monkeypatch.setattr(
        library, "validate", lambda path, rows=None: {"status": "refused", "detail": "no"}
    )
    request = request_for(mode="analytical", problems=["4096x4096x1024"])
    result = engine.analytical(request, tmp_path / "out", logic_root=root, progress=quiet)
    assert result["outcome"] == "failed" and result["logic_file"] is None
    assert "install" not in result and not (tmp_path / "out").exists()


@needs_generator
def test_type_mismatches_refuse_the_file(tmp_path, monkeypatch):
    import tensilelite.Kintsugi.logic_loader as loader

    class Loaded:
        solutions = [{"Valid": True}]
        typeMismatches = {"DataType": "mismatch"}
        exactLogic = []

    monkeypatch.setattr(loader, "load_logic", lambda path: Loaded())
    verdict = library.validate(tmp_path / "x.yaml")
    assert verdict["status"] == "refused" and "type mismatches" in verdict["detail"]


@needs_generator
def test_a_spent_budget_is_reported_not_hidden(root, tmp_path):
    request = request_for(mode="library", time_budget_s=0.001)
    result = engine.build_library(request, tmp_path / "lib", logic_root=root, progress=quiet)
    assert not result["target_met"] and result["outcome"] != "accepted"
    assert result["budget"]["model_complete"] is False
    assert result["unscored"]
    if result["validation"]["status"] == "not written":
        assert "time budget" in result["validation"]["detail"]


def gpu_records(winner, runner_up):
    return [
        {"index": 7, "uid": "0uNotInThePool", "kernel_name": "rocroller_kernel", "us": 5.0},
        {"index": 11, "uid": winner.solution["SolutionUID"], "us": 9.0},
        {"index": 12, "name": runner_up.solution["SolutionNameMin"], "us": 12.0},
        {"index": 13, "kernel_name": "broken", "us": 1.0, "status": "error"},
    ]


@needs_generator
def test_gpu_mode_times_installed_kernels_and_writes_the_measured_winner(
    root, tmp_path, monkeypatch
):
    fake_gpu(monkeypatch, tmp_path)
    monkeypatch.setenv("HIPBLASLT_TUNING_FILE", str(tmp_path / "tuning.txt"))
    request = request_for(mode="gpu", backend="gpu", problems=["640x480x320", "1000x300x5000"])
    kernels = engine.context(request, root).kernels
    winner, runner_up = kernels[3], kernels[5]
    bench, sweep = fake_bench(tmp_path, gpu_records(winner, runner_up))
    result = gpu.optimize(
        request, tmp_path / "gpu", logic_root=root, bench=str(bench), devices="0", progress=quiet
    )
    assert result["evidence"] == "measured" and result["outcome"] == "accepted"
    first = result["sizes"][0]
    assert first["kernels_timed"] == 3 and first["failed_records"] == 1
    assert first["fastest_installed"]["uid"] == "0uNotInThePool"
    assert first["chosen"]["kernel"] == winner.name and first["chosen"]["measured_us"] == 9.0
    assert "not a generator-checked kernel" in first["note"]
    assert first["analytical_choice"]["predicted_us"] > 0
    assert "runtime_edits" not in first  # not an exact row of a shipped file
    assert result["validation"]["status"] == "accepted"
    data = corpus.read_logic(result["logic_file"])
    assert len(data["Solutions"]) == 1 and len(data["ExactLogic"]) == 2
    invocations = calls(sweep)
    assert len(invocations) == 2
    for argv in invocations:
        assert argv[argv.index("--algo_method") + 1] == "all"
        assert "--use_gpu_timer" in argv and "--adaptive" in argv
        assert argv[argv.index("--a_type") + 1] == "f16_r"


@needs_generator
@pytest.mark.parametrize(
    "change, reason",
    [
        ({"schema": "other/1"}, "unknown record schema"),
        ({"problem": {"m": 641}}, "problem m"),
        ({"arch": "gfx950"}, "device gfx950"),
        ({"cus": 80}, None),  # a CU-agnostic logic file takes any CU count
        ({"timing_status": "noisy"}, "timing noisy"),
        ({"failures": 2}, "failed the bench's checks"),
    ],
)
def test_gpu_mode_rejects_records_of_another_problem_or_device(
    root, tmp_path, monkeypatch, change, reason
):
    fake_gpu(monkeypatch, tmp_path)
    request = request_for(mode="gpu", problems=["640x480x320"])
    kernel = engine.context(request, root).kernels[3]
    record = dict({"index": 1, "uid": kernel.solution["SolutionUID"], "us": 9.0}, **change)
    bench, _ = fake_bench(tmp_path, [record])
    result = gpu.optimize(
        request, tmp_path / "gpu", logic_root=root, bench=str(bench), progress=quiet
    )
    size = result["sizes"][0]
    if reason is None:
        assert size["chosen"]["kernel"] == kernel.name
        return
    assert size["chosen"] is None and result["evidence"] == "none"
    assert result["outcome"] == "failed" and result["logic_file"] is None
    assert any(key.startswith(reason) for key in size["rejected_records"])


@needs_generator
def test_gpu_mode_trusts_uids_over_names_and_fails_on_a_bad_exit(root, tmp_path, monkeypatch):
    fake_gpu(monkeypatch, tmp_path)
    request = request_for(mode="gpu", problems=["640x480x320"])
    kernel = engine.context(request, root).kernels[3]
    # A record with an unknown nonzero UID is never matched to a pool kernel by name.
    conflicting = {"index": 1, "uid": "0uFromAnotherBuild", "name": kernel.name, "us": 9.0}
    bench, _ = fake_bench(tmp_path, [conflicting])
    result = gpu.optimize(
        request, tmp_path / "a", logic_root=root, bench=str(bench), progress=quiet
    )
    assert result["sizes"][0]["chosen"] is None and result["outcome"] == "failed"
    good = {"index": 1, "uid": kernel.solution["SolutionUID"], "us": 9.0}
    bench, _ = fake_bench(tmp_path, [good], exit_code=3)
    with pytest.raises(RuntimeError, match="exited with status 3"):
        gpu.optimize(request, tmp_path / "b", logic_root=root, bench=str(bench), progress=quiet)


@needs_generator
def test_gpu_mode_narrows_devices_and_drops_tuning_overrides(root, tmp_path, monkeypatch):
    monkeypatch.setenv("HIP_VISIBLE_DEVICES", "-1")
    request = request_for(mode="gpu", problems=["640x480x320"])
    bench, sweep = fake_bench(tmp_path, [])
    with pytest.raises(engine.NeedsInput, match="No GPU is visible"):
        gpu.optimize(request, tmp_path / "gpu", logic_root=root, bench=str(bench), progress=quiet)
    assert calls(sweep) == []
    monkeypatch.setenv("HIPBLASLT_TUNING_FILE", "x")
    environment = gpu.bench_environment("1")
    assert environment["HIP_VISIBLE_DEVICES"] == "1" and "HIPBLASLT_TUNING_FILE" not in environment
    with pytest.raises(ValueError, match="one GPU index"):
        gpu._devices("0,1")


def test_gpu_mode_refuses_a_request_that_rules_out_a_gpu(root, tmp_path, monkeypatch):
    fake_gpu(monkeypatch, tmp_path)
    bench, sweep = fake_bench(tmp_path, [])
    request = from_arguments(
        {"description": "fp16 NN gfx942 64x64x64 without using a GPU", "mode": "gpu"}
    )
    with pytest.raises(engine.NeedsInput, match="rules out a GPU"):
        gpu.optimize(request, tmp_path / "gpu", logic_root=root, bench=str(bench), progress=quiet)
    assert calls(sweep) == []


@needs_generator
def test_gpu_time_budget_stops_the_bench_and_keeps_what_was_measured(root, tmp_path, monkeypatch):
    fake_gpu(monkeypatch, tmp_path)
    request = request_for(mode="gpu", problems=["640x480x320", "1000x300x5000"], time_budget_s=30)
    kernel = engine.context(request, root).kernels[3]
    bench, _ = fake_bench(
        tmp_path, [{"index": 1, "uid": kernel.solution["SolutionUID"], "us": 9.0}]
    )
    real = gpu.sweep
    calls_made = []

    def sweep(*arguments, **options):
        calls_made.append(options["timeout"])
        if len(calls_made) == 2:
            raise gpu.TimedOut("hipblaslt-bench ran past the time budget and was stopped")
        return real(*arguments, **options)

    monkeypatch.setattr(gpu, "sweep", sweep)
    result = gpu.optimize(
        request, tmp_path / "gpu", logic_root=root, bench=str(bench), progress=quiet
    )
    assert all(timeout <= 30 for timeout in calls_made)
    assert result["outcome"] == "partial" and result["stopped_by"].startswith("time budget")
    assert result["sizes"][0]["chosen"]["kernel"] == kernel.name
    assert "skipped" in result["sizes"][1] and result["logic_file"]


def test_a_timed_out_child_is_stopped_with_its_descendants(tmp_path):
    marker = tmp_path / "grandchild-ran"
    grandchild = tmp_path / "grandchild.py"
    grandchild.write_text(
        f"import time\ntime.sleep(3)\nopen({str(marker)!r}, 'w').close()\n", encoding="utf-8"
    )
    child = tmp_path / "child.py"
    child.write_text(
        "import subprocess, sys, time\n"
        f"subprocess.Popen([sys.executable, {str(grandchild)!r}])\n"
        "time.sleep(30)\n",
        encoding="utf-8",
    )
    started = time.monotonic()
    with pytest.raises(gpu.TimedOut):
        gpu.run([sys.executable, str(child)], cwd=tmp_path, env=dict(os.environ), timeout=1)
    assert time.monotonic() - started < 10
    time.sleep(3.5)
    assert not marker.exists()
    with pytest.raises(gpu.TimedOut):
        gpu.run([sys.executable, "-c", "pass"], cwd=tmp_path, env=None, timeout=0)


def test_runtime_edits_come_from_the_whole_graph():
    def edit(row, param, status="preview", delta=-1.0, **changes):
        item = {
            "node": f"edit:{row}{param}",
            "selector": f"{row}:{param}",
            "exact_index": row,
            "param": param,
            "tier": "runtime",
            "status": status,
            "measurable": True,
            "legality": {"legal": True, "reject_reasons": []},
            "prediction": {"expected_delta_pct": delta},
        }
        item.update(changes)
        return item

    graph = {
        "edits": [
            edit(3, "GlobalSplitU", delta=-1.0),
            edit(3, "WorkGroupMapping", status="not_queued", delta=-4.0),
            edit(3, "StaggerU", status="blocked", delta=-9.0),
            edit(3, "ClusterDim", status="illegal", delta=-8.0),
            edit(3, "PrefetchGlobalRead", tier="compile_time", delta=-7.0),
            edit(3, "Unmeasurable", measurable=False, delta=-6.0),
            edit(1, "GlobalSplitU", delta=-20.0),
        ],
        # Empty on purpose: the summary leaves previews out and is truncated across rows.
        "summary_index": {"next_edits": []},
    }
    ranked = gpu.select_edits(graph, 3, 5)
    assert [item["selector"] for item in ranked] == ["3:WorkGroupMapping", "3:GlobalSplitU"]
    assert gpu.select_edits(graph, 3, 1)[0]["selector"] == "3:WorkGroupMapping"


@needs_generator
def test_gpu_mode_measures_the_graphs_best_runtime_edits_of_an_exact_row(
    root, tmp_path, monkeypatch
):
    fake_gpu(monkeypatch, tmp_path, ids=("0", "2"))
    ctx = engine.context(request_for(mode="gpu", problems=["64x64x64"]), root)
    data = corpus.read_logic(root / HHS)
    (m, n, batch, k, *_), _ = data["ExactLogic"][3]
    request = request_for(mode="gpu", problems=[f"{m}x{n}x{k}x{batch}"])
    kernel = ctx.kernels[0]
    bench, _ = fake_bench(
        tmp_path, [{"index": 1, "uid": kernel.solution["SolutionUID"], "us": 3.0}]
    )
    previews, measured = [], []
    graph = json.loads(
        json.dumps(
            {
                "edits": [
                    {
                        "node": f"edit:{selector}",
                        "selector": selector,
                        "exact_index": int(selector.split(":")[0]),
                        "param": selector.split(":")[1],
                        "tier": "runtime",
                        "status": "preview",
                        "measurable": True,
                        "legality": {"legal": True, "reject_reasons": []},
                        "prediction": {"expected_delta_pct": delta},
                    }
                    for selector, delta in (
                        ("1:GlobalSplitU", -9.0),
                        ("3:WorkGroupMapping", -4.0),
                        ("3:GlobalSplitU", -1.0),
                    )
                ],
                "summary_index": {"next_edits": []},
            }
        )
    )

    def preview(logic, work, graph_path, timeout):
        previews.append((logic, work))
        graph_path.write_text(json.dumps(graph), encoding="utf-8")
        return 0, {}, ""

    def measure(logic, selectors, executable, work, *, devices=None, timeout=1800):
        measured.append((logic, selectors, devices, work))
        return {"status": "measured", "measurements": [], "overlay": None}

    monkeypatch.setattr(gpu, "_preview", preview)
    monkeypatch.setattr(gpu, "measure_edits", measure)
    output = tmp_path / "gpu"
    result = gpu.optimize(
        request, output, logic_root=root, bench=str(bench), devices="2", edits=5, progress=quiet
    )
    edits = result["sizes"][0]["runtime_edits"]
    assert edits["exact_row"] == 3 and [logic for logic, _ in previews] == [root / HHS]
    assert [item["selector"] for item in edits["ranked_by_graph"]] == [
        "3:WorkGroupMapping",
        "3:GlobalSplitU",
    ]
    assert measured[0][:3] == (root / HHS, ["3:WorkGroupMapping", "3:GlobalSplitU"], "2")
    # Each attempt works in a new absolute directory under the output.
    work = measured[0][3]
    assert work.is_absolute() and work.parent == output.resolve()


@pytest.mark.skipif(
    not shutil.which(os.environ.get("KINTSUGI_SCORER", "origami-score")),
    reason="set KINTSUGI_SCORER or put origami-score on PATH",
)
@needs_generator
def test_the_real_graph_proposes_runtime_edits_of_an_exact_row(tmp_path):
    # The graph reads logic only inside this checkout, so this uses the shipped file.
    ranked, problem = gpu.graph_edits(SHIPPED / HHS, 3, tmp_path, limit=3)
    assert problem is None and ranked
    assert all(item["selector"].startswith("3:") for item in ranked)


@pytest.mark.skipif(
    not shutil.which(os.environ.get("KINTSUGI_SCORER", "origami-score")),
    reason="set KINTSUGI_SCORER or put origami-score on PATH",
)
def test_origami_backends_rank_the_grid_kernels(root):
    for backend in ("origami-analytical", "formocast"):
        request = request_for(
            mode="analytical", backend=backend, problems=["4096x4096x1024", "128x8192x2048"]
        )
        result = engine.rank(request, logic_root=root, top=3, progress=quiet)
        assert result["backend"]["name"] == backend and result["prefilter"]["backend"] == "roofline"
        for item in result["ranking"]:
            values = [candidate["predicted_us"] for candidate in item["candidates"]]
            assert (
                values
                and values == sorted(values)
                and all(math.isfinite(value) for value in values)
            )


# What origami-score answers when it refuses the probe edit itself rather than the kernel.
_PROBE_REFUSALS = {
    "unsupported parameter",
    "edit does not start at the incumbent value",
    "expected the stored fields that the edit rewrites",
    "expected the same launch for both kernels",
    "expected TensileLite kernels",
    "The model reads no field that this edit changes.",
    "not the ExactLogic incumbent",
    "exact row mismatch",
    "invalid or duplicate edit id",
}


@pytest.mark.skipif(
    not shutil.which(os.environ.get("KINTSUGI_SCORER", "origami-score")),
    reason="set KINTSUGI_SCORER or put origami-score on PATH",
)
def test_the_origami_probe_edit_is_scorable(root):
    # Fails when origami-score stops accepting the probe edit, which would leave both Origami
    # backends without a single score while every kernel looked merely unsupported.
    request = request_for(mode="analytical", problems=["4096x4096x1024", "128x8192x2048"])
    ctx = engine.context(request, root)
    grid = [
        row
        for row, kernel in enumerate(ctx.kernels)
        if models.OrigamiProbe.refuses(kernel.solution, kernel.stream_k) is None
        and models.OrigamiProbe.unprobeable(kernel.solution) is None
    ]
    assert len(grid) >= 10
    cells = [(row, column) for row in grid for column in range(len(request.problems))]
    for backend in ("origami-analytical", "formocast"):
        probe = models.OrigamiProbe(backend, compute_units=ctx.device.compute_units)
        scores = probe.scores(ctx.kernels, cells, ctx.header, request.problems)
        refused = {reason for reason in scores.reasons if reason in _PROBE_REFUSALS}
        assert not refused and probe.stale() not in scores.reasons, (backend, scores.reasons)
        scored = {row for row, _ in scores.latency}
        assert len(scored) * 2 >= len(grid), (backend, len(scored), len(grid), scores.reasons)
        assert all(math.isfinite(value) and value > 0 for value in scores.latency.values())


def test_auto_resolves_to_a_backend_that_exists(monkeypatch, tmp_path):
    monkeypatch.setenv("KINTSUGI_SCORER", str(tmp_path / "missing"))
    assert models.resolve("auto") == "roofline"
    with pytest.raises(ValueError, match="not installed"):
        models.resolve("formocast", "gfx942")
    with pytest.raises(ValueError):
        models.resolve("gpu")
    assert Request().target_efficiency == 0.8


@needs_generator
def test_library_mode_builds_every_served_data_type(root, tmp_path):
    request = parse_text(
        "Build me a complete Origami library for all data types on gfx942 without using any "
        "GPUs, within 2 minutes, use roofline"
    )
    served, not_served = engine.served_types(request, root)
    # The tree holds a plain FP16 family and a BF16 family with bias.
    assert [label for _, label in served] == ["fp16", "bf16"]
    assert all(not one.all_types and not one.questions for one, _ in served)
    # gfx942 resolves the 8-bit floats to their FNUZ variants.
    assert {item["type"] for item in not_served} >= {
        "fp32",
        "fp64",
        "int8",
        "fp8 (fnuz)",
        "bf8 (fnuz)",
    }
    result = engine.build_libraries(request, tmp_path / "libs", logic_root=root, progress=quiet)
    assert result["kind"] == "library-set" and result["outcome"] == "accepted"
    assert result["budget"]["per_type_s"] == pytest.approx(60)
    rows = result["data_types"]
    assert [row["type"] for row in rows] == ["fp16", "bf16"]
    for row, built in zip(rows, result["libraries"]):
        assert row["outcome"] == built["outcome"] == "accepted"
        assert row["validation"] == "accepted" and row["backend"] == "roofline"
        assert row["kernels"] == len(built["kernels"]) == built["validation"]["solutions"] > 0
        assert row["backend_fallback"] is None
        assert row["sizes_at_target"] == row["coverage_sizes"]
        logic = corpus.read_logic(row["logic_file"])
        assert logic["LibraryType"] == "Prediction"
        assert os.path.dirname(row["logic_file"]) == str(tmp_path / "libs" / row["type"])
    assert result["libraries"][0]["context"]["problem_type"]["a"] == "H"
    assert result["libraries"][1]["context"]["problem_type"]["a"] == "B"


def test_library_set_retries_with_the_roofline_when_origami_scores_no_kernel(
    root, tmp_path, monkeypatch
):
    request = parse_text("library for all data types on gfx942, no GPU, within 2 minutes")
    calls_made = []

    def fake_build(one, directory, **options):
        calls_made.append((one.spec.a, one.backend, str(directory)))
        if one.backend == "auto":
            return {
                "outcome": "failed",
                "backend": {"name": "origami-analytical"},
                "coverage": {"sizes_served": 0},
                "validation": {"status": "not written", "reason": "no_selection", "detail": "x"},
            }
        return {
            "outcome": "accepted",
            "backend": {"name": "roofline"},
            "coverage": {"sizes_served": 5, "sizes_at_target": 5, "sizes": 5},
            "validation": {"status": "accepted"},
            "kernels": [{}],
            "logic_file": str(directory / "f.yaml"),
        }

    monkeypatch.setattr(engine, "build_library", fake_build)
    result = engine.build_libraries(request, tmp_path / "libs", logic_root=root, progress=quiet)
    assert result["outcome"] == "accepted"
    assert [(a, backend) for a, backend, _ in calls_made] == [
        ("H", "auto"),
        ("H", "roofline"),
        ("B", "auto"),
        ("B", "roofline"),
    ]
    assert calls_made[1][2].endswith("fp16/roofline")
    for row in result["data_types"]:
        assert row["backend"] == "roofline" and row["backend_fallback"].startswith(
            "origami-analytical scored no kernel"
        )
    # A named backend never falls back, and a set where no type wrote a file fails.
    calls_made.clear()
    named = parse_text("library for all data types on gfx942, no GPU, use origami")
    monkeypatch.setattr(
        engine,
        "build_library",
        lambda one, directory, **options: calls_made.append(one.backend)
        or {
            "outcome": "failed",
            "backend": {"name": "origami-analytical"},
            "coverage": {"sizes_served": 0},
            "validation": {"status": "not written", "reason": "no_selection"},
        },
    )
    failed = engine.build_libraries(named, tmp_path / "named", logic_root=root, progress=quiet)
    assert calls_made == ["origami-analytical", "origami-analytical"]
    assert failed["outcome"] == "failed" and "no data type" in failed["validation"]["detail"]
