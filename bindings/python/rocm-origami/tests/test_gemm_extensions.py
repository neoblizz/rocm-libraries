"""Offline fixed-launch cost and diagnostic bindings."""

import origami
import pytest
from helpers import HARDWARE


def test_serial_l2_is_local_and_opt_in():
    hardware = origami.get_hardware_for_arch(
        origami.architecture_t.gfx1201, 64, 131072, 524288, 8 << 20, 2970000
    )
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
    options = origami.mechanisms_t()
    options.reuse = options.camping = True
    options.mall_bytes = 64 << 20
    args = problem, hardware, config, options
    traffic = origami.estimate_with_mechanisms(*args)
    serial = origami.estimate_with_serial_l2(*args)
    assert serial.stock_cycles == traffic.stock_cycles
    assert serial.l2_miss_bytes == traffic.l2_miss_bytes > 0
    assert serial.cycles > traffic.cycles
    with pytest.raises(ValueError, match="gfx1201"):
        origami.estimate_with_serial_l2(problem, HARDWARE["gfx942"], config, options)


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
    assert options.compute_clocks_ghz is None
    with pytest.raises(TypeError):
        options.compute_clocks_ghz = [2.0, 1.9, 1.8]
    options.compute_clocks_ghz = [2.0, 1.9, 1.8, 1.7]
    with pytest.raises(ValueError, match="MI300X"):
        origami.estimate_with_mechanisms(*args, options)
    hardware = origami.get_hardware_for_arch(
        origami.architecture_t.gfx942, 304, 65536, 512 << 10, 4 << 20, 2100000
    )
    args = problem, hardware, config
    stock = origami.compute_total_latency(*args)
    slower = origami.estimate_with_mechanisms(*args, options)
    assert slower.compute_clock_ghz == 2.0
    assert slower.stock_cycles == stock
    assert slower.partial_bytes == split.partial_bytes
    options.compute_clocks_ghz = [2.0, 1.9, 1.8, 0.0]
    with pytest.raises(ValueError, match="compute clocks"):
        origami.estimate_with_mechanisms(*args, options)
    options.compute_clocks_ghz = None
    assert origami.estimate_with_mechanisms(*args, options).compute_clock_ghz == 0


def test_demand_curve():
    hardware = origami.get_hardware_for_arch(
        origami.architecture_t.gfx942, 304, 65536, 512 << 10, 32 << 20, 2100000
    )
    problem = origami.problem_t()
    problem.size = origami.dim3_t(128, 128, 2048)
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
    options = origami.mechanisms_t()
    options.reuse = options.camping = True
    options.mall_bytes = 256 << 20
    assert options.demand is None

    def price():
        return origami.estimate_with_mechanisms(problem, hardware, config, options)

    baseline = price()
    curve = origami.demand_curve_t()
    curve.low_bytes, curve.high_bytes = 4096, 8192
    options.demand = curve
    assert price().cycles == baseline.cycles
    curve.mall_low, curve.mall_high = 0.125, 0.25
    curve.dram_high = 0.5
    options.demand = curve
    charged = price()
    assert charged.demand_bytes == 8192
    assert origami.trace_demand_bytes(problem, hardware, config, options) == charged.demand_bytes
    assert charged.dram_excess == 0.5
    assert charged.mall_excess == 0.25
    assert charged.concentration > 0
    assert charged.cycles == baseline.cycles
    curve.exposure = 1
    options.demand = curve
    assert price().cycles > charged.cycles
    curve.exposure = 0
    curve.dram_high = 10
    options.demand = curve
    assert price().cycles > charged.cycles
    curve.dram_high = 0.5
    for name, invalid in [("exposure", -1), ("dram_low", 0.8), ("mall_high", float("nan")),
                          ("low_bytes", 0), ("high_bytes", 4096)]:
        value = getattr(curve, name)
        setattr(curve, name, invalid)
        options.demand = curve
        with pytest.raises(ValueError, match="invalid demand curve"):
            price()
        setattr(curve, name, value)
    options.demand = curve
    options.parts = 2
    with pytest.raises(ValueError, match="static single-part"):
        price()
