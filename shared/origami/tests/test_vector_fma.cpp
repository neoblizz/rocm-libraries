/*******************************************************************************
 *
 * Copyright (C) 2026 Advanced Micro Devices, Inc. All rights reserved.
 * SPDX-License-Identifier: MIT
 *
 *******************************************************************************/

// Vector-FMA (no matrix instruction) GEMM kernels: f32 and f64 on RDNA, which has no matrix
// instruction for either type.  TensileLite's makeOrigamiConfig gives such a kernel
// mi = {1, 1, 64}; the model must rank it at the vector FMA rate rather than reject it, and
// leave every matrix-instruction kernel (and the dot2 kernels sharing that encoding) as it was.

#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>
#include <cmath>
#include <cstddef>
#include <limits>
#include <tuple>
#include <vector>
#include "common.hpp"

using Catch::Approx;
using arch_t = origami::hardware_t::architecture_t;
using origami::data_type_t;

namespace {

constexpr double kRejected = std::numeric_limits<double>::max();

// Hardware as a device reports it (CUs, LDS, register file, L2, clock); the architecture
// constants come from Origami's tables.
origami::hardware_t device(arch_t arch) {
  using hw = origami::hardware_t;
  switch (arch) {
    case arch_t::gfx90a:
      return hw::get_hardware_for_arch(arch, 110, 65536, 524288, 8388608, 1700000);
    case arch_t::gfx942:
      return hw::get_hardware_for_arch(arch, 304, 65536, 524288, 4194304, 2100000);
    case arch_t::gfx950:
      return hw::get_hardware_for_arch(arch, 256, 163840, 524288, 4194304, 2400000);
    case arch_t::gfx1100:
      return hw::get_hardware_for_arch(arch, 96, 65536, 393216, 6291456, 2500000);
    case arch_t::gfx1250:
      return hw::get_hardware_for_arch(arch, 256, 327680, 524288, 100663296, 2400000);
    case arch_t::gfx1201:
    default: return hw::get_hardware_for_arch(arch, 64, 131072, 524288, 8388608, 2970000);
  }
}

origami::problem_t problem(size_t m, size_t n, size_t k, data_type_t type) {
  origami::problem_t p;
  p.size        = {m, n, k};
  p.batch       = 1;
  p.a_transpose = origami::transpose_t::T;
  p.b_transpose = origami::transpose_t::N;
  p.a_dtype = p.b_dtype = p.mi_dtype = type;
  p.c_dtype = p.d_dtype = (type == data_type_t::Double) ? type : data_type_t::Float;
  return p;
}

// A data-parallel kernel.  The wave group defaults to 2 per tile dimension of at least 64.
origami::config_t kernel(size_t mt_m,
                         size_t mt_n,
                         size_t mt_k,
                         origami::dim3_t mi,
                         int one_lds_buffer = 0,
                         int wave_group_m   = 0,
                         int wave_group_n   = 0) {
  origami::config_t c;
  c.mt              = {mt_m, mt_n, mt_k};
  c.mi              = mi;
  c.occupancy       = (mt_m * mt_n <= 64 * 64) ? 2 : 1;
  c.stream_k        = 0;
  c.grid_selection  = origami::grid_selection_t::data_parallel;
  auto& tp          = c.tensile();
  tp.one_lds_buffer = one_lds_buffer;
  tp.wave_group_m   = wave_group_m > 0 ? wave_group_m : ((mt_m >= 64) ? 2 : 1);
  tp.wave_group_n   = wave_group_n > 0 ? wave_group_n : ((mt_n >= 64) ? 2 : 1);
  return c;
}

// A gfx1201 SGEMM/DGEMM solution as TensileLite hands it to Origami: MatrixInstruction []
// becomes mi {1, 1, 64}; MIWaveGroup is [WorkGroup0 / 32, WorkGroup1] ([0, 16] for a
// 16 x 16 workgroup); wave32; PrefetchGlobalRead 2; CUOccupancy -1 clamped to 1.
origami::config_t tensilelite_mac(size_t mt_m, size_t mt_n, size_t mt_k, size_t wg0, size_t wg1) {
  origami::config_t c;
  c.mt             = {mt_m, mt_n, mt_k};
  c.mi             = {1, 1, 64};
  c.occupancy      = 1;
  c.stream_k       = 0;
  c.grid_selection = origami::grid_selection_t::data_parallel;
  c.grvw_a = c.grvw_b     = 1;
  auto& tp                = c.tensile();
  tp.wavefront_size       = 32;
  tp.wave_group_m         = static_cast<int>(wg0 / 32);
  tp.wave_group_n         = static_cast<int>(wg1);
  tp.prefetch_global_read = 2;
  return c;
}

constexpr origami::dim3_t kNoMI{1, 1, 64};

}  // namespace

TEST_CASE("Vector FMA: per-CU FMA rates", "[gemm][vector_fma]") {
  using hw = origami::hardware_t;
  // RDNA: 2 SIMD32 per CU; f64 at 1/16 of f32.
  for (auto arch : {arch_t::gfx1100,
                    arch_t::gfx1101,
                    arch_t::gfx1151,
                    arch_t::gfx1200,
                    arch_t::gfx1201,
                    arch_t::gfx1170}) {
    REQUIRE(hw::get_vector_fma_per_clk_per_cu(arch, data_type_t::Float) == 64);
    REQUIRE(hw::get_vector_fma_per_clk_per_cu(arch, data_type_t::Double) == 4);
  }
  // CDNA: 4 SIMD16 per CU; f64 at the f32 rate.
  for (auto arch : {arch_t::gfx90a, arch_t::gfx942, arch_t::gfx950}) {
    REQUIRE(hw::get_vector_fma_per_clk_per_cu(arch, data_type_t::Float) == 64);
    REQUIRE(hw::get_vector_fma_per_clk_per_cu(arch, data_type_t::Double) == 64);
  }
  // Unknown: gfx125x, and types other than f32 / f64.
  REQUIRE(hw::get_vector_fma_per_clk_per_cu(arch_t::gfx1250, data_type_t::Float) == 0);
  REQUIRE(hw::get_vector_fma_per_clk_per_cu(arch_t::gfx1251, data_type_t::Double) == 0);
  REQUIRE(hw::get_vector_fma_per_clk_per_cu(arch_t::gfx1201, data_type_t::Half) == 0);
  REQUIRE(hw::get_vector_fma_per_clk_per_cu(arch_t::gfx1201, data_type_t::BFloat16) == 0);
  REQUIRE(device(arch_t::gfx1201).vector_fma_per_clk_per_cu(data_type_t::Float) == 64);
}

TEST_CASE("Vector FMA: which configs are vector-FMA kernels", "[gemm][vector_fma]") {
  const auto gfx1201 = device(arch_t::gfx1201);
  const auto gfx1100 = device(arch_t::gfx1100);
  for (auto type : {data_type_t::Float, data_type_t::Double}) {
    const auto p = problem(1024, 1024, 1024, type);
    REQUIRE(origami::gemm::is_vector_fma_config(p, gfx1201, kernel(64, 64, 16, kNoMI)));
    REQUIRE(origami::gemm::is_vector_fma_config(p, gfx1100, kernel(64, 64, 16, kNoMI)));
    // config_t's default instruction is not the "no instruction" encoding.
    REQUIRE_FALSE(origami::gemm::is_vector_fma_config(p, gfx1201, kernel(64, 64, 16, {0, 0, 0})));
    // CDNA and gfx1250 have f32 / f64 matrix instructions: {1, 1, 64} keeps the legacy dot2
    // rule there (which does not say what opcode the kernel uses).
    for (auto arch : {arch_t::gfx90a, arch_t::gfx942, arch_t::gfx950, arch_t::gfx1250})
      REQUIRE_FALSE(
          origami::gemm::is_vector_fma_config(p, device(arch), kernel(64, 64, 16, kNoMI)));
  }
  // f16 / bf16 have WMMA on RDNA: {1, 1, 64} is not a vector-FMA kernel there.
  for (auto type : {data_type_t::Half, data_type_t::BFloat16})
    REQUIRE_FALSE(origami::gemm::is_vector_fma_config(
        problem(1024, 1024, 1024, type), gfx1201, kernel(64, 64, 16, kNoMI)));
  // A WMMA kernel is not.
  REQUIRE_FALSE(origami::gemm::is_vector_fma_config(
      problem(1024, 1024, 1024, data_type_t::Half), gfx1201, kernel(64, 64, 16, {16, 16, 16})));
}

TEST_CASE("Vector FMA: f32 and f64 kernels are feasible on gfx1201", "[gemm][vector_fma]") {
  const auto hw = device(arch_t::gfx1201);
  for (auto type : {data_type_t::Float, data_type_t::Double}) {
    for (size_t m : {1, 2, 3, 64, 4096}) {
      const auto p = problem(m, 4096, 4096, type);
      for (const auto& c : {kernel(16, 16, 8, kNoMI),
                            kernel(64, 64, 16, kNoMI),
                            kernel(128, 128, 16, kNoMI),
                            tensilelite_mac(64, 64, 16, 16, 16)}) {
        INFO("type " << origami::datatype_to_string(type) << " M " << m << " MT " << c.mt.m << "x"
                     << c.mt.n << "x" << c.mt.k);
        REQUIRE(origami::gemm::is_config_feasible(p, hw, c));
        const double latency = origami::gemm::compute_total_latency(p, hw, c);
        REQUIRE(latency > 0.0);
        REQUIRE(latency < kRejected);
      }
    }
  }
}

TEST_CASE("Vector FMA: dot2 rules are unchanged where matrix instructions exist",
          "[gemm][vector_fma]") {
  // The legacy dot2 rule (only for M < 3) still applies on CDNA: to f16 dot2 and to the
  // f32 / f64 {1, 1, 64} encoding, whose kernels are not costed as vector FMA there.
  for (auto arch : {arch_t::gfx942, arch_t::gfx950}) {
    const auto hw = device(arch);
    for (auto type : {data_type_t::Half, data_type_t::Float, data_type_t::Double}) {
      INFO("arch " << origami::hardware_t::arch_enum_to_name(arch) << " type "
                   << origami::datatype_to_string(type));
      REQUIRE(origami::gemm::is_config_feasible(
          problem(2, 4096, 4096, type), hw, kernel(16, 64, 64, kNoMI)));
      REQUIRE_FALSE(origami::gemm::is_config_feasible(
          problem(512, 512, 512, type), hw, kernel(64, 64, 16, kNoMI)));
      REQUIRE(origami::gemm::compute_total_latency(
                  problem(512, 512, 512, type), hw, kernel(64, 64, 16, kNoMI)) == kRejected);
    }
  }
  // f16 {1, 1, 64} on gfx1201 (it has f16 WMMA) is still rejected for M > 2.
  REQUIRE_FALSE(origami::gemm::is_config_feasible(problem(512, 512, 512, data_type_t::Half),
                                                  device(arch_t::gfx1201),
                                                  kernel(64, 64, 16, kNoMI)));
}

TEST_CASE("Vector FMA: per-tile compute is the FMAs at the CU's vector rate",
          "[gemm][vector_fma]") {
  const auto hw = device(arch_t::gfx1201);
  const auto c  = kernel(64, 64, 16, kNoMI);
  // 64 x 64 x 16 = 65536 FMAs; 64 f32 FMAs per clock per CU, 4 in f64.
  REQUIRE(origami::gemm::compute_mt_compute_latency(
              problem(4096, 4096, 4096, data_type_t::Float), hw, c) == 1024);
  REQUIRE(origami::gemm::compute_mt_compute_latency(
              problem(4096, 4096, 4096, data_type_t::Double), hw, c) == 16384);
  // Scales with the tile volume, including MT_K (no 64-wide K instruction to round to).
  REQUIRE(origami::gemm::compute_mt_compute_latency(
              problem(4096, 4096, 4096, data_type_t::Float), hw, kernel(64, 64, 8, kNoMI)) == 512);
  REQUIRE(origami::gemm::compute_mt_compute_latency(
              problem(4096, 4096, 4096, data_type_t::Float), hw, kernel(16, 16, 8, kNoMI)) == 32);
}

TEST_CASE("Vector FMA: total latency stays within the gfx1201 roofline", "[gemm][vector_fma]") {
  const auto hw          = device(arch_t::gfx1201);
  const double cus       = static_cast<double>(hw.N_CU);
  auto achieved_fraction = [&](data_type_t type, size_t s, const origami::config_t& c) {
    const auto p        = problem(s, s, s, type);
    const double cycles = origami::gemm::compute_total_latency(p, hw, c);
    const double fmas   = static_cast<double>(s) * s * s;
    const double peak   = cus * static_cast<double>(hw.vector_fma_per_clk_per_cu(type));
    return (fmas / peak) / cycles;  // achieved / single-issue peak
  };
  for (auto type : {data_type_t::Float, data_type_t::Double}) {
    INFO("type " << origami::datatype_to_string(type));
    // A large compute-bound GEMM runs below the vector peak, but not far below it.
    const double large = achieved_fraction(type, 4096, tensilelite_mac(128, 128, 16, 32, 32));
    REQUIRE(large < 1.0);
    REQUIRE(large > 0.4);
    // A small GEMM is launch / memory bound: far below the peak (and still scored).
    const double small = achieved_fraction(type, 64, tensilelite_mac(16, 16, 8, 8, 8));
    REQUIRE(small > 0.0);
    REQUIRE(small < 0.1);
  }
  // f64 runs at 1/16 of the f32 rate: a compute-bound f64 GEMM is many times slower.
  const auto p32     = problem(4096, 4096, 4096, data_type_t::Float);
  const auto p64     = problem(4096, 4096, 4096, data_type_t::Double);
  const auto c       = tensilelite_mac(128, 128, 16, 32, 32);
  const double ratio = origami::gemm::compute_total_latency(p64, hw, c) /
                       origami::gemm::compute_total_latency(p32, hw, c);
  REQUIRE(ratio > 8.0);
  REQUIRE(ratio < 17.0);
  // More work takes longer.
  REQUIRE(
      origami::gemm::compute_total_latency(problem(1024, 1024, 1024, data_type_t::Float), hw, c) <
      origami::gemm::compute_total_latency(p32, hw, c));
}

TEST_CASE("Vector FMA: ranking among gfx1201 f32 and f64 kernels", "[gemm][vector_fma]") {
  const auto hw = device(arch_t::gfx1201);
  // Tiles of the shipped gfx1201 SGEMM logic (ThreadTile 2 x 2 and 4 x 4).
  const std::vector<origami::config_t> base = {tensilelite_mac(16, 16, 8, 8, 8),
                                               tensilelite_mac(32, 32, 8, 16, 16),
                                               tensilelite_mac(64, 64, 16, 16, 16),
                                               tensilelite_mac(128, 128, 16, 32, 32)};
  std::vector<origami::config_t> configs    = base;
  for (size_t i = 0; i < configs.size(); ++i) configs[i].index = i;

  for (auto type : {data_type_t::Float, data_type_t::Double}) {
    INFO("type " << origami::datatype_to_string(type));
    auto best = [&](size_t m, size_t n, size_t k) {
      const auto ranked = origami::rank_configs(problem(m, n, k, type), hw, configs);
      REQUIRE(ranked.size() == configs.size());
      // Every kernel is scored, none falls to the rejected tail.
      for (const auto& r : ranked) REQUIRE(r.latency < kRejected);
      for (size_t i = 1; i < ranked.size(); ++i)
        REQUIRE(ranked[i - 1].latency <= ranked[i].latency);
      return ranked.front().config.index;
    };
    // Small problems want small tiles (more CUs busy, less edge work); large ones the largest
    // tile (least memory traffic per FMA).
    REQUIRE(best(64, 64, 64) == 0);
    REQUIRE(best(1, 1024, 1024) == 0);
    REQUIRE(best(4096, 4096, 4096) == 3);
    REQUIRE(best(1024, 1024, 1024) == 3);
  }
}

TEST_CASE("Vector FMA: a vector-FMA kernel's edge rows are charged once", "[gemm][vector_fma]") {
  // A GEMV (M = 1) on a 128-row tile issues 128 rows of FMAs: the tile costs its own
  // compute, not 128x that.
  const auto hw = device(arch_t::gfx1201);
  const auto p  = problem(1, 1024, 1024, data_type_t::Float);
  const auto c  = tensilelite_mac(128, 128, 16, 32, 32);
  const double fma_cycles =
      static_cast<double>(origami::gemm::compute_mt_compute_latency(p, hw, c)) * (1024.0 / 16.0);
  const double total = origami::gemm::compute_total_latency(p, hw, c);
  REQUIRE(total > fma_cycles);
  REQUIRE(total < 4.0 * fma_cycles);
}

TEST_CASE("Vector FMA: one-LDS-buffer kernels use the vector K-step", "[gemm][vector_fma]") {
  const auto hw = device(arch_t::gfx1201);
  const auto p  = problem(2048, 2048, 2048, data_type_t::Float);
  {
    // 128 x 128 x 32: writing the tile (256 clocks) takes as long as its last K-step
    // (128 x 128 / 64 = 256 clocks), so one buffer exposes nothing.
    const double two = origami::gemm::compute_total_latency(p, hw, kernel(128, 128, 32, kNoMI, 0));
    const double one = origami::gemm::compute_total_latency(p, hw, kernel(128, 128, 32, kNoMI, 1));
    REQUIRE(two < kRejected);
    REQUIRE(one < kRejected);
    REQUIRE(one >= two);
  }
  // 32 x 32 x 32, occupancy 1, PrefetchGlobalRead 2: writing the tile (64 clocks) outlasts the
  // last K-step (32 x 32 / 64 = 16 clocks), so each of the 62 main and 1 drain iterations
  // exposes the write and two barriers: (64 + 2 x 100) x 63.
  auto c                           = kernel(32, 32, 32, kNoMI, 0);
  c.occupancy                      = 1;
  c.tensile().prefetch_global_read = 2;
  auto c1                          = c;
  c1.tensile().one_lds_buffer      = 1;
  const auto two = origami::gemm::compute_tile_latency_terms(p, hw, c, {p, hw, c});
  const auto one = origami::gemm::compute_tile_latency_terms(p, hw, c1, {p, hw, c1});
  REQUIRE(two.L_single_lds_buffer == 0.0);
  REQUIRE(one.L_single_lds_buffer == Approx(16632.0));
  REQUIRE(one.L_tile_total > two.L_tile_total);
}

TEST_CASE("Vector FMA: the epilogue has no AccVGPR copy", "[gemm][vector_fma]") {
  // gfx1201 copies WMMA (and dot2) results out of accumulation registers; a vector-FMA kernel
  // accumulates in VGPRs.  The same f32 tile read as an f16-compute {1, 1, 64} (dot2) kernel
  // differs only in that copy.
  const auto hw   = device(arch_t::gfx1201);
  const auto p    = problem(1024, 1024, 1024, data_type_t::Float);
  auto p_dot2     = p;
  p_dot2.mi_dtype = data_type_t::Half;
  const auto c    = kernel(64, 64, 16, kNoMI);
  REQUIRE(origami::gemm::is_vector_fma_config(p, hw, c));
  REQUIRE_FALSE(origami::gemm::is_vector_fma_config(p_dot2, hw, c));
  const double vector = origami::gemm::compute_epilogue_latency(p, hw, c, {p, hw, c});
  const double dot2   = origami::gemm::compute_epilogue_latency(p_dot2, hw, c, {p_dot2, hw, c});
  REQUIRE(vector > 0.0);
  REQUIRE(vector < dot2);
}

TEST_CASE("Vector FMA: matrix-instruction kernels keep their latencies", "[gemm][vector_fma]") {
  // Values from the model before vector-FMA kernels were costed (base commit c4336f39213).
  struct golden {
    arch_t arch;
    data_type_t type;
    origami::dim3_t mi, mt, size;
    int one_lds;
    size_t mt_compute;
    double latency;
  };
  const golden cases[] = {
      {arch_t::gfx942,
       data_type_t::BFloat16,
       {32, 32, 8},
       {256, 256, 64},
       {4096, 4096, 4096},
       0,
       4096,
       456217.14635294117},
      {arch_t::gfx942,
       data_type_t::Double,
       {16, 16, 4},
       {64, 64, 16},
       {4096, 4096, 4096},
       0,
       512,
       4031716.7807999998},
      {arch_t::gfx950,
       data_type_t::Half,
       {1, 1, 64},
       {16, 64, 64},
       {1, 4096, 4096},
       0,
       4096,
       12625150.037775574},
      {arch_t::gfx1100,
       data_type_t::Half,
       {16, 16, 16},
       {128, 64, 32},
       {127, 255, 33},
       0,
       1024,
       30273.955053738686},
      {arch_t::gfx1201,
       data_type_t::Half,
       {16, 16, 16},
       {128, 128, 32},
       {4096, 4096, 4096},
       0,
       1024,
       4627382.5931034479},
      {arch_t::gfx1201,
       data_type_t::BFloat16,
       {16, 16, 16},
       {64, 64, 32},
       {1024, 4096, 1024},
       1,
       256,
       463492.1796506067},
      {arch_t::gfx1250,
       data_type_t::BFloat16,
       {16, 16, 32},
       {256, 256, 64},
       {4096, 4096, 4096},
       0,
       1024,
       253841.34603054379},
  };
  for (const auto& g : cases) {
    INFO("arch " << origami::hardware_t::arch_enum_to_name(g.arch) << " type "
                 << origami::datatype_to_string(g.type) << " MI " << g.mi.m << "x" << g.mi.n << "x"
                 << g.mi.k);
    const auto hw = device(g.arch);
    const auto p  = problem(g.size.m, g.size.n, g.size.k, g.type);
    const auto c  = kernel(g.mt.m, g.mt.n, g.mt.k, g.mi, g.one_lds);
    REQUIRE_FALSE(origami::gemm::is_vector_fma_config(p, hw, c));
    REQUIRE(origami::gemm::is_config_feasible(p, hw, c));
    REQUIRE(origami::gemm::compute_mt_compute_latency(p, hw, c) == g.mt_compute);
    REQUIRE(origami::gemm::compute_total_latency(p, hw, c) == Approx(g.latency).epsilon(1e-12));
  }
}

TEST_CASE("Vector FMA: analytical Stream-K grids are scored without recursion",
          "[gemm][vector_fma][streamk]") {
  // config.grid_selection = analytical used to re-enter grid selection from its own scoring
  // loop until the stack overflowed, as soon as a feasible config had at most one tile per CU.
  const auto hw = device(arch_t::gfx1201);
  for (auto type : {data_type_t::Float, data_type_t::Double}) {
    for (size_t mn : {64, 256}) {  // one tile, and 16 tiles on 64 CUs
      INFO("type " << origami::datatype_to_string(type) << " M = N = " << mn);
      auto c                      = kernel(64, 64, 16, kNoMI);
      c.stream_k                  = 3;
      c.grid_selection            = origami::grid_selection_t::analytical;
      c.workspace_size            = size_t{1} << 30;
      c.workspace_size_per_elem_c = 4;
      const auto p                = problem(mn, mn, 1024, type);
      const double latency        = origami::gemm::compute_total_latency(p, hw, c);
      REQUIRE(latency > 0.0);
      REQUIRE(latency < kRejected);
      const auto ranked = origami::rank_configs(p, hw, {c});
      REQUIRE(ranked.size() == 1);
      REQUIRE(ranked.front().latency == Approx(latency));
    }
  }
  // A matrix-instruction kernel takes the same path.
  auto c                      = kernel(64, 64, 32, {16, 16, 16});
  c.stream_k                  = 3;
  c.grid_selection            = origami::grid_selection_t::analytical;
  c.workspace_size            = size_t{1} << 30;
  c.workspace_size_per_elem_c = 4;
  REQUIRE(origami::gemm::compute_total_latency(problem(64, 64, 1024, data_type_t::Half), hw, c) <
          kRejected);
}

TEST_CASE("Vector FMA: empty problems are rejected, not divided by", "[gemm][vector_fma]") {
  const auto hw = device(arch_t::gfx1201);
  for (auto type : {data_type_t::Float, data_type_t::Double}) {
    for (size_t mt_k : {16, 32}) {  // K * bits aligned to 128 B only at 32 (f32) / 16 (f64)
      for (auto a_t : {origami::transpose_t::N, origami::transpose_t::T}) {
        for (auto b_t : {origami::transpose_t::N, origami::transpose_t::T}) {
          for (int sk : {0, 5}) {
            auto c           = kernel(64, 64, mt_k, kNoMI);
            c.stream_k       = sk;
            c.grid_selection = sk ? origami::grid_selection_t::k_split_aware
                                  : origami::grid_selection_t::data_parallel;
            for (auto [m, n, batch] :
                 {std::tuple<size_t, size_t, size_t>{0, 64, 1}, {64, 0, 1}, {64, 64, 0}}) {
              INFO("type " << origami::datatype_to_string(type) << " MT_K " << mt_k << " M " << m
                           << " N " << n << " batch " << batch << " StreamK " << sk);
              auto p        = problem(m, n, 1024, type);
              p.a_transpose = a_t;
              p.b_transpose = b_t;
              p.batch       = batch;
              (void)origami::gemm::is_config_feasible(p, hw, c);
              REQUIRE(origami::gemm::compute_total_latency(p, hw, c) == kRejected);
              REQUIRE(origami::rank_configs(p, hw, {c}).size() == 1);
            }
          }
        }
      }
    }
    // K = 0 still writes the output (an epilogue), so it is scored.
    const double k0 = origami::gemm::compute_total_latency(
        problem(64, 64, 0, type), hw, kernel(64, 64, 16, kNoMI));
    REQUIRE(k0 > 0.0);
    REQUIRE(k0 < kRejected);
  }
}

TEST_CASE("Vector FMA: Stream-K grids are charged their busiest CU's iterations",
          "[gemm][vector_fma][streamk]") {
  // f64 64 x (64 t) x 4096 on 64 CUs: t tiles of 256 64 x 64 x 16 iterations (16384 clocks each
  // at 4 FMAs per clock).  No schedule finishes before the busiest CU's share of the FMAs.
  const auto hw = device(arch_t::gfx1201);
  for (size_t tiles : {63, 64, 65}) {
    for (bool uniform : {false, true}) {
      for (int sk : {0, 3, 5}) {
        auto c                      = kernel(64, 64, 16, kNoMI);
        c.occupancy                 = 1;
        c.stream_k                  = sk;
        c.grid_selection            = sk ? origami::grid_selection_t::number_of_cus
                                         : origami::grid_selection_t::data_parallel;
        c.workspace_size            = size_t{1} << 30;
        c.workspace_size_per_elem_c = 8;
        auto p                      = problem(64, 64 * tiles, 4096, data_type_t::Double);
        p.uniform_summation_order   = uniform;
        INFO("tiles " << tiles << " uniform " << uniform << " StreamK " << sk);
        const double latency = origami::gemm::compute_total_latency(p, hw, c);
        REQUIRE(latency < kRejected);
        const double iters        = static_cast<double>(tiles) * 256.0;
        const double busiest_iter = std::ceil(iters / 64.0);
        REQUIRE(latency >= busiest_iter * 16384.0);
      }
    }
  }
  // With a CU budget the busiest CU has more to do.
  auto c                      = kernel(64, 64, 16, kNoMI);
  c.occupancy                 = 1;
  c.stream_k                  = 3;
  c.grid_selection            = origami::grid_selection_t::number_of_cus;
  c.workspace_size            = size_t{1} << 30;
  c.workspace_size_per_elem_c = 8;
  auto p                      = problem(64, 64 * 63, 4096, data_type_t::Double);
  p.num_cus                   = 32;
  REQUIRE(origami::gemm::compute_total_latency(p, hw, c) >=
          std::ceil(63.0 * 256.0 / 32.0) * 16384.0);
}

TEST_CASE("Vector FMA: the K-loop counts each full iteration once", "[gemm][vector_fma]") {
  // Main, drain and terminal iterations sum to the full iterations for PrefetchGlobalRead
  // 0, 1 and 2, with K below, at and above DepthU.
  const auto hw = device(arch_t::gfx1201);
  for (size_t k : {8, 16, 17, 32, 160}) {
    for (int pgr : {0, 1, 2}) {
      INFO("K " << k << " PGR " << pgr);
      const auto p                     = problem(64, 64, k, data_type_t::Double);
      auto c                           = kernel(64, 64, 16, kNoMI);
      c.tensile().prefetch_global_read = pgr;
      const auto t   = origami::gemm::compute_tile_latency_terms(p, hw, c, {p, hw, c});
      const long nll = t.k_iters > 0 ? 1 : 0;
      REQUIRE(t.num_main_iters + t.num_ngll_iters + nll == t.k_iters);
    }
  }
}

TEST_CASE("Vector FMA: short-K and batched waste is bounded by one K-window",
          "[gemm][vector_fma]") {
  const auto hw = device(arch_t::gfx1201);
  const auto c  = kernel(64, 64, 16, kNoMI);
  for (auto type : {data_type_t::Float, data_type_t::Double}) {
    INFO("type " << origami::datatype_to_string(type));
    auto latency = [&](size_t k, size_t batch) {
      auto p  = problem(64, 64, k, type);
      p.batch = batch;
      return origami::gemm::compute_total_latency(p, hw, c);
    };
    // A K-window wider than K costs at most the full window: K = 1 is no slower than K = 16,
    // and K = 17 about as fast as K = 32 (its tail window loads without overlapping compute).
    REQUIRE(latency(1, 1) <= latency(16, 1));
    REQUIRE(latency(15, 1) <= latency(16, 1));
    REQUIRE(latency(17, 1) <= 1.05 * latency(32, 1));
    // Two batches of one tile each fit one timestep: no more than the tile again.
    REQUIRE(latency(16, 2) <= 2.0 * latency(16, 1));
    REQUIRE(latency(32, 2) <= 2.0 * latency(32, 1));
    // The waste is charged: the window's unused depth is still paid.
    const auto p = problem(64, 64, 1, type);
    const auto t = origami::gemm::compute_tile_latency_terms(p, hw, c, {p, hw, c});
    REQUIRE(t.L_du_waste == Approx(15.0 / 16.0 * t.L_compute * t.eff_scale));
  }
}

TEST_CASE("Vector FMA: occupancy counts workgroups per WGP", "[gemm][vector_fma]") {
  // TensileLite's CUOccupancy is per WGP (4 SIMDs) on RDNA, two physical CUs of 2 SIMDs.
  const auto hw = device(arch_t::gfx1201);
  const auto p  = problem(4096, 4096, 4096, data_type_t::Float);
  for (int occupancy : {1, 2, 4}) {
    auto c       = kernel(64, 64, 16, kNoMI);
    c.occupancy  = occupancy;
    const auto t = origami::gemm::compute_tile_latency_terms(p, hw, c, {p, hw, c});
    REQUIRE(t.wgs_per_cu == Approx(occupancy / 2.0));
  }
}

TEST_CASE("Vector FMA: impossible launches are rejected", "[gemm][vector_fma]") {
  const auto hw = device(arch_t::gfx1201);
  const auto c  = kernel(64, 64, 16, kNoMI);
  for (size_t m : {1, 64}) {
    INFO("M " << m);
    const auto ok = problem(m, 64, 64, data_type_t::Float);
    REQUIRE(origami::gemm::is_config_feasible(ok, hw, c));
    // A wavefront TensileLite does not build.
    auto w7                     = c;
    w7.tensile().wavefront_size = 7;
    REQUIRE_FALSE(origami::gemm::is_config_feasible(ok, hw, w7));
    REQUIRE(origami::gemm::compute_total_latency(ok, hw, w7) == kRejected);
    for (int w : {32, 64}) {
      auto cw                     = c;
      cw.tensile().wavefront_size = w;
      REQUIRE(origami::gemm::is_config_feasible(ok, hw, cw));
    }
    // No D.
    auto no_d    = ok;
    no_d.d_dtype = data_type_t::None;
    REQUIRE_FALSE(origami::gemm::is_config_feasible(no_d, hw, c));
    // Integer inputs, and an input wider than the FMA type.
    auto i8    = ok;
    i8.a_dtype = i8.b_dtype = data_type_t::Int8;
    REQUIRE_FALSE(origami::gemm::is_config_feasible(i8, hw, c));
    auto wide    = ok;
    wide.b_dtype = data_type_t::Double;
    REQUIRE_FALSE(origami::gemm::is_config_feasible(wide, hw, c));
    // A narrower float input converted on load is possible.
    auto half    = ok;
    half.a_dtype = data_type_t::Half;
    REQUIRE(origami::gemm::is_config_feasible(half, hw, c));
  }
}
