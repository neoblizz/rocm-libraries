// Usage: loaded on CPU by underfill.model.native against the pinned extension.
#include <nanobind/nanobind.h>
#include <nanobind/stl/array.h>
#include <nanobind/stl/optional.h>

#include "gemm_extensions.cpp"
#include "service.hpp"

namespace origami::gemm {
class Roof {
    problem_t problem;
    hardware_t hardware;
    config_t config;
    context_t context;
    mechanism_estimate_t observed{};
    detail::memory_model_t memory;
    tile_latency_terms_t original;

  public:
    Roof(const problem_t& input, const hardware_t& device, const config_t& settings, const mechanisms_t& options)
        : problem(input), hardware(device), config(settings), context(problem, hardware, config) {
        if (!problem.uniform_summation_order || problem.batch != 1 || config.stream_k || !options.warm ||
            !options.reuse || !options.camping || !options.fixup || options.dynamic || !options.grid ||
            options.grid != context.num_output_tiles * options.parts || options.stagger.staggerU ||
            !(options.parts == 1 || options.parts == 2 || options.parts == 4) ||
            config.tensile().global_accumulation != 2 || config.tensile().global_split_u != int(options.parts))
            throw std::invalid_argument("expected a warm, dense USO1 static grid");
        observed.grid = options.grid;
        observed.rounds = context.num_timesteps;
        const auto parts = schedule(problem, hardware, config, options, context, observed);
        memory = trace_panels(problem, hardware, config, context, options, parts, observed);
        original = detail::price_tile(problem, hardware, config, context, memory);
    }

    std::array<double, 12> terms() const {
        return {double(context.active_cus), double(observed.resident_workers), observed.rounds,
                hardware.mem1_perf_ratio, hardware.mem3_perf_ratio, context.mem_bw_limited,
                original.memory.L_mem_l2, original.memory.L_mem_mall, original.memory.L_mem_dram,
                original.L_compute, original.L_mainloop, original.L_tile_total};
    }

    double price(double baseline, std::optional<double> bytes) const {
        if (!bytes) return baseline;
        const double peak = hardware.mem1_perf_ratio;
        const double active = context.active_cus;
        const double share = peak / hardware.N_CU;
        if (!std::isfinite(*bytes) || *bytes < share || *bytes > peak)
            throw std::invalid_argument("cap outside the L2 domain");
        if (active == hardware.N_CU || *bytes == share) return baseline;
        auto device = hardware;
        auto state = context;
        device.mem1_perf_ratio = std::min(peak, active * *bytes) * hardware.N_CU / active;
        const auto capped = detail::price_tile(problem, device, config, state, memory);
        if (capped.memory.L_mem_mall != original.memory.L_mem_mall ||
            capped.memory.L_mem_dram != original.memory.L_mem_dram || capped.L_compute != original.L_compute ||
            capped.memory.L_mem_l2 > original.memory.L_mem_l2 * (1 + 1e-12))
            throw std::logic_error("unexpected non-L2 change");
        return baseline + observed.rounds * (capped.L_tile_total - original.L_tile_total);
    }
};
}

NB_MODULE(_roof, module) {
    using namespace origami::gemm;
    nanobind::class_<Roof>(module, "Roof")
        .def(nanobind::init<const origami::problem_t&, const origami::hardware_t&,
                            const origami::config_t&, const mechanisms_t&>())
        .def("terms", &Roof::terms)
        .def("price", &Roof::price);
    module.def("post", &native_post_cycles);
    module.def("estimate", &estimate_with_mechanisms);
}
