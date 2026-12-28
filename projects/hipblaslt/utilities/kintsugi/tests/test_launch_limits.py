# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The dispatch replay follows the host's launch-grid task predicate and its policy."""

import re
import types
from pathlib import Path

import numpy as np
import pytest
from kintsugi.advisor.zeroshot import launch, scoring

from .advisor_cases import needs_generator

HIPBLASLT = Path(__file__).resolve().parents[3]
HOST = HIPBLASLT / "tensilelite"
PLAIN = {
    "WorkGroup": [8, 8, 1],
    "MacroTile0": 16,
    "MacroTile1": 16,
    "DepthU": 16,
    "InternalSupportParams": {"KernArgsVersion": 3},
}
STREAM = dict(PLAIN, TileProcessingStrategy="StreamK")
# 64 threads and one work group per batch: 167471200 * 64 work items.
HUGE = {"m": 2, "n": 1, "k": 8, "batch": 167471200}
SMALL = {"m": 2, "n": 1, "k": 8, "batch": 4}


def _record(order):
    """A launch record for a device that runs with uniform summation order on or off."""
    scorer = types.SimpleNamespace(policy={"uniform_summation_order": order})
    return launch.record("any", scorer)


def test_constants_and_policy_follow_the_host_sources():
    predicates = (HOST / "include/Tensile/ContractionTaskPredicates.hpp").read_text()
    body = predicates.split("struct LaunchLimits", 1)[1].split("struct WorkspaceCheck", 1)[0]
    limit = re.search(r"workItems > std::numeric_limits<(\w+)_t>::max\(\)", body).group(1)
    assert launch.WORK_ITEMS_MAX == np.iinfo(limit).max
    grid = re.search(
        r"MaxClusterGridDimYZ\s*=\s*(\d+)", (HOST / "include/Tensile/Tensile.hpp").read_text()
    )
    assert launch.CLUSTER_GRID_MAX == int(grid.group(1))
    # Every task predicate the host can deserialize is evaluated somewhere in the replay.
    traits = (HOST / "include/Tensile/Serialization/Predicates.hpp").read_text()
    task = traits.split("SubclassMappingTraits<Predicates::Predicate<Task>, IO>", 1)[1]
    task = task.split("GetSubclasses()", 1)[1].split("return rv;", 1)[0]
    assert set(re.findall(r"Pair<Predicates::Contraction::(\w+)>", task)) == set(launch.CLASSIFIED)
    # The loader never packs a batch into the grid's x or y.
    state = (HOST / "src/msgpack/SolutionState.cpp").read_text()
    assert re.findall(r"packBatchDims\s*=\s*(\w+);", state) == ["0"]
    # The generator and the loader attach the predicate to every kernel that is not persistent.
    generator = (HOST / "tensilelite/Contractions.py").read_text()
    extra = generator.split("def ExtraPredicates(cls, state):", 1)[1].split("return rv", 1)[0]
    assert re.search(r"if not isPersistent\(state\):\s*rv \+= \[cls\('LaunchLimits'\)\]", extra)
    assert re.search(
        r"if\(!policyOf\(d\)\.persistent\(\)\)\s*predicates\.push_back\(\s*"
        r"std::make_shared<Predicates::Contraction::LaunchLimits>\(\)\);",
        state,
    )
    # The handle's default, as the policy table copies it.
    table = launch.POLICY["uniform_summation_order"]
    handle = (HIPBLASLT / "library/src/amd_detail/rocblaslt/src/handle.cpp").read_text()
    off = handle.split("uniform_summation_order = 0;", 1)[0].rsplit("gcnArchName", 1)[1]
    assert re.findall(r'arch\.find\("(\w+)"\)', off) == table["off_when_arch_contains"]
    header = (HIPBLASLT / "library/src/amd_detail/rocblaslt/src/include/handle.h").read_text()
    default = re.search(r"uniform_summation_order\s*=\s*(\d+);", header).group(1)
    assert int(default) == table["default"] == 1
    assert launch.policy("another") == (True, "hipBLASLt handle default")
    for pattern in table["off_when_arch_contains"]:
        assert launch.policy(pattern + "0")[0] is False


def test_the_scorer_policy_replaces_the_handle_default():
    class Scorer:
        policy = {"uniform_summation_order": False}

    assert launch.policy("another", Scorer()) == (False, "scorer launch policy")
    Scorer.policy = lambda self: {"uniform_summation_order": True}
    off = launch.POLICY["uniform_summation_order"]["off_when_arch_contains"][0]
    assert launch.record(off, Scorer())["uniform_summation_order"] is True


def test_work_items_and_cluster_grids():
    assert launch.work_items(PLAIN, 2, 1, 167471200) == 10_718_156_800
    assert launch.reason(PLAIN, HUGE) == "work items"
    assert launch.reason(PLAIN, SMALL) is None
    edge = launch.WORK_ITEMS_MAX // 64
    assert launch.reason(PLAIN, dict(HUGE, batch=edge)) is None
    assert launch.reason(PLAIN, dict(HUGE, batch=edge + 1)) == "work items"
    # 17 x 33 tiles of 16 x 16 in each of two batches.
    assert launch.work_items(PLAIN, 257, 513, 2) == 64 * 17 * 33 * 2
    cluster = dict(PLAIN, ClusterDim=[2, 2], GlobalSplitU=1)
    assert launch.reason(cluster, SMALL) is None
    assert launch.reason(cluster, dict(SMALL, batch=65536)) == "cluster grid"
    rows = 16 * 2 * 65535
    assert launch.reason(cluster, dict(SMALL, n=rows)) is None
    assert launch.reason(cluster, dict(SMALL, n=rows + 1)) == "cluster grid"
    assert launch.reason(dict(cluster, GlobalSplitU=2), dict(SMALL, n=rows)) == "cluster grid"
    automatic = dict(cluster, GlobalSplitU=-1)
    assert launch.reason(automatic, SMALL) == "unresolved"
    assert launch.reason(automatic, dict(SMALL, n=rows + 1)) == "cluster grid"


def _counts(**found):
    return {**dict.fromkeys(launch.OUTCOMES, 0), **found}


@needs_generator
def test_the_replay_follows_the_host_under_either_order():
    solutions = [PLAIN, STREAM]
    assert [launch.carries(s) for s in solutions] == [True, False]
    shapes = [SMALL, HUGE]
    admitted = np.ones((2, 2), dtype=bool)
    latency = np.array([[1.0, 1.0], [2.0, 2.0]])  # the plain kernel ranks first
    tiles = [(16, 16, 16)] * 2

    def replay(order, kernels=solutions):
        record = _record(order)
        rows = len(kernels)
        selectable, launchable = launch.apply(admitted[:rows], kernels, shapes, record)
        picks = scoring.runtime_pick(
            latency[:rows],
            selectable,
            [1.0] * rows,
            [0] * rows,
            tiles[:rows],
            shapes,
            range(rows),
            cus=64,
        )
        return list(picks), selectable, launchable, record["kernel_sizes"]

    # Order on: the host passes over the plain kernel and launches the persistent one.
    picks, selectable, launchable, counts = replay(True)
    assert picks == [0, 1] and not selectable[0, 1] and selectable[1].all()
    assert (selectable == launchable).all() and counts == _counts(refused=1)
    # Order off: the host selects the plain kernel and its launch is refused.
    picks, selectable, launchable, counts = replay(False)
    assert picks == [0, 0] and selectable.all()
    assert launchable.tolist() == [[True, False], [True, True]]
    assert counts == _counts(launch_refused=1)
    assert admitted.all()
    # Without a persistent kernel the size is served by nothing under the order.
    assert replay(True, solutions[:1])[0] == [0, -1]
    # A grid the host does not fold into x has no work-item guard: the outcome is the host's.
    older = dict(PLAIN, InternalSupportParams={"KernArgsVersion": 0})
    picks, selectable, launchable, counts = replay(False, [older])
    assert launchable.all() and counts == _counts(selected_above_limit=1)


@needs_generator
def test_an_unresolved_cluster_grid_is_counted_and_fails_the_certificate():
    automatic = dict(PLAIN, ClusterDim=[2, 2], GlobalSplitU=-1)
    admitted = np.ones((1, 2), dtype=bool)
    record = _record(True)
    assert launch.unresolved_reason(record) is None
    selectable, launchable = launch.apply(admitted, [automatic], [SMALL, HUGE], record)
    assert not selectable.any() and not launchable.any()
    assert record["kernel_sizes"] == _counts(refused=1, unresolved=1)
    assert "1 kernel-size pairs" in launch.unresolved_reason(record)
    off = _record(False)
    selectable, launchable = launch.apply(admitted, [automatic], [SMALL, HUGE], off)
    assert selectable.all() and launchable.all()
    assert off["kernel_sizes"] == _counts(selected_above_limit=1)
    assert launch.unresolved_reason(off) is None
    # The cluster limit is the launch guard's too.
    fixed = dict(automatic, GlobalSplitU=1)
    selectable, launchable = launch.apply(admitted, [fixed], [SMALL, dict(SMALL, batch=65536)], off)
    assert selectable.all() and launchable.tolist() == [[True, False]]
    assert off["kernel_sizes"] == _counts(selected_above_limit=1, launch_refused=1)


@pytest.mark.parametrize("order", [True, False])
def test_rows_without_an_admitted_size_are_left_alone(order):
    record = _record(order)
    nothing = np.zeros((1, 2), dtype=bool)
    for mask in launch.apply(nothing, [PLAIN], [SMALL, HUGE], record):
        assert not mask.any()
    assert not any(record["kernel_sizes"].values())
