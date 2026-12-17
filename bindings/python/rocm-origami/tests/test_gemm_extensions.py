"""Offline fixed-launch cost and diagnostic bindings."""

import origami
import pytest
from helpers import HARDWARE


def test_opt_in_estimate():
    problem = origami.problem_t()
    problem.size = origami.dim3_t(128, 128, 256)
    problem.batch = 1
    problem.a_transpose = origami.transpose_t.T
    problem.b_transpose = origami.transpose_t.N
    problem.a_dtype = problem.b_dtype = problem.mi_dtype = origami.data_type_t.Half
    problem.c_dtype = problem.d_dtype = problem.mi_dtype
    config = origami.config_t()
    config.mt = origami.dim3_t(64, 64, 32)
    config.mi = origami.dim3_t(16, 16, 16)
    config.occupancy = 1
    config.stream_k = 0
    args = problem, HARDWARE["gfx942"], config
    options = origami.mechanisms_t()
    stock = origami.compute_total_latency(*args)
    assert origami.estimate_with_mechanisms(*args, options).cycles == stock
    options.reuse = True
    with pytest.raises(ValueError, match="cache size"):
        origami.estimate_with_mechanisms(*args, options)
    options.mall_bytes = 256 << 20
    options.mapping = origami.workgroup_mapping_t()
    options.stagger = origami.staggerU_t()
    options.reduction = origami.reduction_t.Parallel
    options.fixup = True
    options.parts = 2
    split = origami.estimate_with_mechanisms(*args, options)
    assert split.stock_cycles == stock
    assert split.grid == 8
    assert split.partial_writes == split.partial_reads == 8
    assert split.l2_read_bytes >= split.l2_miss_bytes >= split.dram_read_bytes > 0
