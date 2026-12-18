constexpr const char* usage = "Usage: e2-apply check|time M N K transB typeA typeB typeD";

#include <dlfcn.h>
#include <hip/hip_ext.h>
#include <link.h>

#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <hipblaslt/hipblaslt-ext.hpp>
#include <iomanip>
#include <iostream>
#include <map>
#include <mutex>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
struct Launch {
    hipFunction_t function;
    std::array<size_t, 8> geometry;
};

struct Trace {
    std::mutex lock;
    std::map<hipModule_t, std::string> files;
    std::map<hipFunction_t, std::pair<std::string, std::string>> symbols;
    std::vector<Launch> launches;
};

Trace& trace() {
    static Trace value;
    return value;
}

template <class Function>
Function nextSymbol(const char* name) {
    auto symbol = reinterpret_cast<Function>(dlsym(RTLD_NEXT, name));
    if (!symbol) std::_Exit(70);
    return symbol;
}
}  // namespace

extern "C" hipError_t hipModuleLoad(hipModule_t* module, const char* file) {
    static auto load = nextSymbol<decltype(&hipModuleLoad)>("hipModuleLoad");
    auto status = load(module, file);
    if (status == hipSuccess) {
        std::lock_guard<std::mutex> guard(trace().lock);
        trace().files[*module] = file;
    }
    return status;
}

extern "C" hipError_t hipModuleGetFunction(hipFunction_t* function, hipModule_t module,
                                           const char* name) {
    static auto lookup = nextSymbol<decltype(&hipModuleGetFunction)>("hipModuleGetFunction");
    auto status = lookup(function, module, name);
    if (status == hipSuccess) {
        std::lock_guard<std::mutex> guard(trace().lock);
        trace().symbols[*function] = {trace().files[module], name};
    }
    return status;
}

extern "C" hipError_t hipExtModuleLaunchKernel(hipFunction_t function, uint32_t globalX,
                                               uint32_t globalY, uint32_t globalZ, uint32_t localX,
                                               uint32_t localY, uint32_t localZ, size_t shared,
                                               hipStream_t stream, void** params, void** extra,
                                               hipEvent_t start, hipEvent_t stop, uint32_t flags) {
    static auto launch =
        nextSymbol<decltype(&hipExtModuleLaunchKernel)>("hipExtModuleLaunchKernel");
    auto status = launch(function, globalX, globalY, globalZ, localX, localY, localZ, shared,
                         stream, params, extra, start, stop, flags);
    if (status == hipSuccess) {
        std::lock_guard<std::mutex> guard(trace().lock);
        trace().launches.push_back(
            {function, {globalX, globalY, globalZ, localX, localY, localZ, shared, flags}});
    }
    return status;
}

namespace {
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

hipDataType inputType(std::string name) {
    check(name == "f8_fnuz_r" || name == "bf8_fnuz_r", usage);
    return name == "f8_fnuz_r" ? HIP_R_8F_E4M3_FNUZ : HIP_R_8F_E5M2_FNUZ;
}

void validate(void* result, size_t elements, hipDataType output) {
    constexpr float expected = 2048.0f + 32.0f;
    uint32_t bits;
    std::memcpy(&bits, &expected, sizeof(bits));
    if (output == HIP_R_16BF) {
        std::vector<uint16_t> values(elements);
        checked(hipMemcpy(values.data(), result, elements * 2, hipMemcpyDeviceToHost));
        check(std::all_of(values.begin(), values.end(),
                          [bits](uint16_t value) { return value == (bits >> 16); }),
              "wrong BF16 output");
    } else {
        std::vector<float> values(elements);
        checked(hipMemcpy(values.data(), result, elements * 4, hipMemcpyDeviceToHost));
        check(std::all_of(values.begin(), values.end(),
                          [](float value) { return value == expected; }),
              "wrong FP32 output");
    }
}

void run(hipblasLtHandle_t handle, char** args) {
    using namespace hipblaslt_ext;
    const bool timed = std::string(args[1]) == "time";
    const int64_t rows = std::stoll(args[2]);
    const int64_t cols = std::stoll(args[3]);
    const int64_t depth = std::stoll(args[4]);
    check(rows > 0 && rows <= 4096 && cols > 0 && cols <= 8192 && depth == 2048, usage);
    check(std::string(args[5]) == "N" || std::string(args[5]) == "T", usage);
    check(std::string(args[8]) == "bf16_r" || std::string(args[8]) == "f32_r", usage);
    const auto opB = std::string(args[5]) == "N" ? HIPBLAS_OP_N : HIPBLAS_OP_T;
    const auto output = std::string(args[8]) == "bf16_r" ? HIP_R_16BF : HIP_R_32F;
    const size_t outputBytes = rows * cols * (output == HIP_R_16BF ? 2 : 4);
    constexpr size_t workspaceBytes = 256u << 20;
    Buffer left(rows * depth), right(cols * depth), dest(outputBytes), workspace(workspaceBytes);
    Buffer scaleA(sizeof(float)), scaleB(sizeof(float)), bias(rows * sizeof(float));
    float one = 1.0f, zero = 0.0f;
    std::vector<float> offset(rows, 32.0f);
    checked(hipMemset(left.data, 0x40, rows * depth));
    checked(hipMemset(right.data, 0x40, cols * depth));
    checked(hipMemset(dest.data, 0, outputBytes));
    checked(hipMemcpy(scaleA.data, &one, sizeof(one), hipMemcpyHostToDevice));
    checked(hipMemcpy(scaleB.data, &one, sizeof(one), hipMemcpyHostToDevice));
    checked(hipMemcpy(bias.data, offset.data(), rows * sizeof(float), hipMemcpyHostToDevice));

    Gemm gemm(handle, HIPBLAS_OP_N, opB, inputType(args[6]), inputType(args[7]), output, output,
              HIPBLAS_COMPUTE_32F);
    GemmEpilogue epilogue;
    epilogue.setMode(HIPBLASLT_EPILOGUE_BIAS);
    epilogue.setAuxDataType(output);
    epilogue.setBiasDataType(HIP_R_32F);
    epilogue.setScalingAType(HIPBLASLT_MATMUL_MATRIX_SCALE_SCALAR_32F);
    epilogue.setScalingBType(HIPBLASLT_MATMUL_MATRIX_SCALE_SCALAR_32F);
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
    checked(gemm.setProblem(rows, cols, depth, 1, epilogue, inputs));
    gemm.setMaxWorkspaceBytes(workspaceBytes);
    GemmPreference preference;
    preference.setMaxWorkspaceBytes(workspaceBytes);
    preference.setUniformSummationOrder(1);
    std::vector<hipblasLtMatmulHeuristicResult_t> results;
    checked(gemm.algoGetHeuristic(1, preference, results));
    check(results.size() == 1 && results.front().workspaceSize <= workspaceBytes,
          "no usable heuristic");
    auto& algo = results.front().algo;
    checked(gemm.initialize(algo, workspace.data));
    {
        std::lock_guard<std::mutex> guard(trace().lock);
        trace().launches.reserve(64);
    }
    checked(gemm.run(nullptr));
    checked(hipStreamSynchronize(nullptr));
    const auto kernels = gemm.getKernelName();
    const auto solution = gemm.getSolutionName();
    const auto index = getIndexFromAlgo(algo);
    const auto uid = getUidFromAlgo(handle, algo);
    check(uid && index >= 0 && !kernels.empty() && !solution.empty(), "incomplete identity");
    validate(dest.data, rows * cols, output);
    if (timed) {
        hipEvent_t start, stop;
        checked(hipEventCreate(&start));
        checked(hipEventCreate(&stop));
        for (int repeat = 1; repeat < 4; ++repeat) checked(gemm.run(nullptr));
        checked(hipStreamSynchronize(nullptr));
        checked(hipEventRecord(start));
        for (int repeat = 0; repeat < 48; ++repeat) checked(gemm.run(nullptr));
        checked(hipEventRecord(stop));
        checked(hipEventSynchronize(stop));
        float milliseconds;
        checked(hipEventElapsedTime(&milliseconds, start, stop));
        checked(hipEventDestroy(start));
        checked(hipEventDestroy(stop));
        validate(dest.data, rows * cols, output);
        std::cout << "us\t" << std::setprecision(12) << milliseconds * 1000.0 / 48 << '\n';
    }
    std::cout << "identity\t" << index << '\t' << uid << '\t' << results.front().workspaceSize
              << '\t' << solution << '\t' << kernels << '\n';
    std::lock_guard<std::mutex> guard(trace().lock);
    for (const auto& observed : trace().launches) {
        const auto& [file, name] = trace().symbols.at(observed.function);
        check(!file.empty() && !name.empty(), "unknown module");
        std::cout << "launch\t" << file << '\t' << name << '\t';
        const char* separator = "";
        for (auto value : observed.geometry) {
            std::cout << separator << value;
            separator = " ";
        }
        std::cout << '\n';
    }
    check(!trace().launches.empty(), "no dispatch observed");
    std::cout << "validated\t" << rows * cols << '\n';
}

int loadedLibrary(dl_phdr_info* info, size_t, void*) {
    const auto* base = std::strrchr(info->dlpi_name, '/');
    const std::string name = base ? base + 1 : info->dlpi_name;
    if (name.rfind("libhipblaslt.so", 0) == 0 || name.rfind("libtensilelite-host.so", 0) == 0)
        std::cout << "loaded\t" << info->dlpi_name << '\n';
    return 0;
}
}  // namespace

int main(int argc, char** argv) try {
    if (argc == 2 && std::string(argv[1]) == "--link-only") return 0;
    check(argc == 9 && (std::string(argv[1]) == "check" || std::string(argv[1]) == "time"), usage);
    int count = 0;
    checked(hipGetDeviceCount(&count));
    check(count == 1, "expected one visible GPU");
    hipDeviceProp_t properties{};
    checked(hipGetDeviceProperties(&properties, 0));
    char pci[64]{};
    checked(hipDeviceGetPCIBusId(pci, sizeof(pci), 0));
    std::cout << "device\t" << properties.gcnArchName << '\t' << properties.multiProcessorCount
              << '\t' << pci << '\n';
    int driver = 0, runtime = 0;
    checked(hipDriverGetVersion(&driver));
    checked(hipRuntimeGetVersion(&runtime));
    std::cout << "versions\t" << driver << '\t' << runtime << '\n';
    hipblasLtHandle_t handle;
    checked(hipblasLtCreate(&handle));
    run(handle, argv);
    dl_iterate_phdr(loadedLibrary, nullptr);
    checked(hipblasLtDestroy(handle));
    return 0;
} catch (const std::exception& error) {
    std::cerr << "E2: " << error.what() << '\n';
    return 1;
}
