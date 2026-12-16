// Copyright Advanced Micro Devices, Inc., or its affiliates.
// SPDX-License-Identifier: MIT
//
// Batch-invariance harness (polymorphic-tensile session: batch-invariance, phase 2).
//
// Extends bench/gfx1201/determinism_harness.cpp with the three things the phase-1 note
// (notes/baseline-gfx1201.md, "determinism.sh" section) said the next experiment needs:
//   1. a pinned solution index (--solution_index), so StaggerU / summation-order effects can be
//      isolated from the library's per-M kernel-selection effect;
//   2. per-row hashes for an arbitrary set of rows (--rows), so invariance is checked at several
//      token positions (hence several macro-tile positions), not just row 0;
//   3. a uniform-summation-order request (--uso), hipBLASLt's existing per-GEMM
//      HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT attribute.
// It also enumerates the solutions valid for a problem (--list), which is what the policy-table
// generator needs.
//
// Layout: TN, matching PyTorch nn.Linear (derivation: notes/baseline-gfx1201.md "Layout mapping").
// The GEMM seen by hipBLASLt is D[N,M] = op(A)[N,K] * op(B)[K,M] with A = weights (col-major
// [K,N], transA=T) and B = activations (col-major [K,M], transB=N). D col-major [N,M] is
// bit-identical to y[M,N] row-major. So the *token* dimension M is the GEMM's second free index,
// and "row r of y" is the contiguous span d[r*N .. (r+1)*N).
//
// Row r of the activation matrix is filled by a formula that does not reference M, so every row
// hash is directly comparable across runs with different M (batch invariance / "zero logP
// difference"). fp16 only, as in the phase-1 harness.
//
// Usage:
//   invariance_harness --m M --k K --n N [--rows 0,1,17,...] [--solution_index IDX]
//                      [--uso -1|0|1] [--repeat R] [--seed S] [--list] [--list-limit N]
//                      [--time] [--time-iters N] [--time-cold N] [--quiet-rows]
//
// Output: one tagged line per record, parseable with awk/grep.
//   PROBLEM m=<M> k=<K> n=<N> uso=<uso> requested_index=<idx>
//   SOLUTION index=<i> ws=<bytes> name=<name> kernel=<kernel>
//   ROWHASH <row> <hex>          (row hashes, from repeat 0)
//   FULLHASH <rep> <hex>         (whole-output hash, one per repeat)
//   TIME_US <median_us>          (with --time) per-call latency, host overhead included
//   TIME_BURST_US <us>           (with --time) back-to-back launches, host overhead amortised
//   LIST <index> <ws> <name> <kernel>   (with --list; only solutions valid for this problem)
//   LISTCOUNT <n>
//   ERR <message>                (then exit 3: "no solution", distinguishable from a crash)

#include <hip/hip_runtime.h>
#include <hipblaslt/hipblaslt.h>
#include <hipblaslt/hipblaslt-ext.hpp>

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#define CHECK_HIP(expr)                                                                   \
    do                                                                                    \
    {                                                                                     \
        hipError_t _e = (expr);                                                           \
        if(_e != hipSuccess)                                                              \
        {                                                                                 \
            fprintf(stderr, "HIP error %d at %s:%d\n", (int)_e, __FILE__, __LINE__);      \
            exit(1);                                                                      \
        }                                                                                 \
    } while(0)

#define CHECK_HIPBLASLT(expr)                                                             \
    do                                                                                    \
    {                                                                                     \
        hipblasStatus_t _s = (expr);                                                      \
        if(_s != HIPBLAS_STATUS_SUCCESS)                                                  \
        {                                                                                 \
            fprintf(stderr, "hipBLASLt error %d at %s:%d\n", (int)_s, __FILE__, __LINE__); \
            exit(1);                                                                      \
        }                                                                                 \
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

// Identical to determinism_harness.cpp's fill, so hashes are comparable across the two tools.
// Depends only on (row, col, ncols, seed) -- never on M.
static float fillval(int64_t row, int64_t col, int64_t ncols, uint32_t seed)
{
    uint32_t h = seed;
    h ^= (uint32_t)(row * 2654435761u);
    h ^= (uint32_t)(col * 40503u);
    h ^= (uint32_t)(ncols * 2246822519u);
    h ^= h >> 15;
    h *= 2246822519u;
    h ^= h >> 13;
    return ((float)(h % 20001) - 10000.0f) / 10000.0f;
}

static std::vector<int64_t> parseCsvInts(const char* s)
{
    std::vector<int64_t> out;
    const char*          p = s;
    while(*p)
    {
        char* end = nullptr;
        long long v = strtoll(p, &end, 10);
        if(end == p)
            break;
        out.push_back((int64_t)v);
        p = end;
        while(*p == ',' || *p == ' ')
            ++p;
    }
    return out;
}

int main(int argc, char** argv)
{
    int64_t  M = 0, K = 0, N = 0;
    int      repeat        = 1;
    uint32_t seed          = 1;
    int      solutionIndex = -1;
    int      uso           = -1; // -1 = inherit handle default (i.e. do not set the attribute)
    bool     doList        = false;
    int      listLimit     = 1000000;
    bool     doTime        = false;
    int      timeIters     = 20;
    int      timeCold      = 5;
    bool     quietRows     = false;
    bool     policy        = false;
    int      heurCount     = 32;
    std::vector<int64_t> rows{0};

    for(int i = 1; i < argc; ++i)
    {
        auto next = [&](const char* what) -> const char* {
            if(i + 1 >= argc)
            {
                fprintf(stderr, "missing value for %s\n", what);
                exit(2);
            }
            return argv[++i];
        };
        if(!strcmp(argv[i], "--m"))
            M = atoll(next("--m"));
        else if(!strcmp(argv[i], "--k"))
            K = atoll(next("--k"));
        else if(!strcmp(argv[i], "--n"))
            N = atoll(next("--n"));
        else if(!strcmp(argv[i], "--rows"))
            rows = parseCsvInts(next("--rows"));
        else if(!strcmp(argv[i], "--solution_index"))
            solutionIndex = atoi(next("--solution_index"));
        else if(!strcmp(argv[i], "--uso"))
            uso = atoi(next("--uso"));
        else if(!strcmp(argv[i], "--repeat"))
            repeat = atoi(next("--repeat"));
        else if(!strcmp(argv[i], "--seed"))
            seed = (uint32_t)atoi(next("--seed"));
        else if(!strcmp(argv[i], "--list"))
            doList = true;
        else if(!strcmp(argv[i], "--list-limit"))
            listLimit = atoi(next("--list-limit"));
        else if(!strcmp(argv[i], "--time"))
            doTime = true;
        else if(!strcmp(argv[i], "--time-iters"))
            timeIters = atoi(next("--time-iters"));
        else if(!strcmp(argv[i], "--time-cold"))
            timeCold = atoi(next("--time-cold"));
        else if(!strcmp(argv[i], "--quiet-rows"))
            quietRows = true;
        else if(!strcmp(argv[i], "--policy"))
            policy = true;
        else if(!strcmp(argv[i], "--heuristic-count"))
            heurCount = atoi(next("--heuristic-count"));
        else
        {
            fprintf(stderr, "unknown arg: %s\n", argv[i]);
            return 2;
        }
    }
    if(M <= 0 || K <= 0 || N <= 0)
    {
        fprintf(stderr,
                "usage: %s --m M --k K --n N [--rows 0,1,..] [--solution_index I] [--uso 0|1]\n"
                "          [--repeat R] [--seed S] [--list] [--time]\n",
                argv[0]);
        return 2;
    }

    using T = hipblasLtHalf;

    hipStream_t stream;
    CHECK_HIP(hipStreamCreate(&stream));
    hipblasLtHandle_t handle;
    CHECK_HIPBLASLT(hipblasLtCreate(&handle));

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
    // -1 means "inherit the handle default"; only touch the attribute when asked, so that the
    // default path is exercised byte-for-byte as the library ships it.
    if(uso >= 0)
    {
        int32_t usoVal = uso;
        CHECK_HIPBLASLT(hipblasLtMatmulDescSetAttribute(
            matmul,
            HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT,
            &usoVal,
            sizeof(usoVal)));
    }

    hipblasLtMatmulPreference_t pref;
    CHECK_HIPBLASLT(hipblasLtMatmulPreferenceCreate(&pref));
    uint64_t max_workspace = 64 * 1024 * 1024;
    CHECK_HIPBLASLT(hipblasLtMatmulPreferenceSetAttribute(
        pref, HIPBLASLT_MATMUL_PREF_MAX_WORKSPACE_BYTES, &max_workspace, sizeof(max_workspace)));

    float alpha = 1.0f, beta = 0.0f;

    printf("PROBLEM m=%lld k=%lld n=%lld uso=%d requested_index=%d\n",
           (long long)M,
           (long long)K,
           (long long)N,
           uso,
           solutionIndex);

    // ---- --list: enumerate every solution the library will accept for THIS problem ----
    // getAllAlgos returns the whole per-(type, transpose) solution set; matmulIsAlgoSupported is
    // what narrows it to the ones valid for this size (and, with the attribute set, to the ones
    // that honour uniform summation order -- uniformSummationOrderSupported() is applied inside
    // the same filter, see tensile_host.cpp / SolutionLibrary.hpp).
    if(doList)
    {
        std::vector<hipblasLtMatmulHeuristicResult_t> all;
        hipblasStatus_t st = hipblaslt_ext::getAllAlgos(handle,
                                                        hipblaslt_ext::GemmType::HIPBLASLT_GEMM,
                                                        transA,
                                                        transB,
                                                        HIP_R_16F,
                                                        HIP_R_16F,
                                                        HIP_R_16F,
                                                        HIP_R_16F,
                                                        HIPBLAS_COMPUTE_32F,
                                                        all);
        if(st != HIPBLAS_STATUS_SUCCESS)
        {
            printf("ERR getAllAlgos failed status=%d\n", (int)st);
            return 3;
        }
        int emitted = 0;
        for(auto& r : all)
        {
            size_t ws = 0;
            if(hipblaslt_ext::matmulIsAlgoSupported(
                   handle, matmul, &alpha, matA, matB, &beta, matD, matD, r.algo, ws)
               != HIPBLAS_STATUS_SUCCESS)
                continue;
            if(ws > max_workspace)
                continue;
            int idx = hipblaslt_ext::getIndexFromAlgo(r.algo);
            printf("LIST %d %zu %s %s\n",
                   idx,
                   ws,
                   hipblaslt_ext::getSolutionNameFromAlgo(handle, r.algo).c_str(),
                   hipblaslt_ext::getKernelNameFromAlgo(handle, r.algo).c_str());
            if(++emitted >= listLimit)
                break;
        }
        printf("LISTCOUNT %d\n", emitted);
        return 0;
    }

    // ---- resolve the algo: pinned index, the policy filter, or the library's own pick ----
    hipblasLtMatmulHeuristicResult_t chosen{};
    size_t                           ws = 0;
    if(policy && solutionIndex < 0)
    {
        // Prototype of the batch-invariant selection policy: ask the ordinary heuristic for its
        // ranked candidate list and take the best-ranked candidate whose summation order is the
        // M-invariant one. Membership is decided here from the solution NAME, which is a
        // prototype expedient -- an in-library implementation would read the same facts off
        // ContractionSolution (sizeMapping.globalSplitU / .LocalSplitU / .workGroupSize.z,
        // TileProcessingStrategy, problemType) exactly as uniformSummationOrderSupported() does
        // (tensilelite/src/ContractionSolution.cpp:7006).
        //
        // The class is: a generated Tensile kernel (Cijk_, so not the handwritten wvSplitK skinny
        // path), with GlobalSplitU pinned to 1 (GSUn1 = auto resolves per launch from the problem
        // size, so its reduction order is M-dependent; GSU>1 adds a cross-workgroup reduction),
        // LocalSplitU/WaveSplitK 1 (WorkGroup[2]), and TileProcessingStrategy None (no StreamK).
        // Macro-tile and DepthU are deliberately NOT constrained: measurement (notes/
        // batch-invariance.md, H2) shows they do not change the bits once StaggerU is clamped.
        std::vector<hipblasLtMatmulHeuristicResult_t> res((size_t)heurCount);
        int                                           count = 0;
        CHECK_HIPBLASLT(hipblasLtMatmulAlgoGetHeuristic(
            handle, matmul, matA, matB, matD, matD, pref, heurCount, res.data(), &count));
        int picked = -1;
        for(int i = 0; i < count; ++i)
        {
            const std::string nm = hipblaslt_ext::getSolutionNameFromAlgo(handle, res[i].algo);
            if(nm.rfind("Cijk", 0) != 0)
                continue;
            if(nm.find("_GSU1_") == std::string::npos)
                continue;
            if(nm.find("_TPSN_") == std::string::npos)
                continue;
            // WG<x>_<y>_<z>: z is LocalSplitU, or WaveSplitK when LocalSplitU==1 and z>1.
            // Either way z != 1 means K is split across lanes and reduced separately.
            size_t wg = nm.find("_WG");
            bool   lsu1 = false;
            if(wg != std::string::npos)
            {
                size_t e = nm.find('_', wg + 3);
                if(e != std::string::npos)
                {
                    const std::string tok = nm.substr(wg + 1, e - wg - 1); // e.g. "WG32"
                    // The WorkGroup triple is "_WG<x>_<y>_<z>_"; walk to the third field.
                    size_t a = nm.find('_', wg + 3);
                    size_t b = (a == std::string::npos) ? a : nm.find('_', a + 1);
                    size_t c = (b == std::string::npos) ? b : nm.find('_', b + 1);
                    if(b != std::string::npos && c != std::string::npos)
                        lsu1 = (nm.substr(b + 1, c - b - 1) == "1");
                    (void)tok;
                }
            }
            if(!lsu1)
                continue;
            if(res[i].workspaceSize > max_workspace)
                continue;
            picked = i;
            break;
        }
        if(picked < 0)
        {
            printf("ERR policy found no invariant-class solution among %d heuristic candidates "
                   "for m=%lld k=%lld n=%lld\n",
                   count,
                   (long long)M,
                   (long long)K,
                   (long long)N);
            return 3;
        }
        printf("POLICY rank=%d of %d candidates\n", picked, count);
        chosen = res[picked];
        ws     = chosen.workspaceSize;
    }
    else if(solutionIndex >= 0)
    {
        std::vector<int>                              idxv{solutionIndex};
        std::vector<hipblasLtMatmulHeuristicResult_t> got;
        if(hipblaslt_ext::getAlgosFromIndex(handle, idxv, got) != HIPBLAS_STATUS_SUCCESS
           || got.empty())
        {
            printf("ERR solution index %d does not exist in this library\n", solutionIndex);
            return 3;
        }
        if(hipblaslt_ext::matmulIsAlgoSupported(
               handle, matmul, &alpha, matA, matB, &beta, matD, matD, got[0].algo, ws)
           != HIPBLAS_STATUS_SUCCESS)
        {
            printf("ERR solution index %d is not valid for m=%lld k=%lld n=%lld uso=%d\n",
                   solutionIndex,
                   (long long)M,
                   (long long)K,
                   (long long)N,
                   uso);
            return 3;
        }
        if(ws > max_workspace)
        {
            printf("ERR solution index %d needs workspace %zu > %llu\n",
                   solutionIndex,
                   ws,
                   (unsigned long long)max_workspace);
            return 3;
        }
        chosen = got[0];
    }
    else
    {
        hipblasLtMatmulHeuristicResult_t res[1];
        int                              count = 0;
        CHECK_HIPBLASLT(hipblasLtMatmulAlgoGetHeuristic(
            handle, matmul, matA, matB, matD, matD, pref, 1, res, &count));
        if(count == 0)
        {
            printf("ERR no solution for m=%lld k=%lld n=%lld uso=%d\n",
                   (long long)M,
                   (long long)K,
                   (long long)N,
                   uso);
            return 3;
        }
        chosen = res[0];
        ws     = chosen.workspaceSize;
    }

    printf("SOLUTION index=%d ws=%zu name=%s kernel=%s\n",
           hipblaslt_ext::getIndexFromAlgo(chosen.algo),
           ws,
           hipblaslt_ext::getSolutionNameFromAlgo(handle, chosen.algo).c_str(),
           hipblaslt_ext::getKernelNameFromAlgo(handle, chosen.algo).c_str());
    fflush(stdout);

    // ---- allocate and fill only after the solution resolved: a --list or an invalid pinned
    // index then costs no host fill of a multi-hundred-MB weight matrix. ----
    std::vector<T> h_w((size_t)N * K), h_x((size_t)M * K), h_d((size_t)M * N, T(0));
    // Parallel only over the outer (row) loop, and fillval depends on nothing but its arguments,
    // so the bytes written are identical to the serial fill in determinism_harness.cpp -- the
    // hashes stay comparable across the two tools. Fills dominate wall-clock for the 70B shapes
    // (hundreds of millions of elements per call) and the A/B sweep makes four calls per cell.
#pragma omp parallel for schedule(static)
    for(int64_t i = 0; i < N; ++i)
        for(int64_t j = 0; j < K; ++j)
            h_w[(size_t)i * K + j] = (T)fillval(i, j, K, seed ^ 0xA5A5A5A5u);
#pragma omp parallel for schedule(static)
    for(int64_t i = 0; i < M; ++i)
        for(int64_t j = 0; j < K; ++j)
            h_x[(size_t)i * K + j] = (T)fillval(i, j, K, seed);

    void *d_w, *d_x, *d_d;
    CHECK_HIP(hipMalloc(&d_w, h_w.size() * sizeof(T)));
    CHECK_HIP(hipMalloc(&d_x, h_x.size() * sizeof(T)));
    CHECK_HIP(hipMalloc(&d_d, h_d.size() * sizeof(T)));
    CHECK_HIP(hipMemcpy(d_w, h_w.data(), h_w.size() * sizeof(T), hipMemcpyHostToDevice));
    CHECK_HIP(hipMemcpy(d_x, h_x.data(), h_x.size() * sizeof(T), hipMemcpyHostToDevice));

    void* d_workspace = nullptr;
    if(ws > 0)
        CHECK_HIP(hipMalloc(&d_workspace, ws));

    auto launch = [&]() {
        return hipblasLtMatmul(handle,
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
                               &chosen.algo,
                               d_workspace,
                               ws,
                               stream);
    };

    for(int r = 0; r < repeat; ++r)
    {
        CHECK_HIP(hipMemset(d_d, 0, h_d.size() * sizeof(T)));
        hipblasStatus_t st = launch();
        if(st != HIPBLAS_STATUS_SUCCESS)
        {
            // Under --uso 1 the library returns INVALID_VALUE rather than silently producing a
            // non-uniform result (hipblaslt.h, UNIFORM_SUMMATION_ORDER_EXT docs). Report it as a
            // refusal, not a crash, so a sweep can record it and continue.
            printf("ERR matmul refused status=%d (uso=%d)\n", (int)st, uso);
            return 3;
        }
        CHECK_HIP(hipStreamSynchronize(stream));
        CHECK_HIP(hipMemcpy(h_d.data(), d_d, h_d.size() * sizeof(T), hipMemcpyDeviceToHost));

        printf("FULLHASH %d %016llx\n",
               r,
               (unsigned long long)fnv1a(h_d.data(), h_d.size() * sizeof(T)));
        if(r == 0 && !quietRows)
        {
            for(int64_t row : rows)
            {
                if(row < 0 || row >= M)
                    continue; // a row beyond this M simply has no hash; the sweep skips it
                printf("ROWHASH %lld %016llx\n",
                       (long long)row,
                       (unsigned long long)fnv1a(h_d.data() + (size_t)row * N, (size_t)N * sizeof(T)));
            }
        }
        fflush(stdout);
    }

    if(doTime)
    {
        for(int i = 0; i < timeCold; ++i)
            (void)launch();
        CHECK_HIP(hipStreamSynchronize(stream));
        std::vector<double> us;
        us.reserve(timeIters);
        hipEvent_t ev0, ev1;
        CHECK_HIP(hipEventCreate(&ev0));
        CHECK_HIP(hipEventCreate(&ev1));
        for(int i = 0; i < timeIters; ++i)
        {
            CHECK_HIP(hipEventRecord(ev0, stream));
            (void)launch();
            CHECK_HIP(hipEventRecord(ev1, stream));
            CHECK_HIP(hipEventSynchronize(ev1));
            float ms = 0.f;
            CHECK_HIP(hipEventElapsedTime(&ms, ev0, ev1));
            us.push_back(ms * 1000.0);
        }
        std::sort(us.begin(), us.end());
        printf("TIME_US %.3f\n", us[us.size() / 2]);

        // TIME_US above is per-call latency: one event pair and one host synchronize per launch,
        // so any host-side work inside hipblasLtMatmul (argument packing, and under uniform
        // summation order the per-launch gate checkUniformSummationOrder(), which re-resolves
        // WGM, StaggerU and the StreamK settings -- ContractionSolution.cpp:7380+) leaves the GPU
        // idle between the two events and is counted.
        //
        // TIME_BURST_US brackets timeIters back-to-back launches with ONE event pair and no
        // intervening synchronize, so the launches pipeline and the host cost is amortised rather
        // than serialised. Comparing the two separates "the kernel got slower" from "the call got
        // more expensive on the host", which matters because the policy's small-M arm differs from
        // the default only in the host-side gate.
        CHECK_HIP(hipEventRecord(ev0, stream));
        for(int i = 0; i < timeIters; ++i)
            (void)launch();
        CHECK_HIP(hipEventRecord(ev1, stream));
        CHECK_HIP(hipEventSynchronize(ev1));
        float burstMs = 0.f;
        CHECK_HIP(hipEventElapsedTime(&burstMs, ev0, ev1));
        printf("TIME_BURST_US %.3f\n", burstMs * 1000.0 / timeIters);

        CHECK_HIP(hipEventDestroy(ev0));
        CHECK_HIP(hipEventDestroy(ev1));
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
