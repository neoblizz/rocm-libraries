// Copyright Advanced Micro Devices, Inc., or its affiliates.
// SPDX-License-Identifier: MIT
//
// GATE VARIANT (session uso-fp8-r2): a copy of rowcol_equivalence_harness.cpp with two additions,
// kept in a separate file so the shared round-1 harness (also edited on pt/uso-column-mode) is
// untouched:  --alpha A  (default 1; use 2^-10 to match uso_timing_harness and keep a 16-bit D
// finite -- reviewer round 4: at alpha=1 the wide fill overflows f16 on pin 10132), and a
// NONFINITE <index> <count> line per launch, so Inf/NaN outputs (whose identical bit patterns
// could mask a difference) are counted instead of hashed silently.
//
// Row/column equivalence harness for the `uso` session (notes/uniform-summation-order.md, Q2/Q3).
//
// WHAT IT TESTS -- the two halves of the documented USO contract
// (library/include/hipblaslt/hipblaslt.h:442), stated in hipBLASLt-native terms:
//
//   D = alpha * op(A) * op(B),  op(A) is [M,K], op(B) is [K,N], D is [M,N] COLUMN-MAJOR ld=M.
//
//   --mode row : every ROW of op(A) is filled with one identical K-vector, so all M rows of D
//                are the same mathematical product and any bitwise difference between rows of D
//                is purely summation order. Row i of D is STRIDED: d[j*M + i], j = 0..N-1.
//   --mode col : every COLUMN of op(B) is filled with one identical K-vector, so all N columns
//                of D are the same product. Column j of D is CONTIGUOUS: d[j*M .. j*M+M-1].
//
// NOTE ON PRIOR WORK. bench/gfx1201/row_uniformity_harness.cpp fills every row of the PyTorch
// activation matrix X and compares contiguous M-blocks of D. In the TN mapping it uses, X is the
// hipBLASLt *B* operand and those blocks are hipBLASLt *columns* of D -- so despite its name it
// measures the COLUMN clause above, in hipBLASLt terms. This harness states the axis explicitly
// so the two clauses cannot be confused. See notes/uniform-summation-order.md Q2.
//
// FP8/BF8 (session uso-fp8). A, B and D may each carry a different type, which is how the
// shipped gfx1201 fp8 logic is actually parameterised -- see tools/logic_dtype_map.py and
// data/logic_dtype_map_gfx1201.csv. The mixed-input kernels (`F8B8*` = A fp8 / B bf8,
// `B8F8*` = A bf8 / B fp8) are reached by setting --a-type and --b-type separately; the host
// derives the combined Tensile computeInputType from the (a_type, b_type) pair at
// library/src/amd_detail/rocblaslt/src/tensile_host.cpp:853-861, and the solution predicate
// splits it back into halves at tensilelite/include/Tensile/ContractionProblemPredicates.hpp:1500-1516.
// fp8 here always means the OCP encodings (E4M3 / E5M2), which is what gfx1201 ships; the FNUZ
// substitution in clients/bench/src/client.cpp:112-117 is gfx942-only.
//
// Usage:
//   rowcol_equivalence_harness M K N [options]
//     --mode row|col        which clause to test (default row)
//     --dtype T             shorthand: sets A, B and D all to T (default f16)
//     --a-type T            A operand type   } T in f16|bf16|f8|bf8|f32
//     --b-type T            B operand type   } fp8 types are OCP: f8 = E4M3, bf8 = E5M2
//     --d-type T            C/D type         }
//     --layout TN|NN|NT|TT  (transA,transB); TN = PyTorch nn.Linear (default TN)
//     --uso -1|0|1          HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT (default -1 = inherit)
//     --all                 enumerate EVERY algo getAllAlgos returns, not just the heuristic pick
//     --solution IDX        run only the algo whose getIndexFromAlgo() == IDX
//     --max-solutions N     cap on how many admissible algos to run under --all (default 0 = no cap)
//     --repeat R            repeats per algo (default 1)
//     --audit-columns       report solution UID and exact differing columns on each repetition
//     --seed S              fill seed (default 1)
//
// Output is line-oriented, one block per algo:
//   ALGO <index> <distinct> of <total> first_diff=<idx|-1> hash=<hex> name=<kernel>
//   ALGO_REFUSED <index> <reason>     -- matmulIsAlgoSupported() rejected it for this problem
// plus a trailing summary:
//   SUMMARY mode=<row|col> dtype=<a>/<b>/<d> layout=<..> uso=<..> ran=<n> uniform=<n> ... alpha=<A>
//   (alpha= appended in the correction round so a gate log certifies its own scale)
//           nonuniform=<n> refused=<n>
//
// Build: bench/gfx1201/build_rowcol_harness.sh

#include <hip/hip_runtime.h>
#include <hipblaslt/hipblaslt.h>
#include <hipblaslt/hipblaslt-ext.hpp>

#include <algorithm>
#include <cmath>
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
// the products span few enough binades that a K-long f32 accumulation is EXACT, so every
// summation order gives bitwise identical output and the stagger cannot be seen -- measured
// here as 40/40 solutions uniform on both axes, all with the same whole-matrix hash, and
// reproduced on CPU (200 random summation orders of a K=2048 E4M3 dot product give 1 distinct
// f32 result; the same test on E5M2 gives 4). That is a property of the *data*, not a guarantee
// from the library.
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

int main(int argc, char** argv)
{
    if(argc < 4)
    {
        fprintf(stderr,
                "usage: %s M K N [--mode row|col] [--dtype T] [--a-type T] [--b-type T]\n"
                "          [--d-type T] [--layout TN|NN|NT|TT]\n"
                "          [--uso -1|0|1] [--all] [--solution IDX] [--max-solutions N]\n"
                "          [--repeat R] [--seed S] [--fill narrow|wide]\n"
                "       T in f16|bf16|f8|bf8|f32 (f8 = OCP E4M3, bf8 = OCP E5M2)\n",
                argv[0]);
        return 2;
    }
    const int64_t M = atoll(argv[1]);
    const int64_t K = atoll(argv[2]);
    const int64_t N = atoll(argv[3]);

    std::string modeStr = "row", dtypeStr = "f16", layoutStr = "TN";
    std::string aTypeStr, bTypeStr, dTypeStr, fillStr = "narrow";
    int32_t     uso = -1;
    bool        all = false, auditColumns = false;
    int         wantSolution = -1, maxSolutions = 0, repeat = 1;
    float       alphaArg = 1.0f;
    uint32_t    seed = 1;

    for(int i = 4; i < argc; ++i)
    {
        if(!strcmp(argv[i], "--mode") && i + 1 < argc)
            modeStr = argv[++i];
        else if(!strcmp(argv[i], "--dtype") && i + 1 < argc)
            dtypeStr = argv[++i];
        else if(!strcmp(argv[i], "--a-type") && i + 1 < argc)
            aTypeStr = argv[++i];
        else if(!strcmp(argv[i], "--b-type") && i + 1 < argc)
            bTypeStr = argv[++i];
        else if(!strcmp(argv[i], "--d-type") && i + 1 < argc)
            dTypeStr = argv[++i];
        else if(!strcmp(argv[i], "--fill") && i + 1 < argc)
            fillStr = argv[++i];
        else if(!strcmp(argv[i], "--layout") && i + 1 < argc)
            layoutStr = argv[++i];
        else if(!strcmp(argv[i], "--uso") && i + 1 < argc)
            uso = atoi(argv[++i]);
        else if(!strcmp(argv[i], "--all"))
            all = true;
        else if(!strcmp(argv[i], "--audit-columns"))
            auditColumns = true;
        else if(!strcmp(argv[i], "--solution") && i + 1 < argc)
            wantSolution = atoi(argv[++i]);
        else if(!strcmp(argv[i], "--max-solutions") && i + 1 < argc)
            maxSolutions = atoi(argv[++i]);
        else if(!strcmp(argv[i], "--alpha") && i + 1 < argc)
            alphaArg = (float)atof(argv[++i]);
        else if(!strcmp(argv[i], "--repeat") && i + 1 < argc)
            repeat = atoi(argv[++i]);
        else if(!strcmp(argv[i], "--seed") && i + 1 < argc)
            seed = (uint32_t)atoi(argv[++i]);
        else
        {
            fprintf(stderr, "unknown arg: %s\n", argv[i]);
            return 2;
        }
    }

    const bool rowMode = (modeStr == "row");
    if(auditColumns && (modeStr != "col" || N < 2))
    {
        fprintf(stderr, "--audit-columns requires --mode col and at least two columns\n");
        return 2;
    }
    if(!rowMode && modeStr != "col")
    {
        fprintf(stderr, "--mode must be row or col\n");
        return 2;
    }
    if(fillStr != "narrow" && fillStr != "wide")
    {
        fprintf(stderr, "--fill must be narrow or wide\n");
        return 2;
    }
    const Fill fill = (fillStr == "wide") ? Fill::WIDE : Fill::NARROW;

    // --dtype is the shorthand that sets all three; --a-type/--b-type/--d-type override it.
    Dt dtA, dtB, dtD;
    if(!parseDt(dtypeStr, dtA))
    {
        fprintf(stderr, "--dtype must be one of f16 bf16 f8 bf8 f32\n");
        return 2;
    }
    dtB = dtD = dtA;
    if(!aTypeStr.empty() && !parseDt(aTypeStr, dtA))
    {
        fprintf(stderr, "bad --a-type %s\n", aTypeStr.c_str());
        return 2;
    }
    if(!bTypeStr.empty() && !parseDt(bTypeStr, dtB))
    {
        fprintf(stderr, "bad --b-type %s\n", bTypeStr.c_str());
        return 2;
    }
    if(!dTypeStr.empty() && !parseDt(dTypeStr, dtD))
    {
        fprintf(stderr, "bad --d-type %s\n", dTypeStr.c_str());
        return 2;
    }
    if(layoutStr.size() != 2 || (layoutStr[0] != 'T' && layoutStr[0] != 'N')
       || (layoutStr[1] != 'T' && layoutStr[1] != 'N'))
    {
        fprintf(stderr, "--layout must be one of TN NN NT TT\n");
        return 2;
    }
    const bool transA = layoutStr[0] == 'T';
    const bool transB = layoutStr[1] == 'T';
    const hipDataType aType = hipType(dtA), bType = hipType(dtB), dType = hipType(dtD);
    const size_t      esA = elemSize(dtA), esB = elemSize(dtB), esD = elemSize(dtD);

    // ---- host fills --------------------------------------------------------
    // op(A) is [M,K]; op(B) is [K,N]. Physical storage depends on the transpose:
    //   transA=N -> A is [M,K] col-major ld=M, element (i,k) at k*M+i
    //   transA=T -> A is [K,M] col-major ld=K, element (k,i) at i*K+k
    //   transB=N -> B is [K,N] col-major ld=K, element (k,j) at j*K+k
    //   transB=T -> B is [N,K] col-major ld=N, element (j,k) at k*N+j
    const size_t             nA = (size_t)M * (size_t)K, nB = (size_t)K * (size_t)N;
    const size_t             nD = (size_t)M * (size_t)N;
    std::vector<uint8_t>     hA(nA * esA), hB(nB * esB), hD(nD * esD, 0);

    // The uniform K-vector that is replicated along the tested axis.
    std::vector<float> uniformVec((size_t)K);
    for(int64_t k = 0; k < K; ++k)
        uniformVec[(size_t)k] = fillvalFor(fill, 0, k, K, seed);

    for(int64_t i = 0; i < M; ++i)
        for(int64_t k = 0; k < K; ++k)
        {
            // row mode: EVERY row of op(A) is uniformVec (ignores i entirely).
            const float  v   = rowMode ? uniformVec[(size_t)k]
                                       : fillvalFor(fill, i, k, K, seed ^ 0xA5A5A5A5u);
            const size_t idx = transA ? (size_t)i * (size_t)K + (size_t)k   // [K,M]: (k,i) at i*K+k
                                      : (size_t)k * (size_t)M + (size_t)i;  // [M,K]: (i,k) at k*M+i
            encodeTo(hA.data() + idx * esA, v, dtA);
        }

    for(int64_t k = 0; k < K; ++k)
        for(int64_t j = 0; j < N; ++j)
        {
            // col mode: EVERY column of op(B) is uniformVec (ignores j entirely).
            const float  v   = rowMode ? fillvalFor(fill, j, k, K, seed ^ 0x5A5A5A5Au)
                                       : uniformVec[(size_t)k];
            const size_t idx = transB ? (size_t)k * (size_t)N + (size_t)j   // [N,K]: (j,k) at k*N+j
                                      : (size_t)j * (size_t)K + (size_t)k;  // [K,N]: (k,j) at j*K+k
            encodeTo(hB.data() + idx * esB, v, dtB);
        }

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

    hipblasLtMatmulDesc_t matmul;
    CHECK_HIPBLASLT(hipblasLtMatmulDescCreate(&matmul, HIPBLAS_COMPUTE_32F, HIP_R_32F));
    hipblasOperation_t opA = transA ? HIPBLAS_OP_T : HIPBLAS_OP_N;
    hipblasOperation_t opB = transB ? HIPBLAS_OP_T : HIPBLAS_OP_N;
    CHECK_HIPBLASLT(
        hipblasLtMatmulDescSetAttribute(matmul, HIPBLASLT_MATMUL_DESC_TRANSA, &opA, sizeof(opA)));
    CHECK_HIPBLASLT(
        hipblasLtMatmulDescSetAttribute(matmul, HIPBLASLT_MATMUL_DESC_TRANSB, &opB, sizeof(opB)));
    hipblasLtEpilogue_t epilogue = HIPBLASLT_EPILOGUE_DEFAULT;
    CHECK_HIPBLASLT(hipblasLtMatmulDescSetAttribute(
        matmul, HIPBLASLT_MATMUL_DESC_EPILOGUE, &epilogue, sizeof(epilogue)));
    // The mode under test. -1 means "inherit the handle", which is the library default path.
    CHECK_HIPBLASLT(hipblasLtMatmulDescSetAttribute(
        matmul, HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT, &uso, sizeof(uso)));

    const float alpha = alphaArg, beta = 0.0f;

    // ---- collect the algos to run -----------------------------------------
    std::vector<hipblasLtMatmulHeuristicResult_t> algos;
    if(all || wantSolution >= 0)
    {
        CHECK_HIPBLASLT(hipblaslt_ext::getAllAlgos(handle,
                                                   hipblaslt_ext::GemmType::HIPBLASLT_GEMM,
                                                   opA,
                                                   opB,
                                                   aType,
                                                   bType,
                                                   dType,
                                                   dType,
                                                   HIPBLAS_COMPUTE_32F,
                                                   algos));
    }
    else
    {
        hipblasLtMatmulPreference_t pref;
        CHECK_HIPBLASLT(hipblasLtMatmulPreferenceCreate(&pref));
        uint64_t maxWorkspace = 128ull * 1024 * 1024;
        CHECK_HIPBLASLT(hipblasLtMatmulPreferenceSetAttribute(
            pref, HIPBLASLT_MATMUL_PREF_MAX_WORKSPACE_BYTES, &maxWorkspace, sizeof(maxWorkspace)));
        algos.resize(1);
        int returned = 0;
        CHECK_HIPBLASLT(hipblasLtMatmulAlgoGetHeuristic(
            handle, matmul, matA, matB, matD, matD, pref, 1, algos.data(), &returned));
        algos.resize(returned);
        CHECK_HIPBLASLT(hipblasLtMatmulPreferenceDestroy(pref));
        if(returned == 0)
        {
            fprintf(stderr,
                    "no heuristic solution for M=%lld K=%lld N=%lld\n",
                    (long long)M,
                    (long long)K,
                    (long long)N);
            return 1;
        }
    }

    const int64_t axisCount  = rowMode ? M : N; // how many D rows / columns to compare
    const int64_t axisStride = rowMode ? 1 : M; // elements between consecutive entries of one
                                                // row (stride M between columns) -- see below

    size_t ran = 0, uniform = 0, nonuniform = 0, refused = 0;
    void*  dWorkspace   = nullptr;
    size_t allocatedWs  = 0;

    for(auto& result : algos)
    {
        const int index = hipblaslt_ext::getIndexFromAlgo(result.algo);
        if(wantSolution >= 0 && index != wantSolution)
            continue;

        // This is where the USO selection gate runs: with the mode on,
        // matmulIsAlgoSupported() applies uniformSummationOrderSupported() and
        // refuses the algos the library would never pick under USO.
        size_t                ws     = 0;
        const hipblasStatus_t status = hipblaslt_ext::matmulIsAlgoSupported(
            handle, matmul, &alpha, matA, matB, &beta, matD, matD, result.algo, ws);
        if(status != HIPBLAS_STATUS_SUCCESS)
        {
            ++refused;
            printf("ALGO_REFUSED %d status=%d\n", index, (int)status);
            continue;
        }

        if(ws > allocatedWs)
        {
            if(dWorkspace)
                CHECK_HIP(hipFree(dWorkspace));
            CHECK_HIP(hipMalloc(&dWorkspace, ws));
            allocatedWs = ws;
        }

        const std::string kernel = hipblaslt_ext::getKernelNameFromAlgo(handle, result.algo);

        for(int r = 0; r < repeat; ++r)
        {
            CHECK_HIP(hipMemset(dD, 0, hD.size()));
            const hipblasStatus_t mm = hipblasLtMatmul(handle,
                                                       matmul,
                                                       &alpha,
                                                       dA,
                                                       matA,
                                                       dB,
                                                       matB,
                                                       &beta,
                                                       dD,
                                                       matD,
                                                       dD,
                                                       matD,
                                                       &result.algo,
                                                       dWorkspace,
                                                       allocatedWs,
                                                       stream);
            if(mm != HIPBLAS_STATUS_SUCCESS)
            {
                // Under USO the launch gate can still refuse; report it rather than aborting.
                ++refused;
                printf("ALGO_REFUSED %d launch_status=%d\n", index, (int)mm);
                break;
            }
            CHECK_HIP(hipStreamSynchronize(stream));
            CHECK_HIP(hipMemcpy(hD.data(), dD, hD.size(), hipMemcpyDeviceToHost));

            if(auditColumns)
            {
                const auto   uid   = hipblaslt_ext::getUidFromAlgo(handle, result.algo);
                const size_t bytes = static_cast<size_t>(M) * esD;
                size_t       unequal = 0;
                for(int64_t column = 1; column < N; ++column)
                    if(std::memcmp(hD.data(), hD.data() + column * bytes, bytes) != 0)
                        ++unequal;
                printf("COLUMNS index=%d uid=%llu repeat=%d unequal=%zu\n",
                       index,
                       static_cast<unsigned long long>(uid),
                       r + 1,
                       unequal);
            }

            // Hash each row (strided) or column (contiguous) of the column-major [M,N] D.
            std::vector<uint64_t> h((size_t)axisCount);
            if(rowMode)
            {
                // Row i of the column-major D is d[j*M + i] for j = 0..N-1 -- strided, so a
                // per-row gather would read the whole buffer M times with no locality. Instead
                // keep M running FNV-1a states and advance all of them while scanning D once in
                // its natural (contiguous) order. FNV-1a is a left fold over bytes, so feeding
                // row i's elements in increasing j is exactly the same hash the gather produced.
                std::fill(h.begin(), h.end(), 1469598103934665603ULL);
                for(int64_t j = 0; j < N; ++j)
                {
                    const uint8_t* colBase = hD.data() + (size_t)j * (size_t)M * esD;
                    for(int64_t i = 0; i < M; ++i)
                    {
                        const unsigned char* p = colBase + (size_t)i * esD;
                        uint64_t             s = h[(size_t)i];
                        for(size_t b = 0; b < esD; ++b)
                        {
                            s ^= p[b];
                            s *= 1099511628211ULL;
                        }
                        h[(size_t)i] = s;
                    }
                }
            }
            else
            {
                for(int64_t j = 0; j < N; ++j)
                    h[(size_t)j] = fnv1a(hD.data() + (size_t)j * (size_t)M * esD,
                                         (size_t)M * esD);
            }
            (void)axisStride;

            int64_t firstDiff = -1;
            for(int64_t i = 1; i < axisCount; ++i)
                if(h[(size_t)i] != h[0])
                {
                    firstDiff = i;
                    break;
                }
            std::vector<uint64_t> uniq(h);
            std::sort(uniq.begin(), uniq.end());
            uniq.erase(std::unique(uniq.begin(), uniq.end()), uniq.end());

            {
                size_t nonfinite = 0;
                for(size_t e = 0; e < nD; ++e)
                {
                    float v = 0.f;
                    if(dtD == Dt::F32)
                        std::memcpy(&v, hD.data() + e * 4, 4);
                    else if(dtD == Dt::F16)
                    {
                        _Float16 x;
                        std::memcpy(&x, hD.data() + e * 2, 2);
                        v = (float)x;
                    }
                    else if(dtD == Dt::BF16)
                    {
                        uint32_t b = (uint32_t)(*(const uint16_t*)(hD.data() + e * 2)) << 16;
                        std::memcpy(&v, &b, 4);
                    }
                    if(!std::isfinite(v))
                        ++nonfinite;
                }
                printf("NONFINITE %d %zu\n", index, nonfinite);
            }
            printf("ALGO %d %zu of %lld first_diff=%lld hash=%016llx name=%s\n",
                   index,
                   uniq.size(),
                   (long long)axisCount,
                   (long long)firstDiff,
                   (unsigned long long)fnv1a(hD.data(), hD.size()),
                   kernel.c_str());
            fflush(stdout);

            if(r == 0)
            {
                ++ran;
                if(uniq.size() == 1)
                    ++uniform;
                else
                    ++nonuniform;
            }
        }

        if(maxSolutions > 0 && (int)ran >= maxSolutions)
            break;
    }

    printf("SUMMARY mode=%s dtype=%s/%s/%s layout=%s uso=%d fill=%s M=%lld K=%lld N=%lld "
           "ran=%zu uniform=%zu nonuniform=%zu refused=%zu alpha=%.10g\n",
           modeStr.c_str(),
           dtName(dtA),
           dtName(dtB),
           dtName(dtD),
           layoutStr.c_str(),
           uso,
           fillStr.c_str(),
           (long long)M,
           (long long)K,
           (long long)N,
           ran,
           uniform,
           nonuniform,
           refused,
           (double)alphaArg);

    if(dWorkspace)
        CHECK_HIP(hipFree(dWorkspace));
    CHECK_HIPBLASLT(hipblasLtMatrixLayoutDestroy(matA));
    CHECK_HIPBLASLT(hipblasLtMatrixLayoutDestroy(matB));
    CHECK_HIPBLASLT(hipblasLtMatrixLayoutDestroy(matD));
    CHECK_HIPBLASLT(hipblasLtMatmulDescDestroy(matmul));
    CHECK_HIP(hipFree(dA));
    CHECK_HIP(hipFree(dB));
    CHECK_HIP(hipFree(dD));
    CHECK_HIP(hipStreamDestroy(stream));
    CHECK_HIPBLASLT(hipblasLtDestroy(handle));
    return 0;
}
