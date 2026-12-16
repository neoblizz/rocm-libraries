#!/usr/bin/env bash
# Usage: codex_review_cache.sh [trusted-column-commit] (CPU only, gfx1201 release headers)
set -euo pipefail
cd "$(dirname "$0")/../.."
revision=$(git rev-parse --verify "${1:-4ab8978b482}^{commit}")
build=${BUILD:-$HOME/pt-build/gfx1201/release}
root=${OUT:-$HOME/pt-data/codex-review}/cache
mkdir -p "$root"
work=$(mktemp -d "$root/${revision:0:11}.XXXXXX")
component=projects/hipblaslt
detail=$component/library/src/amd_detail
source=$detail/rocblaslt/src
git show "$revision:$source/include/TuningCacheStore.hpp" > "$work/TuningCacheStore.hpp"
git show "$revision:$source/TuningCacheStore.cpp" > "$work/TuningCacheStore.cpp"
git show "$revision:$component/clients/tests/src/tuning_store_test.cpp" |
    sed -n '/^    const std::string kStamp/,/^    std::vector<int32_t> indexesOf/{ /indexesOf/!p; };
            /^    std::string legacyRow(/,/^    }$/p' > "$work/fixtures.hpp"
git show "$revision:$source/include/handle.h" |
    sed -n '/^inline int32_t effective_uniform_summation_order(/,/^}$/p' > "$work/resolve.hpp"
git show "$revision:$source/rocblaslt_grouped_matmul.cpp" > "$work/grouped.cpp"
sed -n '/^    struct Placeholders$/,/^    };$/p;
        /^    struct GroupedLaunch$/,/^    };$/p' "$work/grouped.cpp" > "$work/fields.hpp"
sed -n '/^        const int32_t uso .*effective_uniform_summation_order(handle, desc);/p' \
    "$work/grouped.cpp" > "$work/mode.hpp"
sed -n '/^            launch->uniformSummationOrder *= *uso;/p' "$work/grouped.cpp" > "$work/remember.hpp"
sed -n '/^        bool reuse .*launch /,/;$/p' "$work/grouped.cpp" > "$work/reuse.hpp"
cat > "$work/probe.cpp" <<'CPP'
#include "TuningCacheStore.hpp"
#include <iostream>
#include <memory>
#include <sstream>
using namespace TensileLite;
#include "fixtures.hpp"

int tuningStore()
{
    int errors = 0;
    for(bool reverse : {false, true})
    {
        OverrideMap store;
        auto key = halfKey();
        std::vector<std::string> rows{legacyRow(key, 900)};
        for(int step : {0, 1, 2, 3})
        {
            int mode = reverse ? 3 - step : step;
            key.uniformSummationOrder = mode;
            rows.push_back(tunedRow(key, tunedEntry(100 + mode, "kernel" + std::to_string(mode))));
        }
        const auto loaded = loadInto(store, fileOf(rows));
        std::cout << "reverse=" << reverse << " accepted=" << loaded.accepted << '\n';
        errors += loaded.readError || loaded.accepted != 4;
        for(int mode : {0, 1, 2})
        {
            key.uniformSummationOrder = mode;
            const auto current = store.find(key);
            const auto old = store.findLegacy(key);
            std::cout << "mode=" << mode << " keyed=";
            for(const auto& entry : current)
                std::cout << entry.solutionIndex << ' ';
            std::cout << "legacy=";
            for(const auto& entry : old)
                std::cout << entry.solutionIndex << ' ';
            std::cout << '\n';
            errors += current.size() != 1 || current.front().solutionIndex != 100 + mode;
            errors += old.size() != 1 || old.front().solutionIndex != 900;
        }
    }
    return errors;
}

namespace grouped
{
using hipStream_t = void*;
using hipblasOperation_t = int;
using hipDataType = int;
using rocblaslt_compute_type = int;
struct GroupedRecord {};
struct Layout { int type = 0; };
struct _rocblaslt_handle { int uniform_summation_order; };
struct _rocblaslt_matmul_desc { int uniform_summation_order, op_A, op_B, compute_type; };
#include "resolve.hpp"
#include "fields.hpp"

int test(bool inherit)
{
    _rocblaslt_handle request{};
    auto handle = &request;
    _rocblaslt_matmul_desc descriptor{};
    auto desc = &descriptor;
    Layout layout;
    auto matA = &layout, matB = &layout, matC = &layout, matD = &layout;
    const int groups = 2;
    const Placeholders bound{64, 64, 64, 64, 1024, groups};
    const bool mx = false;
    int storage;
    void* workspace = &storage;
    size_t workspaceSizeInBytes = 1 << 20;
    hipStream_t stream = nullptr;
    auto launch = std::make_shared<GroupedLaunch>();
    launch->algoIndex = 100;
    launch->workspace = workspace;
    launch->workspaceSize = workspaceSizeInBytes;
    launch->groupCount = groups;
    launch->placeholders = bound;
    auto setMode = [&](int mode) {
        handle->uniform_summation_order = inherit ? mode : 0;
        desc->uniform_summation_order = inherit ? -1 : mode;
        return effective_uniform_summation_order(handle, desc);
    };
    auto canReuse = [&](int algoIndex) {
#include "mode.hpp"
#include "reuse.hpp"
        return reuse;
    };
    int stale = 0, stable = 0, changedIndex = 0;
    for(int first : {0, 1, 2})
        for(int second : {0, 1, 2})
        {
            const int before = setMode(first);
#include "mode.hpp"
#include "remember.hpp"
            const int after = setMode(second);
            if(before != first || after != second)
                return 1;
            if(canReuse(100))
                ++(before == after ? stable : stale);
            changedIndex += canReuse(101);
        }
    std::cout << (inherit ? "handle" : "descriptor") << " reuse for same mode=" << stable
              << "/3 changed mode=" << stale << "/6 changed index=" << changedIndex << "/9\n";
    return stable != 3 || stale != 0 || changedIndex != 0;
}
}

int main()
{
    int errors = tuningStore();
    errors += grouped::test(false);
    errors += grouped::test(true);
    return errors != 0;
}
CPP
"${CXX:-/opt/rocm/bin/amdclang++}" -std=c++20 -O1 -DNDEBUG -DROCM_USE_FLOAT16 -DUSE_PROF_API=1 \
    -D__HIP_PLATFORM_AMD__=1 -I"$work" -I"$source/include" -I"$component/tensilelite/include" \
    -I"$build/tensilelite/include" -I"$component/tensilelite/rocisa" -Ishared/origami/include \
    -I"$build/origami/include" -I"$detail/include" -I"$detail/rocblaslt/include" \
    -I"$build/library/include" -I"$component/library/include" -isystem /opt/rocm/include \
    "$work/probe.cpp" "$work/TuningCacheStore.cpp" -o "$work/probe"
"$work/probe"
