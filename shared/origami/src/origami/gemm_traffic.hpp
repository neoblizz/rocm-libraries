#pragma once

#include <optional>

#include "origami/gemm.hpp"

namespace origami::gemm::detail {

struct memory_model_t {
  std::optional<cache_hit_rates_t> hits;
  double mall_scale = 1;
  double dram_scale = 1;
  double exposure   = 0;
  bool serial_l2    = false;
};

struct overlap_t {
  double raw     = 0;
  double exposed = 0;
};

tile_latency_terms_t price_tile(const problem_t& problem,
                                const hardware_t& hardware,
                                const config_t& config,
                                context_t& context,
                                const memory_model_t& memory,
                                double compute_scale);
}
