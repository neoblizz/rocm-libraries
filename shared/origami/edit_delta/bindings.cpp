#include <nanobind/nanobind.h>
#include <nanobind/stl/string.h>

#include <algorithm>
#include <cmath>
#include <exception>
#include <initializer_list>
#include <limits>
#include <optional>
#include <vector>

#include "origami/edit_delta.hpp"
#include "origami/gemm.hpp"
#include "origami/origami.hpp"
#include "origami/simulator/tensilelite/formocast_simulator.hpp"

namespace nb = nanobind;

namespace {
using namespace origami;

hardware_t profile(const std::string& name) {
  using arch = hardware_t::architecture_t;
  if (name == "gfx942")
    return hardware_t::get_hardware_for_arch(arch::gfx942, 304, 65536, 524288, 4194304, 2100000);
  if (name == "gfx950")
    return hardware_t::get_hardware_for_arch(arch::gfx950, 256, 163840, 524288, 4194304, 2400000);
  if (name == "gfx1201")
    return hardware_t::get_hardware_for_arch(arch::gfx1201, 64, 131072, 524288, 8388608, 2970000);
  throw nb::value_error("unsupported hardware profile");
}

// The hardware the hipBLASLt runtime ranks with: hardware_t::get_hardware_for_properties applied
// to the device properties HIP reports for the target (multiProcessorCount in WGPs on RDNA,
// sharedMemPerBlock, l2CacheSize, clockRate and memoryClockRate). These are device properties, not
// performance data. A target without a recorded property set uses its nominal profile.
hardware_t runtime_profile(const std::string& name) {
  using arch = hardware_t::architecture_t;
  if (name == "gfx1201") {
    // 32 WGPs (64 CUs), 64 KiB LDS per workgroup, 8 MiB L2, SCLK 2400 MHz, MCLK 1258 MHz.
    const auto constants = hardware_t::get_arch_constants(arch::gfx1201, std::nullopt, 64);
    return hardware_t(arch::gfx1201, 64, 65536, 524288, constants, 1, 8388608, 2.4, 1.258);
  }
  return profile(name);
}

nb::dict hardware_profile(const std::string& arch) {
  const auto hardware  = profile(arch);
  const auto constants = Formocast{}.getHardwareConstants(hardware.arch);
  nb::dict simulator;
  simulator["NumCUs"]          = constants.NumCUs;
  simulator["NumXCDs"]         = constants.NumXCDs;
  simulator["L2CacheCapacity"] = constants.L2CacheCapacity;
  simulator["boost_frequency"] = constants.boost_frequency;
  simulator["math_frequency"]  = constants.math_frequency;
  simulator["mem_frequency"]   = constants.mem_frequency;
  nb::dict result;
  result["arch"]              = arch;
  result["N_CU"]              = hardware.N_CU;
  result["NUM_XCD"]           = hardware.NUM_XCD;
  result["compute_clock_ghz"] = hardware.compute_clock_ghz;
  result["lds_capacity"]      = hardware.lds_capacity;
  result["rf_capacity"]       = hardware.rf_capacity;
  result["L2_capacity"]       = hardware.L2_capacity;
  result["wavefront_size"]    = hardware.wavefront_size();
  result["formocast"]         = simulator;
  return result;
}

int field(const nb::dict& source, const char* name, int fallback = 0) {
  return source.contains(name) ? nb::cast<int>(source[name]) : fallback;
}

data_type_t dtype(int id, bool operand_b = false) {
  switch (id) {
    case 0: return data_type_t::Float;
    case 1: return data_type_t::Double;
    case 4: return data_type_t::Half;
    case 6: return data_type_t::Int32;
    case 7: return data_type_t::BFloat16;
    case 8: return data_type_t::Int8;
    case 10: return data_type_t::XFloat32;
    case 11: return data_type_t::Float8_fnuz;
    case 12: return data_type_t::BFloat8_fnuz;
    case 13: return operand_b ? data_type_t::BFloat8_fnuz : data_type_t::Float8_fnuz;
    case 14: return operand_b ? data_type_t::Float8_fnuz : data_type_t::BFloat8_fnuz;
    case 15: return data_type_t::Float8;
    case 16: return data_type_t::BFloat8;
    case 17: return operand_b ? data_type_t::BFloat8 : data_type_t::Float8;
    case 18: return operand_b ? data_type_t::Float8 : data_type_t::BFloat8;
    default: return data_type_t::None;
  }
}

problem_t make_problem(const nb::dict& shape, const nb::dict& type) {
  problem_t problem;
  problem.size = {
      nb::cast<size_t>(shape["m"]), nb::cast<size_t>(shape["n"]), nb::cast<size_t>(shape["k"])};
  problem.batch       = nb::cast<size_t>(shape["batch"]);
  problem.a_transpose = field(type, "TransposeA") ? transpose_t::T : transpose_t::N;
  problem.b_transpose = field(type, "TransposeB") ? transpose_t::T : transpose_t::N;
  const int input     = nb::cast<int>(type["DataType"]);
  const int mac       = field(type, "MacDataTypeA", input);
  problem.a_dtype     = dtype(field(type, "DataTypeA", mac));
  problem.b_dtype     = dtype(field(type, "DataTypeB", field(type, "MacDataTypeB", input)), true);
  problem.c_dtype = problem.d_dtype = dtype(field(type, "DestDataType", input));
  problem.mi_dtype                  = dtype(field(type, "F32XdlMathOp") == 10 ? 10 : mac);
  return problem;
}

config_t make_config(const nb::dict& solution, const nb::dict& type) {
  config_t config;
  config.index = nb::cast<size_t>(solution["SolutionIndex"]);
  config.mt    = {nb::cast<size_t>(solution["MacroTile0"]),
                  nb::cast<size_t>(solution["MacroTile1"]),
                  nb::cast<size_t>(solution["DepthU"])};
  // A kernel without a matrix instruction (MatrixInstruction [] or [0, 0, 0]) is ranked by the
  // runtime with the dot2 lane widths {1, 1, 64} (TensileLite's makeOrigamiConfig).
  const auto instruction = nb::cast<nb::list>(solution["MatrixInstruction"]);
  if (nb::len(instruction) >= 3)
    config.mi = {nb::cast<size_t>(instruction[0]),
                 nb::cast<size_t>(instruction[1]),
                 nb::cast<size_t>(instruction[2])};
  else if (nb::len(instruction) == 0)
    config.mi = {0, 0, 0};
  else
    throw nb::value_error("expected an empty or complete MatrixInstruction");
  if (config.mi == dim3_t{0, 0, 0}) config.mi = {1, 1, 64};
  config.stream_k                       = field(solution, "StreamK");
  config.grid_selection                 = grid_selection_t::data_parallel;
  config.occupancy                      = field(solution, "CUOccupancy");
  config.workgroup_mapping              = nb::cast<int>(solution["WorkGroupMapping"]);
  config.workspace_size                 = std::numeric_limits<size_t>::max();
  config.workspace_size_per_elem_c      = field(solution, "_WorkspaceSizePerElemC");
  config.hand_optimized_main_loop       = field(solution, "UseCustomMainLoopSchedule") > 0;
  config.subtile                        = field(solution, "UseSubtileImpl");
  config.cache_hints_a                  = field(solution, "NonTemporalA");
  config.cache_hints_b                  = field(solution, "NonTemporalB");
  config.cache_hints_d                  = field(solution, "NonTemporalD");
  config.grvw_a                         = nb::cast<size_t>(solution["GlobalReadVectorWidthA"]);
  config.grvw_b                         = nb::cast<size_t>(solution["GlobalReadVectorWidthB"]);
  config.gwvw_d                         = nb::cast<size_t>(solution["StoreVectorWidth"]);
  config.vector_width_a                 = nb::cast<int>(solution["VectorWidthA"]);
  config.vector_width_b                 = nb::cast<int>(solution["VectorWidthB"]);
  auto& params                          = config.tensile();
  params.depth_u                        = config.mt.k;
  params.global_split_u                 = nb::cast<int16_t>(solution["GlobalSplitU"]);
  params.global_accumulation            = nb::cast<int>(solution["_GlobalAccumulation"]);
  params.global_split_u_coalesced       = field(solution, "GlobalSplitUCoalesced");
  params.global_split_u_wgm_round_robin = field(solution, "GlobalSplitUWorkGroupMappingRoundRobin");
  params.workgroup_mapping_xcc          = field(solution, "WorkGroupMappingXCC", 1);
  params.workgroup_mapping_xcc_group    = field(solution, "WorkGroupMappingXCCGroup", -1);
  params.local_split_u                  = field(solution, "LocalSplitU", 1);
  params.wavefront_size                 = nb::cast<int>(solution["WavefrontSize"]);
  const auto threads                    = nb::cast<size_t>(solution["NumThreads"]);
  if (params.wavefront_size <= 0 || threads % params.wavefront_size)
    throw nb::value_error("expected whole wavefronts per workgroup");
  params.wave_num                  = threads / params.wavefront_size;
  params.wave_group_m              = nb::cast<int>(solution["MIWaveGroup"][0]);
  params.wave_group_n              = nb::cast<int>(solution["MIWaveGroup"][1]);
  params.prefetch_global_read      = nb::cast<int>(solution["PrefetchGlobalRead"]);
  params.buffer_load               = field(solution, "BufferLoad", 1);
  params.buffer_store              = field(solution, "BufferStore", 1);
  params.math_clocks_unrolled_loop = field(solution, "MathClocksUnrolledLoop");
  params.direct_to_vgpr_a          = field(solution, "DirectToVgprA");
  params.direct_to_vgpr_b          = field(solution, "DirectToVgprB");
  params.direct_to_lds_a           = field(solution, "DirectToLdsA");
  params.direct_to_lds_b           = field(solution, "DirectToLdsB");
  params.num_loads_coalesced_a     = field(solution, "NumLoadsCoalescedA", 1);
  params.num_loads_coalesced_b     = field(solution, "NumLoadsCoalescedB", 1);
  params.swizzle_a                 = field(type, "SwizzleTensorA");
  params.swizzle_b                 = field(type, "SwizzleTensorB");
  params.one_lds_buffer            = field(solution, "1LDSBuffer") == 1;
  params.source_swap               = field(solution, "SourceSwap");
  params.unroll_major_lds_a        = field(solution, "UnrollMajorLDSA", -1);
  params.unroll_major_lds_b        = field(solution, "UnrollMajorLDSB", -1);
  params.lds_transpose_read_a      = field(solution, "enableLDSTrA");
  params.lds_transpose_read_b      = field(solution, "enableLDSTrB");
  return config;
}

// The config the runtime ranks a solution of an Origami (Prediction) library with: TensileLite's
// makeOrigamiConfig (UtilsOrigami.hpp) field for field, plus the two fields the library loader
// sets (Serialization/PredictionLibrary.hpp). Fields makeOrigamiConfig leaves out keep Origami's
// defaults (grid selection k_split_aware, GlobalSplitU 1, ...), as at run time.
config_t make_runtime_config(const nb::dict& solution) {
  config_t config;
  config.index           = field(solution, "SolutionIndex");
  config.mt              = {nb::cast<size_t>(solution["MacroTile0"]),
                            nb::cast<size_t>(solution["MacroTile1"]),
                            nb::cast<size_t>(solution["DepthU"])};
  const auto instruction = nb::cast<nb::list>(solution["MatrixInstruction"]);
  config.mi              = {1, 1, 64};
  if (nb::len(instruction) >= 3) {
    const dim3_t mi = {nb::cast<size_t>(instruction[0]),
                       nb::cast<size_t>(instruction[1]),
                       nb::cast<size_t>(instruction[2])};
    if (!(mi == dim3_t{0, 0, 0})) config.mi = mi;
  } else if (nb::len(instruction) != 0) {
    throw nb::value_error("expected an empty or complete MatrixInstruction");
  }
  const bool temporal = field(solution, "_HasTemporalHint") != 0;
  auto hint           = [&](const char* name, bool load) {
    const int value = field(solution, name);
    return load ? (value == 1 || value == 3 ? 4 : 0) : (value == 1 ? 4 : 0);
  };
  config.hand_optimized_main_loop = field(solution, "UseCustomMainLoopSchedule") > 0;
  config.subtile                  = field(solution, "UseSubtileImpl") != 0;
  config.occupancy                = std::max(field(solution, "CUOccupancy"), 1);
  config.workgroup_mapping        = field(solution, "WorkGroupMapping");
  config.cache_hints_a  = temporal ? hint("TemporalHintA", true) : field(solution, "NonTemporalA");
  config.cache_hints_b  = temporal ? hint("TemporalHintB", true) : field(solution, "NonTemporalB");
  config.cache_hints_d  = temporal ? hint("TemporalHintD", false) : field(solution, "NonTemporalD");
  config.workspace_size = std::numeric_limits<size_t>::max();
  config.workspace_size_per_elem_c = field(solution, "_WorkspaceSizePerElemC");
  config.stream_k                  = field(solution, "StreamK");
  config.grvw_a                    = nb::cast<size_t>(solution["GlobalReadVectorWidthA"]);
  config.grvw_b                    = nb::cast<size_t>(solution["GlobalReadVectorWidthB"]);
  config.gwvw_d                    = nb::cast<size_t>(solution["StoreVectorWidth"]);
  config.vector_width_a            = nb::cast<int>(solution["VectorWidthA"]);
  config.vector_width_b            = nb::cast<int>(solution["VectorWidthB"]);
  if (solution.contains("ClusterDim") && !solution["ClusterDim"].is_none()) {
    const auto cluster = nb::cast<nb::list>(solution["ClusterDim"]);
    config.cluster_dim = {nb::len(cluster) > 0 ? nb::cast<size_t>(cluster[0]) : 1,
                          nb::len(cluster) > 1 ? nb::cast<size_t>(cluster[1]) : 1,
                          nb::len(cluster) > 2 ? nb::cast<size_t>(cluster[2]) : 1};
  }
  tensile_params_t params;
  params.local_split_u                 = field(solution, "LocalSplitU", 1);
  params.direct_to_vgpr_a              = field(solution, "DirectToVgprA") != 0;
  params.direct_to_vgpr_b              = field(solution, "DirectToVgprB") != 0;
  params.direct_to_lds_a               = field(solution, "DirectToLdsA") != 0;
  params.direct_to_lds_b               = field(solution, "DirectToLdsB") != 0;
  params.wavefront_size                = nb::cast<int>(solution["WavefrontSize"]);
  params.wave_group_m                  = nb::cast<int>(solution["MIWaveGroup"][0]);
  params.wave_group_n                  = nb::cast<int>(solution["MIWaveGroup"][1]);
  params.prefetch_global_read          = nb::cast<int>(solution["PrefetchGlobalRead"]);
  params.buffer_load                   = field(solution, "BufferLoad", 1) != 0;
  params.buffer_store                  = field(solution, "BufferStore", 1) != 0;
  params.workgroup_mapping_xcc         = field(solution, "WorkGroupMappingXCC", 1);
  params.workgroup_mapping_xcc_group   = field(solution, "WorkGroupMappingXCCGroup", -1);
  params.one_lds_buffer                = field(solution, "1LDSBuffer") == 1;
  params.source_swap                   = field(solution, "SourceSwap") != 0;
  params.unroll_major_lds_a            = solution.contains("UnrollMajorLDSA")
                                             ? static_cast<int>(field(solution, "UnrollMajorLDSA") != 0)
                                             : -1;
  params.unroll_major_lds_b            = solution.contains("UnrollMajorLDSB")
                                             ? static_cast<int>(field(solution, "UnrollMajorLDSB") != 0)
                                             : -1;
  params.lds_transpose_read_a          = field(solution, "enableLDSTrA") != 0;
  params.lds_transpose_read_b          = field(solution, "enableLDSTrB") != 0;
  params.tdm_inst                      = field(solution, "TDMInst");
  params.prefetch_gl2                  = field(solution, "PrefetchGL2");
  params.prefetch_local_read           = field(solution, "PrefetchLocalRead", 1);
  params.half_plr                      = field(solution, "HalfPLR");
  params.multicast                     = field(solution, "Multicast") != 0;
  params.adaptive_gemm                 = field(solution, "AdaptiveGemm");
  params.temporal_hint_a               = temporal ? field(solution, "TemporalHintA") : -1;
  params.temporal_hint_b               = temporal ? field(solution, "TemporalHintB") : -1;
  params.temporal_hint_d               = temporal ? field(solution, "TemporalHintD") : -1;
  params.tdm_fuse                      = field(solution, "TDMFuse");
  params.stream_k_per_tile_extra_iters = field(solution, "_PerTileExtraIters") != 0;
  config.backend                       = params;
  return config;
}

// The CU count of a logic file must be the one the hardware profile models.
void check_compute_units(const nb::dict& solution, const hardware_t& hardware) {
  if (!solution["CUCount"].is_none() && nb::cast<size_t>(solution["CUCount"]) != hardware.N_CU)
    throw nb::value_error("logic CU count does not match the hardware profile");
}

int estimated_clocks(const problem_t& problem, const hardware_t& hardware, const config_t& config) {
  const auto clocks = gemm::compute_mt_compute_latency(problem, hardware, config);
  if (clocks > std::numeric_limits<int>::max()) throw nb::value_error("invalid loop clock count");
  return static_cast<int>(clocks);
}

nb::dict report(edit_delta::result_t result, std::initializer_list<const char*> notes) {
  const bool ok = result.status == edit_delta::status_t::ok;
  if (ok) {
    for (const char* note : notes) {
      if (!note) continue;
      if (!result.detail.empty()) result.detail += " ";
      result.detail += note;
    }
  }
  const char* status = ok                                                   ? "ok"
                       : result.status == edit_delta::status_t::unsupported ? "unsupported"
                                                                            : "error";
  nb::dict output;
  output["status"]              = status;
  output["detail"]              = result.detail;
  output["base_us"]             = ok ? nb::cast(result.base_us) : nb::none();
  output["edit_us"]             = ok ? nb::cast(result.edit_us) : nb::none();
  output["predicted_delta_pct"] = ok ? nb::cast(result.predicted_delta_pct) : nb::none();
  return output;
}

constexpr const char* floored_occupancy = "Missing or nonpositive CUOccupancy: using 1.";

nb::dict score_edit(const std::string& name,
                    const std::string& arch,
                    const nb::dict& type,
                    const nb::dict& solution,
                    const nb::dict& edit) {
  const auto hardware = profile(arch);
  check_compute_units(solution, hardware);
  const auto problem         = make_problem(nb::cast<nb::dict>(edit["problem"]), type);
  auto base                  = make_config(solution, type);
  const bool floor_occupancy = base.occupancy < 1;
  if (floor_occupancy) base.occupancy = 1;
  const bool infer_clocks = name == "formocast" && !base.tensile().math_clocks_unrolled_loop;
  if (infer_clocks)
    base.tensile().math_clocks_unrolled_loop = estimated_clocks(problem, hardware, base);
  auto edited      = base;
  const auto param = nb::cast<std::string>(edit["param"]);
  if (param == "GlobalSplitU")
    edited.tensile().global_split_u = nb::cast<int16_t>(edit["to"]);
  else if (param == "WorkGroupMapping")
    edited.workgroup_mapping = nb::cast<int>(edit["to"]);
  else
    throw nb::value_error("unsupported parameter");
  return report(
      edit_delta::score(problem, hardware, base, edited, name),
      {infer_clocks ? "Missing loop clocks: estimated with compute_mt_compute_latency." : nullptr,
       floor_occupancy ? floored_occupancy : nullptr});
}

// A structural edit builds another kernel, which has no assembled loop to count yet,
// so the simulation estimates the loop clocks of both kernels the same way.
nb::dict score_kernels(const std::string& name,
                       const std::string& arch,
                       const nb::dict& type,
                       const nb::dict& solution,
                       const nb::dict& edited_solution,
                       const nb::dict& shape) {
  const auto hardware = profile(arch);
  check_compute_units(solution, hardware);
  const auto problem         = make_problem(shape, type);
  auto base                  = make_config(solution, type);
  auto edited                = make_config(edited_solution, type);
  const bool floor_occupancy = base.occupancy < 1 || edited.occupancy < 1;
  if (base.occupancy < 1) base.occupancy = 1;
  if (edited.occupancy < 1) edited.occupancy = 1;
  const bool simulated = name == "formocast";
  if (simulated) {
    base.tensile().math_clocks_unrolled_loop   = 0;
    edited.tensile().math_clocks_unrolled_loop = 0;
    // Two kernels the model cannot tell apart must stay equal, so estimate only if they differ.
    if (!(base == edited)) {
      const int base_clocks                      = estimated_clocks(problem, hardware, base);
      const int edited_clocks                    = estimated_clocks(problem, hardware, edited);
      base.tensile().math_clocks_unrolled_loop   = base_clocks;
      edited.tensile().math_clocks_unrolled_loop = edited_clocks;
    }
  }
  return report(
      edit_delta::score_kernels(problem, hardware, base, edited, name),
      {simulated ? "Loop clocks of both kernels estimated with compute_mt_compute_latency."
                 : nullptr,
       floor_occupancy ? floored_occupancy : nullptr});
}

// The latency the hipBLASLt runtime ranks a kernel of an Origami (Prediction) library with:
// rank_configs_analytical's compute_ranked_latency, which refuses a tile that does not fit in
// LDS and otherwise takes compute_total_latency, without the edit scorer's launch checks. The
// config is the runtime's (make_runtime_config) and the hardware is the runtime's
// properties-based profile (runtime_profile), so the ranking is the runtime's ranking.
nb::dict rank_latency(const std::string& arch,
                      const nb::dict& type,
                      const nb::dict& solution,
                      const nb::dict& shape) {
  nb::dict output;
  output["us"]       = nb::none();
  output["mi_known"] = false;
  try {
    const auto hardware = runtime_profile(arch);
    check_compute_units(solution, hardware);
    const auto problem = make_problem(shape, type);
    const auto config  = make_runtime_config(solution);
    // Whether the hardware profile knows this matrix instruction for the type: an unknown one
    // is costed with a placeholder latency, so its score says nothing about the kernel.
    const auto known   = hardware.get_valid_matrix_instructions(problem.mi_dtype);
    output["mi_known"] = std::find(known.begin(), known.end(), config.mi) != known.end();
    if (!gemm::check_lds_capacity(
            hardware, config.mt, gemm::lds_dtype_a(problem, hardware), problem.b_dtype)) {
      output["status"] = "rejected";
      output["detail"] = "LDS capacity exceeded";
      return output;
    }
    const double cycles = gemm::compute_total_latency(problem, hardware, config);
    const double us     = cycles / (hardware.compute_clock_ghz * 1000);
    if (!(cycles > 0) || !std::isfinite(us) || cycles >= std::numeric_limits<double>::max()) {
      output["status"] = "rejected";
      output["detail"] = "the model rejected the launch";
      return output;
    }
    output["status"] = "ok";
    output["detail"] = "";
    output["us"]     = us;
  } catch (const std::exception& error) {
    output["status"] = "unsupported";
    output["detail"] = error.what();
  }
  return output;
}

// The order origami::rank_configs (analytical) lists ``solutions`` in for one problem, with the
// runtime's configs and hardware: indexes into ``solutions`` and their latencies. Used to test
// that the Python replay of the runtime's order (scoring.runtime_order) is exact.
nb::list rank_order(const std::string& arch,
                    const nb::dict& type,
                    const nb::list& solutions,
                    const nb::dict& shape) {
  const auto hardware = runtime_profile(arch);
  const auto problem  = make_problem(shape, type);
  std::vector<config_t> configs;
  for (size_t i = 0; i < nb::len(solutions); ++i) {
    auto config  = make_runtime_config(nb::cast<nb::dict>(solutions[i]));
    config.index = i;
    configs.push_back(config);
  }
  memoize_non_temporal_availability(configs);
  const auto ranked = rank_configs(problem, hardware, configs, rank_options_t{});
  nb::list out;
  for (const auto& result : ranked) {
    nb::list item;
    item.append(result.config.index);
    item.append(result.latency);
    out.append(item);
  }
  return out;
}

}  // namespace

NB_MODULE(_origami_edit_delta, module) {
  module.def("rank_latency", &rank_latency);
  module.def("rank_order", &rank_order);
  module.attr("RANK_PARITY") = 2;
  module.def("score", &score_edit);
  module.def("score_kernels", &score_kernels);
  module.def("hardware_profile", &hardware_profile);
  module.def("backends", [] {
    nb::dict result;
    for (const auto& [name, backend] : origami::edit_delta::backends()) {
      nb::dict metadata;
      metadata["kind"]           = backend.kind;
      metadata["eval_ms_median"] = backend.eval_ms_median;
      metadata["accuracy_ref"]   = backend.accuracy_ref;
      result[name.c_str()]       = metadata;
    }
    return result;
  });
}
