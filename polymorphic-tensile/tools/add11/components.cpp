// Usage: CPU-only diagnostic compiled by add11.adapter against the pinned Origami static library.
#include <nanobind/nanobind.h>
#include <nanobind/stl/array.h>

#include <algorithm>
#include <cmath>
#include <stdexcept>

#include "gemm_traffic.hpp"
#include "origami/gemm_extensions.hpp"
#include "origami/heuristics.hpp"
#include "origami/math.hpp"

namespace origami::gemm {

static std::array<double, 6> components(const problem_t& problem, const hardware_t& hardware,
                                        const config_t& config, const mechanisms_t& options,
                                        size_t threads) {
  using math::safe_ceil_div;
  using defaults = heuristic_defaults_t;
  const auto active = estimate_with_mechanisms(problem, hardware, config, options);
  const auto parts = options.parts;
  if (hardware.arch != hardware_t::architecture_t::gfx942 || hardware.N_CU != 304 ||
      hardware.compute_clock_ghz != 2.1 || !problem.batch || !parts || parts > 2 ||
      config.stream_k || !config.has_tensile_params() || config.tensile().global_split_u != int(parts) ||
      options.dynamic || options.work_stealing || !options.reuse || !options.fixup || !options.warm ||
      !options.compute_clocks_ghz || !options.grid || !options.mapping || options.demand ||
      (threads != 128 && threads != 256) || active.grid != options.grid || active.queue_cycles ||
      active.fixup_cycles || active.compute_clock_ghz <= 0.)
    throw std::invalid_argument("expected a warm, resolved static gfx942 launch");

  context_t context(problem, hardware, config);
  const auto tiles = context.num_output_tiles;
  const auto stock_main = compute_tile_latency(problem, hardware, config, context) * context.num_timesteps;
  const auto stock_post = compute_parallel_reduction_latency(problem, hardware, config, context);
  context.num_wgs = active.grid;
  context.splitting_factor = parts;
  context.k_per_split = safe_ceil_div(problem.size.k, parts);
  context.k_iters = safe_ceil_div(context.k_per_split, config.mt.k);
  context.num_timesteps = safe_ceil_div(active.grid, context.n_cu);
  context.active_cus = std::min(active.grid, context.n_cu);
  context.mem_bw_limited = compute_mem_bw_from_occupancy(hardware, context.active_cus);
  context.tile_schedule = hybrid_mode_t::static_;
  if (options.reduction) context.reduction_strategy = *options.reduction;
  detail::memory_model_t memory;
  memory.hits = active.hits;
  memory.mall_scale += active.concentration * active.mall_excess;
  memory.dram_scale += active.concentration * active.dram_excess;
  const double scale = hardware.compute_clock_ghz / active.compute_clock_ghz;
  const auto terms = detail::price_tile(problem, hardware, config, context, memory, scale);
  const auto post = compute_parallel_reduction_latency(problem, hardware, config, context);
  const double check = active.stock_cycles + (terms.L_tile_total * active.rounds - stock_main) + (post - stock_post);
  const double epilogue = active.rounds * terms.L_epilogue * terms.weight_tile_total;
  const bool parallel = parts == 2 && config.tensile().global_accumulation == 2;
  if (active.rounds != context.num_timesteps || active.grid != parts * tiles || (post > 0) != parallel ||
      !std::isfinite(check) || std::abs(check - active.cycles) > 1.e-7 || !(epilogue > 0) ||
      !(active.cycles > post + epilogue))
    throw std::invalid_argument("unreconciled static Origami bill");

  double tree = 0., service = 0.;
  if (parts == 2 && !parallel) {
    if (config.tensile().global_accumulation != 3 || options.reduction != reduction_t::tree)
      throw std::invalid_argument("expected the fixed-last inline reducer");
    auto no_tree = context;
    no_tree.reduction_strategy = reduction_t::parallel;
    const auto base = detail::price_tile(problem, hardware, config, no_tree, memory, scale);
    tree = (terms.L_tile_total - base.L_tile_total) * active.rounds;
    if (!(tree > 0. && tree < epilogue) || terms.L_mainloop != base.L_mainloop ||
        terms.L_prologue != base.L_prologue || terms.L_lsu_reduce != base.L_lsu_reduce ||
        terms.weight_tile_total != base.weight_tile_total)
      throw std::invalid_argument("non-epilogue work changed");
    const size_t rounds = safe_ceil_div(tiles, context.n_cu);
    const double elements = double(problem.size.m) * problem.size.n * problem.batch;
    const auto bandwidth = hardware.mem2_perf_ratio *
                           compute_mem_bw_from_occupancy(hardware, std::min(tiles, context.n_cu));
    const double sync = rounds * (defaults::EPILOGUE_SALU_OVERHEAD + 2. * defaults::L_BARRIER + defaults::EPILOGUE_L_SMEM);
    const double reads = elements * defaults::EPILOGUE_WORKSPACE_BYTES_PER_ELEM / bandwidth;
    const auto wave_cost = safe_ceil_div(threads / 64, hardware.simds_per_cu()) * hardware.valu_cycles_per_instruction();
    const double adds = double(rounds) * safe_ceil_div(config.mt.mn(), threads) * wave_cost;
    service = sync + std::max(reads, adds);
  }
  return {active.cycles, epilogue, post, tree, service, active.compute_clock_ghz};
}
}

NB_MODULE(_add11, module) {
  module.def("components", &origami::gemm::components);
}
