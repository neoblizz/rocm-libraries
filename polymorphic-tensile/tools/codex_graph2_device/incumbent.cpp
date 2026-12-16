// Usage: python3 tools/codex_graph2_probe.py local gate|measure (takes the GPU lock).
#include <dlfcn.h>
#include <hip/hip_ext.h>
#include <hip/hip_runtime.h>
#include <hipblaslt/hipblaslt-ext.hpp>
#include <openssl/sha.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <string>
#include <vector>

static void require(bool valid, const char* reason)
{
    if(!valid)
    {
        std::fprintf(stderr, "Identification rejected: %s\n", reason);
        std::exit(1);
    }
}

static void check(hipError_t status)
{
    require(status == hipSuccess, hipGetErrorString(status));
}

static void check(hipblasStatus_t status)
{
    require(status == HIPBLAS_STATUS_SUCCESS, "hipBLASLt status");
}

static std::string digest(const void* data, size_t size)
{
    std::array<unsigned char, SHA256_DIGEST_LENGTH> hash{};
    require(SHA256(static_cast<const unsigned char*>(data), size, hash.data()), "sha256");
    std::string text;
    for(unsigned byte : hash)
    {
        char hex[3];
        std::snprintf(hex, sizeof(hex), "%02x", byte);
        text += hex;
    }
    return text;
}

static constexpr int pin = 729;
static constexpr uint64_t expectedUid = 366143595342083825ULL;
static constexpr unsigned columns = 128;
static constexpr auto mainHash = "72f43b314e54497ca083294d65ae45aaac90b5ad7e3cf2309df2f4007d795e18";
static constexpr auto postName = "Cijk_SH_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU8_VW4";

struct Buffer
{
    void* ptr = nullptr;
    explicit Buffer(size_t size)
    {
        if(size)
            check(hipMalloc(&ptr, size));
    }
    Buffer(const Buffer&) = delete;
    ~Buffer()
    {
        if(ptr)
            check(hipFree(ptr));
    }
};

struct Binding
{
    uint32_t rows, depth, split, word;
    hipStream_t stream;
    void *left, *right, *output, *workspace;
    unsigned main = 0, post = 0;
    hipFunction_t kernel = nullptr, reduce = nullptr;
    unsigned groups() const { return (rows / 64) * 2 * split; }
};

static Binding* active = nullptr;

extern "C" hipError_t hipExtModuleLaunchKernel(hipFunction_t function, uint32_t globalX, uint32_t globalY,
                                                uint32_t globalZ, uint32_t localX, uint32_t localY,
                                                uint32_t localZ, size_t shared, hipStream_t stream,
                                                void** params, void** extra, hipEvent_t start, hipEvent_t stop,
                                                uint32_t flags)
{
    static auto launch = reinterpret_cast<decltype(&hipExtModuleLaunchKernel)>(
        dlsym(RTLD_NEXT, "hipExtModuleLaunchKernel"));
    require(active && launch && function && !params && extra && extra[0] == HIP_LAUNCH_PARAM_BUFFER_POINTER
                && extra[1] && extra[2] == HIP_LAUNCH_PARAM_BUFFER_SIZE && extra[3]
                && extra[4] == HIP_LAUNCH_PARAM_END,
            "unexpected launch");
    auto& expected = *active;
    const bool post = expected.split > 1 && expected.main > expected.post;
    auto& bound = post ? expected.reduce : expected.kernel;
    if(!bound)
    {
        const auto symbol = hipKernelNameRef(function);
        require(symbol && (post ? !std::strcmp(symbol, postName) : digest(symbol, std::strlen(symbol)) == mainHash),
                "wrong device function");
        bound = function;
    }
    require(bound == function && stream == expected.stream && globalY == 1 && globalZ == 1 && localY == 1
                && localZ == 1 && localX == (post ? 256 : 128)
                && globalX == localX * (post ? expected.rows / 8 : expected.groups()),
            "wrong grid or function");
    const auto size = *static_cast<size_t*>(extra[3]);
    require(size == (post ? 160 : 208), "packet length");
    const auto* bytes = static_cast<const uint8_t*>(extra[1]);
    auto word = [&](unsigned offset) {
        uint32_t number;
        std::memcpy(&number, bytes + offset, sizeof(number));
        return number;
    };
    auto pointer = [&](unsigned offset) {
        void* value;
        std::memcpy(&value, bytes + offset, sizeof(value));
        return value;
    };
    if(post)
    {
        require(pointer(0) == expected.output && pointer(8) == expected.workspace && expected.workspace
                    && pointer(16) == expected.output && word(72) == 0x3f800000 && word(76) == 0
                    && word(120) == expected.rows && word(124) == columns && word(128) == 1
                    && word(132) == expected.split,
                "post-GSU path");
        ++expected.post;
    }
    else
    {
        void* target = expected.split > 1 ? expected.workspace : expected.output;
        if(word(4) != expected.word || word(8) != 0x08010008)
            std::fprintf(stderr, "Rejected launch words: %08x %08x\n", word(4), word(8));
        require(word(0) == 1 && word(4) == expected.word && word(8) == 0x08010008
                    && word(12) == expected.groups() && word(16) == expected.rows && word(20) == columns
                    && word(24) == 1 && word(28) == expected.depth && pointer(32) == expected.left
                    && pointer(40) == expected.right && word(48) == expected.depth && word(56) == expected.depth
                    && word(64) == 0x3f800000 && word(68) == 0 && target && pointer(72) == target
                    && pointer(80) == target && word(88) == expected.rows && word(96) == expected.rows,
                "main arguments");
        ++expected.main;
    }
    return launch(function, globalX, globalY, globalZ, localX, localY, localZ, shared, stream, params, extra,
                  start, stop, flags);
}

using Half = _Float16;

struct Problem
{
    const char* key;
    unsigned rows, depth, split;
    hipStream_t stream;
    Buffer left, right, output;

    Problem(const char* name, unsigned height, unsigned inner, unsigned parts)
        : key(name), rows(height), depth(inner), split(parts), left(2 * rows * depth),
          right(2 * columns * depth), output(2 * rows * columns)
    {
        check(hipStreamCreate(&stream));
    }

    void fill(const std::string& pattern) const
    {
        const bool exact = pattern == "exact";
        for(bool first : {true, false})
        {
            const unsigned extent = first ? rows : columns;
            std::vector<Half> data(size_t(extent) * depth);
            uint32_t seed = first ? 13579 : 24680;
            bool same = first ? pattern == "rows" : pattern == "cols";
            for(unsigned tile = 0; tile < extent; ++tile)
            {
                Half* dest = data.data() + tile * depth;
                if(same && tile)
                    std::memcpy(dest, data.data(), 2 * depth);
                else if(exact)
                    std::fill_n(dest, depth, Half((1 + tile % (first ? 7 : 5)) / 32.0f));
                else
                    for(unsigned inner = 0; inner < depth; ++inner)
                    {
                        seed = seed * 1664525u + 1013904223u;
                        dest[inner] = Half((int(seed >> 16) - 32768) * 0x1p-15f);
                    }
            }
            check(hipMemcpy(first ? left.ptr : right.ptr, data.data(), data.size() * 2, hipMemcpyHostToDevice));
        }
    }

    ~Problem() { check(hipStreamDestroy(stream)); }
};

struct Arm
{
    const Problem& problem;
    bool edit;
    float alpha = 1, beta = 0;
    Buffer scratch;
    Binding binding;
    hipblasLtHandle_t handle;
    hipblasLtMatrixLayout_t left, right, output;
    hipblasLtMatmulDesc_t desc;
    std::unique_ptr<hipblaslt_ext::Gemm> instance;

    Arm(const Problem& inputs, bool changed)
        : problem(inputs), edit(changed),
          scratch(edit && inputs.split > 1 ? 4 * inputs.rows * columns * inputs.split : 0),
          binding{inputs.rows, inputs.depth, edit ? inputs.split : 1, edit ? inputs.split : 0x01200001,
                  inputs.stream, inputs.left.ptr, inputs.right.ptr, inputs.output.ptr, scratch.ptr}
    {
        check(hipblasLtCreate(&handle));
        check(hipblasLtSetUniformSummationOrder(handle, int(edit)));
        check(hipblasLtMatrixLayoutCreate(&left, HIP_R_16F, inputs.depth, inputs.rows, inputs.depth));
        check(hipblasLtMatrixLayoutCreate(&right, HIP_R_16F, inputs.depth, columns, inputs.depth));
        check(hipblasLtMatrixLayoutCreate(&output, HIP_R_16F, inputs.rows, columns, inputs.rows));
        check(hipblasLtMatmulDescCreate(&desc, HIPBLAS_COMPUTE_32F, HIP_R_32F));
        hipblasOperation_t transpose = HIPBLAS_OP_T, normal = HIPBLAS_OP_N;
        int mode = int(edit);
        check(hipblasLtMatmulDescSetAttribute(desc, HIPBLASLT_MATMUL_DESC_TRANSA, &transpose, sizeof(transpose)));
        check(hipblasLtMatmulDescSetAttribute(desc, HIPBLASLT_MATMUL_DESC_TRANSB, &normal, sizeof(normal)));
        check(hipblasLtMatmulDescSetAttribute(desc, HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT,
                                              &mode, sizeof(mode)));
        std::vector<int> indices{pin};
        std::vector<hipblasLtMatmulHeuristicResult_t> results;
        check(hipblaslt_ext::getAlgosFromIndex(handle, indices, results));
        require(results.size() == 1, "missing index");
        check(results.front().state);
        auto& algo = results.front().algo;
        instance = std::make_unique<hipblaslt_ext::Gemm>(handle, desc, &alpha, inputs.left.ptr, left,
                    inputs.right.ptr, right, &beta, inputs.output.ptr, output, inputs.output.ptr, output);
        hipblaslt_ext::GemmTuning tuning;
        tuning.setSplitK(binding.split);
        size_t workspace = 0;
        check(instance->isAlgoSupported(algo, tuning, workspace));
        const auto uid = hipblaslt_ext::getUidFromAlgo(handle, algo);
        const auto index = hipblaslt_ext::getIndexFromAlgo(algo);
        const auto name = hipblaslt_ext::getKernelNameFromAlgo(handle, algo);
        const auto hash = digest(name.data(), name.size());
        require(index == pin && uid == expectedUid && hash == mainHash, "wrong solution");
        require(workspace == (scratch.ptr ? 4 * inputs.rows * columns * binding.split : 0), "workspace size");
        instance->setMaxWorkspaceBytes(workspace);
        check(instance->initialize(algo, tuning, scratch.ptr, true, inputs.stream));
        std::printf("BIND %s %d %u %u %u %d %lu %s %u %u %u %zu %s\n", problem.key, mode, inputs.rows,
                    columns, inputs.depth, index, uid, hash.c_str(), binding.split, binding.word,
                    binding.groups(), workspace, scratch.ptr ? postName : "direct");
    }

    void run()
    {
        const auto count = binding.main;
        active = &binding;
        check(instance->run(binding.stream));
        active = nullptr;
        require(binding.main == count + 1 && binding.post == (scratch.ptr ? binding.main : 0), "launch count");
    }

    void gate(const std::string& pattern)
    {
        std::string previous;
        for(unsigned trial = 0; trial < 2; ++trial)
        {
            std::vector<Half> data(columns * problem.rows);
            check(hipMemsetAsync(binding.output, trial ? 0xff : 0x55, 2 * data.size(), binding.stream));
            run();
            check(hipStreamSynchronize(binding.stream));
            check(hipMemcpy(data.data(), binding.output, 2 * data.size(), hipMemcpyDeviceToHost));
            unsigned differences = 0, nonzero = 0;
            for(unsigned column = 0; column < columns; ++column)
                for(unsigned row = 0; row < problem.rows; ++row)
                {
                    const auto offset = column * problem.rows + row;
                    const auto value = data[offset];
                    require(std::isfinite(float(value)), "nonfinite D");
                    nonzero += value != 0;
                    if(pattern == "exact")
                    {
                        const auto expected = Half((1 + row % 7) * (1 + column % 5) * problem.depth / 1024.0f);
                        differences += expected != value;
                    }
                    else
                    {
                        const auto origin = pattern == "rows" ? column * problem.rows : row;
                        differences += std::memcmp(&data[offset], &data[origin], 2) != 0;
                    }
                }
            const auto hash = digest(data.data(), 2 * data.size());
            require(nonzero && (trial == 0 || hash == previous), "unwritten or changing D");
            require(differences == 0 || (!edit && pattern == "rows"), "reference or bitwise failure");
            std::printf("GATE %s %d %s %u %u %u %s\n", problem.key, int(edit), pattern.c_str(), trial,
                        nonzero, differences, hash.c_str());
            previous = hash;
        }
    }

    ~Arm()
    {
        instance.reset();
        check(hipblasLtMatmulDescDestroy(desc));
        check(hipblasLtMatrixLayoutDestroy(left));
        check(hipblasLtMatrixLayoutDestroy(right));
        check(hipblasLtMatrixLayoutDestroy(output));
        check(hipblasLtDestroy(handle));
    }
};

static void experiment(const Problem& problem, bool measure)
{
    Arm base(problem, false), change(problem, true);
    for(auto pattern : {"exact", "rows", "cols"})
    {
        problem.fill(pattern);
        base.gate(pattern);
        change.gate(pattern);
    }
    if(measure)
    {
        problem.fill("general");
        hipEvent_t first, last;
        check(hipEventCreate(&first));
        check(hipEventCreate(&last));
        for(unsigned block = 0; block < 9; ++block)
            for(unsigned position = 0; position < 4; ++position)
            {
                Arm& arm = ((position == 1 || position == 2) != bool(block % 2)) ? change : base;
                for(int warm = 0; warm < 4; ++warm)
                    arm.run();
                check(hipEventRecord(first, problem.stream));
                for(int iteration = 0; iteration < 48; ++iteration)
                    arm.run();
                check(hipEventRecord(last, problem.stream));
                check(hipEventSynchronize(last));
                float elapsed;
                check(hipEventElapsedTime(&elapsed, first, last));
                std::printf("SLOT %s %u %u %d 48 %u %u %.9f\n", problem.key, block, position, int(arm.edit),
                            arm.binding.main, arm.binding.post, 1000.0 * elapsed / 48);
            }
        check(hipEventDestroy(last));
        check(hipEventDestroy(first));
    }
    std::printf("END %s %u %u %u %u\n", problem.key, base.binding.main, base.binding.post,
                change.binding.main, change.binding.post);
}

int main(int argc, char** argv)
{
    require(argc == 2 && (std::string(argv[1]) == "gate" || std::string(argv[1]) == "measure"), "stage");
    int runtime, driver;
    hipDeviceProp_t prop{};
    check(hipGetDeviceProperties(&prop, 0));
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    require(std::string(prop.gcnArchName).substr(0, std::strcspn(prop.gcnArchName, ":")) == "gfx1201"
                && prop.multiProcessorCount == 32 && prop.warpSize == 32, "device");
    std::printf("DEVICE gfx1201 %d %d %d %d\n", prop.multiProcessorCount, runtime, driver, prop.clockRate);
    const bool measure = std::string(argv[1]) == "measure";
    experiment(Problem("collision", 4352, 16384, 1), measure);
    experiment(Problem("replay", 3968, 15872, 8), measure);
}
