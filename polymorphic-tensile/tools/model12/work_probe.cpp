// Usage: tools/model12/workpool.sh run work1 0,1 (synthetic ticket and reduction work under ptq).
#include <hip/hip_ext.h>
#include <hip/hip_runtime.h>

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <strings.h>
#include <vector>

using Tick = unsigned long long;
constexpr unsigned limit = 32768, capacity = 304;

struct Span {
    Tick begin, end;
    unsigned winner, polls;
};

struct Data {
    float* workspace;
    void* output;
    unsigned *tickets, *error;
    Span* spans;
};

static void require(bool ok, const char* message) {
    if(!ok) {
        std::printf("REJECT %s\n", message);
        std::exit(1);
    }
}

static void check(hipError_t status) {
    require(status == hipSuccess, hipGetErrorName(status));
}

__device__ __forceinline__ Tick stamp() {
    Tick cycles;
    asm volatile("s_waitcnt vmcnt(0) lgkmcnt(0)\n\ts_memtime %0\n\ts_waitcnt lgkmcnt(0)"
                 : "=s"(cycles) : : "memory");
    return cycles;
}

__device__ __forceinline__ float partial(unsigned index, unsigned part, unsigned salt) {
    return 1 + part + ((index ^ salt) & 3);
}

template<unsigned parts, class Output>
__global__ void work(Data data, unsigned tiles, unsigned words, unsigned salt, unsigned complete) {
    const unsigned tile = blockIdx.x % tiles, part = blockIdx.x / tiles;
    const unsigned wave = threadIdx.x / 64, lane = threadIdx.x % 64;
    const unsigned length = words * blockDim.x;
    const unsigned plane = tiles * length, start = tile * length + threadIdx.x;
    const bool local = parts == 2 && part == 1;
    const Tick begin = stamp();
    if(!complete || !local) {
#pragma unroll 1
        for(unsigned offset = 0; offset < length; offset += blockDim.x)
            data.workspace[part * plane + start + offset] = partial(start + offset, part, salt);
    }
    unsigned winner = 0, polls = 0;
    if(complete) {
        __threadfence();
        if(lane == 0) {
            auto ticket = &data.tickets[wave * tiles + tile];
            if(local) {
                while(!(__hip_atomic_load(ticket, __ATOMIC_ACQUIRE, __HIP_MEMORY_SCOPE_AGENT) & 1u)
                      && ++polls < limit) {}
                __hip_atomic_store(ticket, 0u, __ATOMIC_RELEASE, __HIP_MEMORY_SCOPE_AGENT);
                winner = polls < limit;
            } else {
                unsigned old = __hip_atomic_fetch_sub(ticket, 1u, __ATOMIC_ACQ_REL, __HIP_MEMORY_SCOPE_AGENT);
                winner = parts != 2 && (old & (parts - 1)) == 1;
            }
        }
        winner = __builtin_amdgcn_readfirstlane(winner);
        if(winner) {
            __threadfence();
#pragma unroll 1
            for(unsigned offset = 0; offset < length; offset += blockDim.x) {
                unsigned index = start + offset;
                float result = data.workspace[index];
#pragma unroll
                for(unsigned source = 1; source < parts; ++source)
                    result += parts == 2 ? partial(index, source, salt) : data.workspace[source * plane + index];
                static_cast<Output*>(data.output)[index] = static_cast<Output>(result);
            }
        }
    }
    const Tick end = stamp();
    if(lane == 0)
        data.spans[blockIdx.x * (blockDim.x / 64) + wave] = Span{begin, end, winner, polls};
}

__global__ void verify(Data data, unsigned plane, unsigned parts, unsigned bytes, unsigned salt, unsigned complete) {
    const unsigned index = blockIdx.x * blockDim.x + threadIdx.x;
    bool valid = true;
    for(unsigned source = 0; source < parts; ++source) {
        float value = data.workspace[source * plane + index];
        valid &= complete && parts == 2 && source == 1 ? __float_as_uint(value) == 0xffffffffu
                                                       : value == partial(index, source, salt);
    }
    unsigned expected = parts * (1 + ((index ^ salt) & 3)) + parts * (parts - 1) / 2;
    if(bytes == 4) {
        float value = static_cast<float*>(data.output)[index];
        valid &= complete ? value == expected : __float_as_uint(value) == 0xffffffffu;
    } else if(bytes == 2) {
        valid &= static_cast<unsigned short*>(data.output)[index] == (complete ? expected : 65535u);
    } else {
        valid &= static_cast<unsigned char*>(data.output)[index] == (complete ? expected : 255u);
    }
    if(!valid) atomicOr(data.error, 1u);
}

template<unsigned parts>
static void* program(unsigned bytes) {
    if(bytes == 1) return reinterpret_cast<void*>(work<parts, unsigned char>);
    if(bytes == 2) return reinterpret_cast<void*>(work<parts, unsigned short>);
    return reinterpret_cast<void*>(work<parts, float>);
}

int main(int argc, char** argv) {
    require(argc == 4 && std::getenv("PT_GPU") && std::getenv("PT_SPLIT8_BUS"), "locked driver required");
    unsigned parts = std::atoi(argv[1]), threads = std::atoi(argv[2]), bytes = std::atoi(argv[3]);
    require((parts == 2 || parts == 4 || parts == 8) && (threads == 128 || threads == 256)
            && (bytes == 1 || bytes == 2 || bytes == 4), "unexpected shape");
    const unsigned waves = threads / 64;
    hipDeviceProp_t device{};
    int runtime, driver, devices;
    char bus[32];
    check(hipGetDeviceCount(&devices));
    check(hipGetDeviceProperties(&device, 0));
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    check(hipDeviceGetPCIBusId(bus, sizeof(bus), 0));
    require(devices == 1 && !strcasecmp(bus, std::getenv("PT_SPLIT8_BUS")) && device.warpSize == 64
            && !std::strncmp(device.gcnArchName, "gfx942", 6) && device.multiProcessorCount == capacity, "device");
    std::printf("DEVICE gfx942 304 %d %d %d\n", runtime, driver, device.clockRate);
    void* function = parts == 2 ? program<2>(bytes) : parts == 4 ? program<4>(bytes) : program<8>(bytes);
    unsigned maximum = capacity * threads * 512;
    Data data{};
    check(hipMalloc(&data.workspace, maximum * sizeof(float)));
    check(hipMalloc(&data.output, maximum / parts * bytes));
    check(hipMalloc(&data.tickets, capacity * waves * sizeof(unsigned)));
    check(hipMalloc(&data.error, sizeof(unsigned)));
    check(hipMalloc(&data.spans, capacity * waves * sizeof(Span)));
    hipEvent_t begin, end;
    check(hipEventCreate(&begin));
    check(hipEventCreate(&end));
    unsigned salt = 0;
    for(unsigned tiles : {1u, 8u, capacity / parts}) {
        unsigned grid = tiles * parts;
        std::vector<Span> spans(grid * waves);
        std::vector<unsigned> winners(tiles * waves), tickets(tiles * waves);
        for(unsigned words : {1u, 4u, 16u, 64u, 256u, 512u}) {
            unsigned plane = tiles * threads * words;
            auto dispatch = [&](unsigned complete, bool hot) {
                ++salt;
                check(hipMemset(data.workspace, 0xff, plane * parts * sizeof(float)));
                check(hipMemset(data.output, 0xff, plane * bytes));
                check(hipMemset(data.spans, 0, spans.size() * sizeof(Span)));
                check(hipMemset(data.tickets, 0, tickets.size() * sizeof(unsigned)));
                check(hipMemset(data.error, 0, sizeof(unsigned)));
                void* args[] = {&data, &tiles, &words, &salt, &complete};
                check(hipExtLaunchKernel(function, grid, threads, args, 0, nullptr, begin, end, 0));
                verify<<<words * tiles, threads>>>(data, plane, parts, bytes, salt, complete);
                check(hipGetLastError());
                unsigned error;
                check(hipMemcpy(&error, data.error, sizeof(error), hipMemcpyDeviceToHost));
                require(!error, "partial or terminal poison");
                check(hipMemcpy(spans.data(), data.spans, spans.size() * sizeof(Span), hipMemcpyDeviceToHost));
                check(hipMemcpy(tickets.data(), data.tickets, tickets.size() * sizeof(unsigned), hipMemcpyDeviceToHost));
                std::fill(winners.begin(), winners.end(), 0u);
                Tick producer = 0, terminal = 0;
                unsigned polls = 0;
                for(unsigned index = 0; index < spans.size(); ++index) {
                    auto span = spans[index];
                    unsigned wave = index % waves, group = index / waves;
                    require(span.begin && span.end > span.begin && span.winner <= complete && span.polls < limit,
                            "span or poll guard");
                    if(complete && parts == 2) require(span.winner == (group >= tiles), "wrong fixed winner");
                    winners[wave * tiles + group % tiles] += span.winner;
                    (span.winner ? terminal : producer) += span.end - span.begin;
                    polls = std::max(polls, span.polls);
                }
                for(unsigned index = 0; index < winners.size(); ++index)
                    require(winners[index] == complete && tickets[index] == (complete && parts > 2 ? 0u - parts : 0u),
                            "wave election");
                float milliseconds;
                check(hipEventElapsedTime(&milliseconds, begin, end));
                require(std::isfinite(milliseconds) && milliseconds > 0, "event guard");
                if(hot) std::printf(" %u %.9g %llu %llu %u", complete, 1000. * milliseconds, producer, terminal, polls);
            };
            for(unsigned warm = 0; warm < 8; ++warm) {
                dispatch(0, false);
                dispatch(1, false);
            }
            for(unsigned visit = 0; visit < 15; ++visit) {
                std::printf("VISIT %u %u %u", tiles, words, visit);
                for(unsigned slot : {0u, 1u, 1u, 0u}) dispatch(slot ^ (visit % 2), true);
                std::puts("");
            }
        }
    }
    check(hipEventDestroy(begin));
    check(hipEventDestroy(end));
    check(hipFree(data.spans));
    check(hipFree(data.error));
    check(hipFree(data.tickets));
    check(hipFree(data.output));
    check(hipFree(data.workspace));
    std::puts("END");
}
