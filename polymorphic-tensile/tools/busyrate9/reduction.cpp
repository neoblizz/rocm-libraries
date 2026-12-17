// Usage: compiled by busyrate9.reduction against the pinned Origami static library.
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

static std::array<double, 10> service(const problem_t& problem, const hardware_t& hardware,
                                      const config_t& config, const mechanisms_t& options,
                                      size_t threads, int mbsk, double helper_us, double write_us) {
  using math::safe_ceil_div;
  using defaults = heuristic_defaults_t;
  const bool parallel = options.reduction == reduction_t::parallel;
  const size_t parts = options.parts;
  const auto active = estimate_with_mechanisms(problem, hardware, config, options);
  if (hardware.arch != hardware_t::architecture_t::gfx942 || hardware.N_CU != 304 ||
      hardware.compute_clock_ghz != 2.1 || config.stream_k || !config.has_tensile_params() ||
      config.tensile().global_split_u != int(parts) || parts < 2 || parts > 8 || problem.batch != 1 ||
      options.dynamic || options.work_stealing || !options.fixup || !options.warm || !options.reuse ||
      !options.compute_clocks_ghz || options.demand || !options.grid || !options.mapping ||
      (threads != 128 && threads != 256) || active.grid != options.grid ||
      active.fixup_cycles || active.queue_cycles || !std::isfinite(write_us) || write_us < 0 ||
      !std::isfinite(helper_us) ||
      (parallel ? config.tensile().global_accumulation != 2 || mbsk != -1 || helper_us <= 0
                : config.tensile().global_accumulation != 3 || mbsk != 0 || helper_us || write_us ||
                      options.reduction != reduction_t::tree))
    throw std::invalid_argument("unsupported static reduction");

  context_t context(problem, hardware, config);
  const auto stock_main = compute_tile_latency(problem, hardware, config, context) * context.num_timesteps;
  const auto stock_post = compute_parallel_reduction_latency(problem, hardware, config, context);
  const size_t tiles = context.num_output_tiles;
  const double elements = double(problem.size.m) * problem.size.n;
  context.num_wgs = active.grid;
  context.splitting_factor = parts;
  context.k_per_split = safe_ceil_div(problem.size.k, parts);
  context.k_iters = safe_ceil_div(context.k_per_split, config.mt.k);
  context.num_timesteps = safe_ceil_div(active.grid, context.n_cu);
  context.active_cus = std::min(active.grid, context.n_cu);
  context.mem_bw_limited = compute_mem_bw_from_occupancy(hardware, context.active_cus);
  context.tile_schedule = hybrid_mode_t::static_;
  context.reduction_strategy = *options.reduction;
  detail::memory_model_t memory;
  memory.hits = active.hits;
  memory.mall_scale += active.concentration * active.mall_excess;
  memory.dram_scale += active.concentration * active.dram_excess;
  const double scale = hardware.compute_clock_ghz / active.compute_clock_ghz;
  const auto terms = detail::price_tile(problem, hardware, config, context, memory, scale);
  const auto post = compute_parallel_reduction_latency(problem, hardware, config, context);
  const double check = active.stock_cycles + (terms.L_tile_total * active.rounds - stock_main) +
                       (post - stock_post);
  if (active.rounds != context.num_timesteps || active.grid != parts * tiles || (post > 0) != parallel ||
      !std::isfinite(check) || std::abs(check - active.cycles) > 1.e-7)
    throw std::invalid_argument("cannot reproduce the incumbent bill");

  const auto epilogue = active.rounds * terms.L_epilogue * terms.weight_tile_total;
  const auto cycles_per_us = hardware.compute_clock_ghz * 1000.;
  double old = post, service = helper_us * cycles_per_us;
  double increment = std::max(0., write_us * cycles_per_us - epilogue);
  double sync = 0., reads = 0., adds = 0., final_store = 0.;
  if (!parallel) {
    auto no_tree = context;
    no_tree.reduction_strategy = reduction_t::parallel;
    const auto base = detail::price_tile(problem, hardware, config, no_tree, memory, scale);
    old = (terms.L_tile_total - base.L_tile_total) * active.rounds;
    if (terms.L_mainloop != base.L_mainloop || terms.L_prologue != base.L_prologue ||
        terms.L_lsu_reduce != base.L_lsu_reduce || terms.weight_tile_total != base.weight_tile_total ||
        std::abs(old - (terms.L_epilogue - base.L_epilogue) * terms.weight_tile_total * active.rounds) > 1.e-7)
      throw std::invalid_argument("non-epilogue work changed");
    const size_t rounds = safe_ceil_div(tiles, context.n_cu);
    const bool fixed_last = parts == 2;
    const auto bandwidth = hardware.mem2_perf_ratio *
                           compute_mem_bw_from_occupancy(hardware, std::min(tiles, context.n_cu));
    sync = rounds * (defaults::EPILOGUE_SALU_OVERHEAD + 2. * defaults::L_BARRIER + defaults::EPILOGUE_L_SMEM);
    reads = elements * (fixed_last ? parts - 1 : parts) * defaults::EPILOGUE_WORKSPACE_BYTES_PER_ELEM / bandwidth;
    const auto wave_cost = safe_ceil_div(threads / 64, hardware.simds_per_cu()) *
                           hardware.valu_cycles_per_instruction();
    adds = double(rounds) * (parts - 1) * safe_ceil_div(config.mt.mn(), threads) * wave_cost;
    if (!fixed_last) final_store = elements * context.d_bytes / bandwidth;
    service = sync + std::max(reads, adds) + final_store;
  }
  const double total = active.cycles - old + service + increment;
  if (!(old > 0. && old < active.cycles && epilogue > 0. && service > 0. && std::isfinite(total) && total > 0.))
    throw std::invalid_argument("invalid reduction replacement");
  return {total, active.cycles, old, service, increment, epilogue, sync, reads, adds, final_store};
}
}

NB_MODULE(_busyrate9, module) {
  module.def("service", &origami::gemm::service);
}
