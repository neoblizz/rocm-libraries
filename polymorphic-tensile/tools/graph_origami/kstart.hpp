// Usage: estimate_with_kstart(..., options[, signed_log_rate]); see tools/kstart/native.cpp.
#pragma once

#include <cmath>
#include <limits>
#include <optional>
#include <stdexcept>

#include "origami/gemm_extensions.hpp"

namespace origami::gemm {

struct kstart_estimate_t {
  mechanism_estimate_t estimate;
  double spread;
};

inline kstart_estimate_t estimate_with_kstart(const problem_t& problem,
                                              const hardware_t& hardware,
                                              const config_t& config,
                                              const mechanisms_t& options,
                                              std::optional<double> log_rate = std::nullopt) {
  auto estimate = estimate_with_mechanisms(problem, hardware, config, options);
  if (!log_rate) return {estimate, 0};
  const auto& stagger = options.stagger;
  if (!std::isfinite(*log_rate) || hardware.arch != hardware_t::architecture_t::gfx942 ||
      hardware.NUM_XCD != 8 || hardware.N_CU != 304 || config.stream_k || !options.reuse ||
      options.parts != 1 || options.sliding || options.demand || !options.mapping ||
      options.strip_a || options.panel_gap_a_bytes || problem.batch != 1 ||
      problem.a_dtype != data_type_t::BFloat16 || problem.b_dtype != data_type_t::BFloat16 ||
      problem.a_transpose != transpose_t::T || problem.b_transpose != transpose_t::N ||
      !config.has_tensile_params() || config.tensile().global_split_u != 1 ||
      !config.tensile().buffer_load || stagger.staggerUMapping > 1 ||
      stagger.staggerUStrideShift > 31 || !config.mt.k || !problem.size.k)
    throw std::invalid_argument("K-start requires a fixed, single-part MI300X BF16 TN launch");
  if (estimate.cycles == std::numeric_limits<double>::max()) return {estimate, 0};
  const context_t context(problem, hardware, config);
  const size_t full = problem.size.k / config.mt.k;
  const size_t count = stagger.staggerU;
  if (estimate.grid != context.num_output_tiles || count > 255 ||
      (count && ((count & (count - 1)) || count > (full >> stagger.staggerUStrideShift) ||
                 (config.tensile().prefetch_global_read >= 3 &&
                  full < static_cast<size_t>(config.tensile().prefetch_global_read)))))
    throw std::invalid_argument("expected resolved stagger and physical grid");
  if (count < 2) return {estimate, 0};
  const size_t extent = stagger.staggerUMapping ? context.grid_n : context.grid_m;
  const double low = extent / count;
  const double extra = extent % count;
  const double equal = (count - extra) * low * low + extra * (low + 1) * (low + 1);
  const double spread = (1 - equal / (double(extent) * extent)) *
                        (double(full * config.mt.k) / problem.size.k);
  estimate.cycles *= std::exp(-*log_rate * spread);
  if (!(estimate.cycles > 0 && estimate.cycles < std::numeric_limits<double>::max()))
    throw std::invalid_argument("invalid K-start latency");
  return {estimate, spread};
}
}  // namespace origami::gemm
