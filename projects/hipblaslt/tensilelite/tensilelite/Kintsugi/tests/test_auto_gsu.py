# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

from copy import deepcopy
from dataclasses import replace

import pytest

from ..automatic import AutomaticSplit, UnresolvedSplit


@pytest.mark.parametrize(
    "geometry, sizes, control_x, edited_x, target",
    [
        ((16, 96, 512, 24), (2, 5888, 1, 32768), 63488, 15872, 1),
        ((16, 80, 512, None), (8, 11264, 1, 16384), 72192, 36096, 1),
        ((16, 112, 256, 28), (16, 117760, 1, 8192), 269312, 538624, 2),
        ((32, 16, 256, 8), (1088, 1, 1, 32768), 69632, 8704, 1),
        ((256, 32, 128, None), (74240, 1, 1, 2048), 74240, 148480, 2),
        ((32, 16, 256, 8), (2944, 8, 1, 2048), 47104, 23552, 1),
    ],
)
def test_split_scales_the_main_launch(native_split, geometry, sizes, control_x, edited_x, target):
    """Changing the split scales the main launch's work item count proportionally."""
    mt0, mt1, depth, sync = geometry
    split = AutomaticSplit(mt0, mt1, depth, 256, 304, sync).resolve(*sizes)
    assert split * edited_x == target * control_x


def test_workgroups_batch_and_transpose(native_split):
    launch = AutomaticSplit(16, 32, 64, 256, 304)
    assert launch.resolve(0, 32, 1, 4096) == 1
    assert launch.resolve(16, 32, 0, 4096) == 1
    assert launch.resolve(16 * 65536, 32 * 65536, 1, 4096) == 1
    assert launch.resolve(64, 1, 5, 65536) == 15
    assert replace(launch, transpose_c01=True).resolve(64, 1, 5, 65536) == 30
    assert launch.resolve(65, 1, 5, 65536) == 12


def test_k_limit_uses_float_then_floor(native_split):
    launch = AutomaticSplit(16, 32, 64, 256, 304)
    assert launch.resolve(16, 32, 1, 1) == 1
    assert launch.resolve(16, 32, 1, 383) == 1
    assert launch.resolve(16, 32, 1, 384) == 2
    depth = 65536
    almost = 86 * 3 * depth - 1
    assert almost // (3 * depth) == 85
    assert replace(launch, depth_u=depth).resolve(16, 32, 1, almost) == 86


def test_mbsk_sync_capacity_counts_batch_once(native_split):
    launch = AutomaticSplit(16, 16, 64, 256, 304, synchronizer=65536)
    assert launch.resolve(400, 32, 2, 4096) == 3
    assert launch.resolve(401, 32, 2, 4096) == 1
    assert replace(launch, synchronizer=None).resolve(401, 32, 2, 4096) == 2


def test_workgroup_and_launch_limits_are_distinct(native_split):
    """Use a synthetic CU budget large enough for each later limit to bind."""
    launch = AutomaticSplit(1, 1, 16, 64, 1 << 30)
    assert launch.resolve(1024, 512, 2, 65536) == 16
    assert replace(launch, threads=1024).resolve(1024, 512, 2, 65536) == 3
    assert replace(launch, threads=1024).resolve(2048, 2048, 1, 65536) == 1
    with pytest.raises(UnresolvedSplit):
        launch.resolve(1 << 32, 1, 1, 65536)
    with pytest.raises(UnresolvedSplit, match="Rounded tile extent"):
        replace(launch, tile_rows=2).resolve((1 << 32) - 1, 1, 1, 65536)


@pytest.mark.parametrize(
    "field", ["tile_rows", "tile_columns", "depth_u", "threads", "compute_units"]
)
def test_native_helper_rejects_zero_divisors(native_split, field):
    launch = AutomaticSplit(16, 32, 64, 256, 304)
    with pytest.raises(UnresolvedSplit, match="must be positive"):
        replace(launch, **{field: 0}).resolve(16, 32, 1, 4096)


def test_binding_uses_serializer_and_never_changes_solution(incumbents):
    solution = deepcopy(incumbents[0])
    solution["GlobalSplitU"] = -1
    solution["_GlobalAccumulation"] = "MultipleBufferSingleKernel"
    original = deepcopy(solution.getAttributes())
    assert AutomaticSplit.bind(solution, 304) == AutomaticSplit(256, 128, 64, 256, 304, 1024)
    assert solution.getAttributes() == original
    with pytest.raises(UnresolvedSplit, match="pass --compute-units N"):
        AutomaticSplit.bind(solution, None)
    solution["_GlobalAccumulation"] = "MultipleBuffer"
    assert AutomaticSplit.bind(solution, 304) == AutomaticSplit(256, 128, 64, 256, 304)


@pytest.mark.parametrize("changes", [{}, {"WorkspaceCheck": [[8, 1], [8, 2]]}])
def test_automatic_split_preserves_independent_workspace_checks(changes):
    original = deepcopy(changes)
    AutomaticSplit.record_changes(changes, stored=-1, resolved=4)
    assert changes == {**original, "AutoGSU": [-1, 4]}


@pytest.mark.parametrize(
    "change",
    [
        {"GroupedGemm": True},
        {"IndicesBatch": []},
        {"IndicesSummation": [3, 4]},
        {"FusedA2A": "Enabled"},
    ],
)
def test_incomplete_exact_problem_is_not_resolved(incumbents, change):
    solution = deepcopy(incumbents[0])
    solution["GlobalSplitU"] = -1
    solution["ProblemType"].getAttributes().update(change)
    with pytest.raises(UnresolvedSplit, match="ordinary GEMM"):
        AutomaticSplit.bind(solution, 304)


@pytest.mark.parametrize(
    "change",
    [
        {"TileProcessingStrategy": "StreamK"},
        {"TileProcessingStrategy": "DataParallel"},
        {"DepthU": 0},
        {"WorkGroup": [16, 0, 1]},
        {"WorkGroup": None},
        {"WorkGroup": [16, 16]},
        {"WorkGroup": [65536, 65536, 1]},
        {"WavefrontSize": 0},
        {"NumElementsPerThread": 0, "_GlobalAccumulation": "MultipleBufferSingleKernel"},
    ],
)
def test_unbound_or_persistent_mapping_is_not_resolved(incumbents, change):
    solution = deepcopy(incumbents[0])
    solution.getAttributes().update(change, GlobalSplitU=-1)
    with pytest.raises(UnresolvedSplit):
        AutomaticSplit.bind(solution, 304)
