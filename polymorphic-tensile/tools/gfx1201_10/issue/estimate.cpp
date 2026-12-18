#include <nanobind/nanobind.h>
#include <origami/gemm.hpp>

#include <cmath>
#include <stdexcept>

NB_MODULE(_wgm_issue, module) {
  using namespace origami;
  using namespace origami::gemm;
  module.def("estimate", [](const problem_t& problem,
                            const hardware_t& hardware,
                            const config_t& config,
                            size_t positive_valu) {
    if (hardware.arch != hardware_t::architecture_t::gfx1201 || config.stream_k ||
        !config.has_tensile_params() || config.tensile().global_split_u != 1 ||
        config.tensile().wavefront_size != 32 || !positive_valu ||
        (config.workgroup_mapping != 8 && config.workgroup_mapping != 1))
      throw std::invalid_argument("expected static single-part gfx1201 WGM 8 or 1");
    const context_t context(problem, hardware, config);
    const auto waves = context.wave_group.m * context.wave_group.n;
    if (!waves || waves != static_cast<size_t>(config.tensile().wave_num) || !context.num_timesteps)
      throw std::invalid_argument("invalid static wave geometry");
    const auto simds = hardware.simds_per_cu();
    const auto batches = (waves + simds - 1) / simds;
    const auto valu = hardware.valu_cycles_per_instruction();
    const auto count = config.workgroup_mapping == 8 ? positive_valu : 0;
    const double stock = compute_total_latency(problem, hardware, config);
    const double cost = static_cast<double>(context.num_timesteps) * batches * valu * count;
    if (!std::isfinite(stock + cost) || stock <= 0)
      throw std::invalid_argument("invalid latency");
    return nanobind::make_tuple(stock, stock + cost, context.num_timesteps, waves, simds, valu, batches);
  });
}
