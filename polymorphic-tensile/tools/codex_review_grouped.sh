#!/usr/bin/env bash
# Usage: codex_review_grouped.sh [trusted-column-mode-commit] [--caps] (CPU, matching release build required)
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ $# -le 2 && ( $# -lt 2 || $2 == --caps ) ]] || exit 2
revision=$(git rev-parse --verify "${1:-2f5fb23f55e}^{commit}")
build=${BUILD:-$HOME/pt-build/gfx1201/release}
root=${OUT:-$HOME/pt-data/codex-review}/grouped
mkdir -p "$root"
work=$(mktemp -d "$root/${revision:0:11}.XXXXXX")
host=projects/hipblaslt/tensilelite
mkdir -p "$work/Tensile"
for header in ContractionProblem.hpp ContractionSolution.hpp; do
    git show "$revision:$host/include/Tensile/$header" > "$work/Tensile/$header"
done
git show "$revision:$host/src/ContractionSolution.cpp" > "$work/solution.cpp"
git show "$revision:projects/hipblaslt/clients/tests/src/row_uniformity_gtest.cpp" |
    sed -n '/^    TensileLite::AMDGPU probeHardware(/,/^    }$/p;
            /^    std::shared_ptr<TensileLite::ContractionSolution> probeSolution(/,/^    }$/p;
            /^    TensileLite::ContractionProblemGemm probeProblem(/,/^    }$/p' > "$work/probes.hpp"
cat > "$work/probe.cpp" <<'CPP'
#include <Tensile/AMDGPU.hpp>
#include <Tensile/ContractionProblem.hpp>
#include <Tensile/ContractionSolution.hpp>
#include <iostream>
#include "probes.hpp"

int caps()
{
    const auto hardware = probeHardware(TensileLite::AMDGPU::Processor::gfx1201, 64);
    auto solution = probeSolution();
    solution->sizeMapping.tileProcessingStrategy = TensileLite::TileProcessingStrategy::None;
    solution->sizeMapping.macroTile = TensileLite::dim3(64, 64, 1);
    solution->sizeMapping.depthU = 128;
    solution->sizeMapping.staggerUMapping = 1;
    solution->sizeMapping.staggerU = 32;
    solution->sizeMapping.staggerStrideShift = 1;
    solution->problemType.groupedGemm = true;
    solution->internalArgsSupport.useUniversalArgs = true;
    auto member = [](size_t columns, int mode) {
        auto problem = TensileLite::ContractionProblemGemm::GEMM(
            false, false, 1024, columns, 4096, 1024, 4096, 1024, 0., false, 1);
        problem.setGroupedGemm(true);
        problem.setComputeInputTypeA(rocisa::DataType::Float);
        problem.setComputeInputTypeB(rocisa::DataType::Float);
        problem.setParams().setUniformSummationOrder(mode);
        problem.setParams().setGSU(1);
        return problem;
    };
    int failures = 0;
    std::cout << "first_N,second_N,mode128,mode512,SU128,SU512,shared_mapping,shared_SU,shared_shift\n";
    for(auto modes : {std::pair{2, 2}, std::pair{2, 1}, std::pair{2, 0}, std::pair{0, 2}, std::pair{0, 0}})
    {
        auto small = member(128, modes.first);
        auto large = member(512, modes.second);
        for(auto const& problem : {small, large})
            if(!solution->uniformSummationOrderSupported(problem, hardware))
                return 2;
        auto individual = [&](auto problem) {
            problem.setGroupedGemm(false);
            return solution->calculateAutoStaggerU(problem, &hardware, 0, 1);
        };
        const auto first = individual(small);
        const auto second = individual(large);
        const auto expected = [](int mode, int cap) {
            return mode == 1 ? std::tuple{0, 0, 0} : mode == 2 ? std::tuple{0, cap, 1} : std::tuple{1, 32, 1};
        };
        failures += first != expected(modes.first, 2) || second != expected(modes.second, 8);
        const int merged = modes.second == 1 ? 1 : modes.first == 2 || modes.second == 2 ? 2 : 0;
        for(bool reverse : {false, true})
        {
            std::vector<TensileLite::ContractionProblemGemm> group{small, large};
            if(reverse)
                std::swap(group[0], group[1]);
            const auto [mapping, stagger, shift]
                = solution->calculateGroupedAutoStaggerU(group, &hardware, 1);
            std::cout << group[0].freeSizeB(0) << ',' << group[1].freeSizeB(0) << ','
                      << modes.first << ',' << modes.second << ',' << std::get<1>(first) << ','
                      << std::get<1>(second) << ',' << mapping << ',' << stagger << ',' << shift << '\n';
            failures += std::tuple{mapping, stagger, shift} != expected(merged, 32);
        }
    }
    return failures ? 1 : 0;
}

int main(int argc, char**)
{
    if(argc == 2)
        return caps();
    const auto hardware = probeHardware();
    auto solution = probeSolution();
    solution->sizeMapping.tileProcessingStrategy = TensileLite::TileProcessingStrategy::None;
    solution->sizeMapping.depthU = 32;
    solution->sizeMapping.staggerUMapping = 1;
    solution->sizeMapping.staggerU = 16;
    solution->sizeMapping.staggerStrideShift = 1;
    int errors = 0;
    for(int first : {0, 1, 2})
        for(int second : {0, 1, 2})
        {
            std::vector<TensileLite::ContractionProblemGemm> problems;
            bool admitted = true;
            for(int mode : {first, second})
            {
                auto problem = probeProblem();
                problem.setGroupedGemm(true);
                problem.setParams().setUniformSummationOrder(mode);
                admitted &= solution->uniformSummationOrderSupported(problem, hardware);
                problems.push_back(problem);
            }
            const auto [mapping, stagger, shift]
                = solution->calculateGroupedAutoStaggerU(problems, &hardware, 1);
            const bool both = first == 1 || second == 1;
            const bool cols = first == 2 || second == 2;
            const bool safe = !admitted || stagger == 0 || (!both && (!cols || mapping == 0));
            std::cout << first << ',' << second << ',' << admitted << ',' << mapping << ','
                      << stagger << ',' << shift << ',' << safe << '\n';
            errors += !safe;
        }
    return errors ? 1 : 0;
}
CPP
"${CXX:-/opt/rocm/llvm/bin/amdclang++}" -std=gnu++20 -O1 -DNDEBUG -ffunction-sections -fdata-sections \
    -DHIPBLASLT_ENABLE_MXDATAGENERATOR -DMSGPACK_DEFAULT_API_VERSION=3 -DORIGAMI_ENABLE_NN=0 \
    -DORIGAMI_ENABLE_OLC=1 -DORIGAMI_STATIC -DTENSILE_MSGPACK -DUSE_PROF_API=1 \
    -D__HIP_HCC_COMPAT_MODE__=1 -D__HIP_PLATFORM_AMD__=1 -Dtensilelite_host_EXPORTS \
    -I"$work" -I"$host/include" -I"$build/tensilelite/include" -I"$host/rocisa" \
    -Ishared/origami/include -I"$build/origami/include" -Ishared/mxdatagenerator/lib/include \
    -isystem /opt/rocm/include -x hip --offload-arch=gfx1201 --offload-host-only \
    "$work/probe.cpp" "$work/solution.cpp" "$host/src/KernelArguments.cpp" -x none -Wl,--gc-sections \
    -Wl,-rpath,"$build/tensilelite" -L"$build/tensilelite" -ltensilelite-host \
    "$build/origami/liborigami.a" -L/opt/rocm/lib -lamdhip64 -o "$work/probe"
if [[ $# == 2 ]]; then
    "$work/probe" --caps
else
    echo 'first,second,both_admitted,mapping,stagger,shift,safe'
    "$work/probe"
fi
