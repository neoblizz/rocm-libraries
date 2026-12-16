#!/usr/bin/env bash
# Usage: codex_review_grouped.sh [trusted-column-mode-commit] (CPU, matching release build required)
set -euo pipefail
cd "$(dirname "$0")/../.."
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

int main()
{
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
echo 'first,second,both_admitted,mapping,stagger,shift,safe'
"$work/probe"
