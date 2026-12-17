// Usage: ptq timed via busyrate9.acquire, on the locked gfx942 pool only.
#include <hip/hip_ext.h>
#include <hip/hip_runtime.h>

#include <array>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

static void require(bool condition, const char* reason) {
    if(!condition) {
        std::printf("REJECT %s\n", reason);
        std::exit(1);
    }
}

static void check(hipError_t status) {
    require(status == hipSuccess, hipGetErrorName(status));
}

#include "counters.hpp"

constexpr unsigned width = 256, capacity = 304, shared_bytes = 48 << 10;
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

__global__ void matrix(float* output, Stamp* trace, unsigned loops) {
    const unsigned worker = blockIdx.x * width + threadIdx.x;
    const float seed = 3 + (worker / 64) % 11;
    const half4_t left[2] = {half4_t{} + _Float16(seed / 16), half4_t{} + _Float16(-3 * seed / 16)};
    const half4_t right[2] = {half4_t{} + _Float16(.625f), half4_t{} + _Float16(-.8125f)};
    fp4_t accum[4]{};
    Stamp begin, end;
    begin.sample();
#pragma unroll 1
    for(unsigned iter = 0; iter < loops; ++iter) {
#pragma unroll
        for(unsigned step = 0; step < 4; ++step) {
#pragma unroll
            for(unsigned num = 0; num < 4; ++num) {
                const unsigned pair = (step + num) % 4;
                accum[num] = __builtin_amdgcn_mfma_f32_16x16x16f16(
                    left[pair / 2], right[pair % 2], accum[num], 0, 0, 0);
            }
        }
    }
    end.sample();
    output[worker] = accum[0][0] + accum[1][1] + accum[2][2] + accum[3][3];
    if(!threadIdx.x) {
        const auto die = __builtin_amdgcn_s_getreg((3 << 11) | 20);
        trace[blockIdx.x] = Stamp{end.cycles - begin.cycles, end.ticks - begin.ticks, die};
    }
}

static void validate(float* output, unsigned groups, unsigned loops) {
    std::vector<float> product(width * groups);
    check(hipMemcpy(product.data(), output, product.size() * sizeof(float), hipMemcpyDeviceToHost));
    for(unsigned worker = 0; worker < product.size(); ++worker)
        require(product[worker] == (3 + (worker / 64) % 11) * 1.5f * loops, "MFMA checksum");
}

static void clocks(Stamp* trace, unsigned groups) {
    std::vector<Stamp> data(groups);
    check(hipMemcpy(data.data(), trace, groups * sizeof(Stamp), hipMemcpyDeviceToHost));
    std::array<Stamp, rates::dies> total{};
    for(auto stamp : data) {
        require(stamp.die < rates::dies && stamp.cycles && stamp.ticks, "clock stamp");
        auto& item = total[stamp.die];
        ++item.die;
        item.cycles += stamp.cycles;
        item.ticks += stamp.ticks;
    }
    std::printf("STAMP");
    for(auto stamp : total)
        std::printf(" %u %llu %llu", stamp.die, stamp.cycles, stamp.ticks);
    std::puts("");
}

int main(int argc, char** argv) {
    std::setvbuf(stdout, nullptr, _IOLBF, 0);
    require(argc == 2 && std::getenv("PT_GPU") && std::getenv("PT_SPLIT8_BUS"), "locked driver");
    const bool smoke = std::string(argv[1]) == "smoke";
    require(smoke || std::string(argv[1]) == "clock", "protocol");
    rates::checked(rocprofiler_force_configure(rates::configure));
    hipDeviceProp_t device{};
    int runtime, driver, wall, devices, blocks;
    char bus[32];
    check(hipGetDeviceCount(&devices));
    check(hipGetDeviceProperties(&device, 0));
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    check(hipDeviceGetAttribute(&wall, hipDeviceAttributeWallClockRate, 0));
    check(hipDeviceGetPCIBusId(bus, sizeof(bus), 0));
    check(hipOccupancyMaxActiveBlocksPerMultiprocessor(&blocks, matrix, width, shared_bytes));
    require(devices == 1 && !strcasecmp(bus, std::getenv("PT_SPLIT8_BUS")) && wall > 0
            && std::string(device.gcnArchName).substr(0, std::strcspn(device.gcnArchName, ":")) == "gfx942"
            && device.multiProcessorCount == capacity && blocks == 1, "device or residency");
    std::printf("DEVICE gfx942 304 %d %d %d %d %d\n", runtime, driver, device.clockRate, wall, blocks);
    float* output;
    Stamp* trace;
    check(hipMalloc(&output, capacity * width * sizeof(float)));
    check(hipMalloc(&trace, capacity * sizeof(Stamp)));
    for(unsigned block = 0; block < (smoke ? 1U : 7U); ++block)
        for(unsigned step = 0; step < (smoke ? 2U : 4U); ++step) {
            const unsigned groups = 76 * (smoke ? 1 + step * 3 : 1 + (step + block) % 4);
            for(unsigned loops : {16U, 64U, 256U, 1024U}) {
                auto launch = [&] {
                    void* args[] = {&output, &trace, &loops};
                    check(hipExtLaunchKernel(reinterpret_cast<void*>(matrix), groups, width, args, shared_bytes,
                                             nullptr, rates::start[0], rates::stop[0], 0));
                };
                check(hipMemset(output, 0xff, groups * width * sizeof(float)));
                launch();
                validate(output, groups, loops);
                for(unsigned warm = 0; warm < 32; ++warm) launch();
                rates::capture(block, loops, groups, width, 0, nullptr, launch);
                validate(output, groups, loops);
                clocks(trace, groups);
            }
        }
    check(hipFree(trace));
    check(hipFree(output));
    std::puts("END");
}
