# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Zero-shot (library-free) Origami libraries: the guard, the sampling, the selection and the
runtime's ranking order on the CPU, and, with TensileLite and a current origami-score, one small
synthesis end to end and the library-free MCP server."""

import json
import os

import numpy as np
import pytest
from kintsugi.advisor import models
from kintsugi.advisor.zeroshot import guard, scoring, select, shapes
from kintsugi.mcp.server import Server
from kintsugi.mcp.tools import InvalidArguments

from .advisor_cases import needs_generator


def scorer_ready():
    """A scorer module with ``rank_latency`` that reports ``mi_known`` (the zero-shot build)."""
    try:
        module, _ = scoring.native_module()
    except (ValueError, ImportError, OSError):
        return False
    return hasattr(module, "rank_latency")


def _reports_mi_known():
    if not scorer_ready():
        return False
    module, _ = scoring.native_module()
    result = module.rank_latency(
        "gfx1201",
        {"DataType": "h", "DestDataType": "h", "ComputeDataType": "s"},
        {"MatrixInstruction": []},
        {"m": 1, "n": 1, "k": 1, "batch": 1},
    )
    return "mi_known" in result


needs_scorer = pytest.mark.skipif(
    not _reports_mi_known(), reason="requires an origami-score built with rank_latency's mi_known"
)


# --- guard -----------------------------------------------------------------------------------


def test_guard_refuses_library_paths_and_records_every_access(tmp_path):
    logic = tmp_path / "x" / "Tensile" / "Logic" / "asm_full"
    logic.mkdir(parents=True)
    (logic / "a.yaml").write_text("x: 1\n")
    denied = tmp_path / "earlier"
    denied.mkdir()
    (denied / "lib.yaml").write_text("x: 1\n")
    mine = tmp_path / "out"
    mine.mkdir()
    (mine / "gfx1201_mine.yaml").write_text("x: 1\n")
    plain = tmp_path / "plain.txt"
    plain.write_text("ok")
    audit = tmp_path / "audit.json"
    with guard.LibraryFree(denied_roots=[denied], allowed_roots=[mine], log_path=audit) as active:
        assert plain.read_text() == "ok"
        assert (mine / "gfx1201_mine.yaml").read_text()  # the job's own directory
        for path in (logic / "a.yaml", denied / "lib.yaml", tmp_path / "TensileLibrary.dat"):
            with pytest.raises(PermissionError):
                open(path, "rb")
        with pytest.raises(PermissionError):
            os.listdir(logic)
    report = json.loads(audit.read_text())
    assert report["library_free"] is False
    assert len(active.violations) == 4
    assert {v["event"] for v in report["violations"]} == {"open", "os.listdir"}
    assert str(plain) in report["paths"]
    # off again: the hook stays installed but records and refuses nothing
    assert (logic / "a.yaml").read_text() == "x: 1\n"
    with guard.LibraryFree() as clean:
        plain.read_text()
    assert clean.report()["library_free"] is True


def test_guard_allows_one_active_guard_per_process():
    with guard.LibraryFree():
        with pytest.raises(RuntimeError):
            guard.LibraryFree().__enter__()


def test_audit_trace_separates_reads_from_metadata():
    trace = [
        '12 openat(AT_FDCWD, "/src/Tensile/Logic/asm_full/a.yaml", O_RDONLY) = 3\n',
        '12 newfstatat(AT_FDCWD, "/data/earlier", {st_mode=S_IFDIR}, 0) = 0\n',
        '12 openat(AT_FDCWD, "/usr/lib/libc.so.6", O_RDONLY|O_CLOEXEC) = 3\n',
        '13 execve("/opt/x/TensileLibrary_gfx1201.co", ["x"], 0x0) = -1 ENOENT\n',
    ]
    result = guard.audit_trace(trace, guard.LibraryFree(denied_roots=["/data/earlier"]))
    assert result["lines"] == 4
    assert [v["call"] for v in result["violations"]] == ["openat", "execve"]
    assert [v["call"] for v in result["metadata"]] == ["newfstatat"]


# --- sizes -----------------------------------------------------------------------------------


@pytest.fixture
def shape_domain():
    device = {"N_CU": 80, "totalGlobalMem": 16 << 30}
    return shapes.domain("test", models.Types("H", "H", "H", "S"), profile=device)


def test_sobol_sizes_stay_in_the_box_and_cover_it_in_log_space(shape_domain):
    # Check the proposal distribution in a box where the joint limits remove no points.
    shape_domain["box"] = {axis: [1, 256] for axis in shapes.AXES}
    sample = shapes.sobol(512, 7, shape_domain)
    for axis in shapes.AXES:
        values = np.array([s[axis] for s in sample])
        low, high = shape_domain["box"][axis]
        assert values.min() >= low and values.max() <= high
        # log-uniform: about half the sizes below the box's geometric middle
        middle = np.sqrt(low * high)
        assert 0.35 < float(np.mean(values < middle)) < 0.65
    assert shapes.sobol(64, 7, shape_domain) == shapes.sobol(64, 7, shape_domain)
    assert len(shapes.dedupe(sample + sample)) == len(shapes.dedupe(sample))


def test_boundary_strata_include_skinny_and_tiny_sizes(shape_domain):
    strata = shapes.boundary_strata(3, 8, shape_domain)
    names = {s["stratum"] for s in strata}
    assert len(names) >= 4
    assert any(min(s["m"], s["n"]) <= 16 for s in strata)


# --- selection -------------------------------------------------------------------------------


def test_saturate_reaches_the_floor_and_minimum_cover_is_exact():
    # Three sizes; kernel 3 alone covers everything at 0.95, kernels 0-2 cover one size each.
    E = np.array(
        [
            [1.0, 0.1, 0.1],
            [0.1, 1.0, 0.1],
            [0.1, 0.1, 1.0],
            [0.96, 0.96, 0.96],
        ]
    )
    weights = np.full(3, 1 / 3)
    chosen, _ = select.saturate(E, weights, 0.95)
    assert select.coverage(E, chosen).min() >= 0.95
    cover = select.minimum_cover(E, 0.95)
    assert cover["integer_kernels"] == 1 and cover["integer_status"] == "optimal"
    stats = select.stats(select.coverage(E, [3]), ["a", "a", "b"])
    assert stats["all"]["worst"] == pytest.approx(0.04)
    assert select.meets(stats, 0.05, 0.05) == []
    assert select.meets(stats, 0.01, 0.05) == ["a", "b"]


def test_certificate_bounds_the_facility_location_optimum():
    rng = np.random.default_rng(1)
    E = rng.random((12, 40))
    weights = np.full(40, 1 / 40)
    chosen, _ = select.refine(
        E, weights, ["r"] * 40, [], worst_target=0.0, p95_target=0.0, flat=0.0
    )
    certificate = select.certificate(E, weights, chosen[:4])
    assert certificate["value"] <= certificate["upper_bound_same_size"] + 1e-12
    assert 0.0 < certificate["certified_ratio"] <= 1.0 + 1e-12


# --- the runtime's ranking -------------------------------------------------------------------


def test_runtime_order_ranks_rejected_kernels_by_tile_intensity():
    inf = float("inf")
    sizes = [(64, 64, 32), (128, 128, 32), (32, 32, 32)]
    intensities = [10.0, 30.0, 5.0]
    # every kernel rejected: the order is tile intensity, highest first
    problem = {"m": 9, "n": 9}
    order = scoring.runtime_order([inf] * 3, intensities, [0] * 3, sizes, problem, cus=64)
    assert order == [1, 0, 2]
    # scored kernels come first, by latency
    order = scoring.runtime_order([inf, 5.0, 2.0], intensities, [0] * 3, sizes, problem, cus=64)
    assert order[:2] == [2, 1]
    admitted = np.array([[True], [False], [True]])
    picks = scoring.runtime_pick(
        np.full((3, 1), inf), admitted, intensities, [0] * 3, sizes, [problem], [0, 1, 2], cus=64
    )
    assert picks.tolist() == [0]  # kernel 1 ranks first but does not admit the size


def test_bands_merge_neighbours_with_one_kernel():
    from kintsugi.advisor.zeroshot.synth import _merge

    assert _merge([[0, 2, 5], [2, 4, 5], [4, 9, 1]]) == [[0, 4, 5], [4, 9, 1]]


@needs_generator  # genes come from the generator's catalog
def test_seeds_and_moves_reach_narrow_reads_and_large_vector_tiles():
    import random

    from kintsugi.advisor.zeroshot.synth import mac_params, mi_params, mutate, seed_genomes

    mi = seed_genomes("mi")
    # A leading free size of 1 needs a global read width of 1.
    assert any(genome.get("grvw") == 1 for genome in mi)
    assert mi_params(dict(mi[0], grvw=1), [16, 16, 16, 1])["GlobalReadVectorWidthA"] == 1
    assert "GlobalReadVectorWidthA" not in mi_params(dict(mi[0], grvw=0), [16, 16, 16, 1])
    rng = random.Random(1)
    legacy = {k: v for k, v in mi[0].items() if k != "grvw"}  # genomes of an earlier record
    children = [mutate(legacy, "mi", rng) for _ in range(200)]  # no KeyError on a new gene
    assert {child.get("grvw", 0) for child in children} >= {0, 1}
    mac = seed_genomes("mac")
    groups = {tuple(mac_params(g)["WorkGroup"][:2]) for g in mac}
    assert (16, 16) in groups
    assert max(g["tt0"] * g["tt1"] for g in mac) >= 128
    gated = mac_params(dict(mac[0], tt0=8, tt1=8, wg0=16, wg1=16, gate=2))
    assert gated["AssertSizeGreaterThan"] == {0: 255, 1: 255}  # two 128-wide tiles per side
    assert "AssertSizeGreaterThan" not in mac_params(dict(mac[0], gate=0))


def test_vector_rate_rewards_register_blocking():
    from types import SimpleNamespace

    from kintsugi.advisor import models
    from kintsugi.advisor.zeroshot.synth import Synthesis

    fake = SimpleNamespace(
        types=SimpleNamespace(a="S", b="S", compute="S"), device=models.hardware("gfx1201")
    )
    rate = lambda tile: Synthesis.vector_rate(fake, {"ThreadTile": tile})  # noqa: E731
    assert rate([1, 2]) < rate([4, 4]) < rate([8, 8]) <= 1.0
    assert rate([16, 16]) > 0.99 and rate([16, 8]) < 0.7  # 64 LDS bytes per clock per CU


def test_narrow_read_kernels_serve_only_sizes_too_small_for_wide_reads():
    from types import SimpleNamespace

    from kintsugi.advisor.zeroshot.synth import Synthesis

    def limits(a, trans_a, trans_b):
        fake = SimpleNamespace(
            types=SimpleNamespace(a=a, b=a),
            logic_type={"TransposeA": trans_a, "TransposeB": trans_b},
        )
        return Synthesis.narrow_limits(fake)

    assert limits("H", False, False) == {0: 8}  # NN: M leads A
    assert limits("H", False, True) == {0: 8, 1: 8}  # NT: M leads A, N leads B
    assert limits("H", True, True) == {1: 8}  # TT: N leads B
    assert limits("F8", True, False) == {0: 16, 1: 16}  # TN: nothing leads; only tiny sizes


# --- the library-free MCP server -------------------------------------------------------------


def test_a_library_free_server_never_scans_the_logic_tree(tmp_path, monkeypatch):
    from kintsugi.advisor import corpus

    def refuse(*_args, **_kwargs):
        raise AssertionError("the logic tree was scanned")

    monkeypatch.setattr(corpus, "scan", refuse)
    monkeypatch.setattr(corpus, "match", refuse)
    server = Server(tmp_path, logic_root=str(tmp_path / "Tensile" / "Logic"), library_free=True)
    result = server.handlers.call("kintsugi_capabilities", {})
    assert result["library_free"] is True
    assert result["modes"]["library"]["source"] == "zero-shot"
    assert not result["modes"]["analytical"]["available"]
    for tool in ("kintsugi_find_logic", "kintsugi_rank_kernels"):
        with pytest.raises(InvalidArguments, match="library-free"):
            server.handlers.call(tool, {"description": "bf16 NN on gfx1201", "problems": ["8x8x8"]})


def test_a_zero_shot_build_takes_no_budget_or_cap(tmp_path):
    server = Server(tmp_path, library_free=True)
    result = server.handlers.call(
        "kintsugi_build_library",
        {"description": "an Origami library of bf16 for gfx1201", "max_kernels": 4},
    )
    assert "no kernel cap" in result["needs_input"][0]


@needs_generator
@needs_scorer
def test_zero_shot_types_come_from_the_generator_and_origami(tmp_path):
    server = Server(tmp_path, library_free=True)
    parsed = server.handlers.call(
        "kintsugi_parse_request",
        {
            "description": "Build an Origami library for gfx1201 for every data type you "
            "support, for any MNK"
        },
    )
    assert parsed["ready"] and parsed["source"] == "zero-shot"
    served = parsed["data_types"]["served"]
    assert {
        "f16->f16/f32",
        "bf16->bf16/f32",
        "i8->i32/i32",
        "f32->f32/f32",
        "f64->f64/f64",
        "f8->b8/f32",
        "b8->b8/f32",
        "f8xb8->b8/f32",
        "b8xf8->b8/f32",
        "f8->bf16/f32",
        "f8->f16/f32",
        "f16->f32/f32",
    } <= set(served)
    assert set(parsed["data_types"]["origami_unscoreable"]) == {
        "f32->f32/f32",
        "f64->f64/f64",
        "f32c->f32c/f32c",
        "f64c->f64c/f64c",
    }
    refused = {item["type"] for item in parsed["data_types"]["not_served"]}
    assert {"f32->f32/xf32", "fp4->f32/f32", "f8n->bf16/f32"} <= refused
    assert parsed["coverage"]["passes"], parsed["coverage"]["reasons"]


@needs_generator
@needs_scorer
def test_a_small_synthesis_is_library_free_and_loads(tmp_path, monkeypatch):
    from kintsugi.advisor.zeroshot import challenge, synth

    scored = set()
    matrix, probe = scoring.RuntimeScorer.matrix, scoring.RuntimeScorer.probe

    def observe(self, solutions, problems, *args, **kwargs):
        scored.update(shapes.key(p) for p in problems)
        return matrix(self, solutions, problems, *args, **kwargs)

    def observe_probe(self, solution, problem):
        scored.add(shapes.key(problem))
        return probe(self, solution, problem)

    monkeypatch.setattr(scoring.RuntimeScorer, "matrix", observe)
    monkeypatch.setattr(scoring.RuntimeScorer, "probe", observe_probe)
    out = tmp_path / "lib"
    out.mkdir()
    with guard.LibraryFree(allowed_roots=[tmp_path]) as active:
        record = synth.synthesize(
            "gfx1201",
            "f16->f16/f32",
            "NN",
            out,
            progress=lambda _m: None,
            generations=1,
            offspring=8,
            targets={"hole_rounds": 0},
        )
    assert not active.violations
    assert record["seeding"]["mode"] == "mi"
    assert record["outcome"] == "accepted", record.get("validation")
    # the hipBLASLt build's own logic check, chip-ID header included
    assert record["build_check"]["status"] == "accepted", record["build_check"]
    assert record["build_check"]["chip_id_failures"] == 0
    assert record["kernel_count"] >= 1
    assert record["certificate"]["regret_reference"].startswith("the frontier's best")
    assert record["certificate"]["regret_of"].startswith("the kernel the runtime dispatches")
    assert "reasons" in record["certificate"]
    sizes = json.loads(json.dumps(record["sizes"]))
    assert record["certificate"]["domain"] == shapes.domain("gfx1201", "f16->f16/f32")
    # The scorer reports no device memory: the budget is the setting the test session records.
    assert sizes["memory"]["source"] == shapes.MEMORY_SETTING
    assert sizes["box"] == record["certificate"]["domain"]["box"]
    assert sizes["compute_units"] == scoring.native_module()[0].hardware_profile("gfx1201")["N_CU"]
    reserved = set()
    for name in ("train", "heldout", "validation", "final_test"):
        split = {tuple(values) for values in sizes["splits"][name]}
        assert len(split) == sizes[name] and not split & reserved
        assert any(batch > 1 for m, n, k, batch in split)
        assert all(shapes.outside_reason(dict(zip(sizes["axes"], s)), sizes) is None for s in split)
        if name != "validation":  # Only MAC routing uses the validation sample.
            assert split <= scored
        reserved.update(split)
    last = record["rounds"][-1]
    assert len(last["adversarial_sizes"]) == last["adversarial_searched"]
    assert set(last["adversarial_sizes"]) <= scored
    assert all("batch" in s for s in last["worst_holes"] + last["uncovered_holes"])
    reserved.update(last["adversarial_sizes"])
    # The mode probe is no split member, and K = 0 is trained on and routed like any size.
    assert sizes["probes"] == [[1024, 1024, 1024, 1]]
    reserved.update(map(tuple, sizes["probes"]))
    assert {shapes.key(s) for s in challenge.synthesis_sizes(record)} == reserved
    assert scored <= reserved
    assert sizes["strata"][shapes.EPILOGUE_ONLY] == 32
    assert any(k == 0 for m, n, k, batch in scored)
    assert set(sizes["strata"]) | set(sizes["excluded_strata"]) == {"sobol", *shapes.STRATA}
    # This device runs with uniform summation order off: the host applies no task predicate,
    # and its launch guard refuses the large batched grids of the kernels it selects.
    launch = record["host_launch"]
    assert launch["uniform_summation_order"] is False
    assert launch["kernel_sizes"]["refused"] == launch["kernel_sizes"]["unresolved"] == 0
    assert launch["kernel_sizes"]["launch_refused"] > 0
    assert launch["kernel_sizes"]["selected_above_limit"] == 0
    # every sampled size a kernel can serve is either covered or reported as uncovered
    uncovered = record["certificate"]["uncovered"]
    assert set(uncovered) >= {"train", "heldout", "adversarial"}
    if any(uncovered[key] for key in ("train", "heldout", "adversarial")):
        assert not record["certificate"]["passes"]
    assert (
        record["facility_location"]["value"]
        <= record["facility_location"]["upper_bound_same_size"] + 1e-12
    )
    assert len(list(out.glob("gfx1201_*.yaml"))) == 1
    # the job records which genes and domains were searched, and what the search produced
    table = record["genes"]
    assert table["genes"]["sk"]["domain"] == [0, 3, 4, 5] and table["genes"]["sk"]["searched"]
    assert table["genes"]["dtl"]["searched"] is False and table["genes"]["dtl"]["probe"]
    assert set(table["usage"]["legal"]["sk"]["derived"]) >= {"0", "3", "4", "5"}
    assert sum(table["usage"]["selected"]["sk"]["derived"].values()) == record["kernel_count"]
    assert table["blind"]["classes"] <= table["blind"]["kernels"]
    assert record["feature_seeds"]["legal"] > 0


def _summary(worst, p95, regime="balanced/compute/saturated"):
    item = {"sizes": 100, "mean": p95 / 2, "p95": p95, "worst": worst, "tail_mean_5pct": worst}
    return {"all": dict(item), "regimes": {regime: dict(item)}}


TARGETS = {"worst": 0.05, "p95": 0.03}


def test_certificate_fails_on_heldout_p95_above_target():
    # A held-out regime with uniform 4% regret meets the 5% worst target but not the 3% p95.
    verdict = select.certificate_verdict(
        train=_summary(0.01, 0.01),
        heldout=_summary(0.04, 0.04),
        targets=TARGETS,
        uncovered={},
        holes_above_target=0,
    )
    assert not verdict["passes"]
    assert any("heldout: p95" in reason for reason in verdict["reasons"])


def test_certificate_fails_on_training_regret_with_clean_heldout():
    verdict = select.certificate_verdict(
        train=_summary(0.20, 0.20),
        heldout=_summary(0.0, 0.0),
        targets=TARGETS,
        uncovered={},
        holes_above_target=0,
    )
    assert not verdict["passes"]
    assert any(reason.startswith("train:") for reason in verdict["reasons"])


def test_certificate_fails_on_empty_splits_unserved_sizes_and_holes():
    clean = _summary(0.0, 0.0)
    assert select.certificate_verdict(
        train=clean, heldout=clean, targets=TARGETS, uncovered={"x": 0}, holes_above_target=0
    )["passes"]
    for kwargs in (
        {"heldout": {"all": None, "regimes": {}}},
        {"uncovered": {"heldout (selected set)": 1}},
        {"holes_above_target": 3},
    ):
        arguments = dict(
            train=clean, heldout=clean, targets=TARGETS, uncovered={}, holes_above_target=0
        )
        arguments.update(kwargs)
        assert not select.certificate_verdict(**arguments)["passes"], kwargs


def test_minimum_cover_reports_a_bound_only_when_known():
    E = np.array([[1.0, 0.0], [0.0, 1.0], [1.0, 1.0]])
    result = select.minimum_cover(E, 0.95)
    assert result["integer_status"] == "optimal"
    assert result["integer_kernels"] == 1
    assert result["integer_bound"] is not None and result["integer_bound"] <= 1 + 1e-9


def test_boundary_strata_cross_every_tiny_value_with_both_axes(shape_domain):
    strata = shapes.boundary_strata(3, 32, shape_domain)
    tiny_m = {s["m"] for s in strata if s["stratum"] == "tiny_m"}
    tiny_n = {s["n"] for s in strata if s["stratum"] == "tiny_n"}
    for value in (1, 2, 3, 4, 5, 7, 8, 9, 15, 16, 17, 31, 32, 33):
        assert value in tiny_m and value in tiny_n, value


def test_exclude_drops_reserved_sizes():
    a = [dict(m=1, n=2, k=3, batch=b, stratum="x") for b in (1, 2)]
    assert shapes.exclude(a, [dict(a[1], stratum="y")]) == a[:1]


def test_guard_denies_earlier_jobs_links_bytes_and_built_libraries(tmp_path):
    work = tmp_path / "work"
    earlier = work / "library-old"
    earlier.mkdir(parents=True)
    (earlier / "old.yaml").write_text("x: 1\n")
    denied = guard.existing_children(work)
    job = work / "library-new"
    job.mkdir()
    (job / "link.yaml").symlink_to(earlier / "old.yaml")
    rules = guard.LibraryFree(denied_roots=denied, allowed_roots=[work])
    assert rules.reason(earlier / "old.yaml")  # an earlier job inside the allowed work dir
    assert rules.reason(job / "link.yaml")  # a link into it
    assert rules.reason(os.fsencode(str(earlier / "old.yaml")))  # a byte path
    assert rules.reason(job / "TensileLibrary.dat")  # a built library name, even when allowed
    assert rules.reason(job / "x" / ".." / ".." / "library-old" / "old.yaml")
    assert rules.reason(job / "mine.yaml") is None


def test_runtime_order_breaks_identical_tiles_by_occupancy():
    sizes = [(64, 64, 32), (64, 64, 32)]
    arguments = ([1.0, 1.0], [10.0, 10.0], [0, 0], sizes)
    # one tile on 64 CUs: the occupancy-1 copy fits the grid better
    order = scoring.runtime_order(*arguments, {"m": 64, "n": 64}, occupancy=[2, 1], cus=64)
    assert order == [1, 0]
    # 100 tiles: two waves per CU on 64 CUs, still one on 256
    square = {"m": 640, "n": 640}
    assert scoring.runtime_order(*arguments, square, occupancy=[2, 1], cus=64) == [0, 1]
    assert scoring.runtime_order(*arguments, square, occupancy=[2, 1], cus=256) == [1, 0]


def test_old_scorer_modules_are_reported_unavailable(tmp_path):
    result = scoring.probe_native(str(tmp_path / "no-such-origami-score"), arch="gfxX")
    assert result["available"] is False and result["detail"]


FP16 = {
    "DataType": 4,
    "DestDataType": 4,
    "ComputeDataType": 0,
    "TransposeA": False,
    "TransposeB": False,
}


def _fp16_kernel(index, tile, occupancy, wavefront):
    return {
        "MacroTile0": tile[0],
        "MacroTile1": tile[1],
        "DepthU": tile[2],
        "MatrixInstruction": [16, 16, 16, 1],
        "GlobalReadVectorWidthA": 8,
        "GlobalReadVectorWidthB": 8,
        "StoreVectorWidth": 4,
        "VectorWidthA": 1,
        "VectorWidthB": 1,
        "WavefrontSize": wavefront,
        "MIWaveGroup": [2, 2],
        "PrefetchGlobalRead": 2,
        "CUOccupancy": occupancy,
        "WorkGroupMapping": 8,
        "CUCount": None,
        "SolutionIndex": index,
    }


def _orders(scorer, solutions, shape):
    """``(python, native, latencies)``: the replayed order, rank_configs' own and the scores."""
    latency, _ = scorer.matrix(solutions, [shape])
    python = scoring.runtime_order(
        latency[:, 0],
        [scoring.tile_intensity(s) for s in solutions],
        [0] * len(solutions),
        [(s["MacroTile0"], s["MacroTile1"], s["DepthU"]) for s in solutions],
        shape,
        [s["CUOccupancy"] for s in solutions],
        cus=scorer.compute_units,
    )
    return python, scorer.native_order(solutions, shape), latency[:, 0]


@needs_scorer
@pytest.mark.parametrize("arch", sorted(models.ORIGAMI_HARDWARE))
def test_python_runtime_order_matches_origami_rank_configs(arch):
    """The CPU replay of the runtime's order is origami::rank_configs' order (runtime config)."""
    rng = np.random.default_rng(5)
    scorer = scoring.RuntimeScorer(arch, FP16)
    assert scorer.compute_units == models.ORIGAMI_HARDWARE[arch]
    wavefront = scorer.native.hardware_profile(arch)["wavefront_size"]
    solutions = []
    for index in range(40):
        mt0, mt1 = (int(v) for v in rng.choice([16, 32, 64, 128, 256], size=2))
        depth = int(rng.choice([32, 64, 128]))
        occupancy = int(rng.choice([1, 2]))
        solutions.append(_fp16_kernel(index, (mt0, mt1, depth), occupancy, wavefront))
    for m, n, k in ((1, 1024, 1024), (64, 64, 65536), (4096, 4096, 4096), (777, 33, 5000)):
        shape = {"m": m, "n": n, "k": k, "batch": 1}
        python, native, _ = _orders(scorer, solutions, shape)
        assert python[0] == native[0], (shape, python[:5], native[:5])


@needs_scorer
@pytest.mark.parametrize("arch", sorted(models.ORIGAMI_HARDWARE))
def test_identical_tiles_tie_break_on_occupancy_by_the_device_cu_count(arch):
    """Two kernels with one macro tile and occupancies 2 and 1 tie on latency while the tile
    grid fits the CUs; rank_configs then takes the occupancy nearest the grid's waves per CU,
    so the replay must divide by the scorer's CU count for the arch, not a fixed one."""
    scorer = scoring.RuntimeScorer(arch, FP16)
    cus = scorer.compute_units
    wavefront = scorer.native.hardware_profile(arch)["wavefront_size"]
    solutions = [_fp16_kernel(10 + i, (64, 64, 32), occ, wavefront) for i, occ in enumerate((2, 1))]
    # 10 x 10 tiles, and exactly one tile per CU
    for m, n in ((640, 640), (64, 64 * cus)):
        shape = {"m": m, "n": n, "k": 1024, "batch": 1}
        python, native, latency = _orders(scorer, solutions, shape)
        assert python == native, (shape, latency.tolist())
        if (m // 64) * (n // 64) <= cus:
            assert abs(latency[0] - latency[1]) < 1e-9, (shape, latency.tolist())
            assert native[0] == 1  # one wave per CU: occupancy 1


@needs_generator
@needs_scorer
@pytest.mark.parametrize("arch", sorted(models.ORIGAMI_HARDWARE))
def test_zero_k_requests_are_scored_and_routed(arch):
    """K = 0 still dispatches a kernel: the replay scores it and picks as Origami orders."""
    scorer = scoring.RuntimeScorer(arch, FP16)
    wavefront = scorer.native.hardware_profile(arch)["wavefront_size"]
    narrow = {"GlobalReadVectorWidthA": 1, "GlobalReadVectorWidthB": 1}
    solutions = [
        dict(_fp16_kernel(index, (tile, tile, 32), 1, wavefront), **narrow)
        for index, tile in enumerate((16, 64))
    ]
    sizes = [(s["MacroTile0"], s["MacroTile1"], s["DepthU"]) for s in solutions]
    intensity = [scoring.tile_intensity(s) for s in solutions]
    # The first size is the K = 0 case of the hipBLASLt test suite (matmul_k0).
    found = [{"m": 4, "n": 4, "k": 0, "batch": 1}, {"m": 300, "n": 70, "k": 0, "batch": 5}]
    latency, reasons = scorer.matrix(solutions, found)
    assert np.isfinite(latency).all() and not reasons
    admitted = scoring.admits(solutions, found, FP16)
    assert admitted.all()
    picks = scoring.runtime_pick(
        latency, admitted, intensity, [0, 0], sizes, found, [0, 1], cus=scorer.compute_units
    )
    for column, shape in enumerate(found):
        assert picks[column] == scorer.native_order(solutions, shape)[0]


def test_mac_thread_tiles_must_be_multiples_of_the_vector_width():
    # The MAC writer walks a thread tile in ThreadTile//VectorWidth steps.
    from kintsugi.advisor.zeroshot.oracle import Oracle, problem_type
    from kintsugi.advisor.zeroshot.synth import mac_params, seed_genomes

    oracle = Oracle("gfx1201", problem_type("f32->f32/f32", "NT"))
    base = dict(seed_genomes("mac")[0], wg0=8, wg1=16, lsu=1, du=32, grvw=4, pgr=1, gate=0)
    good = oracle.derive(mac_params(dict(base, tt0=8, tt1=8, vw=4)))
    assert good.legal, good.reasons
    for tt0, tt1, vw in ((6, 6, 4), (6, 8, 4), (2, 3, 2)):
        bad = oracle.derive(mac_params(dict(base, tt0=tt0, tt1=tt1, vw=vw, grvw=vw)))
        assert not bad.legal
        assert any("multiple of VectorWidth" in reason for reason in bad.reasons), bad.reasons
