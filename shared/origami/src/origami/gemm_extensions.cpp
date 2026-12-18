#include "origami/gemm_extensions.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <limits>
#include <list>
#include <numeric>
#include <stdexcept>
#include <unordered_map>
#include <vector>

#include "gemm_traffic.hpp"
#include "origami/math.hpp"
#include "origami/streamk.hpp"

namespace origami::gemm {
namespace {

using math::safe_ceil_div;

class panel_cache_t {
  using order_t = std::list<std::pair<size_t, size_t>>;
  order_t order;
  std::unordered_map<size_t, order_t::iterator> entries;
  size_t available;

 public:
  explicit panel_cache_t(size_t capacity) : available(capacity) {}

  bool hit(size_t key, size_t bytes) {
    auto found = entries.find(key);
    if (found != entries.end()) {
      order.splice(order.begin(), order, found->second);
      return true;
    }
    while (available < bytes && !order.empty()) {
      available += order.back().second;
      entries.erase(order.back().first);
      order.pop_back();
    }
    if (bytes <= available) {
      order.emplace_front(key, bytes);
      entries.emplace(key, order.begin());
      available -= bytes;
    }
    return false;
  }
};

struct phase_histogram_t {
  static constexpr size_t line_bytes = 128;
  static constexpr size_t bins       = 32;
  static constexpr size_t period     = bins * line_bytes;
  std::array<double, bins> weights{};

  void add(size_t base, size_t rows, size_t stride, size_t row_bytes) {
    const size_t cycle = period / std::gcd(stride, period);
    for (size_t row = 0; row < std::min(cycle, rows); ++row) {
      const size_t bin = ((base + row * stride) / line_bytes) % bins;
      weights[bin] += static_cast<double>(safe_ceil_div(rows - row, cycle)) * row_bytes;
    }
  }

  double collision() const {
    const double sum = std::accumulate(weights.begin(), weights.end(), 0.0);
    if (sum == 0) return 0;
    const double squares = std::inner_product(weights.begin(), weights.end(), weights.begin(), 0.0);
    return std::clamp((bins * squares / (sum * sum) - 1) / (bins - 1), 0.0, 1.0);
  }
};

struct operand_t {
  size_t extent, width, element_bytes, pitch, gap, bundle;
  bool contiguous_k, bypass;

  size_t access(size_t tile, size_t first, size_t depth, phase_histogram_t* phase) const {
    const size_t rows   = std::min(width, extent - tile * width);
    const size_t packed = std::min(bundle, rows);
    const size_t count  = contiguous_k ? safe_ceil_div(rows, packed) : depth;
    const size_t span   = (contiguous_k ? depth * packed : rows) * element_bytes;
    const size_t stride = bundle == width && contiguous_k ? span : pitch * element_bytes * packed;
    const size_t base =
        (contiguous_k ? tile * width * pitch + first * packed : first * pitch + tile * width) *
            element_bytes +
        tile * gap;
    if (phase) phase->add(base, count, stride, span);
    constexpr size_t sector = heuristic_defaults_t::DRAM_SECTOR_BYTES;
    if (stride % sector == 0) return count * safe_ceil_div(span + base % sector, sector) * sector;
    const size_t cycle = sector / std::gcd(stride, sector);
    size_t sectors     = 0;
    for (size_t row = 0; row < std::min(count, cycle); ++row) {
      const size_t offset = (base + row * stride) % sector;
      sectors += safe_ceil_div(span + offset, sector) * safe_ceil_div(count - row, cycle);
    }
    return sectors * sector;
  }
};

size_t stagger_start(const staggerU_t& stagger,
                     const dim4_t& tile,
                     const dim4_t& grid,
                     size_t iterations,
                     int prefetch) {
  if (!stagger.staggerU || (prefetch >= 3 && iterations < static_cast<size_t>(prefetch))) return 0;
  if (stagger.staggerUStrideShift > 31 || stagger.staggerUMapping > 4)
    throw std::invalid_argument("invalid stagger field");
  size_t count = stagger.staggerU;
  while (count > (iterations >> stagger.staggerUStrideShift)) count >>= 1;
  if (count < 2) return 0;
  const size_t serial    = tile.m + grid.m * (tile.n + grid.n * tile.b);
  const size_t drivers[] = {tile.m, tile.n, tile.b, serial, count - 1};
  return (drivers[stagger.staggerUMapping] & (count - 1)) << stagger.staggerUStrideShift;
}

size_t remap_rank(size_t rank, size_t total, const workgroup_mapping_t& mapping) {
  const size_t domains = mapping.wgmxcc;
  if (domains <= 1) return rank;
  const size_t block  = mapping.wgmxccchunk && mapping.wgmxccchunk <= total / domains
                            ? mapping.wgmxccchunk * domains
                            : total;
  const size_t start  = rank / block * block;
  const size_t count  = std::min(total - start, block);
  const size_t domain = (rank - start) % domains;
  return start + domain * (count / domains) + std::min(domain, count % domains) +
         (rank - start) / domains;
}

size_t gsu_rank(size_t rank, const dim4_t& grid, bool round_robin) {
  const size_t batch    = rank / grid.mnk();
  const size_t row      = rank % grid.m;
  const size_t expanded = rank % grid.mnk() / grid.m;
  const size_t column   = round_robin ? expanded % grid.n : expanded / grid.k;
  const size_t split    = round_robin ? expanded / grid.n : expanded % grid.k;
  return batch * grid.mnk() + (column * grid.m + row) * grid.k + split;
}

struct traffic_t {
  double requested = 0, misses = 0, dram = 0;

  double hit_l2() const { return requested ? 1 - misses / requested : 0; }
  double hit_mall() const { return misses ? 1 - dram / misses : 0; }
};

struct panel_t {
  dim4_t tile;
  size_t domain, start, count;
};

void validate_demand(const mechanisms_t& options,
                     const hardware_t& hardware,
                     const config_t& config) {
  const auto& curve = *options.demand;
  if (!options.camping || !options.reuse || options.parts != 1 || config.stream_k ||
      (config.has_tensile_params() && config.tensile().global_split_u != 1) || options.sliding ||
      hardware.arch != hardware_t::architecture_t::gfx942 || hardware.NUM_XCD != 8 ||
      hardware.N_CU != 304)
    throw std::invalid_argument("demand requires static single-part MI300X reuse and camping");
  if (!curve.low_bytes || curve.low_bytes >= curve.high_bytes ||
      !(0 <= curve.mall_low && curve.mall_low <= curve.mall_high &&
        std::isfinite(curve.mall_high)) ||
      !(0 <= curve.dram_low && curve.dram_low <= curve.dram_high &&
        std::isfinite(curve.dram_high)) ||
      !(0 <= curve.exposure && curve.exposure <= 1))
    throw std::invalid_argument("invalid demand curve");
}

double interpolate(double bytes, const demand_curve_t& curve, double low, double high) {
  if (bytes <= curve.low_bytes) return low * (bytes / curve.low_bytes);
  if (bytes >= curve.high_bytes) return high;
  return low + (high - low) * ((bytes - curve.low_bytes) / (curve.high_bytes - curve.low_bytes));
}

detail::memory_model_t trace_panels(const problem_t& problem,
                                    const hardware_t& hardware,
                                    const config_t& config,
                                    const context_t& context,
                                    const mechanisms_t& options,
                                    size_t parts,
                                    mechanism_estimate_t& result) {
  if (hardware.has_MALL() && !options.mall_bytes)
    throw std::invalid_argument("an explicit last-level cache size is required");
  const auto& params = config.has_tensile_params() ? config.tensile() : tensile_params_t{};
  const bool a_inner = problem.a_transpose == transpose_t::T;
  const bool b_inner = problem.b_transpose == transpose_t::N;
  if (options.strip_a && !a_inner) throw std::invalid_argument("strip layout needs K-contiguous A");
  const size_t lda = options.lda ? options.lda : (a_inner ? problem.size.k : problem.size.m);
  const size_t ldb = options.ldb ? options.ldb : (b_inner ? problem.size.k : problem.size.n);
  if (lda < (a_inner ? problem.size.k : problem.size.m) ||
      ldb < (b_inner ? problem.size.k : problem.size.n))
    throw std::invalid_argument("leading dimension smaller than the contiguous extent");
  const operand_t operands[] = {
      {problem.size.m,
       config.mt.m,
       static_cast<size_t>(context.a_bytes),
       lda,
       options.panel_gap_a_bytes,
       options.strip_a ? config.mt.m : (params.swizzle_a ? config.mi.m : 1),
       a_inner,
       config.cache_hints_a > 3},
      {problem.size.n,
       config.mt.n,
       static_cast<size_t>(context.b_bytes),
       ldb,
       0,
       params.swizzle_b ? config.mi.n : 1,
       b_inner,
       config.cache_hints_b > 3}};
  const dim4_t grid{parts, context.grid_m, context.grid_n, problem.batch};
  const size_t iters = safe_ceil_div(problem.size.k, config.mt.k);
  const size_t full  = problem.size.k / config.mt.k;
  const size_t units =
      std::max<size_t>(1, context.n_cu * hardware.simds_per_cu() / hardware_t::OCCUPANCY_SIMDS);
  const size_t live = std::min(
      result.grid, options.resident_workers ? options.resident_workers : units * config.occupancy);
  result.resident_workers = live;
  const auto stagger =
      params.buffer_load && !(config.stream_k && parts > 1) ? options.stagger : staggerU_t{};
  const auto mapping = options.mapping.value_or(context.wgm);
  if (!mapping.wgm || mapping.wgm == std::numeric_limits<int32_t>::min())
    throw std::invalid_argument("resolved WGM is required");
  const workgroup_mapping_t slabs{0, 0, 1, mapping.wgm};
  const bool contiguous = config.stream_k || params.global_split_u_coalesced;
  std::vector<panel_cache_t> caches;
  for (size_t domain = 0; domain < hardware.num_l2_domains(); ++domain)
    caches.emplace_back(hardware.l2_domain_capacity());
  panel_cache_t mall(hardware.has_MALL() ? options.mall_bytes : 0);
  std::vector<panel_t> wave, previous;
  wave.reserve(live);
  const size_t steps = safe_ceil_div(iters, parts);
  traffic_t traffic[2];
  double collision_bytes = 0;
  for (int pass = options.warm ? -1 : 0; pass <= 0; ++pass) {
    wave.clear();
    for (size_t base = 0; base < grid.total() + (options.sliding ? live : 0); base += live) {
      if (options.sliding) wave.swap(previous);
      wave.clear();
      for (size_t rank = base; rank < std::min(base + live, grid.total()); ++rank) {
        size_t mapped = remap_rank(rank, grid.total(), mapping);
        if (!config.stream_k && parts > 1)
          mapped = gsu_rank(mapped, grid, params.global_split_u_wgm_round_robin);
        const auto tile    = wgm_to_grid(grid, slabs, mapped);
        const size_t count = full / parts + (tile.k < full % parts);
        wave.push_back({tile,
                        hardware.dispatch_xcd(rank % result.grid),
                        stagger_start(stagger, tile, grid, count, params.prefetch_global_read),
                        count});
      }
      const auto active = std::max(wave.size(), previous.size());
      for (size_t tick = 0; tick < steps; ++tick) {
        phase_histogram_t histogram;
        double phase_bytes = 0;
        for (size_t slot = 0; slot < active; ++slot) {
          const size_t delay = options.sliding ? slot * steps / live : 0;
          const auto& cohort = tick < delay ? previous : wave;
          if (slot >= cohort.size()) continue;
          const auto& worker = cohort[slot];
          const size_t step  = tick < delay ? steps + tick - delay : tick - delay;
          const auto& tile   = worker.tile;
          const bool tail    = step == worker.count && iters != full && tile.k == full % parts;
          if (!tail && step >= worker.count) continue;
          const size_t local = tail ? 0 : (step + worker.start) % worker.count;
          const size_t iter  = tail ? full
                               : contiguous
                                   ? tile.k * (full / parts) + std::min(tile.k, full % parts) + local
                                   : tile.k + parts * local;
          const size_t first = iter * config.mt.k;
          const size_t depth = std::min(config.mt.k, problem.size.k - first);
          for (size_t side : {0u, 1u}) {
            const auto& operand = operands[side];
            const size_t index  = side ? tile.n : tile.m;
            const size_t coord  = (grid.m + grid.n) * tile.b + (side ? grid.m : 0) + index;
            const size_t key    = coord * iters + iter;
            const size_t bytes  = operand.access(index, first, depth, nullptr);
            const bool missed   = operand.bypass || !caches[worker.domain].hit(key, bytes);
            const bool fetch    = missed && (operand.bypass || !mall.hit(key, bytes));
            if (pass != 0) continue;
            auto& counts = traffic[side];
            counts.requested += bytes;
            if (missed) counts.misses += bytes;
            if (fetch) counts.dram += bytes;
            if (missed && options.camping) {
              operand.access(index, first, depth, &histogram);
              phase_bytes += bytes;
            }
          }
        }
        if (phase_bytes) collision_bytes += histogram.collision() * phase_bytes;
        if (config.cache_hints_d <= 3 && (options.sliding || tick + 1 == steps)) {
          for (size_t slot = 0; slot < active; ++slot) {
            const size_t delay = options.sliding ? slot * steps / live : 0;
            if ((tick + 1) % steps != delay) continue;
            const auto& cohort = delay ? previous : wave;
            if (slot >= cohort.size()) continue;
            const auto& worker = cohort[slot];
            const auto& tile   = worker.tile;
            if (tile.k != 0) continue;
            const size_t key   = ~(tile.m + grid.m * (tile.n + grid.n * tile.b));
            const size_t bytes = static_cast<size_t>(context.output_tile_bytes);
            caches[worker.domain].hit(key, bytes);
            mall.hit(key, bytes);
          }
        }
      }
    }
  }
  for (size_t side : {0u, 1u}) {
    const auto& counts = traffic[side];
    result.l2_read_bytes += counts.requested;
    result.l2_miss_bytes += counts.misses;
    if (hardware.has_MALL() && !operands[side].bypass) result.mall_read_bytes += counts.misses;
    result.dram_read_bytes += counts.dram;
  }
  detail::memory_model_t memory;
  result.hits = {
      traffic[0].hit_l2(), traffic[1].hit_l2(), traffic[0].hit_mall(), traffic[1].hit_mall()};
  if (options.reuse) memory.hits = result.hits;
  if (options.camping && result.l2_miss_bytes) {
    result.concentration = collision_bytes / result.l2_miss_bytes;
    result.mall_excess   = options.mall_phase_excess;
    result.dram_excess   = options.dram_phase_excess;
    if (options.demand) {
      const auto& curve   = *options.demand;
      const auto rounds   = safe_ceil_div(result.grid, live);
      const double pgr    = std::max<int>(1, params.prefetch_global_read);
      result.demand_bytes = pgr * result.l2_miss_bytes / hardware.NUM_XCD / rounds / iters;
      result.mall_excess = interpolate(result.demand_bytes, curve, curve.mall_low, curve.mall_high);
      result.dram_excess = interpolate(result.demand_bytes, curve, curve.dram_low, curve.dram_high);
      memory.exposure    = curve.exposure;
    }
    memory.mall_scale += result.concentration * result.mall_excess;
    memory.dram_scale += result.concentration * result.dram_excess;
  }
  return memory;
}

size_t distributed(size_t total, size_t groups, size_t rank) {
  return total / groups + (rank < total % groups);
}

size_t queue_rounds(size_t items,
                    size_t grid,
                    size_t queues,
                    bool steal,
                    mechanism_estimate_t& result) {
  if (!queues || grid < std::min(queues, items) || grid > items || (queues == 1 && steal) ||
      (queues & (queues - 1)))
    throw std::invalid_argument("invalid dynamic queue shape");
  std::vector<size_t> remaining(queues), idle(queues);
  size_t peak = 0;
  for (size_t queue = 0; queue < queues; ++queue) {
    remaining[queue]      = distributed(items, queues, queue);
    const size_t workers  = distributed(grid, queues, queue);
    const size_t incoming = steal ? distributed(grid, queues, (queue + queues - 1) % queues) : 0;
    peak                  = std::max(peak, remaining[queue] + workers + incoming);
    result.tickets += remaining[queue] + workers + incoming;
  }
  size_t rounds = 0;
  while (items) {
    for (size_t queue = 0; queue < queues; ++queue) {
      const size_t workers = distributed(grid, queues, queue);
      const size_t home    = std::min(workers, remaining[queue]);
      remaining[queue] -= home;
      items -= home;
      idle[queue] = workers - home;
    }
    if (steal) {
      for (size_t queue = 0; queue < queues; ++queue) {
        auto& neighbour    = remaining[(queue + 1) % queues];
        const size_t taken = std::min(idle[queue], neighbour);
        neighbour -= taken;
        items -= taken;
        result.stolen_items += taken;
      }
    }
    ++rounds;
  }
  result.queue_cycles = static_cast<double>(peak);
  return rounds;
}

size_t schedule(const problem_t& problem,
                const hardware_t& hardware,
                const config_t& config,
                const mechanisms_t& options,
                context_t& context,
                mechanism_estimate_t& result) {
  const size_t tiles   = context.num_output_tiles;
  const size_t iters   = safe_ceil_div(problem.size.k, config.mt.k);
  const size_t grid    = result.grid;
  size_t parts         = options.parts;
  const bool stream    = config.stream_k != 0;
  const auto reduction = options.reduction.value_or(context.reduction_strategy);
  const bool parallel  = reduction == reduction_t::parallel;
  double work          = 1;
  if ((!options.dynamic && options.work_stealing) || (stream && !options.dynamic && parts != 1) ||
      (!stream && (options.sk_tiles || options.dp_only)))
    throw std::invalid_argument("inconsistent launch mode");
  if (options.dynamic) {
    if (!stream || !options.grid || options.dp_only || parallel || grid > tiles * parts ||
        options.sk_tiles.value_or(parts > 1 ? tiles : 0) != (parts > 1 ? tiles : 0))
      throw std::invalid_argument("expected a resolved arrival or whole-tile queue");
    const size_t items = parts * tiles;
    work               = safe_ceil_div(items, grid);
    if (options.stealing) {
      const auto rounds = queue_rounds(items,
                                       grid,
                                       options.queues ? options.queues : hardware.NUM_XCD,
                                       options.work_stealing,
                                       result);
      result.queue_cycles *= options.ticket_cycles;
      if (options.fixup)
        work = rounds;
      else
        result.rounds *= static_cast<double>(rounds) / work;
    }
  } else if (stream) {
    const auto split    = streamk::static_split(tiles, iters, grid, 1, options.dp_only, 1);
    const size_t region = options.sk_tiles.value_or(split.sk_tiles);
    if (region > tiles || (options.dp_only && region) || (region && (tiles - region) % grid) ||
        (region && grid > region * iters) ||
        (parallel && (region != tiles || grid % tiles || grid <= tiles)))
      throw std::invalid_argument("inconsistent static Stream-K region");
    if (!region) {
      work  = safe_ceil_div(tiles, grid);
      parts = 1;
    } else {
      const bool per_tile = problem.uniform_summation_order && config.has_tensile_params() &&
                            config.tensile().stream_k_per_tile_extra_iters;
      if (grid % tiles == 0 && (iters % (grid / tiles) == 0 || per_tile || parallel)) {
        parts = grid / tiles;
      } else {
        parts                = 1;
        const size_t steps   = region * iters;
        const size_t longest = safe_ceil_div(steps, grid);
        work                 = (tiles - region) / grid + static_cast<double>(longest) / iters;
        size_t previous = tiles, chain = 0;
        for (size_t rank = 1; options.fixup && rank < grid; ++rank) {
          const size_t cut = rank * (steps / grid) + std::min(rank, steps % grid);
          if (cut % iters == 0) continue;
          chain             = cut / iters == previous ? chain + 1 : 1;
          previous          = cut / iters;
          result.peak_peers = std::max(result.peak_peers, chain);
          ++result.partial_writes;
        }
      }
    }
  } else if (!stream && grid != tiles * parts) {
    throw std::invalid_argument("GSU worker count does not match the resolved parts");
  }
  if (!options.fixup || (!stream && parts == 1)) return parts;
  if (parts > iters || reduction == reduction_t::atomic || reduction == reduction_t::spinlock)
    throw std::invalid_argument("unsupported split or reduction");
  if (parts > 1) {
    result.peak_peers     = parts - 1;
    result.partial_writes = tiles * (parts - (options.dynamic || parallel ? 0 : 1));
  }
  result.partial_reads = result.partial_writes;
  const size_t partial_elements =
      parallel ? problem.size.m * problem.size.n * problem.batch : tiles * config.mt.mn();
  const size_t partial_width = config.workspace_size_per_elem_c
                                   ? config.workspace_size_per_elem_c
                                   : heuristic_defaults_t::EPILOGUE_WORKSPACE_BYTES_PER_ELEM;
  result.partial_bytes       = static_cast<double>(result.partial_writes + result.partial_reads) *
                         (static_cast<double>(partial_elements) / tiles) * partial_width;
  context.num_wgs            = grid;
  context.splitting_factor   = parts;
  context.k_per_split        = safe_ceil_div(problem.size.k, parts);
  context.k_iters            = safe_ceil_div(context.k_per_split, config.mt.k);
  context.num_timesteps      = safe_ceil_div(grid, context.n_cu);
  context.active_cus         = std::min(grid, context.n_cu);
  context.mem_bw_limited     = compute_mem_bw_from_occupancy(hardware, context.active_cus);
  context.tile_schedule      = options.dynamic ? hybrid_mode_t::dynamic : hybrid_mode_t::static_;
  context.reduction_strategy = reduction;
  result.rounds              = work * context.num_timesteps;
  return parts;
}

double compute_clock(const hardware_t& hardware,
                     const config_t& config,
                     const mechanisms_t& options,
                     const context_t& context,
                     size_t grid) {
  if (hardware.arch != hardware_t::architecture_t::gfx942 || hardware.NUM_XCD != 8 ||
      hardware.N_CU != 304 || context.n_cu != hardware.N_CU || config.stream_k || options.dynamic ||
      (options.parts > 1 && !options.fixup))
    throw std::invalid_argument("compute clocks require a resolved static MI300X grid");
  if (config.has_tensile_params()) {
    const auto split = config.tensile().global_split_u;
    if (split <= 0 || static_cast<size_t>(split) != options.parts)
      throw std::invalid_argument("expected a resolved Tensile split matching parts");
  }
  const auto& clocks = *options.compute_clocks_ghz;
  const auto valid   = [](double rate) { return std::isfinite(rate) && rate > 0; };
  if (!valid(hardware.compute_clock_ghz) || !std::all_of(clocks.begin(), clocks.end(), valid))
    throw std::invalid_argument("expected positive finite compute clocks in GHz");
  if (grid >= hardware.N_CU) return clocks.back();
  const double position = std::max(4.0 * grid / hardware.N_CU, 1.0) - 1.0;
  const size_t lower    = static_cast<size_t>(position);
  return clocks[lower] + (position - lower) * (clocks[lower + 1] - clocks[lower]);
}

double missing_fixup(const problem_t& problem,
                     const hardware_t& hardware,
                     const config_t& config,
                     const context_t& context,
                     const mechanism_estimate_t& result) {
  if (!result.peak_peers || context.reduction_strategy == reduction_t::parallel) return 0;
  const size_t peers_paid = context.splitting_factor - 1;
  if (result.peak_peers > peers_paid) {
    auto cut             = context;
    cut.splitting_factor = 1 + result.peak_peers;
    return compute_epilogue_latency(problem, hardware, config, cut) -
           compute_epilogue_latency(problem, hardware, config, context);
  }
  if (context.tile_schedule != hybrid_mode_t::dynamic) return 0;
  const double bandwidth =
      context.mem_bw_limited *
      (hardware.has_MALL() ? hardware.mem2_perf_ratio : hardware.mem3_perf_ratio);
  return result.partial_bytes / context.splitting_factor / bandwidth;
}
}  // namespace

double trace_demand_bytes(const problem_t& problem,
                          const hardware_t& hardware,
                          const config_t& config,
                          const mechanisms_t& options) {
  if (!options.demand || !config.occupancy || !config.mt.mnk() || !config.mi.mnk() ||
      !problem.size.mnk() || !problem.batch || options.dynamic || options.sk_tiles ||
      options.dp_only || options.work_stealing)
    throw std::invalid_argument("expected a dense demand trace");
  validate_demand(options, hardware, config);
  const context_t context(problem, hardware, config);
  if (!context.num_output_tiles || !context.n_cu || context.a_bytes < 1 || context.b_bytes < 1 ||
      (options.grid && options.grid != context.num_output_tiles))
    throw std::invalid_argument("expected a static, byte-addressable GEMM");
  mechanism_estimate_t result;
  result.grid = context.num_output_tiles;
  trace_panels(problem, hardware, config, context, options, 1, result);
  return result.demand_bytes;
}

static mechanism_estimate_t estimate_impl(const problem_t& problem,
                                         const hardware_t& hardware,
                                         const config_t& config,
                                         const mechanisms_t& options,
                                         bool serial_l2) {
  mechanism_estimate_t result;
  if (options.demand) validate_demand(options, hardware, config);
  result.stock_cycles = compute_total_latency(problem, hardware, config);
  result.cycles       = result.stock_cycles;
  const bool enabled  = options.reuse || options.camping || options.fixup || options.stealing ||
                       options.compute_clocks_ghz;
  if (!enabled || !std::isfinite(result.cycles) || result.cycles <= 0 ||
      result.cycles == std::numeric_limits<double>::max())
    return result;
  context_t context(problem, hardware, config);
  if (hardware.is_cdna5() || config.prediction_mode != prediction_modes_t::estimation ||
      !problem.size.k || !context.num_output_tiles || !context.n_cu || context.a_bytes < 1 ||
      context.b_bytes < 1 || !config.mi.mnk())
    throw std::invalid_argument("expected a dense, byte-addressable analytical GEMM");
  result.grid   = options.grid      ? options.grid
                  : config.stream_k ? context.num_wgs
                                    : context.num_output_tiles * options.parts;
  result.rounds = static_cast<double>(context.num_timesteps);
  if (!result.grid || !options.parts || options.parts > safe_ceil_div(problem.size.k, config.mt.k))
    throw std::invalid_argument("invalid worker or part count");
  for (double cost : {options.ticket_cycles, options.mall_phase_excess, options.dram_phase_excess})
    if (!std::isfinite(cost) || cost < 0) throw std::invalid_argument("invalid service cost");
  const double stock_main =
      compute_tile_latency(problem, hardware, config, context) * result.rounds;
  const double stock_post = compute_parallel_reduction_latency(problem, hardware, config, context);
  const size_t parts      = schedule(problem, hardware, config, options, context, result);
  double compute_scale    = 1;
  if (options.compute_clocks_ghz) {
    result.compute_clock_ghz = compute_clock(hardware, config, options, context, result.grid);
    compute_scale            = hardware.compute_clock_ghz / result.compute_clock_ghz;
    if (!std::isfinite(compute_scale) || compute_scale <= 0)
      throw std::invalid_argument("unrepresentable compute clock ratio");
  }
  detail::memory_model_t memory;
  if (options.reuse || options.camping)
    memory = trace_panels(problem, hardware, config, context, options, parts, result);
  memory.serial_l2 = serial_l2;
  const auto terms = detail::price_tile(problem, hardware, config, context, memory, compute_scale);
  result.fixup_cycles = missing_fixup(problem, hardware, config, context, result);
  const double post   = compute_parallel_reduction_latency(problem, hardware, config, context);
  result.cycles += (terms.L_tile_total * result.rounds - stock_main) + (post - stock_post) +
                   result.fixup_cycles + result.queue_cycles;
  if (!std::isfinite(result.cycles) || result.cycles <= 0)
    throw std::invalid_argument("invalid extended GEMM latency");
  return result;
}

mechanism_estimate_t estimate_with_mechanisms(const problem_t& problem,
                                              const hardware_t& hardware,
                                              const config_t& config,
                                              const mechanisms_t& options) {
  return estimate_impl(problem, hardware, config, options, false);
}

mechanism_estimate_t estimate_with_serial_l2(const problem_t& problem,
                                             const hardware_t& hardware,
                                             const config_t& config,
                                             const mechanisms_t& options) {
  if (hardware.arch != hardware_t::architecture_t::gfx1201 || !options.reuse || !options.camping ||
      config.stream_k || options.parts != 1 || options.dynamic || options.sliding ||
      (config.has_tensile_params() && config.tensile().global_split_u != 1))
    throw std::invalid_argument("serial L2 requires static single-part gfx1201 reuse and camping");
  return estimate_impl(problem, hardware, config, options, true);
}
}  // namespace origami::gemm
