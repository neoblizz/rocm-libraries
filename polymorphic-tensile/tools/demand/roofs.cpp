// Usage: built and called by tools/demand/roofs.py against the isolated static Origami build.
#include <nanobind/nanobind.h>
#include <stdexcept>

#include "gemm_traffic.hpp"
#include "origami/gemm_extensions.hpp"

NB_MODULE(_demand_roofs, module) {
  module.def("terms", [](const origami::problem_t& problem,
                         const origami::hardware_t& hardware,
                         const origami::config_t& config,
                         const origami::gemm::mechanism_estimate_t& estimate) {
    using namespace origami::gemm;
    context_t context(problem, hardware, config);
    if (config.stream_k || context.num_output_tiles != estimate.grid ||
        estimate.rounds != context.num_timesteps || estimate.mall_excess || estimate.dram_excess ||
        estimate.partial_bytes || estimate.queue_cycles || estimate.fixup_cycles)
      throw std::invalid_argument("expected static, unscaled single-part trace");
    const double baseline = compute_tile_latency(problem, hardware, config, context) * estimate.rounds;
    detail::memory_model_t memory;
    memory.hits      = estimate.hits;
    const auto terms = detail::price_tile(problem, hardware, config, context, memory);
    if (estimate.stock_cycles + (terms.L_tile_total * estimate.rounds - baseline) != estimate.cycles)
      throw std::invalid_argument("tile decomposition does not recover the frozen price");
    const auto& service = terms.memory;
    return nanobind::make_tuple(service.L_mem_l2, service.L_mem_mall, service.L_mem_dram, service.L_mem);
  });
}
