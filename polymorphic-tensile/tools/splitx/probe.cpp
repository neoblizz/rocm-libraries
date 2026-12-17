// Usage: PYTHONPATH=tools python3 -B -m splitx.collect gate local (only through the locked driver).
#include <dlfcn.h>
#include <hip/hip_ext.h>
#include <hip/hip_runtime.h>
#include <hipblaslt/hipblaslt-ext.hpp>
#include <openssl/sha.h>

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <string>
#include <vector>

static void require(bool condition, const char* reason)
{
    if(!condition)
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
    if(status != HIPBLAS_STATUS_SUCCESS)
    {
        std::printf("STATUS %d\n", int(status));
        require(false, "hipBLASLt");
    }
}

static std::string digest(const void* data, size_t bytes)
{
    std::array<unsigned char, SHA256_DIGEST_LENGTH> hash{};
    require(SHA256(static_cast<const unsigned char*>(data), bytes, hash.data()), "digest");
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
    size_t bytes;
    void* ptr{};

    explicit Buffer(size_t count) : bytes(count)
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

static uint16_t bf16(float value)
{
    uint32_t bits;
    std::memcpy(&bits, &value, 4);
    return (bits + 0x7fff + ((bits >> 16) & 1)) >> 16;
}

static uint16_t sample(unsigned value)
{
    value ^= value >> 16;
    value *= 0x7feb352dU;
    value ^= value >> 15;
    value *= 0x846ca68bU;
    value ^= value >> 16;
    return bf16((int(value >> 16) - 32768) * 0x1p-15f * float(1U << (value % 10)) * 0x1p-4f);
}

struct Problem
{
    std::string arch, symbol, helper;
    unsigned rows, cols, depth, parts, tiles, threads, packed, mapping;
    int index;
    uint64_t uid;
    bool measure;
    std::array<std::string, 3> captured;
    Buffer left, right, output, workspace;
    hipStream_t stream{};

    explicit Problem(char** args)
        : arch(args[2]), symbol(args[8]), helper(args[9]), rows(std::stoul(args[3])), cols(std::stoul(args[4])),
          depth(std::stoul(args[5])), parts(std::stoul(args[10])), tiles(std::stoul(args[11])),
          threads(std::stoul(args[12])), packed(std::stoul(args[13])), mapping(std::stoul(args[14])),
          index(std::stoi(args[6])), uid(std::stoull(args[7])), measure(std::string(args[1]) == "measure"),
          captured{args[15], args[16], args[17]}, left(2ULL * rows * depth), right(2ULL * cols * depth),
          output(2ULL * rows * cols), workspace(std::stoull(args[18]))
    {
        require((measure || std::string(args[1]) == "gate") && (parts == 2 || parts == 4)
                    && workspace.bytes >= 4ULL * parts * rows * cols && workspace.bytes <= (256ULL << 20)
                    && rows && cols && depth && tiles, "plan");
        check(hipStreamCreate(&stream));
    }

    unsigned exactCount() const { return 1U << (31 - __builtin_clz(depth)); }

    void fill(const std::string& pattern) const
    {
        for(bool first : {true, false})
        {
            const auto& target = first ? left : right;
            const bool repeated = pattern == (first ? "rows" : "cols");
            std::vector<uint16_t> data(target.bytes / 2);
            for(unsigned tile = 0; tile < (first ? rows : cols); ++tile)
            {
                uint16_t* dest = data.data() + size_t(tile) * depth;
                if(repeated && tile)
                    std::memcpy(dest, data.data(), 2 * depth);
                else if(pattern == "exact")
                {
                    for(unsigned inner = 0; inner < depth; ++inner)
                    {
                        const bool vary = (inner % 101) < 33;
                        const float sign = !first && inner < (depth - exactCount()) / 2 ? -1.f : 1.f;
                        dest[inner] = bf16(sign * (1 + tile % (first ? 7 : 5)) * (1 + (vary == first)) / 32.f);
                    }
                }
                else
                    for(unsigned inner = 0; inner < depth; ++inner)
                        dest[inner] = sample((depth * tile + inner) ^ (first ? 13579U : 24680U));
            }
            check(hipMemcpy(target.ptr, data.data(), target.bytes, hipMemcpyHostToDevice));
        }
    }

    ~Problem() { check(hipStreamDestroy(stream)); }
};

struct Packet
{
    hipFunction_t function{};
    std::vector<uint32_t> raw;
    unsigned count{};

    void bind(hipFunction_t handle, const void* data, size_t bytes, const Problem& problem,
              bool edit, bool post, unsigned groups, unsigned width)
    {
        ++count;
        if(function)
        {
            require(handle == function && bytes == 4 * raw.size() && !std::memcmp(raw.data(), data, bytes),
                    "changed launch");
            return;
        }
        function = handle;
        const char* name = hipKernelNameRef(handle);
        require(name, "missing symbol");
        const auto symbol = digest(name, std::strlen(name));
        const bool local = problem.arch == "gfx1201";
        std::printf("KERNEL %d %d %s %zu %u %u\n", edit, post, symbol.c_str(), bytes, groups, width);
        require(post ? name == problem.helper : symbol == problem.symbol, "wrong function");
        require(bytes == (post ? (local ? 160 : 96) : problem.packed) && bytes % 4 == 0, "packet length");
        raw.resize(bytes / 4);
        std::memcpy(raw.data(), data, bytes);
        auto packet = raw;
        auto address = [&](size_t offset, const Buffer& expected, uint32_t tag) {
            void* pointer;
            std::memcpy(&pointer, raw.data() + offset / 4, 8);
            require(pointer && pointer == expected.ptr, "wrong pointer");
            packet[offset / 4] = tag;
            packet[offset / 4 + 1] = 0;
        };
        if(post)
        {
            address(0, problem.output, 3);
            address(8, problem.workspace, 4);
            address(16, problem.output, 3);
            const unsigned scalar = local ? 18 : 6;
            const unsigned shape = local ? 30 : 14;
            require(std::all_of(raw.begin() + 6, raw.begin() + scalar, [](unsigned word) { return !word; }),
                    "post epilogue");
            require(raw[scalar] == 0x3f800000 && !raw[scalar + 1] && raw[shape] == problem.rows
                        && raw[shape + 1] == problem.cols && raw[shape + 2] == 1
                        && raw[shape + 3] == problem.parts, "post path");
        }
        else
        {
            address(32, problem.left, 1);
            address(40, problem.right, 2);
            address(72, edit ? problem.workspace : problem.output, edit ? 4 : 3);
            address(80, edit ? problem.workspace : problem.output, edit ? 4 : 3);
            if(local)
            {
                const unsigned start = bytes == 208 ? 27 : 26;
                require(std::all_of(raw.begin() + start, raw.begin() + start + 12,
                                    [](unsigned word) { return !word; }), "main epilogue");
            }
            require(raw[0] == 1 && raw[1] == (edit ? problem.parts : 1) && raw[2] == problem.mapping
                        && raw[3] == groups && raw[4] == problem.rows && raw[5] == problem.cols
                        && raw[6] == 1 && raw[7] == problem.depth && raw[12] == problem.depth
                        && raw[14] == problem.depth && raw[16] == 0x3f800000 && !raw[17]
                        && raw[22] == problem.rows && raw[24] == problem.rows, "main packet");
        }
        const auto hash = digest(packet.data(), bytes);
        std::printf("PACK %d %d %s", edit, post, hash.c_str());
        for(auto word : packet)
            std::printf(" %u", word);
        std::puts("");
        require(problem.captured[edit + post] == (problem.measure ? hash : "-"), "wrong gate packet");
    }
};

struct Binding
{
    const Problem& problem;
    bool edit;
    Packet main, post;
};

static Binding* active{};

extern "C" hipError_t hipExtModuleLaunchKernel(hipFunction_t function, uint32_t globalX, uint32_t globalY,
                                               uint32_t globalZ, uint32_t localX, uint32_t localY,
                                               uint32_t localZ, size_t shared, hipStream_t stream,
                                               void** params, void** extra, hipEvent_t start, hipEvent_t stop,
                                               uint32_t flags)
{
    static auto launch = reinterpret_cast<decltype(&hipExtModuleLaunchKernel)>(
        dlsym(RTLD_NEXT, "hipExtModuleLaunchKernel"));
    require(active && launch && function && !params && extra && !start && !stop && !flags && !shared
                && extra[0] == HIP_LAUNCH_PARAM_BUFFER_POINTER && extra[1]
                && extra[2] == HIP_LAUNCH_PARAM_BUFFER_SIZE && extra[3] && extra[4] == HIP_LAUNCH_PARAM_END,
            "not a packed launch");
    auto& state = *active;
    const auto& problem = state.problem;
    const bool post = state.edit && state.main.count > state.post.count;
    const unsigned width = post ? 256 : problem.threads;
    const unsigned groups = post ? (problem.rows * problem.cols + 1023) / 1024
                                 : problem.tiles * (state.edit ? problem.parts : 1);
    require(stream == problem.stream && globalX == groups * width && localX == width
                && localY == 1 && localZ == 1 && globalY == 1 && globalZ == 1, "grid");
    auto& packet = post ? state.post : state.main;
    packet.bind(function, extra[1], *static_cast<size_t*>(extra[3]), problem, state.edit, post, groups, width);
    return launch(function, globalX, globalY, globalZ, localX, localY, localZ, shared,
                  stream, params, extra, start, stop, flags);
}

struct Arm
{
    Binding binding;
    float alpha = 1, beta = 0;
    hipblasLtHandle_t handle{};
    hipblasLtMatrixLayout_t left{}, right{}, output{};
    hipblasLtMatmulDesc_t desc{};
    std::unique_ptr<hipblaslt_ext::Gemm> instance;

    Arm(const Problem& problem, bool edit) : binding{problem, edit, {}, {}}
    {
        check(hipblasLtCreate(&handle));
        int mode = 1;
        check(hipblasLtSetUniformSummationOrder(handle, mode));
        check(hipblasLtMatrixLayoutCreate(&left, HIP_R_16BF, problem.depth, problem.rows, problem.depth));
        check(hipblasLtMatrixLayoutCreate(&right, HIP_R_16BF, problem.depth, problem.cols, problem.depth));
        check(hipblasLtMatrixLayoutCreate(&output, HIP_R_16BF, problem.rows, problem.cols, problem.rows));
        check(hipblasLtMatmulDescCreate(&desc, HIPBLAS_COMPUTE_32F, HIP_R_32F));
        hipblasOperation_t transpose = HIPBLAS_OP_T, normal = HIPBLAS_OP_N;
        check(hipblasLtMatmulDescSetAttribute(desc, HIPBLASLT_MATMUL_DESC_TRANSA, &transpose, sizeof(transpose)));
        check(hipblasLtMatmulDescSetAttribute(desc, HIPBLASLT_MATMUL_DESC_TRANSB, &normal, sizeof(normal)));
        check(hipblasLtMatmulDescSetAttribute(desc, HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT,
                                             &mode, sizeof(mode)));
        hipblasLtMatmulPreference_t pref{};
        check(hipblasLtMatmulPreferenceCreate(&pref));
        uint64_t budget = 256ULL << 20;
        check(hipblasLtMatmulPreferenceSetAttribute(pref, HIPBLASLT_MATMUL_PREF_MAX_WORKSPACE_BYTES,
                                                   &budget, sizeof(budget)));
        hipblasLtMatmulHeuristicResult_t result{};
        int returned = 0;
        check(hipblasLtMatmulAlgoGetHeuristic(handle, desc, left, right, output, output, pref, 1, &result, &returned));
        check(hipblasLtMatmulPreferenceDestroy(pref));
        require(returned == 1, "no top1");
        check(result.state);
        auto& algo = result.algo;
        auto identity = [&](const char* tag) {
            const auto index = hipblaslt_ext::getIndexFromAlgo(algo);
            const auto uid = hipblaslt_ext::getUidFromAlgo(handle, algo);
            const auto name = hipblaslt_ext::getKernelNameFromAlgo(handle, algo);
            const auto hash = digest(name.data(), name.size());
            std::printf("%s %d %d %llu %s\n", tag, edit, index, static_cast<unsigned long long>(uid), hash.c_str());
            require(index == problem.index && uid == problem.uid && hash == problem.symbol, "incumbent mismatch");
        };
        identity("PICK");
        instance = std::make_unique<hipblaslt_ext::Gemm>(handle, desc, &alpha, problem.left.ptr, left,
                    problem.right.ptr, right, &beta, problem.output.ptr, output, problem.output.ptr, output);
        hipblaslt_ext::GemmTuning tuning;
        tuning.setSplitK(edit ? problem.parts : 1);
        size_t bytes = 0;
        check(instance->isAlgoSupported(algo, tuning, bytes));
        identity("BIND");
        std::printf("SPACE %d %zu\n", edit, bytes);
        require(bytes == (edit ? problem.workspace.bytes : 0), "workspace");
        instance->setMaxWorkspaceBytes(bytes);
        check(instance->initialize(algo, tuning, edit ? problem.workspace.ptr : nullptr, true, problem.stream));
    }

    void run()
    {
        const auto count = binding.main.count;
        active = &binding;
        check(instance->run(binding.problem.stream));
        active = nullptr;
        require(binding.main.count == count + 1 && binding.post.count == (binding.edit ? count + 1 : 0),
                "launch count");
    }

    void gate(const std::string& pattern)
    {
        const auto& problem = binding.problem;
        std::string previous;
        std::vector<uint16_t> data(problem.output.bytes / 2);
        for(unsigned trial = 0; trial < 2; ++trial)
        {
            for(const auto* buffer : {&problem.output, &problem.workspace})
                check(hipMemsetAsync(buffer->ptr, trial ? 0xff : 0x55, buffer->bytes, problem.stream));
            run();
            check(hipStreamSynchronize(problem.stream));
            check(hipMemcpy(data.data(), problem.output.ptr, problem.output.bytes, hipMemcpyDeviceToHost));
            unsigned differences = 0, nonzero = 0;
            for(unsigned col = 0; col < problem.cols; ++col)
                for(unsigned row = 0; row < problem.rows; ++row)
                {
                    const unsigned pos = col * problem.rows + row;
                    const auto value = data[pos];
                    require((value & 0x7f80) != 0x7f80, "nonfinite");
                    nonzero += (value & 0x7fff) != 0;
                    const auto expected = pattern == "exact"
                        ? bf16((1 + row % 7) * (1 + col % 5) * problem.exactCount() / 512.f)
                        : data[pattern == "rows" ? col * problem.rows : row];
                    differences += expected != value;
                }
            const auto checksum = digest(data.data(), problem.output.bytes);
            std::printf("GATE %s %d %u %u %u %s\n", pattern.c_str(), binding.edit, trial,
                        nonzero, differences, checksum.c_str());
            require(!differences && nonzero && (!trial || previous == checksum), "product or axis validation");
            previous = checksum;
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

static void timed(const Problem& problem, Arm& base, Arm& change)
{
    problem.fill("general");
    base.run();
    change.run();
    check(hipStreamSynchronize(problem.stream));
    hipEvent_t begin, end;
    check(hipEventCreate(&begin));
    check(hipEventCreate(&end));
    for(unsigned block = 0; block < 8; ++block)
        for(unsigned slot = 0; slot < 4; ++slot)
        {
            const bool edit = (slot == 1 || slot == 2) != bool(block % 2);
            auto& arm = edit ? change : base;
            for(unsigned warm = 0; warm < 4; ++warm)
                arm.run();
            check(hipEventRecord(begin, problem.stream));
            const auto first = std::chrono::steady_clock::now();
            for(unsigned hot = 0; hot < 48; ++hot)
                arm.run();
            const auto last = std::chrono::steady_clock::now();
            check(hipEventRecord(end, problem.stream));
            check(hipEventSynchronize(end));
            float elapsed;
            check(hipEventElapsedTime(&elapsed, begin, end));
            const double host = std::chrono::duration<double, std::micro>(last - first).count();
            std::printf("SLOT %u %u %d 48 %u %u %.9f %.9f\n", block, slot, edit, arm.binding.main.count,
                        arm.binding.post.count, elapsed * 1000.0 / 48, host / 48);
        }
    check(hipEventDestroy(end));
    check(hipEventDestroy(begin));
}

int main(int argc, char** argv)
{
    std::setvbuf(stdout, nullptr, _IOLBF, 0);
    require(argc == 19 && std::getenv("PT_SPLITX_LOCKED"), "locked driver required");
    const std::string arch = argv[2];
    hipDeviceProp_t properties{};
    int runtime, driver, devices;
    check(hipGetDeviceCount(&devices));
    check(hipGetDeviceProperties(&properties, 0));
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    require(devices == 1 && arch == std::string(properties.gcnArchName).substr(0, std::strcspn(properties.gcnArchName, ":"))
                && properties.multiProcessorCount == (arch == "gfx942" ? 304 : 32), "device");
    std::printf("DEVICE %s %d %d %d %d\n", arch.c_str(), properties.multiProcessorCount,
                runtime, driver, properties.clockRate);
    Problem problem(argv);
    Arm base(problem, false), change(problem, true);
    if(problem.measure)
        timed(problem, base, change);
    else
        for(const auto* pattern : {"exact", "rows", "cols"})
        {
            problem.fill(pattern);
            base.gate(pattern);
            change.gate(pattern);
        }
    std::printf("END %u %u %u %u\n", base.binding.main.count, base.binding.post.count,
                change.binding.main.count, change.binding.post.count);
}
