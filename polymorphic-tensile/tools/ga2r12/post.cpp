// Usage: tools/ga2r12/pool.sh run (frozen synthetic primitives on a locked MI300X only).
#include <hip/hip_runtime.h>
#include <hip/hip_bf16.h>
#include <hip/hip_fp16.h>
#include <hip/hip_fp8.h>

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <string>
#include <strings.h>
#include <vector>

static void require(bool condition, const char* reason) {
    if (!condition) {
        std::fprintf(stderr, "%s\n", reason);
        std::exit(1);
    }
}

static void check(hipError_t result) {
    require(result == hipSuccess, hipGetErrorString(result));
}

constexpr unsigned threads = 256;
constexpr unsigned guard = 256;

__host__ __device__ unsigned pattern(unsigned index) {
    unsigned value = (index ^ (index >> 10)) * 0x9e3779b9u;
    return 1 + ((value ^ (value >> 17)) & 7);
}

__global__ void planes(float4* data, unsigned vectors) {
    unsigned index = blockIdx.x * blockDim.x + threadIdx.x;
    if (index >= 2 * vectors) return;
    const unsigned base = 4 * (index < vectors ? index : index - vectors);
    const float scale = index < vectors ? .25f : .75f;
    data[index] = make_float4(scale * pattern(base), scale * pattern(base + 1),
                              scale * pattern(base + 2), scale * pattern(base + 3));
}

enum Output { F16, B16, F32, F8, B8 };

template<Output type>
__device__ unsigned short narrow(float value) {
    if constexpr (type == F16) return __half_as_ushort(__float2half_rn(value));
    return __bfloat16_as_ushort(__float2bfloat16(value));
}

template<Output type>
__global__ void reduce(const float4* __restrict__ data, void* __restrict__ destination,
                       unsigned vectors, float scale) {
    unsigned index = blockIdx.x * blockDim.x + threadIdx.x;
    if (index >= vectors) return;
    const float4 left = data[index], right = data[index + vectors];
    const float4 value = make_float4((left.x + right.x) * scale, (left.y + right.y) * scale,
                                    (left.z + right.z) * scale, (left.w + right.w) * scale);
    if constexpr (type == F32)
        static_cast<float4*>(destination)[index] = value;
    else if constexpr (type == F8)
        static_cast<unsigned*>(destination)[index] = __hip_fp8x4_e4m3_fnuz(value).__x;
    else if constexpr (type == B8)
        static_cast<unsigned*>(destination)[index] = __hip_fp8x4_e5m2_fnuz(value).__x;
    else
        static_cast<ushort4*>(destination)[index] = make_ushort4(narrow<type>(value.x), narrow<type>(value.y),
                                                                 narrow<type>(value.z), narrow<type>(value.w));
}

struct Cells {
    float4* partial;
    void* output;
    hipEvent_t begin, end;
};

struct Shape {
    unsigned id, rows, columns, workspace;
    std::string format;

    unsigned size() const { return rows * columns; }
    unsigned bytes() const { return format == "f32" ? 4 : (format == "f16" || format == "bf16" ? 2 : 1); }
    unsigned grid(unsigned count) const { return (count + 1023) / 1024; }

    void run(const Cells& cells, bool chain) const {
        const unsigned vectors = size() / 4;
        planes<<<grid(2 * size()), threads>>>(cells.partial, vectors);
        if (!chain) return;
        const unsigned groups = grid(size());
        if (format == "f16") reduce<F16><<<groups, threads>>>(cells.partial, cells.output, vectors, 1.f);
        else if (format == "bf16") reduce<B16><<<groups, threads>>>(cells.partial, cells.output, vectors, 1.f);
        else if (format == "f32") reduce<F32><<<groups, threads>>>(cells.partial, cells.output, vectors, 1.f);
        else if (format == "fp8") reduce<F8><<<groups, threads>>>(cells.partial, cells.output, vectors, 1.f);
        else if (format == "bf8") reduce<B8><<<groups, threads>>>(cells.partial, cells.output, vectors, 1.f);
        else require(false, "invalid format");
    }

    unsigned bits(unsigned value) const {
        unsigned mantissa, bias;
        if (format == "fp8") { mantissa = 3; bias = 8; }
        else if (format == "bf8") { mantissa = 2; bias = 16; }
        else if (format == "f16") { mantissa = 10; bias = 15; }
        else if (format == "bf16") { mantissa = 7; bias = 127; }
        else { mantissa = 23; bias = 127; }
        unsigned exponent = 31u - __builtin_clz(value);
        return ((exponent + bias - 1) << mantissa) + ((value << mantissa) >> exponent);
    }

    void gate(const Cells& cells, unsigned phase) const {
        const unsigned length = size() * bytes();
        check(hipMemset(cells.partial, 0xa5, workspace + guard));
        check(hipMemset(cells.output, 0xa5, length + guard));
        run(cells, true);
        check(hipGetLastError());
        std::vector<float> data((workspace + guard) / sizeof(float));
        check(hipMemcpy(data.data(), cells.partial, workspace + guard, hipMemcpyDeviceToHost));
        std::vector<unsigned char> result(length + guard);
        check(hipMemcpy(result.data(), cells.output, length + guard, hipMemcpyDeviceToHost));
        for (unsigned index = 0; index < size(); ++index) {
            unsigned value = pattern(index), packed = 0;
            std::memcpy(&packed, result.data() + index * bytes(), bytes());
            require(data[index] == .25f * value && data[index + size()] == .75f * value && packed == bits(value),
                    "plane or output mismatch");
        }
        const auto* raw = reinterpret_cast<const unsigned char*>(data.data());
        for (unsigned index = 8 * size(); index < workspace + guard; ++index)
            require(raw[index] == 0xa5, "workspace padding overwritten");
        for (unsigned index = length; index < length + guard; ++index)
            require(result[index] == 0xa5, "output guard overwritten");
        std::printf("EXACT %u %u %u %u\n", phase, id, 3 * size(), workspace - 8 * size() + 2 * guard);
    }

    void events(const Cells& cells, unsigned block) const {
        const char* order = block % 2 ? "PWWP" : "WPPW";
        for (unsigned slot = 0; slot < 4; ++slot) {
            const bool chain = order[slot] == 'P';
            for (unsigned hot = 0; hot < 8; ++hot) run(cells, chain);
            check(hipGetLastError());
            check(hipDeviceSynchronize());
            check(hipEventRecord(cells.begin));
            for (unsigned hot = 0; hot < 32; ++hot) run(cells, chain);
            check(hipEventRecord(cells.end));
            check(hipGetLastError());
            check(hipEventSynchronize(cells.end));
            float elapsed = 0;
            check(hipEventElapsedTime(&elapsed, cells.begin, cells.end));
            std::printf("EVENT %u %u %u %c %.12g\n", block, id, slot, order[slot], elapsed * 1000. / 32.);
        }
    }
};

int main(int argc, char** argv) {
    require(argc == 2, "expected mode");
    std::string mode = argv[1];
    require(mode == "events" || mode == "trace" || mode == "counters", "bad mode");
    const char* lane = std::getenv("PT_GPU");
    const char* visible = std::getenv("HIP_VISIBLE_DEVICES");
    const char* expected = std::getenv("PT_POST_BUS");
    require(lane && visible && expected && !std::strcmp(lane, visible) &&
            (!std::strcmp(lane, "2") || !std::strcmp(lane, "3")), "missing builder pin");
    std::vector<Shape> shapes;
    Shape shape{};
    unsigned maximum = 0;
    while (std::cin >> shape.id >> shape.format >> shape.rows >> shape.columns >> shape.workspace) {
        const auto elements = 1ull * shape.rows * shape.columns;
        require(shape.id == shapes.size() && shape.rows % 4 == 0 && elements > 2048 &&
                8 * elements <= shape.workspace && shape.workspace <= (1u << 29), "bad workspace");
        shapes.push_back(shape);
        maximum = std::max(maximum, shape.workspace);
    }
    require(std::cin.eof() && !shapes.empty(), "empty or invalid schedule");
    int count, runtime, driver;
    hipDeviceProp_t properties{};
    char bus[64]{};
    check(hipGetDeviceCount(&count));
    require(count == 1, "unmasked devices");
    check(hipGetDeviceProperties(&properties, 0));
    check(hipDeviceGetPCIBusId(bus, sizeof(bus), 0));
    require(!strncasecmp(bus, expected, sizeof(bus)) && !std::strncmp(properties.gcnArchName, "gfx942", 6) &&
            properties.multiProcessorCount == 304, "unexpected device");
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    std::printf("DEVICE gfx942 304 %d %d %d\n", runtime, driver, properties.clockRate);
    Cells cells{};
    check(hipMalloc(&cells.partial, maximum + guard));
    check(hipMalloc(&cells.output, maximum / 2 + guard));
    for (const auto& item : shapes)
        std::printf("GRID %u %s %u %u %u %u %u %u\n", item.id, item.format.c_str(), item.rows, item.columns,
                    item.workspace, item.grid(2 * item.size()), item.grid(item.size()), threads);
    if (mode == "events") {
        check(hipEventCreate(&cells.begin));
        check(hipEventCreate(&cells.end));
        for (const auto& item : shapes) item.gate(cells, 0);
        for (unsigned block = 0; block < 12; ++block)
            for (unsigned step = 0; step < shapes.size(); ++step)
                shapes[(step + block) % shapes.size()].events(cells, block);
        for (const auto& item : shapes) item.gate(cells, 1);
        check(hipEventDestroy(cells.begin));
        check(hipEventDestroy(cells.end));
    } else {
        unsigned visits = mode == "trace" ? 8 : 2;
        for (const auto& item : shapes) {
            for (unsigned visit = 0; visit < visits; ++visit) item.run(cells, true);
            check(hipGetLastError());
            check(hipDeviceSynchronize());
            std::printf("PAIR %u %u\n", item.id, visits);
        }
    }
    check(hipFree(cells.output));
    check(hipFree(cells.partial));
    std::puts("END");
}
