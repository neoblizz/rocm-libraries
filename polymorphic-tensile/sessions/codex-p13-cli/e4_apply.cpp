constexpr const char* usage = "Usage: e4-apply check|time panel_index loaded_index numeric_uid";

#include <hip/hip_runtime_api.h>
#include <link.h>

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <hipblaslt/hipblaslt-ext.hpp>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
struct Problem {
    int64_t rows, cols, depth;
    hipblasOperation_t opA, opB;
    hipDataType input, output;
    bool bias;
};

Problem problem(int index) {
    switch (index) {
        case 21:
            return {576, 32, 2304, HIPBLAS_OP_T, HIPBLAS_OP_N, HIP_R_16BF, HIP_R_16BF, false};
        case 184:
            return {160, 3, 512, HIPBLAS_OP_T, HIPBLAS_OP_T, HIP_R_32F, HIP_R_32F, true};
        case 234:
            return {512, 512, 512, HIPBLAS_OP_N, HIPBLAS_OP_T, HIP_R_16BF, HIP_R_16BF, false};
        case 292:
            return {2, 13824, 32768, HIPBLAS_OP_N, HIPBLAS_OP_N, HIP_R_16BF, HIP_R_32F, true};
        default:
            throw std::runtime_error(usage);
    }
}

void check(bool valid, const char* reason) {
    if (!valid) throw std::runtime_error(reason);
}

void checked(hipError_t status) {
    if (status != hipSuccess) throw std::runtime_error(hipGetErrorString(status));
}

void checked(hipblasStatus_t status) {
    if (status != HIPBLAS_STATUS_SUCCESS)
        throw std::runtime_error("hipBLASLt status " + std::to_string(status));
}

struct Buffer {
    void* data = nullptr;
    explicit Buffer(size_t bytes) {
        if (bytes) checked(hipMalloc(&data, bytes));
    }
    Buffer(const Buffer&) = delete;
    Buffer& operator=(const Buffer&) = delete;
    ~Buffer() {
        if (data) static_cast<void>(hipFree(data));
    }
};

template <class Element>
void fill(void* data, size_t count, Element value) {
    const std::vector<Element> chunk(std::min<size_t>(count, 1 << 20), value);
    for (size_t offset = 0; offset < count; offset += chunk.size()) {
        const auto bytes = std::min(chunk.size(), count - offset) * sizeof(Element);
        checked(hipMemcpy(static_cast<Element*>(data) + offset, chunk.data(), bytes,
                          hipMemcpyHostToDevice));
    }
}

void ones(void* data, size_t count, hipDataType type) {
    if (type == HIP_R_16BF)
        fill<uint16_t>(data, count, 0x3f80);
    else
        fill<float>(data, count, 1.0f);
}

template <class Element>
void validate(const void* data, size_t count, Element expected) {
    std::vector<Element> values(count);
    checked(hipMemcpy(values.data(), data, count * sizeof(Element), hipMemcpyDeviceToHost));
    check(std::all_of(values.begin(), values.end(),
                      [expected](Element value) { return value == expected; }),
          "wrong output");
}

int loadedLibrary(dl_phdr_info* info, size_t, void*) {
    const auto* base = std::strrchr(info->dlpi_name, '/');
    const std::string name = base ? base + 1 : info->dlpi_name;
    if (name.rfind("libhipblaslt.so", 0) == 0 || name.rfind("libtensilelite-host.so", 0) == 0)
        std::printf("loaded\t%s\n", info->dlpi_name);
    return 0;
}

void run(hipblasLtHandle_t handle, const Problem& key, int index, uint64_t uid, bool timed) {
    using namespace hipblaslt_ext;
    const size_t width = key.input == HIP_R_16BF ? 2 : 4;
    const size_t elements = key.rows * key.cols;
    const size_t bytes = elements * (key.output == HIP_R_16BF ? 2 : 4);
    constexpr size_t capacity = 256u << 20;
    Buffer left(key.rows * key.depth * width), right(key.cols * key.depth * width);
    Buffer dest(bytes), workspace(capacity), bias(key.bias ? key.rows * sizeof(float) : 0);
    ones(left.data, key.rows * key.depth, key.input);
    ones(right.data, key.cols * key.depth, key.input);
    checked(hipMemset(dest.data, 0, bytes));
    float one = 1.0f, zero = 0.0f;
    Gemm gemm(handle, key.opA, key.opB, key.input, key.input, key.output, key.output,
              HIPBLAS_COMPUTE_32F);
    GemmInputs inputs;
    inputs.setA(left.data);
    inputs.setB(right.data);
    inputs.setC(dest.data);
    inputs.setD(dest.data);
    inputs.setAlpha(&one);
    inputs.setBeta(&zero);
    GemmEpilogue epilogue;
    epilogue.setMode(key.bias ? HIPBLASLT_EPILOGUE_BIAS : HIPBLASLT_EPILOGUE_DEFAULT);
    epilogue.setAuxDataType(key.output);
    epilogue.setBiasDataType(key.output);
    if (key.bias) {
        fill<float>(bias.data, key.rows, 32.0f);
        inputs.setBias(bias.data);
    }
    checked(gemm.setProblem(key.rows, key.cols, key.depth, 1, epilogue, inputs));
    gemm.setMaxWorkspaceBytes(capacity);
    GemmPreference preference;
    preference.setMaxWorkspaceBytes(capacity);
    preference.setUniformSummationOrder(1);
    std::vector<hipblasLtMatmulHeuristicResult_t> results;
    checked(gemm.algoGetHeuristic(1, preference, results));
    check(results.size() == 1 && results.front().workspaceSize <= capacity, "no usable heuristic");
    auto& algo = results.front().algo;
    const int selected = getIndexFromAlgo(algo);
    const auto number = getUidFromAlgo(handle, algo);
    std::printf("selected\t%d\t%llu\t%zu\n", selected, static_cast<unsigned long long>(number),
                results.front().workspaceSize);
    check(index == selected && uid == number && uid != 0, "heuristic chose another incumbent");
    checked(gemm.initialize(algo, workspace.data));
    hipEvent_t start{}, stop{};
    if (timed) {
        checked(hipEventCreate(&start));
        checked(hipEventCreate(&stop));
        checked(hipStreamSynchronize(nullptr));
        checked(hipEventRecord(start));
    }
    checked(gemm.run(nullptr));
    if (timed) {
        checked(hipEventRecord(stop));
        checked(hipEventSynchronize(stop));
        float milliseconds;
        checked(hipEventElapsedTime(&milliseconds, start, stop));
        checked(hipEventDestroy(start));
        checked(hipEventDestroy(stop));
        std::printf("us\t%.12g\n", milliseconds * 1000.0);
    }
    checked(hipStreamSynchronize(nullptr));
    const float expected = static_cast<float>(key.depth) + (key.bias ? 32.0f : 0.0f);
    if (key.output == HIP_R_16BF) {
        uint32_t bits;
        std::memcpy(&bits, &expected, sizeof(bits));
        check((bits & 0xffff) == 0, "inexact BF16 reference");
        validate<uint16_t>(dest.data, elements, bits >> 16);
    } else {
        validate<float>(dest.data, elements, expected);
    }
    std::printf("identity\t%s\t%s\n", gemm.getSolutionName().c_str(), gemm.getKernelName().c_str());
    std::printf("validated\t%zu\t%.0f\n", elements, expected);
    dl_iterate_phdr(loadedLibrary, nullptr);
    check(std::fflush(stdout) == 0, "cannot write validation");
    if (!timed) {
        checked(gemm.run(nullptr));
        throw std::runtime_error("missing capture exit");
    }
}
}  // namespace

int main(int argc, char** argv) try {
    check(argc == 5 && (std::string(argv[1]) == "check" || std::string(argv[1]) == "time"), usage);
    const auto key = problem(std::stoi(argv[2]));
    const bool timed = std::string(argv[1]) == "time";
    check(timed == (std::getenv("LD_PRELOAD") == nullptr), "wrong interposer mode");
    int count = 0;
    checked(hipGetDeviceCount(&count));
    check(count == 1, "expected one visible GPU");
    hipDeviceProp_t properties{};
    checked(hipGetDeviceProperties(&properties, 0));
    char pci[64]{};
    checked(hipDeviceGetPCIBusId(pci, sizeof(pci), 0));
    std::printf("device\t%s\t%d\t%s\n", properties.gcnArchName, properties.multiProcessorCount,
                pci);
    hipblasLtHandle_t handle;
    checked(hipblasLtCreate(&handle));
    run(handle, key, std::stoi(argv[3]), std::stoull(argv[4]), timed);
    checked(hipblasLtDestroy(handle));
    return 0;
} catch (const std::exception& error) {
    std::fprintf(stderr, "E4: %s\n", error.what());
    return 1;
}
