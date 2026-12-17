// Usage: ptq timed via busyrate9.acquire traffic on the locked MI300X pool.
#include <hip/hip_runtime.h>

#include <array>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <string>
#include <strings.h>
#include <thread>
#include <vector>

static void require(bool ok, const char* message) {
    if(!ok) {
        std::printf("REJECT %s\n", message);
        std::exit(1);
    }
}

static void check(hipError_t status) {
    require(status == hipSuccess, hipGetErrorName(status));
}

constexpr unsigned width = 256, capacity = 304, lds = 48 << 10, depth = 2048, reuse = 16;
using half4_t = _Float16 __attribute__((ext_vector_type(4)));
using fp4_t = float __attribute__((ext_vector_type(4)));

struct Stamp {
    unsigned long long cycles, ticks;
    unsigned die;

    __device__ __forceinline__ void sample() {
        asm volatile("s_memtime %0\n\ts_memrealtime %1\n\ts_waitcnt lgkmcnt(0)"
                     : "=s"(cycles), "=s"(ticks) : : "memory");
    }
};

__global__ void init(half4_t* source, unsigned count, unsigned salt) {
    for(unsigned index = blockIdx.x * width + threadIdx.x; index < count; index += gridDim.x * width) {
        unsigned bits = (index + salt) * 0x9e3779b9U;
        half4_t values{};
#pragma unroll
        for(unsigned field = 0; field < 4; ++field) {
            bits ^= bits >> 16;
            bits *= 0x7feb352dU;
            values[field] = _Float16((int(bits >> 21) - 1024) / 1024.f);
        }
        source[index] = index % (capacity * width) < 64 ? half4_t{} + _Float16(.25f) : values;
    }
}

template<unsigned steps>
__global__ void mixed(const half4_t* __restrict__ wide, const half4_t* __restrict__ hot,
                      float* output, Stamp* stamps) {
    const unsigned worker = blockIdx.x * width + threadIdx.x;
    fp4_t accum[8]{};
    Stamp begin, end;
    begin.sample();
    half4_t next_left[4], next_right[4];
#pragma unroll
    for(unsigned tile = 0; tile < 4; ++tile) {
        next_left[tile] = wide[tile * capacity * width + worker];
        next_right[tile] = hot[tile * capacity * width + worker];
    }
#pragma unroll 1
    for(unsigned iter = 0; iter < depth; iter += 4) {
        half4_t left[4], right[4];
#pragma unroll
        for(unsigned tile = 0; tile < 4; ++tile) {
            left[tile] = next_left[tile];
            right[tile] = next_right[tile];
            next_left[tile] = wide[((iter + 4 + tile) % depth) * capacity * width + worker];
            next_right[tile] = hot[((iter + 4 + tile) % reuse) * capacity * width + worker];
        }
        __builtin_amdgcn_sched_barrier(0);
#pragma unroll
        for(unsigned step = 0; step < steps; ++step) {
#pragma unroll
            for(unsigned lane = 0; lane < 8; ++lane) {
                accum[lane] = __builtin_amdgcn_mfma_f32_16x16x16f16(
                    left[(step + lane) % 4], right[(step / 4 + lane) % 4], accum[lane], 0, 0, 0);
            }
        }
    }
    end.sample();
    float sum = 0;
#pragma unroll
    for(unsigned lane = 0; lane < 8; ++lane) sum += accum[lane][lane % 4];
    output[worker] = sum;
    if(!threadIdx.x) {
        const auto die = __builtin_amdgcn_s_getreg((3 << 11) | 20);
        stamps[blockIdx.x] = {end.cycles - begin.cycles, end.ticks - begin.ticks, die};
    }
}

template<unsigned steps>
static std::vector<float> product(float* output, unsigned groups) {
    std::vector<float> values(groups * width);
    check(hipMemcpy(values.data(), output, values.size() * sizeof(float), hipMemcpyDeviceToHost));
    for(unsigned index = 0; index < values.size(); ++index) {
        require(std::isfinite(values[index]), "nonfinite mixed output");
        if(index < 64) require(values[index] == 2.f * steps * depth, "MFMA sentinel");
    }
    return values;
}

static long long nowUs() {
    return std::chrono::duration_cast<std::chrono::microseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count();
}

static void barrier(unsigned slot) {
    check(hipDeviceSynchronize());
    auto directory = std::filesystem::path(std::getenv("PT_MIX_SYNC"));
    const auto prefix = "ready-" + std::to_string(slot) + "-";
    require(std::filesystem::create_directory(directory / (prefix + std::getenv("PT_GPU"))), "stale barrier");
    const auto limit = nowUs() + 30000000;
    for(unsigned peer = 0; peer < 8; ++peer) {
        while(!std::filesystem::exists(directory / (prefix + std::to_string(peer)))) {
            require(nowUs() < limit, "barrier timeout");
            std::this_thread::sleep_for(std::chrono::microseconds(100));
        }
    }
}

template<unsigned steps>
static void ladder(bool array) {
    half4_t *wide, *hot;
    float* output;
    Stamp* stamps;
    check(hipMalloc(&wide, capacity * width * depth * sizeof(half4_t)));
    check(hipMalloc(&hot, capacity * width * reuse * sizeof(half4_t)));
    check(hipMalloc(&stamps, capacity * sizeof(Stamp)));
    check(hipMalloc(&output, capacity * width * sizeof(float)));
    init<<<2048, width>>>(wide, capacity * width * depth, 137);
    init<<<2048, width>>>(hot, capacity * width * reuse, 941);
    hipEvent_t first, begin, end, last;
    check(hipEventCreate(&first));
    check(hipEventCreate(&begin));
    check(hipEventCreate(&end));
    check(hipEventCreate(&last));
    float* tail;
    Stamp* scratch;
    check(hipMalloc(&tail, capacity * width * sizeof(float)));
    check(hipMalloc(&scratch, capacity * sizeof(Stamp)));
    constexpr unsigned base = 100 * steps;
    int blocks;
    check(hipOccupancyMaxActiveBlocksPerMultiprocessor(&blocks, mixed<steps>, width, lds));
    require(blocks == 1, "unexpected residency");
    const bool leader = !std::strcmp(std::getenv("PT_GPU"), "7") && steps == 16;
    if(array) barrier(base);
    auto execute = [&](unsigned phase) {
        if(phase) barrier(base + 1);
        for(unsigned block = 0; block < (array ? 15u : 7u); ++block) {
            for(unsigned step = 0; step < 4; ++step) {
                const unsigned groups = 76 * (1 + (step + block) % 4);
                auto launch = [&] { mixed<steps><<<groups, width, lds>>>(wide, hot, output, stamps); };
                check(hipMemset(output, 0xff, groups * width * sizeof(float)));
                launch();
                const auto reference = product<steps>(output, groups);
                check(hipMemset(output, 0x55, groups * width * sizeof(float)));
                if(phase) barrier(base + 2 + 4 * block + step);
                const auto issued = nowUs();
                check(hipEventRecord(first));
                for(unsigned warm = 0; warm < 32; ++warm) launch();
                check(hipEventRecord(begin));
                launch();
                check(hipEventRecord(end));
                if(array)
                    for(unsigned warm = 0; warm < 32; ++warm) mixed<steps><<<groups, width, lds>>>(wide, hot, tail, scratch);
                check(hipEventRecord(last));
                check(hipEventSynchronize(last));
                const auto finished = nowUs();
                float ms, warmMs, tailMs;
                check(hipEventElapsedTime(&ms, begin, end));
                check(hipEventElapsedTime(&warmMs, first, begin));
                check(hipEventElapsedTime(&tailMs, end, last));
                require(ms > 0 && product<steps>(output, groups) == reference, "mixed replay");
                if(array) require(product<steps>(tail, groups) == reference, "tail replay");
                std::vector<Stamp> samples(groups);
                check(hipMemcpy(samples.data(), stamps, groups * sizeof(Stamp), hipMemcpyDeviceToHost));
                std::array<Stamp, 8> total{};
                unsigned invalid = 0;
                for(auto item : samples) {
                    require(item.die < 8 && item.cycles && item.ticks, "stamp");
                    const double rate = .1 * item.cycles / item.ticks;
                    invalid += !(rate > 0 && rate < 2.2);
                    auto& sum = total[item.die];
                    ++sum.die;
                    sum.cycles += item.cycles;
                    sum.ticks += item.ticks;
                }
                if(array) std::printf("WINDOW %u %u %lld %lld %.9f %.9f %u\n", phase, steps, issued, finished,
                                      warmMs * 1000., tailMs * 1000., invalid);
                std::printf("MIX %u %u %.9f", block, groups, ms * 1000.);
                for(auto sum : total) std::printf(" %u %llu %llu", sum.die, sum.cycles, sum.ticks);
                std::puts("");
            }
        }
    };
    if(!array || leader) execute(0);
    if(array) execute(1);
    check(hipFree(scratch));
    check(hipFree(tail));
    check(hipEventDestroy(first));
    check(hipEventDestroy(begin));
    check(hipEventDestroy(end));
    check(hipEventDestroy(last));
    check(hipFree(output));
    check(hipFree(stamps));
    check(hipFree(hot));
    check(hipFree(wide));
}

__global__ void fill(fp4_t* partial) {
    const unsigned index = blockIdx.x * width + threadIdx.x;
    const float value = 1 + index % 31;
    partial[index] = fp4_t{value, -value, value * 2, value + 1};
}

__global__ void reduce(const fp4_t* __restrict__ partial, fp4_t* __restrict__ result, unsigned stride) {
    const unsigned index = blockIdx.x * width + threadIdx.x;
    result[index] = (partial[index] + partial[index + stride]) +
                    (partial[index + 2 * stride] + partial[index + 3 * stride]);
}

__global__ void launch_control(float* output) {
    if(!threadIdx.x) *output = 1;
}

static void bandwidth() {
    fp4_t *partial, *result;
    check(hipMalloc(&partial, 256 << 20));
    check(hipMalloc(&result, 64 << 20));
    hipEvent_t begin, end;
    check(hipEventCreate(&begin));
    check(hipEventCreate(&end));
    constexpr unsigned bytes[] = {1 << 16, 1 << 18, 1 << 20, 4 << 20, 16 << 20, 64 << 20, 128 << 20, 256 << 20};
    for(unsigned block = 0; block < 9; ++block) {
        for(unsigned step = 0; step < std::size(bytes); ++step) {
            const unsigned count = bytes[(step + block) % std::size(bytes)];
            const unsigned stride = count / (4 * sizeof(fp4_t));
            auto write = [&] { fill<<<4 * stride / width, width>>>(partial); };
            auto read = [&] { reduce<<<stride / width, width>>>(partial, result, stride); };
            auto time = [&](auto call) {
                for(unsigned warm = 0; warm < 8; ++warm) call();
                check(hipEventRecord(begin));
                for(unsigned hot = 0; hot < 48; ++hot) call();
                check(hipEventRecord(end));
                check(hipEventSynchronize(end));
                float ms;
                check(hipEventElapsedTime(&ms, begin, end));
                require(ms > 0, "traffic event");
                return ms * 1000. / 48;
            };
            const auto empty = time([&] { launch_control<<<1, width>>>(reinterpret_cast<float*>(result)); });
            check(hipMemset(partial, 0xff, count));
            const auto store = time(write);
            check(hipMemset(result, 0xff, count / 4));
            const auto load = time(read);
            const auto both = time([&] { write(); read(); });
            std::vector<fp4_t> values(stride);
            check(hipMemcpy(values.data(), result, count / 4, hipMemcpyDeviceToHost));
            for(unsigned index = 0; index < stride; ++index) {
                float expected = 0;
                for(unsigned peer = 0; peer < 4; ++peer) expected += 1 + (index + peer * stride) % 31;
                auto value = values[index];
                require(value[0] == expected && value[1] == -expected && value[2] == 2 * expected
                        && value[3] == expected + 4, "partial reference");
            }
            std::printf("STREAM %u %u %.9f %.9f %.9f %.9f\n", block, count, empty, store, load, both);
        }
    }
    check(hipEventDestroy(begin));
    check(hipEventDestroy(end));
    check(hipFree(partial));
    check(hipFree(result));
}

int main(int argc, char** argv) {
    require(argc == 2 && std::getenv("PT_GPU") && std::getenv("PT_SPLIT8_BUS"), "locked driver required");
    const bool array = !std::strcmp(argv[1], "array");
    require(array ? std::getenv("PT_MIX_SYNC") != nullptr : !std::strcmp(argv[1], "traffic"), "mode");
    hipDeviceProp_t device{};
    int runtime, driver, wall, devices, blocks;
    char bus[32];
    check(hipGetDeviceCount(&devices));
    check(hipGetDeviceProperties(&device, 0));
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    check(hipDeviceGetAttribute(&wall, hipDeviceAttributeWallClockRate, 0));
    check(hipDeviceGetPCIBusId(bus, sizeof(bus), 0));
    check(hipOccupancyMaxActiveBlocksPerMultiprocessor(&blocks, mixed<16>, width, lds));
    require(devices == 1 && !strcasecmp(bus, std::getenv("PT_SPLIT8_BUS")) && wall > 0
            && !std::strncmp(device.gcnArchName, "gfx942", 6) && device.multiProcessorCount == capacity && blocks == 1,
            "device or occupancy");
    std::printf("DEVICE gfx942 304 %d %d %d %d %d\n", runtime, driver, device.clockRate, wall, blocks);
    ladder<16>(array);
    if(array) {
        ladder<32>(true);
        ladder<4>(true);
    } else {
        bandwidth();
    }
    std::puts("END");
}
