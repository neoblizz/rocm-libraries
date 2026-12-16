// Usage: build.sh client; run.py verify|bench CELL [CHUNK] under gpu-lock.
#include <hip/hip_ext.h>
#include <hip/hip_runtime.h>
#include <hipblaslt/hipblaslt-ext.hpp>
#include <hipblaslt/hipblaslt.h>
#include <openssl/sha.h>

#include <algorithm>
#include <array>
#include <bit>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

using Bytes = std::vector<unsigned char>;

static void require(bool ok, const char* reason)
{
    if(!ok)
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

static std::string sha(const void* data, size_t count)
{
    unsigned char hash[SHA256_DIGEST_LENGTH];
    require(SHA256(static_cast<const unsigned char*>(data), count, hash), "SHA256");
    std::ostringstream out;
    out << std::hex << std::setfill('0');
    for(auto byte : hash)
        out << std::setw(2) << int(byte);
    return out.str();
}

static std::string sha(const Bytes& data)
{
    return sha(data.data(), data.size());
}

static hipDataType type(char letter)
{
    switch(letter)
    {
    case 'b': return HIP_R_8F_E5M2;
    case 'f': return HIP_R_8F_E4M3;
    case 'h': return HIP_R_16F;
    default: throw std::runtime_error("bad input dtype");
    }
}

struct Problem
{
    std::string name, dtype, symbol;
    int rows, columns, depth, height, width, unroll, threads, index;
    uint64_t uid;
    int groups() const { return (rows / height) * (columns / width); }
    int period() const { return depth * (dtype == "hh" ? 2 : 1); }
    size_t resultSize() const { return size_t(rows) * columns * (dtype == "hh" ? 2 : 4); }

    void guard() const
    {
        require(dtype == "bb" || dtype == "ff" || dtype == "fb" || dtype == "hh", "dtype");
        require(rows > 0 && columns > 0 && depth > 0 && height > 0 && width > 0 && unroll > 0
                    && rows % height == 0 && columns % width == 0 && depth % unroll == 0
                    && height % 2 == 0 && width % 2 == 0 && std::has_single_bit(unsigned(period()))
                    && (depth == 4096 || depth == 8192) && (threads == 128 || threads == 256)
                    && size_t(std::max(rows, columns)) * period() < (1ull << 32)
                    && index >= 0 && uid > 0,
                "unsupported shape");
    }
};

struct Buffer
{
    void* allocation = nullptr;
    void* pointer = nullptr;

    Buffer(size_t bytes, size_t align)
    {
        check(hipMalloc(&allocation, bytes + align - 1));
        pointer = reinterpret_cast<void*>((uintptr_t(allocation) + align - 1) & ~(align - 1));
        require(pointer && uintptr_t(pointer) % align == 0, "unaligned base");
    }
    Buffer(const Buffer&) = delete;
    ~Buffer() { (void)hipFree(allocation); }
};

template <typename Value>
static uint16_t encode(Value value)
{
    uint16_t result = 0;
    static_assert(sizeof(Value) <= sizeof(result));
    std::memcpy(&result, &value, sizeof(value));
    return result;
}

static uint16_t bits(float number, char dtype)
{
    const auto halfValue = static_cast<_Float16>(number);
    if(dtype == 'h')
        return encode(halfValue);
    if(dtype == 'b')
        return encode(hipblaslt_bf8(halfValue));
    return encode(hipblaslt_f8(halfValue));
}

static int leftValue(int row) { return 1 + row % 7; }
static int rightValue(int column) { return (1 + column % 5) * (column % 2 ? -1 : 1); }

static void fill(Buffer& buffer, const Problem& problem, bool left, const std::string& pattern)
{
    const char dtype = problem.dtype[left ? 0 : 1];
    const int extent = left ? problem.rows : problem.columns;
    const int size = dtype == 'h' ? 2 : 1;
    std::array<uint16_t, 65536> values{};
    for(unsigned code = 0; code < values.size(); ++code)
    {
        float magnitude = std::exp2(-6.0f + (code & 32767) * (12.0f / 32768));
        values[code] = bits(code < 32768 ? magnitude : -magnitude, dtype);
    }
    uint32_t state = (left ? 0x6583ca57u : 0x7b3d2633u) ^ (pattern == "columns" ? 0xd4756782u : 0);
    Bytes host(size_t(extent) * problem.period());
    for(int outer = 0; outer < extent; ++outer)
    {
        auto destination = host.data() + size_t(outer) * problem.period();
        if(!left && pattern == "columns" && outer)
        {
            std::memcpy(destination, host.data(), problem.period());
            continue;
        }
        auto exact = bits(left ? leftValue(outer) : rightValue(outer), dtype);
        for(int inner = 0; inner < problem.depth; ++inner)
        {
            state ^= state << 13;
            state ^= state >> 17;
            state ^= state << 5;
            const auto value = pattern == "exact" ? exact : values[state >> 16];
            destination[inner * size] = value & 255;
            if(size == 2)
                destination[inner * size + 1] = value >> 8;
        }
    }
    check(hipMemcpy(buffer.pointer, host.data(), host.size(), hipMemcpyHostToDevice));
}

struct Inputs
{
    Buffer left, right, output;
    hipStream_t stream;

    explicit Inputs(const Problem& problem)
        : left(size_t(problem.rows) * problem.period(), 2 * problem.period()),
          right(size_t(problem.columns) * problem.period(), 2 * problem.period()),
          output(problem.resultSize(), 256)
    {
        check(hipStreamCreate(&stream));
    }

    void prepare(const Problem& problem, const std::string& pattern)
    {
        fill(left, problem, true, pattern);
        fill(right, problem, false, pattern);
    }

    template <class Launch>
    Bytes validate(const Problem& problem, const std::string& pattern, char arm, int trial, Launch launch)
    {
        check(hipMemsetAsync(output.pointer, 0xff, problem.resultSize(), stream));
        launch();
        check(hipStreamSynchronize(stream));
        Bytes host(problem.resultSize());
        check(hipMemcpy(host.data(), output.pointer, host.size(), hipMemcpyDeviceToHost));
        size_t mismatches = 0;
        int first = -1;
        const int size = problem.dtype == "hh" ? 2 : 4;
        for(int column = 0; column < problem.columns; ++column)
            for(int row = 0; row < problem.rows; ++row)
            {
                auto element = host.data() + (row + size_t(column) * problem.rows) * size;
                float value;
                if(size == 2)
                {
                    _Float16 halfValue;
                    std::memcpy(&halfValue, element, size);
                    value = halfValue;
                }
                else
                    std::memcpy(&value, element, size);
                require(std::isfinite(value), "nonfinite or unwritten output");
                if(pattern == "exact")
                    require(value == leftValue(row) * rightValue(column) * problem.depth * 0x1p-10f,
                            "integer reference failed");
                if(pattern == "columns" && std::memcmp(element, host.data() + row * size, size))
                {
                    ++mismatches;
                    if(first == -1)
                        first = column;
                }
            }
        require((arm == 'A' || arm == 'N') || mismatches == 0, "column contract broken");
        std::cout << "VALID " << arm << ' ' << pattern << ' ' << trial << ' ' << host.size() << ' '
                  << problem.columns << ' ' << mismatches << ' ' << first << ' ' << sha(host) << ' '
                  << sha(host.data(), problem.rows * size) << std::endl;
        return host;
    }

    ~Inputs() { (void)hipStreamDestroy(stream); }
};

static void probe(const Problem& problem, Inputs& tensors, char arm)
{
    const int mode = arm == 'A' ? 0 : 2;
    hipblasLtHandle_t handle;
    check(hipblasLtCreate(&handle));
    hipblasLtMatrixLayout_t left, right, output;
    check(hipblasLtMatrixLayoutCreate(&left, type(problem.dtype[0]), problem.depth, problem.rows, problem.depth));
    check(hipblasLtMatrixLayoutCreate(&right, type(problem.dtype[1]), problem.depth, problem.columns, problem.depth));
    check(hipblasLtMatrixLayoutCreate(&output, problem.dtype == "hh" ? HIP_R_16F : HIP_R_32F,
                                      problem.rows, problem.columns, problem.rows));
    hipblasLtMatmulDesc_t operation;
    check(hipblasLtMatmulDescCreate(&operation, HIPBLAS_COMPUTE_32F, HIP_R_32F));
    hipblasOperation_t transpose = HIPBLAS_OP_T, normal = HIPBLAS_OP_N;
    check(hipblasLtMatmulDescSetAttribute(operation, HIPBLASLT_MATMUL_DESC_TRANSA, &transpose, sizeof(transpose)));
    check(hipblasLtMatmulDescSetAttribute(operation, HIPBLASLT_MATMUL_DESC_TRANSB, &normal, sizeof(normal)));
    check(hipblasLtMatmulDescSetAttribute(operation, HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT,
                                          &mode, sizeof(mode)));
    std::vector<int> indices{problem.index};
    std::vector<hipblasLtMatmulHeuristicResult_t> pins;
    check(hipblaslt_ext::getAlgosFromIndex(handle, indices, pins));
    require(pins.size() == 1, "missing or multiple pins");
    check(pins[0].state);
    auto& algo = pins[0].algo;
    const float alpha = 0x1p-10f, beta = 0.0f;
    size_t workspace = 0;
    check(hipblaslt_ext::matmulIsAlgoSupported(handle, operation, &alpha, left, right, &beta,
                                               output, output, algo, workspace));
    const int selected = hipblaslt_ext::getIndexFromAlgo(algo);
    const uint64_t uid = hipblaslt_ext::getUidFromAlgo(handle, algo);
    const auto symbol = hipblaslt_ext::getKernelNameFromAlgo(handle, algo);
    require(selected == problem.index && uid == problem.uid && symbol == problem.symbol && !workspace,
            "invalid binding");
    std::cout << "OBS " << arm << ' ' << mode << ' ' << selected << ' ' << uid << ' '
              << sha(symbol.data(), symbol.size()) << ' ' << workspace << std::endl;
    tensors.prepare(problem, "general");
    tensors.validate(problem, "general", arm, 0, [&] {
        check(hipblasLtMatmul(handle, operation, &alpha, tensors.left.pointer, left, tensors.right.pointer,
                              right, &beta, tensors.output.pointer, output, tensors.output.pointer, output,
                              &algo, nullptr, 0, tensors.stream));
    });
    check(hipblasLtMatmulDescDestroy(operation));
    check(hipblasLtMatrixLayoutDestroy(output));
    check(hipblasLtMatrixLayoutDestroy(right));
    check(hipblasLtMatrixLayoutDestroy(left));
    check(hipblasLtDestroy(handle));
}

struct Image
{
    hipModule_t module;
    hipFunction_t function;
    std::string hash, observed;

    Image(const std::string& path, const std::string& symbol)
    {
        std::ifstream file(path, std::ios::binary | std::ios::ate);
        require(file.good() && file.tellg() > 0, "missing module");
        Bytes bytes(file.tellg());
        file.seekg(0);
        file.read(reinterpret_cast<char*>(bytes.data()), bytes.size());
        require(file.good(), "short module");
        hash = sha(bytes);
        check(hipModuleLoadData(&module, bytes.data()));
        check(hipModuleGetFunction(&function, module, symbol.c_str()));
        auto name = hipKernelNameRef(function);
        require(name && name == symbol, "unexpected runtime symbol");
        observed = sha(name, std::strlen(name));
    }
    Image(const Image&) = delete;
    ~Image() { (void)hipModuleUnload(module); }
};

struct Dispatch
{
    const Image& image;
    const Problem& problem;
    Bytes packet;
    std::string binding;

    Dispatch(const Image& image, const Problem& problem, const Inputs& inputs, const std::string& hex, char arm)
        : image(image), problem(problem)
    {
        require(hex.size() == 408 || hex.size() == 416, "packet size");
        for(size_t offset = 0; offset < hex.size(); offset += 2)
            packet.push_back(std::stoul(hex.substr(offset, 2), nullptr, 16));
        std::array<uint32_t, 8> header;
        std::memcpy(header.data(), packet.data(), sizeof(header));
        require(header[0] == 1 && (header[1] & 0xffff) == 1 && header[2] == 0x08010008
                    && header[3] == problem.groups() && header[4] == problem.rows
                    && header[5] == problem.columns && header[6] == 1 && header[7] == problem.depth,
                "launch envelope");
        const int mode = arm == 'A' || arm == 'N' ? 0 : 2;
        require(mode == 0 || header[1] >> 29 == 0, "column mode is not mapping zero");
        std::ostringstream fields;
        fields << arm << ' ' << mode << ' ' << problem.index << ' ' << problem.uid << ' '
               << image.observed << ' ' << image.hash << ' ' << sha(packet) << ' ' << header[1]
               << ' ' << problem.groups() << ' ' << problem.threads;
        binding = fields.str();
        std::cout << "DISPATCH " << binding << std::endl;
        static_assert(sizeof(void*) == 8);
        for(auto [offset, value] : {std::pair{32, inputs.left.pointer}, {40, inputs.right.pointer},
                                   {72, inputs.output.pointer}, {80, inputs.output.pointer}})
            std::memcpy(packet.data() + offset, &value, sizeof(value));
    }

    void launch(hipStream_t stream)
    {
        size_t length = packet.size();
        void* extra[] = {HIP_LAUNCH_PARAM_BUFFER_POINTER, packet.data(), HIP_LAUNCH_PARAM_BUFFER_SIZE,
                         &length, HIP_LAUNCH_PARAM_END};
        check(hipExtModuleLaunchKernel(image.function, problem.groups() * problem.threads, 1, 1,
                                       problem.threads, 1, 1, 0, stream, nullptr, extra, nullptr, nullptr));
    }
};

static void replay(const Problem& problem, Inputs& inputs, char** args, bool verify)
{
    const Image base(args[14], problem.symbol), ring(args[15], problem.symbol);
    require(base.function != ring.function && base.hash != ring.hash, "aliased images");
    const int chunk = std::stoi(args[18]), launches = std::stoi(args[19]);
    require(launches > 0 && (verify ? chunk == -1 : chunk >= 0), "stage");
    const std::string arms = "ACNR";
    std::vector<Dispatch> calls;
    for(auto arm : arms)
        calls.emplace_back(arm == 'R' ? ring : base, problem, inputs,
                           arm == 'A' || arm == 'N' ? args[16] : args[17], arm);
    for(std::string pattern : {"exact", "columns", "general"})
    {
        if(!verify && pattern != "general")
            continue;
        inputs.prepare(problem, pattern);
        Bytes on, column;
        for(size_t index = 0; index < arms.size(); ++index)
        {
            auto& reference = index % 2 == 0 ? on : column;
            for(int trial = 0; trial < (verify ? 3 : 1); ++trial)
            {
                Bytes result = inputs.validate(problem, pattern, arms[index], trial,
                                               [&] { calls[index].launch(inputs.stream); });
                if(reference.empty())
                    reference = std::move(result);
                else
                    require(reference == result, "byte mismatch against reference");
            }
        }
        if(pattern == "exact" || problem.name == "gate128")
            require(on == column, "identity control");
    }
    if(verify)
        return;

    std::array<hipEvent_t, 8> events;
    for(auto& event : events)
        check(hipEventCreate(&event));
    for(int local = 0; local < 8; ++local)
    {
        std::string order = arms.substr(local / 2) + arms.substr(0, local / 2);
        if(local % 2)
            std::reverse(order.begin(), order.end());
        order += std::string(order.rbegin(), order.rend());
        for(int slot = 0; slot < 8; ++slot)
        {
            Dispatch& dispatch = calls.at(arms.find(order[slot]));
            std::this_thread::sleep_for(std::chrono::milliseconds(12));
            for(int warm = 0; warm < 2 * launches; ++warm)
                dispatch.launch(inputs.stream);
            for(size_t position = 0; position < events.size(); ++position)
            {
                check(hipEventRecord(events[position], inputs.stream));
                if(position + 1 != events.size())
                    for(int repeat = 0; repeat < launches; ++repeat)
                        dispatch.launch(inputs.stream);
            }
            check(hipEventSynchronize(events.back()));
            std::cout << "SLOT " << 8 * chunk + local << ' ' << slot << ' ' << dispatch.binding
                      << ' ' << launches;
            for(size_t position = 1; position < events.size(); ++position)
            {
                float elapsed;
                check(hipEventElapsedTime(&elapsed, events[position - 1], events[position]));
                require(std::isfinite(elapsed) && elapsed > 0, "bad event");
                std::cout << ' ' << std::fixed << std::setprecision(9) << 1000.0 * elapsed / launches;
            }
            std::cout << std::endl;
        }
    }
    for(auto event : events)
        check(hipEventDestroy(event));
}

int main(int argc, char** argv)
try
{
    require(std::getenv("PANEL_UNDER_LOCK") && std::string(std::getenv("PANEL_UNDER_LOCK")) == "1",
            "use run.py");
    require(argc == 15 || argc == 20, "bad CLI");
    const std::string action = argv[1];
    const Problem problem{argv[2], argv[3], argv[4], std::stoi(argv[5]), std::stoi(argv[6]),
                          std::stoi(argv[7]), std::stoi(argv[8]), std::stoi(argv[9]), std::stoi(argv[10]),
                          std::stoi(argv[11]), std::stoi(argv[12]), std::stoull(argv[13])};
    problem.guard();
    require((action == "probe" && argc == 15) || ((action == "verify" || action == "bench") && argc == 20),
            "wrong task");
    int runtime, driver, device;
    hipDeviceProp_t properties{};
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    check(hipGetDevice(&device));
    check(hipGetDeviceProperties(&properties, device));
    require(std::string(properties.gcnArchName).starts_with("gfx1201"), "wrong device");
    std::cout << "DEVICE " << properties.gcnArchName << ' ' << properties.multiProcessorCount << ' '
              << runtime << ' ' << driver << ' ' << properties.clockRate << std::endl;
    std::cout << "START " << action << ' ' << problem.name << ' ' << problem.dtype << ' '
              << problem.rows << ' ' << problem.columns << ' ' << problem.depth << ' ' << problem.index
              << ' ' << problem.uid << std::endl;
    Inputs inputs(problem);
    if(action == "probe")
        probe(problem, inputs, argv[14][0]);
    else
        replay(problem, inputs, argv, action == "verify");
    check(hipDeviceSynchronize());
    std::cout << "COMPLETE " << action << ' ' << problem.name << std::endl;
    return 0;
}
catch(const std::exception& error)
{
    std::cerr << "FAILED " << error.what() << '\n';
    return 1;
}
