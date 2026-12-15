// Copyright Advanced Micro Devices, Inc., or its affiliates.
// SPDX-License-Identifier: MIT
//
// Row-uniformity harness for su0-retune experiment E1 step 4 (notes/staggeru.md section 8).
//
// Every row of the activation matrix X is filled IDENTICALLY, so every row of D is
// mathematically the same dot product and any bitwise difference between rows comes purely from
// the summation order the kernel used for that row. StaggerU offsets each workgroup's start
// position in the K loop, so it is expected to make rows differ; with the stagger off the rows
// should agree. Run the same binary with and without TENSILE_DISABLE_STAGGERU=1 to test that.
//
// Usage: row_uniformity_harness M K N [--repeat N] [--seed S]
// Prints SOLUTION_INDEX / KERNEL_NAME, then per repeat:
//   DISTINCT_ROWS_<r> <count> of <M>     -- 1 means every row is bitwise identical (uniform)
//   FIRST_DIFF_ROW_<r> <idx|-1>
//   FULL_HASH_<r> <hex>
//
// Derived from determinism_harness.cpp (same TN layout derivation, see notes/baseline-gfx1201.md).
// Original header follows.
// Minimal standalone hipBLASLt GEMM harness for the baseline-gfx1201 determinism check
// (polymorphic-tensile spec: same-GEMM-repeat bitwise identity, and batch-invariance of a fixed
// input row across different M). hipblaslt-bench (clients/bench) has no option to dump the raw
// output buffer, so this harness exists per the spec's documented fallback ("write a minimal
// harness ... linked to the built hipBLASLt").
//
// Layout: TN, matching PyTorch nn.Linear (see polymorphic-tensile/notes/baseline-gfx1201.md,
// "Layout mapping" section, for the derivation). fp16 only (HIP's native _Float16 makes the host
// fill trivial; bf16 would need manual bit conversion, left as a follow-up -- see notes caveats).
//
// Usage: determinism_harness M K N [--repeat N] [--seed S]
//   Prints, one per line:
//     SOLUTION_INDEX <n>
//     SOLUTION_NAME <name>
//     KERNEL_NAME <name>
//     ROW0_HASH <hex>      -- FNV-1a of row 0 of the output (the row whose input is M-invariant)
//     FULL_HASH_<rep> <hex> -- FNV-1a of the whole output buffer, once per repeat
//
// Row 0 of the activation matrix (X) is filled from a fixed function of K and the seed only --
// not of M -- so ROW0_HASH can be compared bitwise across runs with different M (batch-invariance
// / "zero logP difference"). FULL_HASH is compared across repeats of the same (M,K,N) to check
// run-to-run determinism of a single shape.

#include <hip/hip_runtime.h>
#include <hipblaslt/hipblaslt.h>
#include <hipblaslt/hipblaslt-ext.hpp>

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include <algorithm>

#define CHECK_HIP(expr)                                                                \
    do                                                                                 \
    {                                                                                  \
        hipError_t _e = (expr);                                                       \
        if(_e != hipSuccess)                                                          \
        {                                                                             \
            fprintf(stderr, "HIP error %d at %s:%d\n", (int)_e, __FILE__, __LINE__);  \
            exit(1);                                                                  \
        }                                                                             \
    } while(0)

#define CHECK_HIPBLASLT(expr)                                                          \
    do                                                                                 \
    {                                                                                  \
        hipblasStatus_t _s = (expr);                                                  \
        if(_s != HIPBLAS_STATUS_SUCCESS)                                              \
        {                                                                             \
            fprintf(stderr, "hipBLASLt error %d at %s:%d\n", (int)_s, __FILE__, __LINE__); \
            exit(1);                                                                  \
        }                                                                             \
    } while(0)

static uint64_t fnv1a(const void* data, size_t n)
{
    const unsigned char* p    = static_cast<const unsigned char*>(data);
    uint64_t             hash = 1469598103934665603ULL;
    for(size_t i = 0; i < n; ++i)
    {
        hash ^= p[i];
        hash *= 1099511628211ULL;
    }
    return hash;
}

// Deterministic fill, independent of M: value depends only on (row index within a fixed scheme,
// col index, seed). Row 0 always gets the same bytes regardless of how many total rows (M) the
// caller allocates, by construction (the formula does not reference M).
static float fillval(int64_t row, int64_t col, int64_t ncols, uint32_t seed)
{
    uint32_t h = seed;
    h ^= (uint32_t)(row * 2654435761u);
    h ^= (uint32_t)(col * 40503u);
    h ^= (uint32_t)(ncols * 2246822519u);
    h ^= h >> 15;
    h *= 2246822519u;
    h ^= h >> 13;
    // map to roughly [-1, 1]
    return ((float)(h % 20001) - 10000.0f) / 10000.0f;
}

int main(int argc, char** argv)
{
    if(argc < 4)
    {
        fprintf(stderr, "usage: %s M K N [--repeat N] [--seed S]  (row-uniformity)\n", argv[0]);
        return 2;
    }
    int64_t  M      = atoll(argv[1]);
    int64_t  K      = atoll(argv[2]);
    int64_t  N      = atoll(argv[3]);
    int      repeat = 1;
    uint32_t seed   = 1;
    for(int i = 4; i < argc; ++i)
    {
        if(!strcmp(argv[i], "--repeat") && i + 1 < argc)
            repeat = atoi(argv[++i]);
        else if(!strcmp(argv[i], "--seed") && i + 1 < argc)
            seed = (uint32_t)atoi(argv[++i]);
    }

    using T = hipblasLtHalf;

    // Weight buffer (row-major [N,K]), activations buffer (row-major [M,K]); fixed seed so the
    // weight never depends on M either.
    std::vector<T> h_w(N * K), h_x(M * K);
    std::vector<T> h_d(M * N, T(0));
    for(int64_t i = 0; i < N; ++i)
        for(int64_t j = 0; j < K; ++j)
            h_w[i * K + j] = (T)fillval(i, j, K, seed ^ 0xA5A5A5A5u);
    for(int64_t i = 0; i < M; ++i)
        for(int64_t j = 0; j < K; ++j)
            // EVERY row identical: the fill ignores the row index entirely, so all M rows of D
            // are the same mathematical dot product and may differ only by summation order.
            h_x[i * K + j] = (T)fillval(0, j, K, seed);

    void *d_w, *d_x, *d_d;
    CHECK_HIP(hipMalloc(&d_w, h_w.size() * sizeof(T)));
    CHECK_HIP(hipMalloc(&d_x, h_x.size() * sizeof(T)));
    CHECK_HIP(hipMalloc(&d_d, h_d.size() * sizeof(T)));
    CHECK_HIP(hipMemcpy(d_w, h_w.data(), h_w.size() * sizeof(T), hipMemcpyHostToDevice));
    CHECK_HIP(hipMemcpy(d_x, h_x.data(), h_x.size() * sizeof(T), hipMemcpyHostToDevice));

    hipStream_t stream;
    CHECK_HIP(hipStreamCreate(&stream));
    hipblasLtHandle_t handle;
    CHECK_HIPBLASLT(hipblasLtCreate(&handle));

    // TN mapping (see file header): A = weight, physically col-major [K,N] ld=K, transA=T;
    // B = activations, physically col-major [K,M] ld=K, transB=N; D physically col-major [N,M]
    // ld=N, which is bit-identical to row-major [M,N] (see notes derivation).
    hipblasLtMatrixLayout_t matA, matB, matD;
    CHECK_HIPBLASLT(hipblasLtMatrixLayoutCreate(&matA, HIP_R_16F, K, N, K));
    CHECK_HIPBLASLT(hipblasLtMatrixLayoutCreate(&matB, HIP_R_16F, K, M, K));
    CHECK_HIPBLASLT(hipblasLtMatrixLayoutCreate(&matD, HIP_R_16F, N, M, N));

    hipblasLtMatmulDesc_t matmul;
    CHECK_HIPBLASLT(hipblasLtMatmulDescCreate(&matmul, HIPBLAS_COMPUTE_32F, HIP_R_32F));
    hipblasOperation_t transA = HIPBLAS_OP_T, transB = HIPBLAS_OP_N;
    CHECK_HIPBLASLT(hipblasLtMatmulDescSetAttribute(
        matmul, HIPBLASLT_MATMUL_DESC_TRANSA, &transA, sizeof(transA)));
    CHECK_HIPBLASLT(hipblasLtMatmulDescSetAttribute(
        matmul, HIPBLASLT_MATMUL_DESC_TRANSB, &transB, sizeof(transB)));
    hipblasLtEpilogue_t epilogue = HIPBLASLT_EPILOGUE_DEFAULT;
    CHECK_HIPBLASLT(hipblasLtMatmulDescSetAttribute(
        matmul, HIPBLASLT_MATMUL_DESC_EPILOGUE, &epilogue, sizeof(epilogue)));

    hipblasLtMatmulPreference_t pref;
    CHECK_HIPBLASLT(hipblasLtMatmulPreferenceCreate(&pref));
    uint64_t max_workspace = 64 * 1024 * 1024;
    CHECK_HIPBLASLT(hipblasLtMatmulPreferenceSetAttribute(
        pref, HIPBLASLT_MATMUL_PREF_MAX_WORKSPACE_BYTES, &max_workspace, sizeof(max_workspace)));

    const int                        request_solutions = 1;
    hipblasLtMatmulHeuristicResult_t heuristicResult[request_solutions];
    int                              returnedAlgoCount = 0;
    CHECK_HIPBLASLT(hipblasLtMatmulAlgoGetHeuristic(handle,
                                                     matmul,
                                                     matA,
                                                     matB,
                                                     matD,
                                                     matD,
                                                     pref,
                                                     request_solutions,
                                                     heuristicResult,
                                                     &returnedAlgoCount));
    if(returnedAlgoCount == 0)
    {
        fprintf(stderr, "no valid solution for M=%lld K=%lld N=%lld\n",
                (long long)M, (long long)K, (long long)N);
        return 1;
    }

    void*  d_workspace = nullptr;
    size_t ws          = heuristicResult[0].workspaceSize;
    if(ws > 0)
        CHECK_HIP(hipMalloc(&d_workspace, ws));

    int index = hipblaslt_ext::getIndexFromAlgo(heuristicResult[0].algo);
    printf("SOLUTION_INDEX %d\n", index);
    printf("SOLUTION_NAME %s\n",
           hipblaslt_ext::getSolutionNameFromAlgo(handle, heuristicResult[0].algo).c_str());
    printf("KERNEL_NAME %s\n",
           hipblaslt_ext::getKernelNameFromAlgo(handle, heuristicResult[0].algo).c_str());

    float alpha = 1.0f, beta = 0.0f;
    for(int r = 0; r < repeat; ++r)
    {
        CHECK_HIP(hipMemset(d_d, 0, h_d.size() * sizeof(T)));
        CHECK_HIPBLASLT(hipblasLtMatmul(handle,
                                        matmul,
                                        &alpha,
                                        d_w,
                                        matA,
                                        d_x,
                                        matB,
                                        &beta,
                                        d_d,
                                        matD,
                                        d_d,
                                        matD,
                                        &heuristicResult[0].algo,
                                        d_workspace,
                                        ws,
                                        stream));
        CHECK_HIP(hipStreamSynchronize(stream));
        CHECK_HIP(hipMemcpy(h_d.data(), d_d, h_d.size() * sizeof(T), hipMemcpyDeviceToHost));

        uint64_t full_hash = fnv1a(h_d.data(), h_d.size() * sizeof(T));
        // D is col-major [N,M] ld=N, which is bit-identical to row-major [M,N]: output row m
        // occupies h_d[m*N .. m*N+N-1]. Hash each one and count how many distinct values occur.
        std::vector<uint64_t> rowh((size_t)M);
        for(int64_t m = 0; m < M; ++m)
            rowh[(size_t)m] = fnv1a(h_d.data() + (size_t)m * (size_t)N, (size_t)N * sizeof(T));
        int64_t first_diff = -1;
        for(int64_t m = 1; m < M; ++m)
            if(rowh[(size_t)m] != rowh[0]) { first_diff = m; break; }
        std::vector<uint64_t> uniq(rowh);
        std::sort(uniq.begin(), uniq.end());
        uniq.erase(std::unique(uniq.begin(), uniq.end()), uniq.end());
        printf("DISTINCT_ROWS_%d %zu of %lld\n", r, uniq.size(), (long long)M);
        printf("FIRST_DIFF_ROW_%d %lld\n", r, (long long)first_diff);
        printf("FULL_HASH_%d %016llx\n", r, (unsigned long long)full_hash);
    }

    if(d_workspace)
        CHECK_HIP(hipFree(d_workspace));
    CHECK_HIPBLASLT(hipblasLtMatrixLayoutDestroy(matA));
    CHECK_HIPBLASLT(hipblasLtMatrixLayoutDestroy(matB));
    CHECK_HIPBLASLT(hipblasLtMatrixLayoutDestroy(matD));
    CHECK_HIPBLASLT(hipblasLtMatmulDescDestroy(matmul));
    CHECK_HIPBLASLT(hipblasLtMatmulPreferenceDestroy(pref));
    CHECK_HIP(hipFree(d_w));
    CHECK_HIP(hipFree(d_x));
    CHECK_HIP(hipFree(d_d));
    CHECK_HIP(hipStreamDestroy(stream));
    CHECK_HIPBLASLT(hipblasLtDestroy(handle));
    return 0;
}
