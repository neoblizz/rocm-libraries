// Usage: run.sh verify or run.sh bench (private panel layout; not a general hipBLASLt client).
#include <hip/hip_runtime.h>
#include <hipblaslt/hipblaslt-ext.hpp>
#include <hipblaslt/hipblaslt.h>

#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using Half = _Float16;

static void require(bool condition, const std::string& reason)
{
    if(!condition)
        throw std::runtime_error(reason);
}

static void check(hipError_t status)
{
    if(status != hipSuccess)
        throw std::runtime_error(hipGetErrorString(status));
}

static void check(hipblasStatus_t status)
{
    if(status != HIPBLAS_STATUS_SUCCESS)
        throw std::runtime_error("hipBLASLt status " + std::to_string(status));
}

struct Buffer
{
    void* raw = nullptr;
    Half* data;

    explicit Buffer(size_t elements)
    {
        constexpr uintptr_t alignment = 8192;
        check(hipMalloc(&raw, elements * sizeof(Half) + alignment));
        data = reinterpret_cast<Half*>((reinterpret_cast<uintptr_t>(raw) + alignment - 1)
                                       & ~(alignment - 1));
    }

    Buffer(const Buffer&) = delete;
    Buffer& operator=(const Buffer&) = delete;
    ~Buffer() { (void)hipFree(raw); }
};

static Half sample(uint32_t index, uint32_t inner, uint32_t seed)
{
    uint32_t hash = seed ^ (index * 2654435761u) ^ (inner * 40503u);
    hash ^= hash >> 15;
    hash *= 2246822519u;
    hash ^= hash >> 13;
    return Half((float(hash % 20001) - 10000.0f) / 10000.0f);
}

static bool different(Half left, Half right)
{
    return std::memcmp(&left, &right, sizeof(Half)) != 0;
}

static int run(int argc, char** argv)
{
    require(argc == 11, "use run.sh");
    const std::string action = argv[1], arm = argv[2], symbol = argv[9];
    const int rows = std::stoi(argv[3]), tokens = std::stoi(argv[4]), depth = std::stoi(argv[5]);
    const int height = std::stoi(argv[6]), index = std::stoi(argv[7]), gap = std::stoi(argv[8]);
    const bool panel = arm == "panel";
    require(panel || arm == "off" || arm == "on", "unknown arm");
    require(action == "verify" || action == "bench", "unknown action");
    require((rows == 4096 || rows == 14336) && (tokens == 128 || tokens == 512)
                && (depth == 4096 || depth == 14336) && (height == 64 || height == 256)
                && gap == 256 && rows % height == 0,
            "unsupported panel geometry");
    const char* library = std::getenv("HIPBLASLT_TENSILE_LIBPATH");
    require(library && std::string(library).ends_with(panel ? "/panel/library/gfx1201" : "/release/Tensile/library/gfx1201"),
            "layout does not match library");

    hipDeviceProp_t props;
    check(hipGetDeviceProperties(&props, 0));
    int runtime = 0, driver = 0;
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    int units = 0;
    check(hipDeviceGetAttribute(&units, hipDeviceAttributePhysicalMultiProcessorCount, 0));
    require(std::string(props.gcnArchName).starts_with("gfx1201") && units == 32
                && std::string(props.name).find("RX 9070 XT") != std::string::npos,
            "unexpected GPU: " + std::string(props.gcnArchName) + " units=" + std::to_string(units));
    hipStream_t stream;
    check(hipStreamCreate(&stream));
    hipblasLtHandle_t handle;
    check(hipblasLtCreate(&handle));
    hipblasLtMatrixLayout_t weights, activations, output;
    check(hipblasLtMatrixLayoutCreate(&weights, HIP_R_16F, depth, rows, depth));
    check(hipblasLtMatrixLayoutCreate(&activations, HIP_R_16F, depth, tokens, depth));
    check(hipblasLtMatrixLayoutCreate(&output, HIP_R_16F, rows, tokens, rows));
    hipblasLtMatmulDesc_t operation;
    check(hipblasLtMatmulDescCreate(&operation, HIPBLAS_COMPUTE_32F, HIP_R_32F));
    hipblasOperation_t transpose = HIPBLAS_OP_T, normal = HIPBLAS_OP_N;
    check(hipblasLtMatmulDescSetAttribute(operation, HIPBLASLT_MATMUL_DESC_TRANSA, &transpose, sizeof(transpose)));
    check(hipblasLtMatmulDescSetAttribute(operation, HIPBLASLT_MATMUL_DESC_TRANSB, &normal, sizeof(normal)));
    int32_t uso = arm != "on";
    check(hipblasLtMatmulDescSetAttribute(
        operation, HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT, &uso, sizeof(uso)));
    hipblasLtMatmulPreference_t preference;
    check(hipblasLtMatmulPreferenceCreate(&preference));
    uint64_t budget = 128ull << 20;
    check(hipblasLtMatmulPreferenceSetAttribute(
        preference, HIPBLASLT_MATMUL_PREF_MAX_WORKSPACE_BYTES, &budget, sizeof(budget)));
    hipblasLtMatmulHeuristicResult_t result;
    int returned = 0;
    check(hipblasLtMatmulAlgoGetHeuristic(handle, operation, weights, activations, output, output,
                                          preference, 1, &result, &returned));
    require(returned == 1, "no incumbent");
    const int selected = hipblaslt_ext::getIndexFromAlgo(result.algo);
    require(selected == index, "incumbent mismatch: " + std::to_string(selected));
    const float alpha = 1.0f, beta = 0.0f;
    size_t workspace = 0;
    check(hipblaslt_ext::matmulIsAlgoSupported(handle, operation, &alpha, weights, activations,
                                               &beta, output, output, result.algo, workspace));
    require(hipblaslt_ext::getKernelNameFromAlgo(handle, result.algo) == symbol, "symbol mismatch");
    require(workspace == 0, "unexpected workspace");

    const size_t padding = gap / sizeof(Half);
    const size_t weightSize = size_t(rows) * depth + (rows / height - 1) * padding;
    const size_t outputSize = size_t(rows) * tokens;
    std::vector<Half> hostA(weightSize), hostB(size_t(tokens) * depth), hostD(outputSize);
    Buffer deviceA(weightSize), deviceB(hostB.size()), deviceD(outputSize);
    auto launch = [&] {
        check(hipblasLtMatmul(handle, operation, &alpha, deviceA.data, weights, deviceB.data,
                              activations, &beta, deviceD.data, output, deviceD.data, output,
                              &result.algo, nullptr, 0, stream));
    };
    std::cout << "CONFIG arm=" << arm << " solution=" << selected << " uso=" << uso
              << " gpu=" << props.gcnArchName << " units=" << units << " reported=" << props.multiProcessorCount
              << " lds=" << props.sharedMemPerMultiprocessor << " runtime=" << runtime
              << " driver=" << driver << " maxClockKHz=" << props.clockRate << '\n';
    std::ofstream dump;
    if(action == "verify")
        dump.open(argv[10], std::ios::binary);
    for(const std::string mode : {"integer", "row", "col", "general"})
    {
        if(action == "bench" && mode != "general")
            continue;
        std::memset(hostA.data(), 0xff, weightSize * sizeof(Half));
        std::vector<std::array<int, 9>> partial(rows);
        for(int row = 0; row < rows; ++row)
        {
            size_t base = size_t(row) * depth + (panel ? (row / height) * padding : 0);
            for(int inner = 0; inner < depth; ++inner)
            {
                Half value = sample(mode == "row" ? 0 : row, inner, 0xa5a5a5a5);
                if(mode == "integer")
                {
                    int sign = value < 0 ? -1 : 1;
                    partial[row][inner % 9] += sign;
                    value = Half(sign);
                }
                hostA[base + inner] = value;
            }
        }
        for(int column = 0; column < tokens; ++column)
            for(int inner = 0; inner < depth; ++inner)
                hostB[size_t(column) * depth + inner] = mode == "integer"
                    ? Half((column >> (inner % 9)) & 1 ? 1 : -1)
                    : sample(mode == "col" ? 0 : column, inner, 0x5a5a5a5a);
        check(hipMemcpy(deviceA.data, hostA.data(), weightSize * sizeof(Half), hipMemcpyHostToDevice));
        check(hipMemcpy(deviceB.data, hostB.data(), hostB.size() * sizeof(Half), hipMemcpyHostToDevice));
        check(hipMemset(deviceD.data, 0xff, outputSize * sizeof(Half)));
        if(action == "bench")
            break;
        launch();
        check(hipStreamSynchronize(stream));
        check(hipMemcpy(hostD.data(), deviceD.data, outputSize * sizeof(Half), hipMemcpyDeviceToHost));
        size_t mismatches = 0;
        for(int column = 0; column < tokens; ++column)
            for(int row = 0; row < rows; ++row)
            {
                const Half actual = hostD[size_t(column) * rows + row];
                require(__builtin_isfinite(float(actual)), "nonfinite output");
                if(mode == "integer")
                {
                    int expected = 0;
                    for(int bit = 0; bit < 9; ++bit)
                        expected += ((column >> bit) & 1 ? 1 : -1) * partial[row][bit];
                    mismatches += different(actual, Half(expected));
                }
                if(mode == "row")
                    mismatches += different(actual, hostD[size_t(column) * rows]);
                if(mode == "col")
                    mismatches += different(actual, hostD[row]);
            }
        dump.write(reinterpret_cast<const char*>(hostD.data()), outputSize * sizeof(Half));
        require(dump.good(), "cannot save output");
        std::cout << "CHECK mode=" << mode << " mismatches=" << mismatches << '\n';
        require(mismatches == 0 || (arm == "on" && (mode == "row" || mode == "col")), "incorrect output");
    }

    if(action == "bench")
    {
        hipEvent_t start, finish;
        check(hipEventCreate(&start));
        check(hipEventCreate(&finish));
        check(hipDeviceSynchronize());
        std::cout << "READY" << std::endl;
        int iterations;
        while(std::cin >> iterations && iterations > 0)
        {
            for(int warm = 0; warm < 24; ++warm)
                launch();
            check(hipEventRecord(start, stream));
            for(int iteration = 0; iteration < iterations; ++iteration)
                launch();
            check(hipEventRecord(finish, stream));
            check(hipEventSynchronize(finish));
            float elapsed;
            check(hipEventElapsedTime(&elapsed, start, finish));
            std::cout << "TIME " << 1000.0 * elapsed / iterations << std::endl;
        }
        check(hipEventDestroy(start));
        check(hipEventDestroy(finish));
    }
    check(hipblasLtMatmulPreferenceDestroy(preference));
    check(hipblasLtMatmulDescDestroy(operation));
    check(hipblasLtMatrixLayoutDestroy(weights));
    check(hipblasLtMatrixLayoutDestroy(activations));
    check(hipblasLtMatrixLayoutDestroy(output));
    check(hipblasLtDestroy(handle));
    check(hipStreamDestroy(stream));
    return 0;
}

int main(int argc, char** argv)
{
    try
    {
        return run(argc, argv);
    }
    catch(const std::exception& error)
    {
        std::cerr << "ERROR: " << error.what() << std::endl;
        return 1;
    }
}
