// Usage: estimate_with_split_cost(problem, hardware, config, options[, service]).
#pragma once

#include <cmath>
#include <limits>
#include <optional>
#include <stdexcept>

#include "origami/gemm_extensions.hpp"

namespace origami::gemm {

struct split_service_t {
  hardware_t::architecture_t arch;
  double fixed_cycles;
  double post_cycles_per_byte;
  double excess_cycles_per_byte;
};

inline double native_post_cycles(const problem_t& problem, const hardware_t& hardware,
                                 const config_t& config, const mechanisms_t& options) {
  if (options.parts == 1) return 0;
  if (!options.fixup || config.stream_k || options.reduction != reduction_t::parallel)
    throw std::invalid_argument("expected a parallel grid split");
  context_t context(problem, hardware, config);
  context.splitting_factor = options.parts;
  context.reduction_strategy = reduction_t::parallel;
  return compute_parallel_reduction_latency(problem, hardware, config, context);
}

inline mechanism_estimate_t estimate_with_split_cost(
    const problem_t& problem, const hardware_t& hardware, const config_t& config,
    const mechanisms_t& options, std::optional<split_service_t> service = std::nullopt) {
  auto estimate = estimate_with_mechanisms(problem, hardware, config, options);
  if (!service || estimate.cycles == std::numeric_limits<double>::max()) return estimate;
  const auto& rate = *service;
  for (double value : {rate.fixed_cycles, rate.post_cycles_per_byte, rate.excess_cycles_per_byte})
    if (!std::isfinite(value) || value < 0) throw std::invalid_argument("invalid split rate");
  const auto parts = options.parts;
  using arch_t = hardware_t::architecture_t;
  if (hardware.arch != rate.arch ||
      !((hardware.arch == arch_t::gfx942 && hardware.N_CU == 304) ||
        (hardware.arch == arch_t::gfx1201 && hardware.N_CU == 64 && problem.a_transpose == transpose_t::T)) ||
      problem.batch != 1 || !problem.uniform_summation_order || problem.b_transpose != transpose_t::N ||
      problem.a_dtype != data_type_t::BFloat16 || problem.b_dtype != data_type_t::BFloat16 ||
      problem.c_dtype != data_type_t::BFloat16 || problem.d_dtype != data_type_t::BFloat16 ||
      !config.has_tensile_params() || config.stream_k || config.tensile().global_split_u != int(parts) ||
      config.tensile().global_accumulation != 2 || config.tensile().global_split_u_coalesced ||
      config.tensile().global_split_u_wgm_round_robin || config.workspace_size_per_elem_c != 4 ||
      !options.warm || !options.reuse || !options.camping || !options.fixup || !options.mapping ||
      options.dynamic || options.work_stealing || options.sliding || options.stagger.staggerU ||
      options.strip_a || options.panel_gap_a_bytes || !options.grid || estimate.grid != options.grid)
    throw std::invalid_argument("expected the calibrated dense USO1 BF16 grid");
  if (parts == 1 && !options.reduction) return estimate;
  if ((parts != 2 && parts != 4) || estimate.partial_writes != estimate.grid ||
      estimate.partial_reads != estimate.grid)
    throw std::invalid_argument("expected dense GSU2/4 workspace");
  const double elements = double(problem.size.m) * problem.size.n;
  const double post = native_post_cycles(problem, hardware, config, options);
  const double remaining = estimate.cycles - post;
  estimate.cycles = remaining + rate.fixed_cycles + rate.post_cycles_per_byte * ((4 * parts + 2) * elements) +
                    rate.excess_cycles_per_byte * ((4 * parts - 2) * elements);
  if (!(post > 0 && remaining > 0 && estimate.cycles < std::numeric_limits<double>::max()))
    throw std::invalid_argument("invalid split service replacement");
  return estimate;
}
}
