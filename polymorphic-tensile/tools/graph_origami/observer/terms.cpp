#include <nanobind/nanobind.h>

#include "gemm_traffic.hpp"
#include "origami/gemm_extensions.hpp"

namespace origami::gemm::detail {
thread_local std::optional<tile_latency_terms_t> observation;

tile_latency_terms_t observe_tile(const problem_t& problem,
                                  const hardware_t& hardware,
                                  const config_t& config,
                                  context_t& context,
                                  const memory_model_t& memory) {
  observation = price_tile(problem, hardware, config, context, memory);
  return *observation;
}
}

#define price_tile observe_tile
#include "gemm_extensions.cpp"
#undef price_tile

NB_MODULE(_graph_terms, module) {
  using namespace origami;
  using namespace origami::gemm;
  module.def("observe", [](const problem_t& problem,
                           const hardware_t& hardware,
                           const config_t& config,
                           const mechanisms_t& options) {
    gemm::detail::observation.reset();
    auto result = estimate_with_mechanisms(problem, hardware, config, options);
    if (!gemm::detail::observation) throw std::invalid_argument("missing tile terms");
    return nanobind::make_tuple(result, *gemm::detail::observation);
  });
}
