#include "origami/edit_delta.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>

#include "origami/gemm.hpp"
#include "origami/math.hpp"
#include "origami/simulator/tensilelite/formocast_simulator.hpp"

namespace origami::edit_delta {
namespace {

bool usable(double value) { return value > 0 && value < std::numeric_limits<double>::max(); }

double analytical(const problem_t& problem, const hardware_t& hardware, config_t config) {
  config.prediction_mode = prediction_modes_t::estimation;
  const double cycles    = gemm::compute_total_latency(problem, hardware, config);
  return usable(cycles) ? cycles / (hardware.compute_clock_ghz * 1000) : cycles;
}

double simulation(const problem_t& problem, const hardware_t& hardware, config_t config) {
  using arch = hardware_t::architecture_t;
  if (hardware.arch != arch::gfx942 && hardware.arch != arch::gfx950 &&
      hardware.arch != arch::gfx1201)
    throw std::invalid_argument("unsupported Formocast architecture");
  const auto constants = Formocast{}.getHardwareConstants(hardware.arch);
  const auto& params   = config.tensile();
  const int group      = params.workgroup_mapping_xcc_group;
  if ((group > 0 ? group : static_cast<int>(constants.NumCUs)) %
      std::max(params.workgroup_mapping_xcc, 1))
    throw std::invalid_argument("Formocast requires XCC to divide the XCC group");
  if (problem.num_cus && problem.num_cus != constants.NumCUs)
    throw std::invalid_argument("Formocast requires the full device");
  config.prediction_mode = prediction_modes_t::simulation;
  const double us        = gemm::compute_total_latency(problem, hardware, config);
  if (us == 9999999.9) throw std::invalid_argument("Formocast rejected the launch");
  return us;
}

bool same_incumbent(config_t base, config_t edited) {
  const bool split_changed = base.tensile().global_split_u != edited.tensile().global_split_u;
  if (split_changed && base.workgroup_mapping != edited.workgroup_mapping) return false;
  edited.tensile().global_split_u = base.tensile().global_split_u;
  edited.workgroup_mapping        = base.workgroup_mapping;
  edited.prediction_mode          = base.prediction_mode;
  return base == edited && base.index == edited.index && base.occupancy == edited.occupancy &&
         base.grid_selection == edited.grid_selection &&
         base.workspace_size == edited.workspace_size &&
         base.workspace_size_per_elem_c == edited.workspace_size_per_elem_c &&
         base.non_temporal_a_available == edited.non_temporal_a_available &&
         base.non_temporal_b_available == edited.non_temporal_b_available;
}

void validate(const problem_t& problem, const hardware_t& hardware, const config_t& config) {
  using arch = hardware_t::architecture_t;
  if (static_cast<unsigned>(hardware.arch) >= static_cast<unsigned>(arch::Count) ||
      !hardware.NUM_XCD || hardware.N_CU < hardware.NUM_XCD || !hardware.parallel_mi_cu ||
      !hardware.L2_capacity || !usable(hardware.compute_clock_ghz) ||
      hardware.N_CU / hardware.NUM_XCD >= 128)
    throw std::invalid_argument("invalid or unsupported hardware profile");
  for (auto axis : {problem.size.m, problem.size.n, problem.size.k, problem.batch})
    if (!axis || axis > std::numeric_limits<int>::max() / 16)
      throw std::invalid_argument("invalid problem dimensions");
  for (auto type : {problem.a_dtype, problem.b_dtype, problem.d_dtype, problem.mi_dtype})
    if (datatype_to_bits(type) < 8) throw std::invalid_argument("unsupported data type");
  if (!config.is_valid() || config.target != target_t::tensilelite || config.stream_k ||
      config.cluster_dim != dim3_t{1, 1, 1} || config.mt.m > 1024 || config.mt.n > 1024 ||
      config.mt.k > 1024 || !config.grvw_a || !config.grvw_b || !config.gwvw_d ||
      config.vector_width_a <= 0 || config.vector_width_b <= 0)
    throw std::invalid_argument("expected a valid, unclustered TensileLite grid kernel");
  const auto instructions = hardware.get_valid_matrix_instructions(problem.mi_dtype);
  if (std::find(instructions.begin(), instructions.end(), config.mi) == instructions.end())
    throw std::invalid_argument("unsupported matrix instruction");
  const auto& params = config.tensile();
  if ((params.depth_u && params.depth_u != config.mt.k) || !params.wave_num ||
      params.wave_num > 32 || params.wave_group_m <= 0 || params.wave_group_n <= 0 ||
      params.local_split_u <= 0 || params.num_loads_coalesced_a <= 0 ||
      params.num_loads_coalesced_b <= 0 || params.workgroup_mapping_xcc < 0 ||
      config.workgroup_mapping == std::numeric_limits<int>::min())
    throw std::invalid_argument("invalid TensileLite parameters");
  if (params.global_split_u <= 0 ||
      static_cast<size_t>(params.global_split_u) > math::safe_ceil_div(problem.size.k, config.mt.k))
    throw std::invalid_argument("invalid GlobalSplitU for this K and DepthU");
  const size_t rows    = math::safe_ceil_div(problem.size.m, config.mt.m);
  const size_t columns = math::safe_ceil_div(problem.size.n, config.mt.n);
  if (rows * columns > (1u << 22) / problem.batch / params.global_split_u)
    throw std::invalid_argument("grid exceeds the scorer's workgroup limit");
}

}  // namespace

const registry_t& backends() {
  static const registry_t registry{
      {"origami-analytical",
       {"analytical",
        0.001193,
        "polymorphic-tensile/phase13/CONTRACT.md: What phase 12 established (P1 graph magnitude, "
        "not stock sign accuracy)",
        analytical,
        "Stock estimation derives grid and mapping; explicit DP GSU/WGM may project to zero."}},
      {"formocast", {"simulation", 0.017728, "unmeasured in phase 12", simulation, ""}}};
  return registry;
}

result_t score(const problem_t& problem,
               const hardware_t& hardware,
               const config_t& base,
               const config_t& edited,
               std::string_view backend,
               const registry_t& registry) {
  const auto found = registry.find(backend);
  if (found == registry.end()) return {status_t::unsupported, "unknown backend"};
  const auto& model = found->second;
  if (!model.evaluate_us) return {status_t::error, "missing evaluator"};
  if (!same_incumbent(base, edited))
    return {status_t::unsupported, "expected only a GSU or WGM edit on one incumbent"};
  try {
    auto evaluate = [&](config_t config) {
      config.tensile();
      validate(problem, hardware, config);
      const double us = model.evaluate_us(problem, hardware, config);
      if (!usable(us)) throw std::invalid_argument("backend rejected the launch");
      return us;
    };
    const double base_us = evaluate(base);
    const double edit_us = evaluate(edited);
    const double delta   = 100.0 * ((edit_us - base_us) / base_us);
    if (!std::isfinite(delta)) return {status_t::error, "non-finite delta"};
    return {status_t::ok, model.detail, base_us, edit_us, delta};
  } catch (const std::invalid_argument& error) {
    return {status_t::unsupported, error.what()};
  } catch (const std::exception& error) { return {status_t::error, error.what()}; } catch (...) {
    return {status_t::error, "backend evaluation failed"};
  }
}

}  // namespace origami::edit_delta
