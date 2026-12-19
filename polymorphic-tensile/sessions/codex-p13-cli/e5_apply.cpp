constexpr const char* usage = "Usage: e5-apply check|time panel_index loaded_index numeric_uid";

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
constexpr auto f8 = HIP_R_8F_E4M3_FNUZ;
constexpr auto bf8 = HIP_R_8F_E5M2_FNUZ;
static_assert(f8 == 1000 && bf8 == 1001);

struct Problem {
    int64_t rows, cols, depth;
    hipblasOperation_t opA, opB;
    hipDataType typeA, typeB, output;
};

Problem problem(int index) {
    switch (index) {
        case 252:
            return {16, 2816, 2048, HIPBLAS_OP_N, HIPBLAS_OP_T, f8, f8, bf8};
        case 138:
            return {48, 608, 2048, HIPBLAS_OP_N, HIPBLAS_OP_T, bf8, bf8, bf8};
        case 141:
            return {288, 416, 4096, HIPBLAS_OP_N, HIPBLAS_OP_T, bf8, bf8, bf8};
        case 146:
            return {1920, 2, 4096, HIPBLAS_OP_T, HIPBLAS_OP_T, bf8, bf8, f8};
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
        checked(hipMalloc(&data, bytes));
    }
    Buffer(const Buffer&) = delete;
    Buffer& operator=(const Buffer&) = delete;
    ~Buffer() {
        static_cast<void>(hipFree(data));
    }
};

int loadedLibrary(dl_phdr_info* info, size_t, void*) {
    const auto* base = std::strrchr(info->dlpi_name, '/');
    const std::string name = base ? base + 1 : info->dlpi_name;
    if (name.rfind("libhipblaslt.so", 0) == 0 || name.rfind("libtensilelite-host.so", 0) == 0)
        std::printf("loaded\t%s\n", info->dlpi_name);
    return 0;
}

void run(hipblasLtHandle_t handle, const Problem& key, int index, uint64_t uid, bool timed) {
    using namespace hipblaslt_ext;
    constexpr size_t capacity = 256u << 20;
    const size_t elements = key.rows * key.cols;
    const size_t biasBytes = key.rows * sizeof(float);
    std::vector<uint8_t> leftHost(key.rows * key.depth, 0);
    const auto step = key.opA == HIPBLAS_OP_T ? key.depth : 1;
    for (int64_t row = 0; row < key.rows; ++row) leftHost[row * step] = 0x40;
    Buffer left(leftHost.size()), right(key.cols * key.depth), dest(elements);
    Buffer bias(biasBytes), workspace(capacity);
    Buffer scaleA(sizeof(float)), scaleB(sizeof(float)), scaleC(sizeof(float)),
        scaleD(sizeof(float));
    std::vector<float> ones(key.rows, 1.0f);
    checked(hipMemcpy(left.data, leftHost.data(), leftHost.size(), hipMemcpyHostToDevice));
    checked(hipMemset(right.data, 0x40, key.cols * key.depth));
    checked(hipMemset(dest.data, 0, elements));
    checked(hipMemcpy(bias.data, ones.data(), biasBytes, hipMemcpyHostToDevice));
    float one = 1.0f, zero = 0.0f;
    for (auto scale : {scaleA.data, scaleB.data, scaleC.data, scaleD.data})
        checked(hipMemcpy(scale, &one, sizeof(one), hipMemcpyHostToDevice));

    Gemm gemm(handle, key.opA, key.opB, key.typeA, key.typeB, key.output, key.output,
              HIPBLAS_COMPUTE_32F);
    GemmInputs inputs;
    inputs.setA(left.data);
    inputs.setB(right.data);
    inputs.setC(dest.data);
    inputs.setD(dest.data);
    inputs.setAlpha(&one);
    inputs.setBeta(&zero);
    inputs.setBias(bias.data);
    inputs.setScaleA(scaleA.data);
    inputs.setScaleB(scaleB.data);
    inputs.setScaleC(scaleC.data);
    inputs.setScaleD(scaleD.data);
    GemmEpilogue epilogue;
    epilogue.setMode(HIPBLASLT_EPILOGUE_BIAS);
    epilogue.setBiasDataType(HIP_R_32F);
    epilogue.setAuxDataType(key.output);
    epilogue.setScalingAType(HIPBLASLT_MATMUL_MATRIX_SCALE_SCALAR_32F);
    epilogue.setScalingBType(HIPBLASLT_MATMUL_MATRIX_SCALE_SCALAR_32F);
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
    const uint8_t expected = key.output == f8 ? 0x48 : 0x44;
    std::vector<uint8_t> values(elements);
    checked(hipMemcpy(values.data(), dest.data, elements, hipMemcpyDeviceToHost));
    check(std::all_of(values.begin(), values.end(),
                      [expected](uint8_t value) { return value == expected; }),
          "wrong FNUZ output");
    std::printf("identity\t%s\t%s\n", gemm.getSolutionName().c_str(), gemm.getKernelName().c_str());
    std::printf("validated\t%zu\t2\t%02x\n", elements, static_cast<unsigned>(expected));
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
    std::fprintf(stderr, "E5: %s\n", error.what());
    return 1;
}
