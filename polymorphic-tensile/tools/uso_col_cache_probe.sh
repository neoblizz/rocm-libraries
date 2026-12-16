#!/usr/bin/env bash
# Usage: polymorphic-tensile/tools/uso_col_cache_probe.sh [commit]   (CPU only; default HEAD)
#
# Grouped C launch cache vs the effective uniform summation order (USO) mode, extracted from the
# source at <commit> (adapted from pt/codex-review tools/codex_review_cache.sh, round 18). It
# compiles the real reuse predicate of rocblaslt_grouped_matmul.cpp, plus the line that computes
# the effective mode and the line that stores it on a rebuilt launch when they exist, and drives
# all nine (first, second) mode pairs through the descriptor and through the handle without a
# new heuristic: a launch built under `first` must be reused for second == first (3/3) and
# rebuilt for every change (0/6 reused), including 2 -> 1 and 0 -> 2. A changed algo index is
# never reused (0/9). Exit 0 iff all hold. Expect exit 1 at 4ab8978b482 and exit 0 from
# 251ea463083 on. The tuning-store half of the reviewer's probe is not repeated here.
set -euo pipefail
cd "$(dirname "$0")/../.."
revision=$(git rev-parse --verify "${1:-HEAD}^{commit}")
work=$(mktemp -d "${TMPDIR:-/tmp}/uso_col_cache.XXXXXX")
trap 'rm -rf "$work"' EXIT
source=projects/hipblaslt/library/src/amd_detail/rocblaslt/src
git show "$revision:$source/include/handle.h" |
    sed -n '/^inline int32_t effective_uniform_summation_order(/,/^}$/p' > "$work/resolve.hpp"
git show "$revision:$source/rocblaslt_grouped_matmul.cpp" > "$work/grouped.cpp"
sed -n '/^    struct Placeholders$/,/^    };$/p; /^    struct GroupedLaunch$/,/^    };$/p' \
    "$work/grouped.cpp" > "$work/fields.hpp"
sed -n '/^        bool reuse .*launch /,/;$/p' "$work/grouped.cpp" > "$work/reuse.hpp"
grep -E '^ +const int32_t uso += effective_uniform_summation_order\(handle, desc\);' \
    "$work/grouped.cpp" > "$work/uso.hpp" || true
grep -E '^ +launch->uniformSummationOrder += uso;' "$work/grouped.cpp" > "$work/store.hpp" || true
echo "revision ${revision:0:11}: computes effective mode: $(wc -l < "$work/uso.hpp")," \
     "stores it on rebuild: $(wc -l < "$work/store.hpp")"
cat > "$work/probe.cpp" <<'CPP'
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <memory>
using hipStream_t            = void*;
using hipblasOperation_t     = int;
using hipDataType            = int;
using rocblaslt_compute_type = int;
struct GroupedRecord {};
struct Layout { int type = 0; };
struct _rocblaslt_handle { int32_t uniform_summation_order; };
struct _rocblaslt_matmul_desc { int32_t uniform_summation_order, op_A, op_B, compute_type; };
#include "resolve.hpp"
#include "fields.hpp"

int test(bool viaHandle)
{
    _rocblaslt_handle      request{};
    _rocblaslt_matmul_desc descriptor{};
    auto handle = &request;
    auto desc   = &descriptor;
    Layout layout;
    auto matA = &layout, matB = &layout, matC = &layout, matD = &layout;
    const int          groups = 2;
    const Placeholders bound{64, 64, 64, 64, 1024, groups};
    const bool         mx = false;
    int                storage;
    void*              workspace            = &storage;
    size_t             workspaceSizeInBytes = 1 << 20;
    hipStream_t        stream               = nullptr;
    auto setMode = [&](int mode) {
        handle->uniform_summation_order = viaHandle ? mode : 0;
        desc->uniform_summation_order   = viaHandle ? -1 : mode;
        return effective_uniform_summation_order(handle, desc);
    };
    int stale = 0, stable = 0, changedIndex = 0;
    for(int first : {0, 1, 2})
        for(int second : {0, 1, 2})
        {
            // The launch the first call built (rocblaslt_grouped_matmul's !reuse branch).
            auto launch = std::make_shared<GroupedLaunch>();
            launch->algoIndex     = 100;
            launch->workspace     = workspace;
            launch->workspaceSize = workspaceSizeInBytes;
            launch->groupCount    = groups;
            launch->placeholders  = bound;
            if(setMode(first) != first)
                return 1;
            {
#include "uso.hpp"
#include "store.hpp"
            }
            // The second call: same algo, workspace and stream; only the mode changed.
            if(setMode(second) != second)
                return 1;
            auto canReuse = [&](int32_t algoIndex) {
#include "uso.hpp"
#include "reuse.hpp"
                return reuse;
            };
            const bool r = canReuse(100);
            if(r)
                ++(first == second ? stable : stale);
            if(r && first != second)
                std::cout << "  stale reuse " << first << " -> " << second << '\n';
            changedIndex += canReuse(101);
        }
    std::cout << (viaHandle ? "handle    " : "descriptor") << " reuse same mode " << stable
              << "/3, changed mode " << stale << "/6, changed index " << changedIndex << "/9\n";
    return stable != 3 || stale != 0 || changedIndex != 0;
}

int main()
{
    const int errors = test(false) + test(true);
    std::cout << (errors ? "FAIL" : "PASS") << '\n';
    return errors != 0;
}
CPP
"${CXX:-g++}" -std=c++20 -O1 -Wno-unused-variable -I"$work" "$work/probe.cpp" -o "$work/probe"
"$work/probe"
