// Usage: tools/origami_eval.py device {build,gate,measure}; never run the device stages unlocked.
#include <dlfcn.h>
#include <hip/hip_ext.h>
#include <hip/hip_runtime.h>
#include <hipblaslt/hipblaslt-ext.hpp>
#include <openssl/sha.h>

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

using Half = _Float16;

static void require(bool valid, const char* reason)
{
    if(!valid)
    {
        std::printf("REJECT %s\n", reason);
        std::exit(1);
    }
}

static void check(hipError_t status)
{
    require(status == hipSuccess, hipGetErrorName(status));
}

static void check(hipblasStatus_t status)
{
    require(status == HIPBLAS_STATUS_SUCCESS, "hipBLASLt status");
}

static std::string digest(const void* data, size_t size)
{
    std::array<unsigned char, SHA256_DIGEST_LENGTH> hash{};
    require(SHA256(static_cast<const unsigned char*>(data), size, hash.data()), "sha256");
    std::string result;
    for(unsigned byte : hash)
    {
        char hex[3];
        std::snprintf(hex, sizeof(hex), "%02x", byte);
        result += hex;
    }
    return result;
}

struct Buffer
{
    void* ptr = nullptr;
    explicit Buffer(size_t bytes)
    {
        if(bytes)
            check(hipMalloc(&ptr, bytes));
    }
    Buffer(const Buffer&) = delete;
    ~Buffer()
    {
        if(ptr)
            check(hipFree(ptr));
    }
};

static auto nativeLaunch()
{
    static auto launch = reinterpret_cast<decltype(&hipExtModuleLaunchKernel)>(
        dlsym(RTLD_NEXT, "hipExtModuleLaunchKernel"));
    require(launch, "native entry");
    return launch;
}

struct Packet
{
    hipFunction_t function{};
    hipStream_t stream{};
    std::array<unsigned, 6> shape{};
    size_t shared{};
    unsigned flags{};
    std::vector<uint8_t> bytes;

    uint32_t word(size_t offset) const
    {
        uint32_t value;
        require(offset + sizeof(value) <= bytes.size(), "truncated packet");
        std::memcpy(&value, bytes.data() + offset, sizeof(value));
        return value;
    }

    void* pointer(size_t offset) const
    {
        void* value;
        require(offset + sizeof(value) <= bytes.size(), "truncated pointer");
        std::memcpy(&value, bytes.data() + offset, sizeof(value));
        return value;
    }

    bool sameLaunch(const Packet& other) const
    {
        return function == other.function && shape == other.shape && stream == other.stream
               && shared == other.shared && flags == other.flags && bytes.size() == other.bytes.size();
    }

    void replay()
    {
        size_t size = bytes.size();
        void* args[] = {HIP_LAUNCH_PARAM_BUFFER_POINTER, bytes.data(), HIP_LAUNCH_PARAM_BUFFER_SIZE,
                        &size, HIP_LAUNCH_PARAM_END};
        check(nativeLaunch()(function, shape[0], shape[1], shape[2], shape[3], shape[4], shape[5],
                             shared, stream, nullptr, args, nullptr, nullptr, flags));
    }
};

static Packet* capture = nullptr;

extern "C" hipError_t hipExtModuleLaunchKernel(hipFunction_t function, uint32_t globalX, uint32_t globalY,
                                                uint32_t globalZ, uint32_t localX, uint32_t localY,
                                                uint32_t localZ, size_t shared, hipStream_t stream,
                                                void** params, void** extra, hipEvent_t start, hipEvent_t stop,
                                                uint32_t flags)
{
    require(capture && !capture->function && function && !params && extra && !start && !stop
                && extra[0] == HIP_LAUNCH_PARAM_BUFFER_POINTER && extra[1]
                && extra[2] == HIP_LAUNCH_PARAM_BUFFER_SIZE && extra[3] && extra[4] == HIP_LAUNCH_PARAM_END,
            "not a single packed dispatch");
    const auto* first = static_cast<const uint8_t*>(extra[1]);
    const auto size = *static_cast<size_t*>(extra[3]);
    require(size == 152, "packet length");
    *capture = {function, stream, {globalX, globalY, globalZ, localX, localY, localZ}, shared, flags,
                std::vector<uint8_t>(first, first + size)};
    return nativeLaunch()(function, globalX, globalY, globalZ, localX, localY, localZ, shared, stream,
                          params, extra, start, stop, flags);
}

static Half sample(uint32_t value)
{
    value ^= value >> 16;
    value *= 0x7feb352dU;
    value ^= value >> 15;
    value *= 0x846ca68bU;
    value ^= value >> 16;
    return Half((int(value >> 16) - 32768) * 0x1p-15f * float(1U << (value % 10)) * 0x1p-4f);
}

static void fill(Buffer& target, unsigned outer, unsigned depth, bool contiguous, bool exact,
                 bool repeated, unsigned salt)
{
    std::vector<Half> data(size_t(outer) * depth);
    for(size_t index = 0; index < data.size(); ++index)
    {
        const unsigned inner = contiguous ? index % depth : index / outer;
        data[index] = exact ? Half(1) : sample((repeated ? inner : unsigned(index)) ^ salt);
    }
    check(hipMemcpy(target.ptr, data.data(), data.size() * sizeof(Half), hipMemcpyHostToDevice));
}

static void timeBlocks(Packet (&packets)[2], unsigned calls)
{
    hipEvent_t begin, end;
    check(hipEventCreate(&begin));
    check(hipEventCreate(&end));
    for(unsigned block = 0; block < 10; ++block)
    {
        for(unsigned slot = 0; slot < 4; ++slot)
        {
            const unsigned arm = unsigned(slot == 1 || slot == 2) ^ (block % 2);
            auto& packet = packets[arm];
            for(unsigned repeat = 0; repeat < 4; ++repeat)
                packet.replay();
            check(hipEventRecord(begin, packet.stream));
            const auto first = std::chrono::steady_clock::now();
            for(unsigned repeat = 0; repeat < calls; ++repeat)
                packet.replay();
            const auto last = std::chrono::steady_clock::now();
            check(hipEventRecord(end, packet.stream));
            check(hipEventSynchronize(end));
            float elapsed;
            check(hipEventElapsedTime(&elapsed, begin, end));
            const double host = std::chrono::duration<double, std::micro>(last - first).count();
            std::printf("SLOT %u %u %u %u %.9f %.9f\n", block, slot, arm, calls,
                        elapsed * 1000.0 / calls, host / calls);
        }
    }
    check(hipEventDestroy(end));
    check(hipEventDestroy(begin));
}

int main(int argc, char** argv)
{
    require(argc == 12 && std::getenv("PT_F_LOCKED"), "run via device driver");
    const bool measure = std::string(argv[1]) == "measure";
    require(measure || std::string(argv[1]) == "gate", "stage");
    const unsigned rows = std::stoul(argv[2]), cols = std::stoul(argv[3]), depth = std::stoul(argv[4]);
    const bool transposed = std::string(argv[5]) == "T";
    const int expectedIndex = std::stoi(argv[6]);
    const uint64_t expectedUid = std::stoull(argv[7]);
    const std::string symbol = argv[8];
    const unsigned groups = std::stoul(argv[9]), word = std::stoul(argv[10]), calls = std::stoul(argv[11]);
    require(calls >= 4 && calls <= 128 && rows && cols && depth && groups, "plan");
    hipDeviceProp_t properties{};
    int runtime, driver;
    check(hipGetDeviceProperties(&properties, 0));
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    require(std::string(properties.gcnArchName).substr(0, std::strcspn(properties.gcnArchName, ":")) == "gfx1201"
                && properties.multiProcessorCount == 32, "device");
    std::printf("DEVICE gfx1201 32 %d %d %d\n", runtime, driver, properties.clockRate);
    hipStream_t stream;
    check(hipStreamCreate(&stream));
    hipblasLtHandle_t handle;
    check(hipblasLtCreate(&handle));
    hipblasLtMatrixLayout_t left, right, output;
    check(hipblasLtMatrixLayoutCreate(&left, HIP_R_16F, transposed ? depth : rows,
                                       transposed ? rows : depth, transposed ? depth : rows));
    check(hipblasLtMatrixLayoutCreate(&right, HIP_R_16F, depth, cols, depth));
    check(hipblasLtMatrixLayoutCreate(&output, HIP_R_16F, rows, cols, rows));
    hipblasLtMatmulDesc_t descriptor[2];
    hipblasOperation_t operation = transposed ? HIPBLAS_OP_T : HIPBLAS_OP_N;
    for(int32_t arm = 0; arm < 2; ++arm)
    {
        auto& desc = descriptor[arm];
        check(hipblasLtMatmulDescCreate(&desc, HIPBLAS_COMPUTE_32F, HIP_R_32F));
        check(hipblasLtMatmulDescSetAttribute(desc, HIPBLASLT_MATMUL_DESC_TRANSA, &operation, sizeof(operation)));
        check(hipblasLtMatmulDescSetAttribute(desc, HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT,
                                               &arm, sizeof(arm)));
    }
    hipblasLtMatmulPreference_t pref;
    check(hipblasLtMatmulPreferenceCreate(&pref));
    uint64_t budget = 128ULL << 20;
    check(hipblasLtMatmulPreferenceSetAttribute(pref, HIPBLASLT_MATMUL_PREF_MAX_WORKSPACE_BYTES,
                                               &budget, sizeof(budget)));
    hipblasLtMatmulHeuristicResult_t incumbent{};
    int returned = 0;
    check(hipblasLtMatmulAlgoGetHeuristic(handle, descriptor[0], left, right, output, output,
                                           pref, 1, &incumbent, &returned));
    require(returned == 1, "no OFF incumbent");
    auto& algo = incumbent.algo;
    const auto index = hipblaslt_ext::getIndexFromAlgo(algo);
    const auto uid = hipblaslt_ext::getUidFromAlgo(handle, algo);
    const auto name = hipblaslt_ext::getKernelNameFromAlgo(handle, algo);
    const auto fingerprint = digest(name.data(), name.size());
    std::printf("PICK %d %llu %s\n", index, static_cast<unsigned long long>(uid), fingerprint.c_str());
    require(index == expectedIndex && uid == expectedUid && fingerprint == symbol, "OFF pick mismatch");
    float alpha = 0x1p-10f, beta = 0;
    size_t scratch = 0;
    for(auto desc : descriptor)
    {
        size_t bytes = 0;
        check(hipblaslt_ext::matmulIsAlgoSupported(handle, desc, &alpha, left, right, &beta, output, output,
                                                    algo, bytes));
        scratch = std::max(scratch, bytes);
    }
    require(scratch <= budget, "workspace");
    const size_t elements = size_t(rows) * cols, bytes = elements * sizeof(Half);
    Buffer inputA(size_t(rows) * depth * sizeof(Half)), inputB(size_t(cols) * depth * sizeof(Half));
    Buffer result(bytes), workspace(scratch);
    std::vector<uint16_t> actual(elements), replay(elements);
    Packet packets[2];
    for(const std::string pattern : {"exact", "rows", "cols", "general"})
    {
        fill(inputA, rows, depth, transposed, pattern == "exact", pattern == "rows", 0xd035U);
        fill(inputB, cols, depth, true, pattern == "exact", pattern == "cols", 0xbb13U);
        for(unsigned arm = 0; arm < 2; ++arm)
        {
            check(hipMemsetAsync(result.ptr, 0xff, bytes, stream));
            Packet current;
            capture = &current;
            check(hipblasLtMatmul(handle, descriptor[arm], &alpha, inputA.ptr, left, inputB.ptr, right,
                                  &beta, result.ptr, output, result.ptr, output, &algo, workspace.ptr, scratch, stream));
            capture = nullptr;
            check(hipStreamSynchronize(stream));
            require(current.function && current.stream == stream, "capture");
            const auto launched = hipKernelNameRef(current.function);
            require(launched && digest(launched, std::strlen(launched)) == symbol, "launched symbol");
            const auto& shape = current.shape;
            if(pattern == "exact")
                std::printf("BIND %u %zu %u %u %u %u %u %u %u %u %u\n", arm, current.bytes.size(),
                            current.word(4), current.word(8), current.word(12), shape[0], shape[1], shape[2],
                            shape[3], shape[4], shape[5]);
            require(shape == std::array<unsigned, 6>{groups * 128, 1, 1, 128, 1, 1},
                    "launch geometry");
            require(current.word(0) == 1 && current.word(4) == (arm ? 1U : word)
                        && current.word(8) == 0x08010008
                        && current.word(12) == groups && current.word(16) == rows && current.word(20) == cols
                        && current.word(24) == 1 && current.word(28) == depth
                        && current.pointer(32) == inputA.ptr && current.pointer(40) == inputB.ptr
                        && current.word(48) == (transposed ? depth : rows) && current.word(56) == depth
                        && current.word(64) == 0x3a800000 && current.word(68) == 0
                        && current.pointer(72) == result.ptr && current.pointer(80) == result.ptr
                        && current.word(88) == rows && current.word(96) == rows, "launch arguments");
            if(pattern == "exact")
                packets[arm] = current;
            require(current.sameLaunch(packets[arm]) && current.bytes == packets[arm].bytes, "unstable dispatch");
            if(arm)
                require(current.sameLaunch(packets[0])
                            && std::equal(current.bytes.begin(), current.bytes.begin() + 4, packets[0].bytes.begin())
                            && std::equal(current.bytes.begin() + 8, current.bytes.end(), packets[0].bytes.begin() + 8),
                        "non-stagger difference");
            check(hipMemcpy(actual.data(), result.ptr, bytes, hipMemcpyDeviceToHost));
            check(hipMemsetAsync(result.ptr, 0x55, bytes, stream));
            packets[arm].replay();
            check(hipStreamSynchronize(stream));
            check(hipMemcpy(replay.data(), result.ptr, bytes, hipMemcpyDeviceToHost));
            require(actual == replay, "nonidentical packet replay");
            size_t differences = 0, nonzero = 0;
            for(size_t pos = 0; pos < elements; ++pos)
            {
                const auto bits = actual[pos];
                require((bits & 0x7c00) != 0x7c00, "nonfinite output");
                nonzero += (bits & 0x7fff) != 0;
                if(pattern == "exact")
                {
                    Half value;
                    std::memcpy(&value, &bits, sizeof(value));
                    require(float(value) == depth * alpha, "exact output");
                }
                if(pattern == "rows")
                    differences += bits != actual[pos / rows * rows];
                if(pattern == "cols")
                    differences += bits != actual[pos % rows];
            }
            std::printf("GATE %s %u %zu %zu %s\n", pattern.c_str(), arm, differences, nonzero,
                        digest(actual.data(), bytes).c_str());
            require(nonzero && (!arm || !differences), "USO or nonzero gate");
        }
    }
    if(measure)
        timeBlocks(packets, calls);
    check(hipblasLtMatmulPreferenceDestroy(pref));
    for(auto desc : descriptor)
        check(hipblasLtMatmulDescDestroy(desc));
    for(auto layout : {left, right, output})
        check(hipblasLtMatrixLayoutDestroy(layout));
    check(hipblasLtDestroy(handle));
    check(hipStreamDestroy(stream));
    std::printf("END\n");
}
