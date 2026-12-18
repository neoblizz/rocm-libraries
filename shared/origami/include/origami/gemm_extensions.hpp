#pragma once

#include <array>
#include <optional>

#include "origami/gemm.hpp"

namespace origami::gemm {

struct demand_curve_t {
  size_t low_bytes  = 0;
  size_t high_bytes = 0;
  double mall_low   = 0;
  double mall_high  = 0;
  double dram_low   = 0;
  double dram_high  = 0;
  double exposure   = 0;
};

struct mechanisms_t {
  bool reuse    = false;
  bool camping  = false;
  bool fixup    = false;
  bool stealing = false;

  staggerU_t stagger{};
  std::optional<workgroup_mapping_t> mapping;
  size_t lda               = 0;
  size_t ldb               = 0;
  size_t panel_gap_a_bytes = 0;
  bool strip_a             = false;
  bool warm                = false;
  bool sliding             = false;
  size_t resident_workers  = 0;
  size_t mall_bytes        = 0;
  double mall_phase_excess = 0;
  double dram_phase_excess = 0;

  size_t grid  = 0;
  size_t parts = 1;
  std::optional<size_t> sk_tiles;
  bool dp_only       = false;
  bool dynamic       = false;
  bool work_stealing = false;
  std::optional<reduction_t> reduction;
  size_t queues        = 0;
  double ticket_cycles = 0;
  std::optional<demand_curve_t> demand;
  std::optional<std::array<double, 4>> compute_clocks_ghz;
};

struct mechanism_estimate_t {
  double stock_cycles     = 0;
  double cycles           = 0;
  size_t grid             = 0;
  size_t resident_workers = 0;
  cache_hit_rates_t hits{};
  double rounds          = 0;
  double l2_read_bytes   = 0;
  double l2_miss_bytes   = 0;
  double mall_read_bytes = 0;
  double dram_read_bytes = 0;
  double concentration   = 0;
  size_t partial_writes  = 0;
  size_t partial_reads   = 0;
  size_t peak_peers      = 0;
  double partial_bytes   = 0;
  double fixup_cycles    = 0;
  size_t tickets         = 0;
  size_t stolen_items    = 0;
  double queue_cycles    = 0;
  double demand_bytes    = 0;
  double mall_excess     = 0;
  double dram_excess     = 0;

  double compute_clock_ghz = 0;
};

ORIGAMI_EXPORT double trace_demand_bytes(const problem_t& problem,
                                         const hardware_t& hardware,
                                         const config_t& config,
                                         const mechanisms_t& options);

ORIGAMI_EXPORT mechanism_estimate_t estimate_with_mechanisms(const problem_t& problem,
                                                             const hardware_t& hardware,
                                                             const config_t& config,
                                                             const mechanisms_t& options);

ORIGAMI_EXPORT mechanism_estimate_t estimate_with_serial_l2(const problem_t& problem,
                                                            const hardware_t& hardware,
                                                            const config_t& config,
                                                            const mechanisms_t& options);
}  // namespace origami::gemm
