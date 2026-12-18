// Usage: compiled by ga3_10.conditional.native for offline accounting, never linked into dispatch.
#include <nanobind/nanobind.h>

#include <stdexcept>

#include "origami/gemm_extensions.hpp"
#include "origami/heuristics.hpp"

namespace origami::gemm {
static double dispatched_latency(const problem_t& problem, const hardware_t& hardware,
                                 const config_t& config) {
  if (!config.is_valid() || hardware.arch != hardware_t::architecture_t::gfx942 ||
      hardware.N_CU != 304 || config.stream_k || !config.has_tensile_params() ||
      config.prediction_mode != prediction_modes_t::estimation ||
      config.tensile().global_accumulation != 2 || config.mi.m != 16 || config.mi.n != 16 ||
      config.mi.k != 8 || get_heuristic_params(problem, hardware, config).reject ||
      (!is_config_feasible(problem, hardware, config) &&
       (config.cache_hints_a != 0 || config.cache_hints_b != 4)))
    throw std::invalid_argument("not the dispatched MI300X GA2 F32 analytical path");
  const context_t context(problem, hardware, config);
  const auto step = compute_timestep_latency(problem, hardware, config, context);
  return step * context.num_timesteps + heuristic_defaults_t::KERNEL_LAUNCH_OVERHEAD +
         compute_parallel_reduction_latency(problem, hardware, config, context);
}
}

#define compute_total_latency dispatched_latency
#include "gemm_extensions.cpp"
#undef compute_total_latency

NB_MODULE(_dispatched, module) {
  module.def("estimate", &origami::gemm::estimate_with_mechanisms);
}
