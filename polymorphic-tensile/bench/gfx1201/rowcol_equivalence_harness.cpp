// Copyright Advanced Micro Devices, Inc., or its affiliates.
// SPDX-License-Identifier: MIT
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
// Usage:
//   rowcol_equivalence_harness M K N [options]
//     --mode row|col        which clause to test (default row)
//     --dtype f16|bf16      A/B/C/D type (default f16); compute is always HIPBLAS_COMPUTE_32F
//     --layout TN|NN|NT|TT  (transA,transB); TN = PyTorch nn.Linear (default TN)
//     --uso -1|0|1          HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT (default -1 = inherit)
//     --all                 enumerate EVERY algo getAllAlgos returns, not just the heuristic pick
//     --solution IDX        run only the algo whose getIndexFromAlgo() == IDX
//     --max-solutions N     cap on how many admissible algos to run under --all (default 0 = no cap)
//     --repeat R            repeats per algo (default 1)
//     --seed S              fill seed (default 1)
//
// Output is line-oriented, one block per algo:
//   ALGO <index> <distinct> of <total> first_diff=<idx|-1> hash=<hex> name=<kernel>
//   ALGO_REFUSED <index> <reason>     -- matmulIsAlgoSupported() rejected it for this problem
// plus a trailing summary:
//   SUMMARY mode=<row|col> dtype=<..> layout=<..> uso=<..> ran=<n> uniform=<n> nonuniform=<n> refused=<n>
//
// Build: bench/gfx1201/build_rowcol_harness.sh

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

// Deterministic pseudo-random value in roughly [-1, 1].
static float fillval(int64_t a, int64_t b, int64_t c, uint32_t seed)
{
    uint32_t h = seed;
    h ^= (uint32_t)(a * 2654435761u);
    h ^= (uint32_t)(b * 40503u);
    h ^= (uint32_t)(c * 2246822519u);
    h ^= h >> 15;
    h *= 2246822519u;
    h ^= h >> 13;
    return ((float)(h % 20001) - 10000.0f) / 10000.0f;
}

// ---- element encoding ------------------------------------------------------
// Two element types are supported. Both are 2 bytes, so the buffers are sized
// uniformly and only the encode step differs.
enum class Dt
{
    F16,
    BF16
};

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

static uint16_t encode(float v, Dt dt)
{
    return dt == Dt::F16 ? encodeF16(v) : encodeBf16(v);
}

int main(int argc, char** argv)
{
    if(argc < 4)
    {
        fprintf(stderr,
                "usage: %s M K N [--mode row|col] [--dtype f16|bf16] [--layout TN|NN|NT|TT]\n"
                "          [--uso -1|0|1] [--all] [--solution IDX] [--max-solutions N]\n"
                "          [--repeat R] [--seed S]\n",
                argv[0]);
        return 2;
    }
    const int64_t M = atoll(argv[1]);
    const int64_t K = atoll(argv[2]);
    const int64_t N = atoll(argv[3]);

    std::string modeStr = "row", dtypeStr = "f16", layoutStr = "TN";
    int32_t     uso = -1;
    bool        all = false;
    int         wantSolution = -1, maxSolutions = 0, repeat = 1;
    uint32_t    seed = 1;

    for(int i = 4; i < argc; ++i)
    {
        if(!strcmp(argv[i], "--mode") && i + 1 < argc)
            modeStr = argv[++i];
        else if(!strcmp(argv[i], "--dtype") && i + 1 < argc)
            dtypeStr = argv[++i];
        else if(!strcmp(argv[i], "--layout") && i + 1 < argc)
            layoutStr = argv[++i];
        else if(!strcmp(argv[i], "--uso") && i + 1 < argc)
            uso = atoi(argv[++i]);
        else if(!strcmp(argv[i], "--all"))
            all = true;
        else if(!strcmp(argv[i], "--solution") && i + 1 < argc)
            wantSolution = atoi(argv[++i]);
        else if(!strcmp(argv[i], "--max-solutions") && i + 1 < argc)
            maxSolutions = atoi(argv[++i]);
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
    if(!rowMode && modeStr != "col")
    {
        fprintf(stderr, "--mode must be row or col\n");
        return 2;
    }
    const Dt dt = (dtypeStr == "bf16") ? Dt::BF16 : Dt::F16;
    if(dtypeStr != "bf16" && dtypeStr != "f16")
    {
        fprintf(stderr, "--dtype must be f16 or bf16\n");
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
    const hipDataType abType = (dt == Dt::F16) ? HIP_R_16F : HIP_R_16BF;

    // ---- host fills --------------------------------------------------------
    // op(A) is [M,K]; op(B) is [K,N]. Physical storage depends on the transpose:
    //   transA=N -> A is [M,K] col-major ld=M, element (i,k) at k*M+i
    //   transA=T -> A is [K,M] col-major ld=K, element (k,i) at i*K+k
    //   transB=N -> B is [K,N] col-major ld=K, element (k,j) at j*K+k
    //   transB=T -> B is [N,K] col-major ld=N, element (j,k) at k*N+j
    std::vector<uint16_t> hA((size_t)M * (size_t)K), hB((size_t)K * (size_t)N);
    std::vector<uint16_t> hD((size_t)M * (size_t)N, 0);

    // The uniform K-vector that is replicated along the tested axis.
    std::vector<float> uniformVec((size_t)K);
    for(int64_t k = 0; k < K; ++k)
        uniformVec[(size_t)k] = fillval(0, k, K, seed);

    for(int64_t i = 0; i < M; ++i)
        for(int64_t k = 0; k < K; ++k)
        {
            // row mode: EVERY row of op(A) is uniformVec (ignores i entirely).
            const float v = rowMode ? uniformVec[(size_t)k]
                                    : fillval(i, k, K, seed ^ 0xA5A5A5A5u);
            hA[transA ? (size_t)i * (size_t)K + (size_t)k   // [K,M]: (k,i) at i*K+k
                      : (size_t)k * (size_t)M + (size_t)i]  // [M,K]: (i,k) at k*M+i
                = encode(v, dt);
        }

    for(int64_t k = 0; k < K; ++k)
        for(int64_t j = 0; j < N; ++j)
        {
            // col mode: EVERY column of op(B) is uniformVec (ignores j entirely).
            const float v = rowMode ? fillval(j, k, K, seed ^ 0x5A5A5A5Au)
                                    : uniformVec[(size_t)k];
            hB[transB ? (size_t)k * (size_t)N + (size_t)j   // [N,K]: (j,k) at k*N+j
                      : (size_t)j * (size_t)K + (size_t)k]  // [K,N]: (k,j) at j*K+k
                = encode(v, dt);
        }

    void *dA, *dB, *dD;
    CHECK_HIP(hipMalloc(&dA, hA.size() * 2));
    CHECK_HIP(hipMalloc(&dB, hB.size() * 2));
    CHECK_HIP(hipMalloc(&dD, hD.size() * 2));
    CHECK_HIP(hipMemcpy(dA, hA.data(), hA.size() * 2, hipMemcpyHostToDevice));
    CHECK_HIP(hipMemcpy(dB, hB.data(), hB.size() * 2, hipMemcpyHostToDevice));

    hipStream_t stream;
    CHECK_HIP(hipStreamCreate(&stream));
    hipblasLtHandle_t handle;
    CHECK_HIPBLASLT(hipblasLtCreate(&handle));

    hipblasLtMatrixLayout_t matA, matB, matD;
    CHECK_HIPBLASLT(hipblasLtMatrixLayoutCreate(
        &matA, abType, transA ? K : M, transA ? M : K, transA ? K : M));
    CHECK_HIPBLASLT(hipblasLtMatrixLayoutCreate(
        &matB, abType, transB ? N : K, transB ? K : N, transB ? N : K));
    CHECK_HIPBLASLT(hipblasLtMatrixLayoutCreate(&matD, abType, M, N, M));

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

    const float alpha = 1.0f, beta = 0.0f;

    // ---- collect the algos to run -----------------------------------------
    std::vector<hipblasLtMatmulHeuristicResult_t> algos;
    if(all || wantSolution >= 0)
    {
        CHECK_HIPBLASLT(hipblaslt_ext::getAllAlgos(handle,
                                                   hipblaslt_ext::GemmType::HIPBLASLT_GEMM,
                                                   opA,
                                                   opB,
                                                   abType,
                                                   abType,
                                                   abType,
                                                   abType,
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
            CHECK_HIP(hipMemset(dD, 0, hD.size() * 2));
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
            CHECK_HIP(hipMemcpy(hD.data(), dD, hD.size() * 2, hipMemcpyDeviceToHost));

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
                    const uint16_t* colBase = hD.data() + (size_t)j * (size_t)M;
                    for(int64_t i = 0; i < M; ++i)
                    {
                        const unsigned char* p = (const unsigned char*)(colBase + i);
                        uint64_t             s = h[(size_t)i];
                        s ^= p[0];
                        s *= 1099511628211ULL;
                        s ^= p[1];
                        s *= 1099511628211ULL;
                        h[(size_t)i] = s;
                    }
                }
            }
            else
            {
                for(int64_t j = 0; j < N; ++j)
                    h[(size_t)j]
                        = fnv1a(hD.data() + (size_t)j * (size_t)M, (size_t)M * 2);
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

            printf("ALGO %d %zu of %lld first_diff=%lld hash=%016llx name=%s\n",
                   index,
                   uniq.size(),
                   (long long)axisCount,
                   (long long)firstDiff,
                   (unsigned long long)fnv1a(hD.data(), hD.size() * 2),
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

    printf("SUMMARY mode=%s dtype=%s layout=%s uso=%d M=%lld K=%lld N=%lld "
           "ran=%zu uniform=%zu nonuniform=%zu refused=%zu\n",
           modeStr.c_str(),
           dtypeStr.c_str(),
           layoutStr.c_str(),
           uso,
           (long long)M,
           (long long)K,
           (long long)N,
           ran,
           uniform,
           nonuniform,
           refused);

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
