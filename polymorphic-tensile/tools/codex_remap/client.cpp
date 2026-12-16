// Usage: run.sh verify|bench or {paired,strip}.sh verify|bench|cost (private layouts only).
#include <hip/hip_runtime.h>
#include <hipblaslt/hipblaslt-ext.hpp>
#include <hipblaslt/hipblaslt.h>

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iomanip>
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

static std::vector<std::array<int, 9>> fillInputs(const std::string& mode, int rows, int tokens,
                                                   int depth, std::vector<Half>& weights,
                                                   std::vector<Half>& activations)
{
    std::vector<std::array<int, 9>> partial(rows);
    for(int row = 0; row < rows; ++row)
        for(int inner = 0; inner < depth; ++inner)
        {
            Half value = sample(mode == "row" ? 0 : row, inner, 0xa5a5a5a5);
            if(mode == "integer")
            {
                int sign = value < 0 ? -1 : 1;
                partial[row][inner % 9] += sign;
                value = Half(sign);
            }
            weights[size_t(row) * depth + inner] = value;
        }
    for(int column = 0; column < tokens; ++column)
        for(int inner = 0; inner < depth; ++inner)
            activations[size_t(column) * depth + inner] = mode == "integer"
                ? Half((column >> (inner % 9)) & 1 ? 1 : -1)
                : sample(mode == "col" ? 0 : column, inner, 0x5a5a5a5a);
    return partial;
}

static __global__ void copyPanels(const uint4* source, uint4* destination, unsigned int width,
                                  unsigned int pitch)
{
    unsigned int offset = blockIdx.x * blockDim.x + threadIdx.x;
    destination[blockIdx.y * pitch + offset] = source[blockIdx.y * width + offset];
}

static __global__ void copyStrips(const uint4* source, uint4* destination, unsigned int height,
                                  unsigned int rowPitch, unsigned int step, unsigned int panelPitch)
{
    const unsigned int offset = blockIdx.x * blockDim.x + threadIdx.x;
    const unsigned int row = blockIdx.z * height + offset / step;
    destination[blockIdx.z * panelPitch + blockIdx.y * height * step + offset]
        = source[row * rowPitch + blockIdx.y * step + offset % step];
}

struct Packing
{
    int panels;
    size_t width, padding;
    Buffer& dense;
    Buffer& packed;
    size_t height = 0, unroll = 0;

    size_t extent() const { return panels * width + (panels - 1) * padding; }

    void host(const Half* source, Half* destination) const
    {
        for(int panel = 0; panel < panels; ++panel)
        {
            auto* output = destination + panel * (width + padding);
            const auto* input = source + panel * width;
            if(!unroll)
            {
                std::memcpy(output, input, width * sizeof(Half));
                continue;
            }
            const size_t depth = width / height;
            for(size_t inner = 0; inner < depth; inner += unroll)
                for(size_t row = 0; row < height; ++row)
                {
                    std::memcpy(output, input + row * depth + inner, unroll * sizeof(Half));
                    output += unroll;
                }
        }
    }

    void device(hipStream_t stream) const
    {
        constexpr int vectors = 256;
        constexpr int elements = sizeof(uint4) / sizeof(Half);
        require(width % (vectors * elements) == 0 && padding % elements == 0, "invalid copy shape");
        const auto* input = reinterpret_cast<const uint4*>(dense.data);
        auto* output = reinterpret_cast<uint4*>(packed.data);
        if(unroll)
        {
            require(height && width % (height * unroll) == 0 && unroll % elements == 0
                        && height * unroll % (vectors * elements) == 0, "invalid strip shape");
            dim3 grid(height * unroll / (vectors * elements), width / (height * unroll), panels);
            copyStrips<<<grid, vectors, 0, stream>>>(input, output, height, width / height / elements,
                                                   unroll / elements, (width + padding) / elements);
        }
        else
            copyPanels<<<dim3(width / (vectors * elements), panels), vectors, 0, stream>>>(
                input, output, width / elements, (width + padding) / elements);
        check(hipGetLastError());
    }

    void upload(const std::vector<Half>& input, bool convert, bool verify, hipStream_t stream) const
    {
        require(input.size() == panels * width, "invalid dense extent");
        check(hipMemcpy(convert ? dense.data : packed.data, input.data(), input.size() * sizeof(Half),
                        hipMemcpyHostToDevice));
        if(!convert)
            return;
        const size_t bytes = extent() * sizeof(Half);
        check(hipMemsetAsync(packed.data, 0xff, bytes, stream));
        device(stream);
        check(hipStreamSynchronize(stream));
        if(verify)
        {
            std::vector<Half> expected(extent()), observed(extent());
            std::memset(expected.data(), 0xff, bytes);
            host(input.data(), expected.data());
            check(hipMemcpy(observed.data(), packed.data, bytes, hipMemcpyDeviceToHost));
            require(std::memcmp(expected.data(), observed.data(), bytes) == 0, "incorrect packed bytes");
        }
    }
};

template <typename Batch>
static void timeSlot(const std::array<hipEvent_t, 8>& events, hipStream_t stream, int iterations,
                     const std::string& label, Batch batch)
{
    batch();
    batch();
    check(hipEventRecord(events.front(), stream));
    for(size_t section = 1; section < events.size(); ++section)
    {
        batch();
        check(hipEventRecord(events[section], stream));
    }
    check(hipEventSynchronize(events.back()));
    std::cout << "TIME " << label << ' ' << iterations;
    for(size_t section = 1; section < events.size(); ++section)
    {
        float elapsed;
        check(hipEventElapsedTime(&elapsed, events[section - 1], events[section]));
        std::cout << ' ' << 1000.0 * elapsed / iterations;
    }
    std::cout << std::endl;
}

template <typename Launch>
static void pairedTimes(hipStream_t stream, Launch launch, const Packing& weights,
                        const Packing& inputs, const std::vector<Half>& hostA, bool allowPacking)
{
    std::array<hipEvent_t, 8> events;
    for(auto& event : events)
        check(hipEventCreate(&event));
    std::vector<Half> offline(allowPacking ? weights.extent() : 0);
    check(hipStreamSynchronize(stream));
    std::cout << std::setprecision(10) << "READY" << std::endl;
    int iterations;
    std::string task;
    while(std::cin >> task >> iterations && iterations > 0)
    {
        if(allowPacking && task == "host")
        {
            const auto start = std::chrono::steady_clock::now();
            weights.host(hostA.data(), offline.data());
            const auto end = std::chrono::steady_clock::now();
            auto micros = std::chrono::duration<double, std::micro>(end - start).count();
            for(int panel = 0; panel < weights.panels; ++panel)
                require(std::memcmp(&offline[panel * (weights.width + weights.padding)],
                                    &hostA[panel * weights.width], weights.width * sizeof(Half)) == 0,
                        "incorrect host pack");
            std::cout << "TIME host 1 " << micros << std::endl;
            continue;
        }
        require(task == "gemm" || (allowPacking && (task == "packA" || task == "packB"
                    || task == "withB" || task == "withAB")), "unexpected timing task");
        const bool packA = task == "packA" || task == "withAB";
        const bool packB = task == "packB" || task == "withB" || task == "withAB";
        const bool multiply = task != "packA" && task != "packB";
        auto batch = [&] {
            for(int iteration = 0; iteration < iterations; ++iteration)
            {
                if(packA)
                    weights.device(stream);
                if(packB)
                    inputs.device(stream);
                if(multiply)
                    launch();
            }
        };
        timeSlot(events, stream, iterations, task, batch);
    }
    for(auto event : events)
        check(hipEventDestroy(event));
}

#ifdef REMAP_STRIP
#include "replay.hpp"
#endif

static int run(int argc, char** argv)
{
    const bool paired = argc == 13;
    require(argc == 11 || paired, "use run.sh or paired.sh");
    const std::string action = argv[1], arm = argv[2], symbol = argv[9];
    const int rows = std::stoi(argv[3]), tokens = std::stoi(argv[4]), depth = std::stoi(argv[5]);
    const int height = std::stoi(argv[6]), index = std::stoi(argv[7]), gap = std::stoi(argv[8]);
    const bool pitch = paired && arm == "pitch";
    const bool strip = paired && arm == "strip" && action == "verify";
    const bool panel = arm == "panel" || pitch || strip;
    const bool stagger = arm == "on" || (paired && arm == "null");
    const bool verify = action == "verify";
    const int leadingB = paired && action != "replay" ? std::stoi(argv[12]) : depth;
    require(gap == 256 && leadingB == depth + (pitch ? 128 : 0)
                && ((rows == 4096 && tokens == 128 && (depth == 4096 || depth == 14336)
                      && index == 739 && height == 64)
                    || (rows == 14336 && depth == 4096
                        && ((tokens == 128 && index == 601 && height == 64)
                            || (tokens == 512 && index == 784 && height == 256)))),
            "unsupported panel geometry");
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
    const size_t unroll = height == 256 ? 32 : 64;
#ifdef REMAP_STRIP
    if(action == "replay" && paired)
    {
        replay(stream, arm, rows, tokens, depth, height, unroll, symbol, argv[10], argv[11], argv[12]);
        check(hipStreamDestroy(stream));
        return 0;
    }
#endif
    require(panel || arm == "off" || stagger, "unknown arm");
    require(verify || action == "bench" || (paired && action == "cost"), "unknown action");
    const char* library = std::getenv("HIPBLASLT_TENSILE_LIBPATH");
    const char* suffix = strip ? "/strip/library/gfx1201"
                               : panel ? "/panel/library/gfx1201" : "/release/Tensile/library/gfx1201";
    require(library && std::string(library).ends_with(suffix), "layout does not match library");
    hipblasLtHandle_t handle;
    check(hipblasLtCreate(&handle));
    hipblasLtMatrixLayout_t weights, activations, output;
    check(hipblasLtMatrixLayoutCreate(&weights, HIP_R_16F, depth, rows, depth));
    check(hipblasLtMatrixLayoutCreate(&activations, HIP_R_16F, depth, tokens, leadingB));
    check(hipblasLtMatrixLayoutCreate(&output, HIP_R_16F, rows, tokens, rows));
    hipblasLtMatmulDesc_t operation;
    check(hipblasLtMatmulDescCreate(&operation, HIPBLAS_COMPUTE_32F, HIP_R_32F));
    hipblasOperation_t transpose = HIPBLAS_OP_T, normal = HIPBLAS_OP_N;
    check(hipblasLtMatmulDescSetAttribute(operation, HIPBLASLT_MATMUL_DESC_TRANSA, &transpose, sizeof(transpose)));
    check(hipblasLtMatmulDescSetAttribute(operation, HIPBLASLT_MATMUL_DESC_TRANSB, &normal, sizeof(normal)));
    int32_t uso = !stagger;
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
    const int heuristic = returned == 1 ? hipblaslt_ext::getIndexFromAlgo(result.algo) : -1;
    require(heuristic == index || pitch, "unexpected dense incumbent");
    if(paired)
    {
        std::vector<int> indices{index};
        std::vector<hipblasLtMatmulHeuristicResult_t> pins;
        check(hipblaslt_ext::getAlgosFromIndex(handle, indices, pins));
        require(pins.size() == 1, "missing pinned solution");
        check(pins[0].state);
        result = pins[0];
    }
    const int selected = hipblaslt_ext::getIndexFromAlgo(result.algo);
    require(selected == index, "incumbent mismatch: " + std::to_string(selected));
    const float alpha = 1.0f, beta = 0.0f;
    size_t workspace = 0;
    check(hipblaslt_ext::matmulIsAlgoSupported(handle, operation, &alpha, weights, activations,
                                               &beta, output, output, result.algo, workspace));
    require(hipblaslt_ext::getKernelNameFromAlgo(handle, result.algo) == symbol, "symbol mismatch");
    const auto uid = hipblaslt_ext::getUidFromAlgo(handle, result.algo);
    require(!paired || (uid && uid == std::stoull(argv[11])
                          && hipblaslt_ext::getIndexFromAlgo(result.algo) == index), "pin changed");
    require(workspace == 0, "unexpected workspace");

    const size_t padding = gap / sizeof(Half);
    const size_t weightSize = size_t(rows) * depth + (rows / height - 1) * padding;
    const size_t outputSize = size_t(rows) * tokens;
    std::vector<Half> hostA(size_t(rows) * depth), hostB(size_t(tokens) * depth), hostD(outputSize);
    Buffer deviceA(weightSize), deviceB(hostB.size() + (tokens - 1) * padding), deviceD(outputSize);
    Buffer denseA(hostA.size()), denseB(hostB.size());
    const Packing packA{rows / height, size_t(height) * depth, padding, denseA, deviceA,
                        size_t(height), strip ? unroll : 0};
    const Packing packB{tokens, size_t(depth), padding, denseB, deviceB};
    auto launch = [&] {
        check(hipblasLtMatmul(handle, operation, &alpha, deviceA.data, weights, deviceB.data,
                              activations, &beta, deviceD.data, output, deviceD.data, output,
                              &result.algo, nullptr, 0, stream));
    };
    std::cout << "CONFIG arm=" << arm << " solution=" << selected << " uso=" << uso
              << " uid=" << uid << " heuristic=" << heuristic << " ldb=" << leadingB
              << " gpu=" << props.gcnArchName << " units=" << units << " reported=" << props.multiProcessorCount
              << " lds=" << props.sharedMemPerMultiprocessor << " runtime=" << runtime
              << " driver=" << driver << " maxClockKHz=" << props.clockRate << '\n';
    std::ofstream dump;
    if(verify)
        dump.open(argv[10], std::ios::binary);
    for(const std::string mode : {"integer", "row", "col", "general"})
    {
        if(!verify && mode != "general")
            continue;
        auto partial = fillInputs(mode, rows, tokens, depth, hostA, hostB);
        packA.upload(hostA, panel, verify, stream);
        packB.upload(hostB, pitch, verify, stream);
        if(!verify)
        {
            check(hipMemsetAsync(deviceD.data, 0xff, outputSize * sizeof(Half), stream));
            break;
        }
        for(int trial = 0; trial < (paired ? 2 : 1); ++trial)
        {
            check(hipMemsetAsync(deviceD.data, trial ? 0x7e : 0xff, outputSize * sizeof(Half), stream));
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
            std::cout << "CHECK mode=" << mode << " mismatches=" << mismatches << " trial=" << trial << '\n';
            require(mismatches == 0 || (stagger && mode == "row"), "incorrect output");
        }
    }

    if(!verify && paired)
        pairedTimes(stream, launch, packA, packB, hostA, action == "cost" && pitch);
    else if(action == "bench")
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
