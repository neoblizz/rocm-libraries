#!/usr/bin/env bash
# Usage: codex_review_set_state.sh NEW_OUTPUT_DIR [--build-only] (gfx1201, internal gpu-lock, no GEMM)
set -euo pipefail
cd "$(dirname "$0")/../.."
out=$(realpath -m "${1:?new output directory required}")
test -z "${2:-}" || test "$2" = '--build-only'
mkdir "$out"
project=$PWD/polymorphic-tensile
release=$HOME/pt-build/uso-column-mode/release
digest=6c8c27f4daf964f2b488408f6a0d700c69752180886bff20421fc23fe95cda71
test "$(sha256sum "$release/library/libhipblaslt.so" | cut -d' ' -f1)" = "$digest"
revision=6d9973db11a
headers=projects/hipblaslt/library/include
hook=projects/hipblaslt/library/src/amd_detail/rocblaslt/src/include/gemm_scheduling_for_test.hpp
git archive "$revision" "$headers" "$hook" | tar -xf - -C "$out"
cat > "$out/state.cpp" <<'CPP'
#include <hipblaslt/hipblaslt-ext.hpp>
#include <hip/hip_runtime.h>
#include <gemm_scheduling_for_test.hpp>
#include <cstdio>
#include <cstdlib>
#include <vector>

namespace ext = hipblaslt_ext;
struct Access : ext::GemmInstance {
    static auto data(ext::GemmInstance& instance) { return instance.*(&Access::m_data); }
};

static void expect(bool pass, const char* stage) {
    if(!pass) {
        std::fprintf(stderr, "failed: %s\n", stage);
        std::exit(2);
    }
}

static void query(ext::GemmInstance& instance, int preference, bool grouped = false) {
    ext::GemmPreference pref;
    if(preference != -1) pref.setUniformSummationOrder(preference);
    std::vector<hipblasLtMatmulHeuristicResult_t> unused;
    const auto status = instance.algoGetHeuristic(1, pref, unused);
    std::printf("query pref=%d rc=%d\n", preference, int(status));
    expect(status == HIPBLAS_STATUS_SUCCESS, grouped ? "group preference" : "regular preference");
}

int main() {
    const bool active = std::getenv("HIPBLASLT_TUNING_OVERRIDE_FILE") != nullptr;
    hipblasLtHandle_t handle = nullptr;
    expect(hipblasLtCreate(&handle) == HIPBLAS_STATUS_SUCCESS, "create");
    auto setHandle = [&](int mode) {
        expect(hipblasLtSetUniformSummationOrder(handle, mode) == HIPBLAS_STATUS_SUCCESS, "set handle");
    };
    hipblasLtMatrixLayout_t input = nullptr, output = nullptr;
    expect(hipblasLtMatrixLayoutCreate(&input, HIP_R_16F, 4096, 512, 4096) == HIPBLAS_STATUS_SUCCESS, "input");
    expect(hipblasLtMatrixLayoutCreate(&output, HIP_R_16F, 512, 512, 512) == HIPBLAS_STATUS_SUCCESS, "output");
    hipblasLtMatmulDesc_t descs[4]{};
    for(int mode : {-1, 0, 1, 2}) {
        auto& desc = descs[mode + 1];
        expect(hipblasLtMatmulDescCreate(&desc, HIPBLAS_COMPUTE_32F, HIP_R_32F) == HIPBLAS_STATUS_SUCCESS, "desc");
        hipblasOperation_t trans = HIPBLAS_OP_T;
        expect(hipblasLtMatmulDescSetAttribute(desc, HIPBLASLT_MATMUL_DESC_TRANSA, &trans, sizeof(trans))
               == HIPBLAS_STATUS_SUCCESS, "transA");
        expect(hipblasLtMatmulDescSetAttribute(desc, HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT,
                                               &mode, sizeof(mode)) == HIPBLAS_STATUS_SUCCESS, "set descriptor");
    }
    void* source = nullptr;
    std::vector<void*> outputs(3);
    expect(hipMalloc(&source, 4096 * 512 * 2) == hipSuccess, "input alloc");
    for(void*& dest : outputs) expect(hipMalloc(&dest, 512 * 512 * 2) == hipSuccess, "output alloc");
    float alpha = 1, beta = 0;
    {
        setHandle(1);
        ext::Gemm gemm(handle, descs[0], &alpha, source, input, source, input, &beta,
                       outputs[0], output, outputs[0], output);
        auto regular = [&](const char* stage, int pref, int expected, int unusedKey) {
            query(gemm, pref);
            int32_t mode = -9, key = -9;
            expect(hipblaslt_gemm_uniform_summation_order_for_test(Access::data(gemm), false, 0, &mode, &key), stage);
            std::printf("%s active=%d problem=%d key=%d\n", stage, active, mode, key);
            expect(mode == expected && key == (active ? expected : unusedKey), stage);
        };
        auto reset = [&](int desc) {
            expect(gemm.setProblem(descs[desc + 1], &alpha, source, input, source, input, &beta,
                                   outputs[0], output, outputs[0], output) == HIPBLAS_STATUS_SUCCESS, "regular set");
        };
        regular("initial", -1, 1, 0);
        regular("override", 2, 2, 2);
        setHandle(0);
        regular("handle-only", -1, 1, 0);
        regular("override", 2, 2, 2);
        reset(-1);
        regular("inherited-re-set", -1, 0, 2);
        reset(1);
        regular("explicit-re-set", -1, 1, 2);
        regular("override", 0, 0, 0);
        regular("restored", -1, 1, 2);

        ext::GroupedGemm group(handle, HIPBLAS_OP_T, HIPBLAS_OP_N, HIP_R_16F, HIP_R_16F,
                               HIP_R_16F, HIP_R_16F, HIPBLAS_COMPUTE_32F);
        auto grouped = [&](std::vector<int> modes) {
            size_t count = modes.size();
            std::vector<hipblasLtMatmulDesc_t> desc;
            for(int mode : modes) desc.push_back(descs[mode + 1]);
            std::vector<void*> alphas(count, &alpha), betas(count, &beta), inputs(count, source);
            std::vector<void*> dests(outputs.begin(), outputs.begin() + count);
            std::vector<hipblasLtMatrixLayout_t> sources(count, input), results(count, output);
            expect(group.setProblem(desc, alphas, inputs, sources, inputs, sources, betas,
                                    dests, results, dests, results) == HIPBLAS_STATUS_SUCCESS, "group set");
            expect(group.getGemmCount() == count, "member count");
            for(int pref : {-1, 0, -1, 2}) {
                query(group, pref, true);
                std::printf("group=");
                for(size_t member = 0; member < count; ++member) {
                    int32_t value = -9;
                    expect(hipblaslt_gemm_uniform_summation_order_for_test(Access::data(group), true, member,
                                                                          &value, nullptr), "group hook");
                    std::printf("%d", value);
                    expect(value == (pref == -1 ? modes[member] : pref), "group mode");
                }
                std::puts("");
            }
        };
        grouped({1, 2});
        grouped({2, 1});
        grouped({0, 2, 1});
    }
    for(auto desc : descs) expect(hipblasLtMatmulDescDestroy(desc) == HIPBLAS_STATUS_SUCCESS, "destroy desc");
    expect(hipblasLtMatrixLayoutDestroy(input) == HIPBLAS_STATUS_SUCCESS, "destroy input");
    expect(hipblasLtMatrixLayoutDestroy(output) == HIPBLAS_STATUS_SUCCESS, "destroy output");
    for(void* dest : outputs) expect(hipFree(dest) == hipSuccess, "free output");
    expect(hipFree(source) == hipSuccess, "free input");
    expect(hipblasLtDestroy(handle) == HIPBLAS_STATUS_SUCCESS, "destroy handle");
}
CPP
/opt/rocm/bin/hipcc --offload-arch=gfx1201 -O1 -std=c++17 -DROCM_USE_FLOAT16 \
    -I "$out/$headers" -I "$out/${hook%/*}" -I /opt/rocm/include "$out/state.cpp" \
    -L "$release/library" -lhipblaslt -Wl,-rpath,"$release/library" -o "$out/state"
if [[ ${2:-} == '--build-only' ]]; then exit 0; fi
"$project/orchestration/gpu-lock.sh" -w 5 timeout 30 bash -euo pipefail -s -- "$project" "$out" "$release" "$digest" <<'LOCK'
source "$1/bench/gfx1201/gpu_busy_check.sh"
if ! use=$(rocm-smi --showuse 2>&1) || [[ $use == *ERROR* ]]; then
    [[ -c /dev/dxg && ! -e /dev/kfd ]] || exit 3
    command -v fuser >/dev/null
    if fuser /dev/dxg >/dev/null 2>&1; then exit 3; fi
elif grep -Eiq 'GPU use.*: *[1-9]' <<<"$use"; then exit 3; fi
gpu_busy_check >/dev/null 2>&1 || exit 3
test "$(sha256sum "$3/library/libhipblaslt.so" | cut -d' ' -f1)" = "$4"
test ! -e "$2/absent.tuning"
date -Is
for mode in off active; do
    extra=()
    if [[ $mode == active ]]; then extra=(HIPBLASLT_TUNING_OVERRIDE_FILE="$2/absent.tuning"); fi
    env -i PATH="$PATH" HOME="$HOME" LD_LIBRARY_PATH="$3/library:$3/tensilelite:$3/origami:/opt/rocm/lib" \
        HIPBLASLT_TENSILE_LIBPATH="$3/Tensile/library/gfx1201" "${extra[@]}" "$2/state" \
        2> "$2/$mode.err" | tee "$2/$mode.log"
done
date -Is
LOCK
