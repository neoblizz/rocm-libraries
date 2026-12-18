#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <iostream>
#include <limits>
#include <stdexcept>

#include "common.hpp"
#include "origami/edit_delta.hpp"

namespace {
using namespace origami;
using namespace origami::edit_delta;

const auto hardware = hardware_t::get_hardware_for_arch(hardware_t::architecture_t::gfx942,
                                                        304,
                                                        65536,
                                                        524288,
                                                        4194304,
                                                        2100000);
const auto problem  = make_problem(2048, 512, 1024);

config_t incumbent() {
  auto config                          = make_config(128, 128, 32, 32, 32, 8, false, 4, 2, 0, 0, 0);
  config.tensile().global_split_u      = 4;
  config.tensile().global_accumulation = 3;
  config.tensile().math_clocks_unrolled_loop = 2048;
  return config;
}

TEST_CASE("Edit delta: endpoints match the selected backend in microseconds", "[edit_delta]") {
  const auto base = incumbent();
  auto edited     = base;
  SECTION("GSU removal") { edited.tensile().global_split_u = 1; }
  SECTION("WGM change") { edited.workgroup_mapping = 1; }

  for (const auto& [name, backend] : backends()) {
    CAPTURE(name);
    const bool simulated = name == "formocast";
    auto expected        = [&](config_t config) {
      config.prediction_mode =
          simulated ? prediction_modes_t::simulation : prediction_modes_t::estimation;
      return gemm::compute_total_latency(problem, hardware, config) /
             (simulated ? 1 : hardware.compute_clock_ghz * 1000);
    };
    const auto result = score(problem, hardware, base, edited, name);
    CAPTURE(result.detail);
    REQUIRE(result.status == status_t::ok);
    CHECK(result.base_us == expected(base));
    CHECK(result.edit_us == expected(edited));
    CHECK(std::isfinite(result.predicted_delta_pct));
    CHECK(result.predicted_delta_pct == Catch::Approx(100 * (result.edit_us / result.base_us - 1)));
    if (name == "formocast") {
      CHECK(result.base_us != result.edit_us);
    } else {
      CHECK(result.predicted_delta_pct == 0);
      CHECK_FALSE(result.detail.empty());
    }
    const auto repeat = score(problem, hardware, base, edited, name);
    CHECK(result.base_us == repeat.base_us);
    CHECK(result.edit_us == repeat.edit_us);
    CHECK(result.predicted_delta_pct == repeat.predicted_delta_pct);
    CHECK(result.detail == repeat.detail);
    CHECK_FALSE(backend.accuracy_ref.empty());
    CHECK(backend.eval_ms_median > 0);
  }
  CHECK(base == incumbent());
}

TEST_CASE("Edit delta: reject invalid or substituted launches before scoring", "[edit_delta]") {
  auto shape  = problem;
  auto device = hardware;
  auto base   = incumbent();
  auto edited = base;
  SECTION("zero M") { shape.size.m = 0; }
  SECTION("missing type") { shape.mi_dtype = data_type_t::None; }
  SECTION("bad clock") { device.compute_clock_ghz = 0; }
  SECTION("invalid hardware") { device.NUM_XCD = 0; }
  SECTION("invalid shape for simulator allocations") {
    shape.batch = std::numeric_limits<size_t>::max();
  }
  SECTION("tile changed") { edited.mt.m = 64; }
  SECTION("solution changed") { ++edited.index; }
  SECTION("occupancy changed") { ++edited.occupancy; }
  SECTION("multiple edits") {
    edited.tensile().global_split_u = 1;
    edited.workgroup_mapping        = 1;
  }
  SECTION("invalid split") { edited.tensile().global_split_u = 0; }
  SECTION("invalid mapping") { edited.workgroup_mapping = std::numeric_limits<int>::min(); }
  SECTION("unresolved mapping") { base.workgroup_mapping = 0; }
  SECTION("invalid XCC group") {
    base.tensile().workgroup_mapping_xcc_group = edited.tensile().workgroup_mapping_xcc_group = -2;
  }
  SECTION("invalid wave count") { base.tensile().wave_num = edited.tensile().wave_num = 0; }
  SECTION("wave32 on gfx942") {
    base.tensile().wavefront_size = edited.tensile().wavefront_size = 32;
  }
  SECTION("inconsistent wave group") {
    base.tensile().wave_group_m = edited.tensile().wave_group_m = 1;
    base.tensile().wave_group_n = edited.tensile().wave_group_n = 1;
  }
  SECTION("oversized wave group") {
    base.tensile().wave_group_m = edited.tensile().wave_group_m = 33;
  }
  SECTION("oversized local split") {
    base.tensile().local_split_u = edited.tensile().local_split_u = 32;
  }
  SECTION("invalid operand layout") { shape.a_transpose = transpose_t::Count; }
  SECTION("invalid wavefront") {
    base.tensile().wavefront_size = edited.tensile().wavefront_size = 1;
  }
  SECTION("oversized vector") { base.gwvw_d = edited.gwvw_d = std::numeric_limits<size_t>::max(); }
  SECTION("invalid instruction") { base.mi = edited.mi = {3, 5, 7}; }
  SECTION("unsupported Stream-K kernel") { base.stream_k = edited.stream_k = 3; }
  for (const auto& [name, backend] : backends()) {
    const auto result = score(shape, device, base, edited, name);
    CAPTURE(name, result.detail);
    CHECK(result.status == status_t::unsupported);
    CHECK_FALSE(result.detail.empty());
  }
}

TEST_CASE("Edit delta: filter both backends' finite rejection sentinels", "[edit_delta]") {
  auto config          = incumbent();
  config.cache_hints_a = 4;
  CHECK(score(problem, hardware, config, config).status == status_t::unsupported);
  config.cache_hints_a = 0;
  const auto small     = make_problem(8, 512, 1024);
  CHECK(score(small, hardware, config, config, "formocast").status == status_t::unsupported);
  auto smaller = hardware;
  smaller.N_CU = 228;
  CHECK(score(problem, smaller, config, config, "formocast").status == status_t::unsupported);
  config.tensile().workgroup_mapping_xcc = 3;
  CHECK(score(problem, hardware, config, config, "formocast").status == status_t::unsupported);
  CHECK(score(problem, make_hardware(1250), config, config, "formocast").status ==
        status_t::unsupported);
}

TEST_CASE("Edit delta: a local registry can extend but not mutate the defaults", "[edit_delta]") {
  const auto config = incumbent();
  auto registry     = backends();
  registry.emplace("broken",
                   backend_t{"analytical",
                             0,
                             "test",
                             [](const problem_t&, const hardware_t&, config_t) -> double {
                               throw std::runtime_error("test failure");
                             },
                             ""});
  CHECK(score(problem, hardware, config, config, "broken", registry).status == status_t::error);
  CHECK(score(problem, hardware, config, config, "broken").status == status_t::unsupported);
  CHECK(backends().at("origami-analytical").kind == "analytical");
  CHECK(backends().at("formocast").kind == "simulation");
  CHECK(backends().at("formocast").accuracy_ref == "unmeasured in phase 12");
}

TEST_CASE("Edit delta: CPU median per GSU pair", "[edit_delta][latency]") {
  using clock                     = std::chrono::steady_clock;
  const auto base                 = incumbent();
  auto edited                     = base;
  edited.tensile().global_split_u = 1;
  for (const auto& [name, backend] : backends()) {
    REQUIRE(score(problem, hardware, base, edited, name).status == status_t::ok);
    std::array<double, 101> times;
    for (auto& ms : times) {
      const auto start  = clock::now();
      const auto result = score(problem, hardware, base, edited, name);
      ms                = std::chrono::duration<double, std::milli>(clock::now() - start).count();
      REQUIRE(result.status == status_t::ok);
    }
    std::sort(times.begin(), times.end());
    std::cout << name << " median ms per pair: " << times[times.size() / 2] << '\n';
  }
}

}  // namespace
