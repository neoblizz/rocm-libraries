// Usage: compiled by usotail.price against the registered analytical Origami static library.
#include <cmath>
#include <nanobind/nanobind.h>
#include <stdexcept>

#include "gemm_traffic.hpp"
#include "origami/gemm_extensions.hpp"

NB_MODULE(_usotail_service, module) {
  module.def("price", [](const origami::problem_t& problem,
                         const origami::hardware_t& hardware,
                         const origami::config_t& config,
                         const origami::gemm::mechanism_estimate_t& estimate,
                         double scale) {
    using namespace origami::gemm;
    context_t context(problem, hardware, config);
    if (config.stream_k || context.num_output_tiles != estimate.grid ||
        estimate.rounds != context.num_timesteps || estimate.mall_excess || estimate.dram_excess ||
        estimate.partial_bytes || estimate.queue_cycles || estimate.fixup_cycles || !std::isfinite(scale) ||
        scale <= 0 || hardware.mem1_perf_ratio <= 0)
      throw std::invalid_argument("not a single-part unscaled service estimate");
    const double baseline = compute_tile_latency(problem, hardware, config, context) * estimate.rounds;
    detail::memory_model_t memory;
    memory.hits = estimate.hits;
    const auto neutral = detail::price_tile(problem, hardware, config, context, memory);
    if (estimate.stock_cycles + (neutral.L_tile_total * estimate.rounds - baseline) != estimate.cycles)
      throw std::invalid_argument("identity pricing does not recover extension");
    auto serviced = hardware;
    serviced.mem1_perf_ratio /= scale;
    const auto adjusted = detail::price_tile(problem, serviced, config, context, memory);
    return nanobind::make_tuple(estimate.stock_cycles + (adjusted.L_tile_total * estimate.rounds - baseline),
                                neutral.memory.L_mem_l2, adjusted.memory.L_mem_l2,
                                neutral.memory.L_mem, adjusted.memory.L_mem,
                                neutral.L_tile_total, adjusted.L_tile_total,
                                adjusted.memory.L_mem_mall, adjusted.memory.L_mem_dram,
                                adjusted.L_main, adjusted.num_main_iters, adjusted.L_prologue);
  });
}
