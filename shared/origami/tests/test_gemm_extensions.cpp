#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>

#include <limits>
#include <stdexcept>

#include "common.hpp"
#include "origami/gemm_extensions.hpp"

namespace {
using namespace origami;
using namespace origami::gemm;

config_t dense(int stream = 0) {
  return make_config(64, 64, 32, 16, 16, 16, false, 1, 1, 0, 0, stream);
}

TEST_CASE("GEMM: opt-in model keeps stock prices and refusals", "[gemm][mechanisms]") {
  const auto hardware = make_hardware(942);
  const auto problem  = make_problem(128, 128, 256);
  auto config         = dense();
  mechanisms_t options;
  const auto stock = compute_total_latency(problem, hardware, config);
  REQUIRE(stock < std::numeric_limits<double>::max());
  REQUIRE(estimate_with_mechanisms(problem, hardware, config, options).cycles == stock);
  options.reuse = true;
  REQUIRE_THROWS_AS(estimate_with_mechanisms(problem, hardware, config, options),
                    std::invalid_argument);
  config.occupancy   = 0;
  const auto refused = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(refused.cycles == std::numeric_limits<double>::max());
  REQUIRE(refused.stock_cycles == refused.cycles);
  REQUIRE(refused.grid == 0);
}

TEST_CASE("GEMM: static compute clocks follow physical grid fill", "[gemm][mechanisms]") {
  const auto hardware = make_hardware(942);
  const auto config   = dense();
  mechanisms_t options;
  const auto price = [&](size_t tiles) {
    return estimate_with_mechanisms(make_problem(tiles * 64, 64, 8192), hardware, config, options);
  };
  const auto stock = price(114);
  REQUIRE(stock.compute_clock_ghz == 0);
  options.compute_clocks_ghz = std::array{1., 1., 1., 1.};
  REQUIRE(price(114).cycles == stock.cycles);
  options.compute_clocks_ghz = std::array{1., .75, .5, .25};
  REQUIRE(price(1).compute_clock_ghz == 1);
  REQUIRE(price(76).compute_clock_ghz == 1);
  const auto between = price(114);
  REQUIRE(between.compute_clock_ghz == .875);
  REQUIRE(between.stock_cycles == stock.cycles);
  REQUIRE(between.cycles > stock.cycles);
  REQUIRE(price(152).compute_clock_ghz == .75);
  REQUIRE(price(190).compute_clock_ghz == .625);
  REQUIRE(price(228).compute_clock_ghz == .5);
  REQUIRE(price(266).compute_clock_ghz == .375);
  REQUIRE(price(304).compute_clock_ghz == .25);
  REQUIRE(price(608).compute_clock_ghz == .25);
  options.parts = 2;
  REQUIRE_THROWS_AS(price(114), std::invalid_argument);
  options.fixup     = true;
  options.reduction = reduction_t::parallel;
  const auto split  = price(114);
  REQUIRE(split.grid == 228);
  REQUIRE(split.compute_clock_ghz == .5);
  REQUIRE(split.partial_reads == 228);
  options.compute_clocks_ghz.reset();
  const auto unscaled = price(114);
  REQUIRE(unscaled.partial_bytes == split.partial_bytes);
  REQUIRE(unscaled.fixup_cycles == split.fixup_cycles);
  REQUIRE(unscaled.rounds == split.rounds);
  options.compute_clocks_ghz = std::array{1., 1., 1., 1.};
  REQUIRE(price(114).cycles == unscaled.cycles);
}

TEST_CASE("GEMM: do not extrapolate an invalid clock profile", "[gemm][mechanisms]") {
  const auto problem  = make_problem(128, 128, 256);
  const auto hardware = make_hardware(942);
  mechanisms_t options;
  options.compute_clocks_ghz = std::array{1., 1., 1., 1.};
  REQUIRE_THROWS_AS(estimate_with_mechanisms(problem, make_hardware(950), dense(), options),
                    std::invalid_argument);
  REQUIRE_THROWS_AS(estimate_with_mechanisms(problem, hardware, dense(3), options),
                    std::invalid_argument);
  auto config = dense();
  for (int split : {-1, 0, 2}) {
    config.tensile().global_split_u = split;
    REQUIRE_THROWS_AS(estimate_with_mechanisms(problem, hardware, config, options),
                      std::invalid_argument);
  }
  options.compute_clocks_ghz->front() = std::numeric_limits<double>::denorm_min();
  REQUIRE_THROWS_AS(estimate_with_mechanisms(problem, hardware, dense(), options),
                    std::invalid_argument);
  options.compute_clocks_ghz->front() = 1.;
  for (double invalid : {0.,
                         -1.,
                         std::numeric_limits<double>::infinity(),
                         std::numeric_limits<double>::quiet_NaN()}) {
    options.compute_clocks_ghz->back() = invalid;
    REQUIRE_THROWS_AS(estimate_with_mechanisms(problem, hardware, dense(), options),
                      std::invalid_argument);
  }
}

TEST_CASE("GEMM: local L2 misses feed shared MALL", "[gemm][mechanisms]") {
  const auto problem  = make_problem(128, 128, 128);
  const auto hardware = make_hardware(950);
  auto config         = dense();
  mechanisms_t options;
  options.reuse      = true;
  options.mall_bytes = 256ULL << 20;
  options.mapping    = workgroup_mapping_t{0, 0, 1, 1};
  const auto cold    = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(cold.grid == 4);
  REQUIRE(cold.l2_read_bytes == 4 * 2 * 64 * 128 * 2);
  REQUIRE(cold.l2_miss_bytes == cold.l2_read_bytes);
  REQUIRE(cold.mall_read_bytes == cold.l2_miss_bytes);
  REQUIRE(cold.dram_read_bytes == 2 * 128 * 128 * 2);
  options.warm    = true;
  const auto warm = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(warm.l2_read_bytes == cold.l2_read_bytes);
  REQUIRE(warm.l2_miss_bytes == 0);
  REQUIRE(warm.dram_read_bytes == 0);
  config.mt.k          = 64;
  config.cache_hints_b = 4;
  const auto bypass =
      estimate_with_mechanisms(make_problem(64, 512, 128), hardware, config, options);
  REQUIRE(bypass.grid == 8);
  REQUIRE(bypass.mall_read_bytes == 0);
  REQUIRE(bypass.dram_read_bytes == 512 * 128 * 2);
}

TEST_CASE("GEMM: demand uses traced misses per XCD cohort and K step", "[gemm][mechanisms]") {
  const auto hardware = make_hardware(942);
  const auto problem  = make_problem(128, 128, 128);
  const auto config   = dense();
  mechanisms_t options;
  options.reuse = options.camping = true;
  options.mall_bytes              = 256ULL << 20;
  options.mapping                 = workgroup_mapping_t{0, 0, 1, 1};
  const auto before               = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE_FALSE(options.demand.has_value());
  REQUIRE(before.demand_bytes == 0);
  options.demand     = demand_curve_t{4096, 12288};
  const auto neutral = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(neutral.cycles == before.cycles);
  REQUIRE(neutral.demand_bytes == 8192);
  REQUIRE(trace_demand_bytes(problem, hardware, config, options) == neutral.demand_bytes);
  options.demand->mall_low  = 0.125;
  options.demand->mall_high = 0.375;
  options.demand->dram_high = 0.875;
  const auto middle         = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(middle.mall_excess == 0.25);
  REQUIRE(middle.dram_excess == 0.4375);
  options.resident_workers = 2;
  const auto first         = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(first.demand_bytes == 4096);
  REQUIRE(first.mall_excess == 0.125);
  REQUIRE(first.dram_excess == 0);
  auto additive                           = config;
  additive.tensile().prefetch_global_read = 1;
  const auto single = estimate_with_mechanisms(problem, hardware, additive, options);
  REQUIRE(single.demand_bytes == 2048);
  REQUIRE(single.mall_excess == 0.0625);
  options.demand->exposure = 1;
  REQUIRE(estimate_with_mechanisms(problem, hardware, additive, options).cycles == single.cycles);
  additive.tensile().global_split_u = 2;
  REQUIRE_THROWS_AS(trace_demand_bytes(problem, hardware, additive, options),
                    std::invalid_argument);
  options.warm   = true;
  const auto hot = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(hot.l2_miss_bytes == 0);
  REQUIRE(hot.demand_bytes == 0);
  REQUIRE(hot.mall_excess == 0);
  options.demand->exposure = 1.01;
  REQUIRE_THROWS_AS(estimate_with_mechanisms(problem, hardware, config, options),
                    std::invalid_argument);
  options.demand->exposure = 0;
  REQUIRE_THROWS_AS(estimate_with_mechanisms(problem, make_hardware(950), config, options),
                    std::invalid_argument);
}

TEST_CASE("GEMM: sector sums follow the leading dimension of each row", "[gemm][mechanisms]") {
  const auto hardware = make_hardware(942);
  const auto problem  = make_problem(2048, 1152, 4480);
  auto config         = dense();
  config.mt.m = config.mt.n = 128;
  mechanisms_t options;
  options.reuse      = true;
  options.mall_bytes = 256ULL << 20;
  const auto trace   = [&] { return estimate_with_mechanisms(problem, hardware, config, options); };
  REQUIRE(trace().l2_read_bytes == 330301440);
  options.lda = 4488;
  REQUIRE(trace().l2_read_bytes == 454164480);
  options.ldb = 4488;
  REQUIRE(trace().l2_read_bytes == 578027520);
  options.lda = 4472;
  REQUIRE_THROWS_AS(trace(), std::invalid_argument);
  options.lda = 0;
  options.ldb = 4472;
  REQUIRE_THROWS_AS(trace(), std::invalid_argument);
  const auto edge = make_problem(65, 67, 64, transpose_t::N, transpose_t::T);
  options.lda     = 72;
  options.ldb     = 80;
  REQUIRE(estimate_with_mechanisms(edge, hardware, config, options).l2_read_bytes ==
          2 * 64 * 3 * 64);
  options.ldb = 66;
  REQUIRE_THROWS_AS(estimate_with_mechanisms(edge, hardware, config, options),
                    std::invalid_argument);
}

TEST_CASE("GEMM: explicit phase and panel layout are not a USO boolean", "[gemm][mechanisms]") {
  auto problem        = make_problem(256, 64, 2048);
  auto config         = dense();
  config.mt.k         = 64;
  const auto hardware = make_hardware(942);
  mechanisms_t options;
  options.camping    = true;
  options.mall_bytes = 256ULL << 20;
  options.mapping    = workgroup_mapping_t{0, 0, 1, 1};
  const auto aligned = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(aligned.concentration == 1);
  REQUIRE(aligned.cycles == aligned.stock_cycles);
  options.stagger                 = {0, 4, 0};
  problem.uniform_summation_order = true;
  const auto spread               = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(spread.concentration < aligned.concentration);
  REQUIRE(spread.dram_read_bytes == aligned.dram_read_bytes);
  options.stagger = {0, 4, 6};
  REQUIRE(estimate_with_mechanisms(problem, hardware, config, options).concentration == 1);
  options.strip_a           = true;
  options.panel_gap_a_bytes = 128;
  REQUIRE(estimate_with_mechanisms(problem, hardware, config, options).concentration < 1);
  problem.a_transpose = transpose_t::N;
  REQUIRE_THROWS_AS(estimate_with_mechanisms(problem, hardware, config, options),
                    std::invalid_argument);
}

TEST_CASE("GEMM: RDNA occupancy counts workgroups per WGP", "[gemm][mechanisms]") {
  const auto hardware = hardware_t::get_hardware_for_arch(
      hardware_t::architecture_t::gfx1201, 64, 131072, 524288, 8 << 20, 2970000);
  const auto problem = make_problem(1088, 256, 448);
  auto config        = dense();
  mechanisms_t options;
  options.reuse       = true;
  options.mall_bytes  = 64ULL << 20;
  const auto lockstep = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(lockstep.resident_workers == 32);
  options.sliding    = true;
  const auto sliding = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(sliding.l2_read_bytes == lockstep.l2_read_bytes);
  REQUIRE(sliding.dram_read_bytes == lockstep.dram_read_bytes);
  config.occupancy = 2;
  REQUIRE(estimate_with_mechanisms(problem, hardware, config, options).resident_workers == 64);
  options.resident_workers = 128;
  REQUIRE(estimate_with_mechanisms(problem, hardware, config, options).resident_workers == 68);
}

TEST_CASE("GEMM: serial L2 exposes miss service without changing traffic", "[gemm][mechanisms]") {
  const auto hardware = hardware_t::get_hardware_for_arch(
      hardware_t::architecture_t::gfx1201, 64, 131072, 524288, 8 << 20, 2970000);
  const auto problem = make_problem(128, 128, 256);
  auto config        = dense();
  mechanisms_t options;
  options.reuse = options.camping = true;
  options.mall_bytes              = 64ULL << 20;
  const auto traffic = estimate_with_mechanisms(problem, hardware, config, options);
  const auto serial  = estimate_with_serial_l2(problem, hardware, config, options);
  REQUIRE(serial.stock_cycles == compute_total_latency(problem, hardware, config));
  REQUIRE(serial.cycles > traffic.cycles);
  REQUIRE(serial.grid == traffic.grid);
  REQUIRE(serial.l2_miss_bytes > 0);
  REQUIRE(serial.hits == traffic.hits);
  REQUIRE(serial.concentration == traffic.concentration);
  REQUIRE(serial.dram_read_bytes == traffic.dram_read_bytes);
  REQUIRE(estimate_with_mechanisms(problem, hardware, config, options).cycles == traffic.cycles);
  options.warm = true;
  const auto resident = estimate_with_serial_l2(problem, hardware, config, options);
  REQUIRE(resident.l2_miss_bytes == 0);
  REQUIRE(resident.cycles == estimate_with_mechanisms(problem, hardware, config, options).cycles);
  REQUIRE_THROWS_AS(estimate_with_serial_l2(problem, make_hardware(942), config, options),
                    std::invalid_argument);
  REQUIRE_THROWS_AS(estimate_with_serial_l2(problem, hardware, dense(3), options),
                    std::invalid_argument);
  REQUIRE_THROWS_AS(estimate_with_serial_l2(problem, hardware, config, {}), std::invalid_argument);
  options.parts = 2;
  REQUIRE_THROWS_AS(estimate_with_serial_l2(problem, hardware, config, options),
                    std::invalid_argument);
}

TEST_CASE("GEMM: static Stream-K counts only interior cuts", "[gemm][mechanisms]") {
  const auto problem  = make_problem(320, 64, 256);
  const auto config   = dense(3);
  const auto hardware = make_hardware(942);
  mechanisms_t options;
  options.fixup     = true;
  options.grid      = 3;
  options.reduction = reduction_t::tree;
  const auto cuts   = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(cuts.partial_writes == 2);
  REQUIRE(cuts.partial_reads == 2);
  REQUIRE(cuts.peak_peers == 1);
  REQUIRE(cuts.partial_bytes == 4 * 64 * 64 * 4);
  REQUIRE(cuts.rounds == Catch::Approx(14.0 / 8));
  REQUIRE(cuts.fixup_cycles > 0);
  options.dp_only  = true;
  const auto whole = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(whole.rounds == 2);
  REQUIRE(whole.partial_bytes == 0);
  REQUIRE(whole.fixup_cycles == 0);
  options.sk_tiles = 5;
  REQUIRE_THROWS_AS(estimate_with_mechanisms(problem, hardware, config, options),
                    std::invalid_argument);
}

TEST_CASE("GEMM: static parallel reduction splits every output tile", "[gemm][mechanisms]") {
  const auto problem  = make_problem(128, 128, 256);
  const auto hardware = make_hardware(942);
  const auto config   = dense(3);
  mechanisms_t options;
  options.fixup     = true;
  options.grid      = 8;
  options.reduction = reduction_t::parallel;
  const auto price  = [&] { return estimate_with_mechanisms(problem, hardware, config, options); };
  const auto split  = price();
  REQUIRE(split.partial_writes == 8);
  REQUIRE(split.partial_reads == 8);
  REQUIRE(split.partial_bytes == 262144);
  options.sk_tiles = 4;
  REQUIRE(price().cycles == split.cycles);
  options.sk_tiles = 2;
  REQUIRE_THROWS_AS(price(), std::invalid_argument);
  options.sk_tiles = 0;
  REQUIRE_THROWS_AS(price(), std::invalid_argument);
  options.dp_only = true;
  REQUIRE_THROWS_AS(price(), std::invalid_argument);
  options.sk_tiles.reset();
  REQUIRE_THROWS_AS(price(), std::invalid_argument);
}

TEST_CASE("GEMM: non-persistent GSU expands Y before mapping slabs", "[gemm][mechanisms]") {
  const auto hardware = make_hardware(942);
  auto config         = dense();
  mechanisms_t options;
  options.reuse      = true;
  options.mall_bytes = 256ULL << 20;
  options.parts      = 2;
  options.mapping    = workgroup_mapping_t{0, 0, 1, 8};
  const auto row = estimate_with_mechanisms(make_problem(512, 64, 256), hardware, config, options);
  REQUIRE(row.l2_miss_bytes == row.l2_read_bytes);
  options.mapping->wgm                            = 1;
  const auto problem                              = make_problem(256, 128, 256);
  config.tensile().global_split_u_wgm_round_robin = false;
  const auto interleaved = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(interleaved.l2_miss_bytes == 3 * interleaved.l2_read_bytes / 4);
  config.tensile().global_split_u_wgm_round_robin = true;
  const auto round_robin = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(round_robin.l2_miss_bytes == round_robin.l2_read_bytes);
  REQUIRE(round_robin.dram_read_bytes == interleaved.dram_read_bytes);
}

TEST_CASE("GEMM: PostGSU and tree use distinct partial counts", "[gemm][mechanisms]") {
  const auto problem               = make_problem(128, 128, 256);
  const auto hardware              = make_hardware(950);
  auto config                      = dense();
  config.workspace_size_per_elem_c = 8;
  mechanisms_t options;
  options.fixup     = true;
  options.parts     = 2;
  options.reduction = reduction_t::parallel;
  const auto split  = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(split.grid == 8);
  REQUIRE(split.partial_writes == 8);
  REQUIRE(split.partial_bytes == 2 * 2 * 128 * 128 * 8);
  options.reduction = reduction_t::tree;
  REQUIRE(estimate_with_mechanisms(problem, hardware, config, options).partial_writes == 4);
  options.grid = 4;
  REQUIRE_THROWS_AS(estimate_with_mechanisms(problem, hardware, config, options),
                    std::invalid_argument);
}

TEST_CASE("GEMM: dynamic queue prices drains and asymmetric home populations",
          "[gemm][mechanisms]") {
  const auto hardware = make_hardware(942);
  const auto config   = dense(4);
  const auto problem  = make_problem(192, 128, 256);
  mechanisms_t options;
  options.stealing = options.fixup = options.dynamic = true;
  options.ticket_cycles                              = 5;
  options.queues                                     = 2;
  options.grid                                       = 3;
  options.reduction                                  = reduction_t::tree;
  const auto home = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(home.rounds == 3);
  REQUIRE(home.tickets == 9);
  REQUIRE(home.queue_cycles == 25);
  options.work_stealing = true;
  const auto steal      = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(steal.tickets == 12);
  REQUIRE(steal.queue_cycles == 30);
  REQUIRE(steal.stolen_items == 1);
  REQUIRE(steal.rounds == 2);
  options.parts       = 2;
  options.grid        = 6;
  const auto balanced = estimate_with_mechanisms(problem, hardware, config, options);
  REQUIRE(balanced.stolen_items == 0);
  REQUIRE(balanced.tickets == 24);
  REQUIRE(balanced.partial_writes == 12);
  REQUIRE(balanced.partial_reads == 12);
  options.sk_tiles = 1;
  REQUIRE_THROWS_AS(estimate_with_mechanisms(problem, hardware, config, options),
                    std::invalid_argument);
  options.sk_tiles.reset();
  options.grid = 0;
  REQUIRE_THROWS_AS(estimate_with_mechanisms(problem, hardware, config, options),
                    std::invalid_argument);
}
}  // namespace
