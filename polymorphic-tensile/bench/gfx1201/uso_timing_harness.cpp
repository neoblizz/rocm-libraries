// Copyright Advanced Micro Devices, Inc., or its affiliates.
// SPDX-License-Identifier: MIT
//
// In-process, solution-pinned, descriptor-level USO timing harness (session uso-fp8-r2).
//
// WHY THIS EXISTS. Round 1 (bench/gfx1201/uso_policy_ab.sh) timed each arm as a separate
// hipblaslt-bench process, set USO through the HANDLE flag (--uniform_summation_order), and let
// each process re-run the heuristic. The adversarial review (pt/codex-review, Corrections) found
// that (a) the "policy" arm was therefore a flag replay, not per-GEMM descriptor plumbing,
// (b) the solution was never pinned or recorded, and (c) the null comparisons had absolute
// medians of 1.2-1.6% with a heavy tail. This harness removes all three:
//
//   * USO is set per GEMM on the MATMUL DESCRIPTOR (HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT,
//     hipblaslt.h:442), one descriptor per arm, all in ONE process and ONE handle. The handle
//     flag is never touched (gfx120x default 0: rocblaslt/src/handle.cpp:120-127; precedence
//     desc-over-handle: rocblaslt/src/include/handle.h:620-630).
//   * The solution is PINNED: the heuristic top-1 is taken once with the OFF descriptor (the
//     shipped pick) and that exact algo is launched by every arm. The ON-descriptor heuristic
//     top-1 is also queried and printed, so "does USO change the pick" is recorded, not assumed.
//   * Arms are interleaved inside one process in a fixed ABBA order per round
//         OFF ON POL NUL NUL POL ON OFF
//     NUL is a second OFF descriptor: NUL-vs-OFF is a null comparison with the same midpoint,
//     i.e. the measured noise floor. POL is the per-GEMM policy decision passed in by the caller
//     (tokens N > --mt-n-min), DECIDED AND SET ON ITS OWN DESCRIPTOR INSIDE THE TIMED REGION on
//     every POL launch (hipblasLtMatmulDescSetAttribute + the comparison), so POL includes the
//     host cost of implementing the policy. POL-vs-(OFF or ON) is otherwise a null by
//     construction and so verifies the descriptor plumbing.
//   Every hipblasLtMatmul status is checked; any failure aborts the cell (no silent timing of
//   failed launches).
//
// Before any timing the pinned algo is (1) checked with matmulIsAlgoSupported under every arm's
// descriptor, and (2) VALIDATED: one launch per distinct USO value, 64 sampled output entries
// compared against a CPU double-precision reference. A failed validation aborts the cell.
//
// Usage:
//   uso_timing_harness M K N [--a-type T] [--b-type T] [--d-type T] [--layout TN|NN|NT|TT]
//                      [--mt-n-min MT] [--rounds R] [--block-ms MS] [--warm W] [--solution IDX]
//                      [--probe] [--arm2-uso V]
//     --arm2-uso V: replace the POL arm by a FIXED descriptor value V, printed as arm COL (used
//              for the column-only mode uso=2 of pt/uso-column-mode, run against that branch's
//              libhipblaslt via LD_LIBRARY_PATH; the baseline library rejects 2).
//     M = output rows (hipBLASLt M; nn.Linear out_features in TN), N = tokens, K = reduction.
//     --probe: after validation, launch OFF once and ON once and exit (for TENSILE_DB=0x40
//              runtime-argument dumps); no timing.
// Output (line-oriented):
//   HEUR off=<idx> on=<idx> same=<0|1>
//   PIN idx=<idx> ws=<bytes> name=<kernel>
//   SUPPORTED off=<st> on=<st> pol=<st> nul=<st>
//   VALID uso=<0|1> maxerr_rel=<x> pass=<0|1>
//   CAL iters=<I> est_us=<t>
//   BLK <round> <pos> <arm> <us_per_launch>
//   DONE
// Build: bench/gfx1201/build_uso_timing_harness.sh
//
// The helpers below (fills, dtype encoding) are copied verbatim from
// bench/gfx1201/rowcol_equivalence_harness.cpp so both harnesses encode identically.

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
            fprintf(                                                                      \
                stderr, "hipBLASLt error %d at %s:%d\n", (int)_s, __FILE__, __LINE__);    \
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

// ---- fills -----------------------------------------------------------------
// WHY THERE ARE TWO. Whether a summation reorder is even *observable* depends on the input
// distribution, not only on the kernel. With `narrow` (|v| <= 1, linear) and fp8 E4M3 inputs,
// the products span few enough binades that no GPU solution's summation order (and none of 200
// random CPU orders of a K=2048 E4M3 dot product) changed the f32 result -- 40/40 solutions
// uniform, identical whole-matrix hash. It is NOT exact: an ascending-magnitude order changes
// the same sum by one ulp (pt/codex-review narrow_witness, reproduced in notes/uso-fp8-r2.md).
// That is a property of the *data*, not a guarantee from the library. (Comment corrected in
// uso-fp8-r2; this harness only uses the wide fill.)
//
// `wide` therefore spreads the magnitudes log-uniformly across the dtype's normal range, which
// is the regime a scaled real fp8 GEMM actually lands in, and is the one the uniformity claim
// has to survive. Always report which fill a number came from.
enum class Fill
{
    NARROW,
    WIDE
};

static uint32_t mix(int64_t a, int64_t b, int64_t c, uint32_t seed)
{
    uint32_t h = seed;
    h ^= (uint32_t)(a * 2654435761u);
    h ^= (uint32_t)(b * 40503u);
    h ^= (uint32_t)(c * 2246822519u);
    h ^= h >> 15;
    h *= 2246822519u;
    h ^= h >> 13;
    return h;
}

// Deterministic pseudo-random value in roughly [-1, 1].
static float fillval(int64_t a, int64_t b, int64_t c, uint32_t seed)
{
    return ((float)(mix(a, b, c, seed) % 20001) - 10000.0f) / 10000.0f;
}

// Deterministic pseudo-random value with a log-uniform magnitude over 2^-6 .. 2^+6 and a random
// sign. 2^-6 is the smallest E4M3 normal, so the range is representable in both fp8 encodings
// and in f16/bf16, and the ~12 binades of input give ~24 binades of products -- wider than an
// f32 mantissa, so the accumulation is order-sensitive by construction.
static float fillvalWide(int64_t a, int64_t b, int64_t c, uint32_t seed)
{
    const uint32_t h    = mix(a, b, c, seed);
    const float    frac = (float)(h >> 8) / (float)(1u << 24); // [0,1)
    const float    mag  = ldexpf(1.0f, -6) * powf(2.0f, 12.0f * frac);
    return (h & 1u) ? -mag : mag;
}

static float fillvalFor(Fill f, int64_t a, int64_t b, int64_t c, uint32_t seed)
{
    return f == Fill::NARROW ? fillval(a, b, c, seed) : fillvalWide(a, b, c, seed);
}

// ---- element encoding ------------------------------------------------------
// Element types are no longer all 2 bytes (fp8/bf8 are 1, f32 is 4), so every buffer is a
// byte vector and the element size travels with the type.
enum class Dt
{
    F16,
    BF16,
    F8,   // OCP E4M3 (hipblaslt_f8, HIP_R_8F_E4M3)
    BF8,  // OCP E5M2 (hipblaslt_bf8, HIP_R_8F_E5M2)
    F32
};

static bool parseDt(const std::string& s, Dt& out)
{
    if(s == "f16")
        out = Dt::F16;
    else if(s == "bf16")
        out = Dt::BF16;
    else if(s == "f8" || s == "f8_r" || s == "fp8")
        out = Dt::F8;
    else if(s == "bf8" || s == "bf8_r")
        out = Dt::BF8;
    else if(s == "f32" || s == "f32_r")
        out = Dt::F32;
    else
        return false;
    return true;
}

static const char* dtName(Dt dt)
{
    switch(dt)
    {
    case Dt::F16: return "f16";
    case Dt::BF16: return "bf16";
    case Dt::F8: return "f8";
    case Dt::BF8: return "bf8";
    case Dt::F32: return "f32";
    }
    return "?";
}

static size_t elemSize(Dt dt)
{
    switch(dt)
    {
    case Dt::F8:
    case Dt::BF8: return 1;
    case Dt::F32: return 4;
    default: return 2;
    }
}

static hipDataType hipType(Dt dt)
{
    switch(dt)
    {
    case Dt::F16: return HIP_R_16F;
    case Dt::BF16: return HIP_R_16BF;
    case Dt::F8: return HIP_R_8F_E4M3;
    case Dt::BF8: return HIP_R_8F_E5M2;
    case Dt::F32: return HIP_R_32F;
    }
    return HIP_R_16F;
}

static uint16_t encodeF16(float v)
{
    hipblasLtHalf h = (hipblasLtHalf)v;
    uint16_t      out;
    std::memcpy(&out, &h, sizeof(out));
    return out;
}

// Round-to-nearest-even float -> bf16, so the fill is not biased by truncation.
static uint16_t encodeBf16(float v)
{
    uint32_t bits;
    std::memcpy(&bits, &v, sizeof(bits));
    const uint32_t lsb   = (bits >> 16) & 1u;
    const uint32_t round = 0x7fffu + lsb;
    return (uint16_t)((bits + round) >> 16);
}

// Write one element of type `dt` at `dst`. fp8/bf8 go through the library's own OCP
// wrappers (library/include/hipblaslt/hipblaslt_float8.h:114,201) rather than a hand-rolled
// bit twiddle, so the harness cannot disagree with the library about the encoding.
static void encodeTo(void* dst, float v, Dt dt)
{
    switch(dt)
    {
    case Dt::F16:
    {
        const uint16_t e = encodeF16(v);
        std::memcpy(dst, &e, 2);
        break;
    }
    case Dt::BF16:
    {
        const uint16_t e = encodeBf16(v);
        std::memcpy(dst, &e, 2);
        break;
    }
    case Dt::F8:
    {
        const hipblaslt_f8 e((_Float16)v);
        std::memcpy(dst, &e, 1);
        break;
    }
    case Dt::BF8:
    {
        const hipblaslt_bf8 e((_Float16)v);
        std::memcpy(dst, &e, 1);
        break;
    }
    case Dt::F32:
        std::memcpy(dst, &v, 4);
        break;
    }
}

#include <chrono>
#include <cmath>
#include <random>

static float decodeFrom(const void* src, Dt dt)
{
    switch(dt)
    {
    case Dt::F16:
    {
        _Float16 h;
        std::memcpy(&h, src, 2);
        return (float)h;
    }
    case Dt::BF16:
    {
        uint16_t b;
        std::memcpy(&b, src, 2);
        uint32_t bits = (uint32_t)b << 16;
        float    f;
        std::memcpy(&f, &bits, 4);
        return f;
    }
    case Dt::F8:
    {
        hipblaslt_f8 e;
        std::memcpy(&e, src, 1);
        return (float)e;
    }
    case Dt::BF8:
    {
        hipblaslt_bf8 e;
        std::memcpy(&e, src, 1);
        return (float)e;
    }
    case Dt::F32:
    {
        float f;
        std::memcpy(&f, src, 4);
        return f;
    }
    }
    return 0.f;
}

int main(int argc, char** argv)
{
    if(argc < 4)
    {
        fprintf(stderr,
                "usage: %s M K N [--a-type T] [--b-type T] [--d-type T] [--layout TN]\n"
                "          [--mt-n-min MT] [--rounds R] [--block-ms MS] [--warm W] [--solution IDX] "
                "[--probe]\n",
                argv[0]);
        return 2;
    }
    const int64_t M = atoll(argv[1]);
    const int64_t K = atoll(argv[2]);
    const int64_t N = atoll(argv[3]);
    std::string   aTypeStr = "f16", bTypeStr = "f16", dTypeStr = "f16", layoutStr = "TN";
    int64_t       mtNmin = 16;
    int           rounds = 15, warm = 2, wantSolution = -1;
    double        blockMs = 10.0;
    bool          probe   = false;
    int32_t       arm2Uso = -99;
    for(int i = 4; i < argc; ++i)
    {
        if(!strcmp(argv[i], "--a-type") && i + 1 < argc)
            aTypeStr = argv[++i];
        else if(!strcmp(argv[i], "--b-type") && i + 1 < argc)
            bTypeStr = argv[++i];
        else if(!strcmp(argv[i], "--d-type") && i + 1 < argc)
            dTypeStr = argv[++i];
        else if(!strcmp(argv[i], "--layout") && i + 1 < argc)
            layoutStr = argv[++i];
        else if(!strcmp(argv[i], "--mt-n-min") && i + 1 < argc)
            mtNmin = atoll(argv[++i]);
        else if(!strcmp(argv[i], "--rounds") && i + 1 < argc)
            rounds = atoi(argv[++i]);
        else if(!strcmp(argv[i], "--block-ms") && i + 1 < argc)
            blockMs = atof(argv[++i]);
        else if(!strcmp(argv[i], "--warm") && i + 1 < argc)
            warm = atoi(argv[++i]);
        else if(!strcmp(argv[i], "--solution") && i + 1 < argc)
            wantSolution = atoi(argv[++i]);
        else if(!strcmp(argv[i], "--arm2-uso") && i + 1 < argc)
            arm2Uso = atoi(argv[++i]);
        else if(!strcmp(argv[i], "--probe"))
            probe = true;
        else
        {
            fprintf(stderr, "unknown arg: %s\n", argv[i]);
            return 2;
        }
    }
    Dt dtA, dtB, dtD;
    if(!parseDt(aTypeStr, dtA) || !parseDt(bTypeStr, dtB) || !parseDt(dTypeStr, dtD))
    {
        fprintf(stderr, "bad type\n");
        return 2;
    }
    // The per-GEMM column policy (tools/uso_predictor.py decide): on iff tokens > MT_N_min.
    auto    policy = [&](int64_t n) -> int32_t { return n > mtNmin ? 1 : 0; };
    const int32_t pol = policy(N);
    const bool        transA = layoutStr[0] == 'T';
    const bool        transB = layoutStr[1] == 'T';
    const hipDataType aType = hipType(dtA), bType = hipType(dtB), dType = hipType(dtD);
    const size_t      esA = elemSize(dtA), esB = elemSize(dtB), esD = elemSize(dtD);

    const size_t         nA = (size_t)M * K, nB = (size_t)K * N, nD = (size_t)M * N;
    std::vector<uint8_t> hA(nA * esA), hB(nB * esB), hD(nD * esD, 0);
    // Wide fill (see Fill::WIDE above): non-degenerate, NaN-free values in every dtype.
    auto idxA = [&](int64_t i, int64_t k) {
        return transA ? (size_t)i * K + k : (size_t)k * M + i;
    };
    auto idxB = [&](int64_t k, int64_t j) {
        return transB ? (size_t)k * N + j : (size_t)j * K + k;
    };
    for(int64_t i = 0; i < M; ++i)
        for(int64_t k = 0; k < K; ++k)
            encodeTo(hA.data() + idxA(i, k) * esA, fillvalWide(i, k, K, 0xA5A5A5A5u), dtA);
    for(int64_t k = 0; k < K; ++k)
        for(int64_t j = 0; j < N; ++j)
            encodeTo(hB.data() + idxB(k, j) * esB, fillvalWide(j, k, K, 0x5A5A5A5Au), dtB);

    void *dA, *dB, *dD;
    CHECK_HIP(hipMalloc(&dA, hA.size()));
    CHECK_HIP(hipMalloc(&dB, hB.size()));
    CHECK_HIP(hipMalloc(&dD, hD.size()));
    CHECK_HIP(hipMemcpy(dA, hA.data(), hA.size(), hipMemcpyHostToDevice));
    CHECK_HIP(hipMemcpy(dB, hB.data(), hB.size(), hipMemcpyHostToDevice));

    hipStream_t stream;
    CHECK_HIP(hipStreamCreate(&stream));
    hipblasLtHandle_t handle;
    CHECK_HIPBLASLT(hipblasLtCreate(&handle));

    hipblasLtMatrixLayout_t matA, matB, matD;
    CHECK_HIPBLASLT(hipblasLtMatrixLayoutCreate(
        &matA, aType, transA ? K : M, transA ? M : K, transA ? K : M));
    CHECK_HIPBLASLT(hipblasLtMatrixLayoutCreate(
        &matB, bType, transB ? N : K, transB ? K : N, transB ? N : K));
    CHECK_HIPBLASLT(hipblasLtMatrixLayoutCreate(&matD, dType, M, N, M));

    hipblasOperation_t opA = transA ? HIPBLAS_OP_T : HIPBLAS_OP_N;
    hipblasOperation_t opB = transB ? HIPBLAS_OP_T : HIPBLAS_OP_N;
    // Arms: 0 OFF, 1 ON, 2 POL, 3 NUL. Each is its own descriptor.
    const bool            colArm     = arm2Uso != -99;
    const char*           armName[4] = {"OFF", "ON", colArm ? "COL" : "POL", "NUL"};
    const int32_t         armUso[4]  = {0, 1, colArm ? arm2Uso : pol, 0};
    hipblasLtMatmulDesc_t desc[4];
    for(int a = 0; a < 4; ++a)
    {
        CHECK_HIPBLASLT(hipblasLtMatmulDescCreate(&desc[a], HIPBLAS_COMPUTE_32F, HIP_R_32F));
        CHECK_HIPBLASLT(hipblasLtMatmulDescSetAttribute(
            desc[a], HIPBLASLT_MATMUL_DESC_TRANSA, &opA, sizeof(opA)));
        CHECK_HIPBLASLT(hipblasLtMatmulDescSetAttribute(
            desc[a], HIPBLASLT_MATMUL_DESC_TRANSB, &opB, sizeof(opB)));
        hipblasLtEpilogue_t epi = HIPBLASLT_EPILOGUE_DEFAULT;
        CHECK_HIPBLASLT(hipblasLtMatmulDescSetAttribute(
            desc[a], HIPBLASLT_MATMUL_DESC_EPILOGUE, &epi, sizeof(epi)));
        CHECK_HIPBLASLT(hipblasLtMatmulDescSetAttribute(
            desc[a], HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT, &armUso[a], sizeof(int32_t)));
    }
    // alpha = 2^-10 (exact): keeps the wide-fill result inside the f16 range (|sum| can exceed
    // 65504 at alpha=1 and overflow a 16-bit D). Applied to the f32 accumulator, so it cannot
    // change the summation order or the launch configuration.
    const float alpha = 0x1p-10f, beta = 0.0f;

    // ---- heuristic picks under OFF and ON ----------------------------------
    hipblasLtMatmulPreference_t pref;
    CHECK_HIPBLASLT(hipblasLtMatmulPreferenceCreate(&pref));
    uint64_t maxWorkspace = 128ull * 1024 * 1024;
    CHECK_HIPBLASLT(hipblasLtMatmulPreferenceSetAttribute(
        pref, HIPBLASLT_MATMUL_PREF_MAX_WORKSPACE_BYTES, &maxWorkspace, sizeof(maxWorkspace)));
    hipblasLtMatmulHeuristicResult_t heur[3];
    int                              heurIdx[3] = {-1, -1, -1};
    for(int a = 0; a < (colArm ? 3 : 2); ++a)
    {
        int returned = 0;
        CHECK_HIPBLASLT(hipblasLtMatmulAlgoGetHeuristic(
            handle, desc[a], matA, matB, matD, matD, pref, 1, &heur[a], &returned));
        if(returned > 0)
            heurIdx[a] = hipblaslt_ext::getIndexFromAlgo(heur[a].algo);
    }
    printf("HEUR off=%d on=%d same=%d\n", heurIdx[0], heurIdx[1], heurIdx[0] == heurIdx[1]);
    if(colArm) // selection under the fixed arm-2 mode (e.g. uso=2) must equal the OFF pick too
        printf("HEUR2 uso=%d idx=%d same_as_off=%d\n", arm2Uso, heurIdx[2], heurIdx[2] == heurIdx[0]);

    hipblasLtMatmulAlgo_t algo;
    if(wantSolution >= 0)
    {
        std::vector<hipblasLtMatmulHeuristicResult_t> all;
        CHECK_HIPBLASLT(hipblaslt_ext::getAllAlgos(handle,
                                                   hipblaslt_ext::GemmType::HIPBLASLT_GEMM,
                                                   opA,
                                                   opB,
                                                   aType,
                                                   bType,
                                                   dType,
                                                   dType,
                                                   HIPBLAS_COMPUTE_32F,
                                                   all));
        bool found = false;
        for(auto& r : all)
            if(hipblaslt_ext::getIndexFromAlgo(r.algo) == wantSolution)
            {
                algo  = r.algo;
                found = true;
                break;
            }
        if(!found)
        {
            fprintf(stderr, "solution %d not found\n", wantSolution);
            return 1;
        }
    }
    else
    {
        if(heurIdx[0] < 0)
        {
            fprintf(stderr, "no heuristic solution\n");
            return 1;
        }
        algo = heur[0].algo;
    }

    size_t wsMax = 0;
    int    st[4];
    for(int a = 0; a < 4; ++a)
    {
        size_t ws = 0;
        st[a]     = (int)hipblaslt_ext::matmulIsAlgoSupported(
            handle, desc[a], &alpha, matA, matB, &beta, matD, matD, algo, ws);
        wsMax = std::max(wsMax, ws);
    }
    printf("POLICY mt_n_min=%lld N=%lld pol=%d\n", (long long)mtNmin, (long long)N, pol);
    printf("SUPPORTED off=%d on=%d pol=%d nul=%d\n", st[0], st[1], st[2], st[3]);
    const std::string kname = hipblaslt_ext::getKernelNameFromAlgo(handle, algo);
    printf("PIN idx=%d ws=%zu name=%s\n", hipblaslt_ext::getIndexFromAlgo(algo), wsMax, kname.c_str());
    if(st[0] || st[1] || st[2] || st[3])
    {
        printf("ABORT unsupported\n");
        return 1;
    }
    void* dWs = nullptr;
    if(wsMax)
        CHECK_HIP(hipMalloc(&dWs, wsMax));

    auto launchRaw = [&](int a) {
        if(a == 2 && !colArm)
        {
            // POL: decide and set per GEMM, inside whatever region is being timed.
            const int32_t v = policy(N);
            hipblasStatus_t s = hipblasLtMatmulDescSetAttribute(
                desc[2], HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT, &v, sizeof(v));
            if(s != HIPBLAS_STATUS_SUCCESS)
                return s;
        }
        return hipblasLtMatmul(handle, desc[a], &alpha, dA, matA, dB, matB, &beta, dD, matD, dD,
                               matD, &algo, dWs, wsMax, stream);
    };
    auto launch = [&](int a) {
        const hipblasStatus_t s = launchRaw(a);
        if(s != HIPBLAS_STATUS_SUCCESS)
        {
            printf("ABORT launch_failed arm=%d status=%d\n", a, (int)s);
            fflush(stdout);
            exit(1);
        }
        return s;
    };

    // ---- validation: sampled entries vs CPU double reference ---------------
    std::mt19937_64 rng(12345);
    bool            allPass = true;
    for(int a = 0; a < (colArm ? 3 : 2); ++a)
    {
        CHECK_HIP(hipMemset(dD, 0, hD.size()));
        if(launchRaw(a) != HIPBLAS_STATUS_SUCCESS)
        {
            printf("VALID uso=%d launch_failed pass=0\n", armUso[a]);
            allPass = false;
            continue;
        }
        CHECK_HIP(hipStreamSynchronize(stream));
        CHECK_HIP(hipMemcpy(hD.data(), dD, hD.size(), hipMemcpyDeviceToHost));
        double worst = 0;
        bool   pass  = true;
        for(int s = 0; s < 64; ++s)
        {
            const int64_t i = (int64_t)(rng() % (uint64_t)M), j = (int64_t)(rng() % (uint64_t)N);
            double        ref = 0, mag = 0;
            for(int64_t k = 0; k < K; ++k)
            {
                const double p = (double)decodeFrom(hA.data() + idxA(i, k) * esA, dtA)
                                 * (double)decodeFrom(hB.data() + idxB(k, j) * esB, dtB);
                ref += p;
                mag += std::fabs(p);
            }
            ref *= (double)alpha;
            mag *= (double)alpha;
            const double got = decodeFrom(hD.data() + ((size_t)j * M + i) * esD, dtD);
            // f32 accumulation error bound ~ K * 2^-24 * sum|p|, plus output rounding.
            const double outEps = (dtD == Dt::F32) ? 0x1p-23 : (dtD == Dt::F16 ? 0x1p-10 : 0x1p-7);
            const double tol    = 1e-4 * mag + 2.0 * outEps * std::fabs(ref) + 1e-30;
            const double err    = std::fabs(got - ref);
            worst               = std::max(worst, err / (mag + 1e-30));
            if(!(err <= tol))
                pass = false;
        }
        printf("VALID uso=%d maxerr_rel=%.3e pass=%d\n", armUso[a], worst, (int)pass);
        allPass = allPass && pass;
    }
    if(!allPass)
    {
        printf("ABORT validation\n");
        return 1;
    }
    if(probe)
    {
        fflush(stdout);
        printf("PROBE_OFF\n");
        fflush(stdout);
        launch(0);
        CHECK_HIP(hipStreamSynchronize(stream));
        printf("PROBE_ON\n");
        fflush(stdout);
        launch(1);
        CHECK_HIP(hipStreamSynchronize(stream));
        if(colArm)
        {
            printf("PROBE_COL\n");
            fflush(stdout);
            launch(2);
            CHECK_HIP(hipStreamSynchronize(stream));
        }
        printf("DONE\n");
        return 0;
    }

    // ---- calibrate iterations per block ------------------------------------
    hipEvent_t e0, e1;
    CHECK_HIP(hipEventCreate(&e0));
    CHECK_HIP(hipEventCreate(&e1));
    for(int w = 0; w < 5; ++w)
        launch(0);
    CHECK_HIP(hipEventRecord(e0, stream));
    for(int w = 0; w < 5; ++w)
        launch(0);
    CHECK_HIP(hipEventRecord(e1, stream));
    CHECK_HIP(hipEventSynchronize(e1));
    float ms = 0;
    CHECK_HIP(hipEventElapsedTime(&ms, e0, e1));
    const double estUs = ms * 1000.0 / 5.0;
    int iters = (int)std::ceil(blockMs * 1000.0 / std::max(estUs, 0.5));
    iters     = std::max(3, std::min(iters, 5000));
    printf("CAL iters=%d est_us=%.3f\n", iters, estUs);

    const int order[8] = {0, 1, 2, 3, 3, 2, 1, 0};
    for(int r = 0; r < rounds; ++r)
        for(int p = 0; p < 8; ++p)
        {
            const int a = order[p];
            for(int w = 0; w < warm; ++w)
                launch(a);
            CHECK_HIP(hipEventRecord(e0, stream));
            const auto h0 = std::chrono::steady_clock::now();
            for(int it = 0; it < iters; ++it)
                launch(a);
            const auto h1 = std::chrono::steady_clock::now();
            CHECK_HIP(hipEventRecord(e1, stream));
            CHECK_HIP(hipEventSynchronize(e1));
            CHECK_HIP(hipEventElapsedTime(&ms, e0, e1));
            // 5th field: HOST enqueue time per launch. If it approaches the GPU time per launch,
            // the block is host-bound and the GPU time measures the host path, not the kernel.
            printf("BLK %d %d %s %.4f %.4f\n", r, p, armName[a], ms * 1000.0 / iters,
                   std::chrono::duration<double, std::micro>(h1 - h0).count() / iters);
        }
    printf("DONE\n");
    return 0;
}
