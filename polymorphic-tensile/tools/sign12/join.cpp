// Usage: tools/sign12/join.sh build | run. Synthetic, primary pool under ptq only.
#include <hip/hip_ext.h>
#include <hip/hip_runtime.h>

#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <strings.h>
#include <type_traits>

constexpr unsigned threads = 256, waves = 4, hot = 8, visits = 15;

struct Buffers {
    float* workspace;
    void* output;
    unsigned *tickets, *failed;
    unsigned char* winners;
};

static void require(bool ok, const char* reason) {
    if(!ok) {
        std::printf("REJECT %s\n", reason);
        std::exit(1);
    }
}

static void check(hipError_t status) {
    require(status == hipSuccess, hipGetErrorName(status));
}

__device__ __forceinline__ unsigned partial(unsigned index, unsigned part, unsigned salt) {
    return 1 + part + ((index ^ salt) & 15) + salt;
}

__device__ __forceinline__ bool consume(unsigned* ticket) {
#pragma unroll 1
    for(unsigned attempt = 0; attempt < 32768; ++attempt) {
        unsigned value;
        asm volatile("s_load_dword %0, %1, 0 glc\n\ts_waitcnt lgkmcnt(0)"
                     : "=&s"(value) : "s"(ticket) : "memory");
        if(value == 1) {
            asm volatile("s_store_dword %0, %1, 0 glc" : : "s"(0u), "s"(ticket) : "memory");
            return true;
        }
    }
    return false;
}

template<unsigned lanes>
using Packet = float __attribute__((ext_vector_type(lanes)));

template<unsigned lanes>
__device__ __forceinline__ void writePartial(Packet<lanes>* address, Packet<lanes> value) {
    if constexpr(lanes == 1)
        asm volatile("global_store_dword %0, %1, off sc0 sc1" : : "v"(address), "v"(value[0]) : "memory");
    if constexpr(lanes == 2)
        asm volatile("global_store_dwordx2 %0, %1, off sc0 sc1" : : "v"(address), "v"(value) : "memory");
    if constexpr(lanes == 4)
        asm volatile("global_store_dwordx4 %0, %1, off sc0 sc1" : : "v"(address), "v"(value) : "memory");
}

template<unsigned lanes>
__device__ __forceinline__ Packet<lanes> readOne(const Packet<lanes>* address) {
    std::conditional_t<lanes == 1, float, Packet<lanes>> value;
    if constexpr(lanes == 1)
        asm volatile("global_load_dword %0, %1, off sc0 sc1\n\ts_waitcnt vmcnt(0)"
                     : "=&v"(value) : "v"(address) : "memory");
    if constexpr(lanes == 2)
        asm volatile("global_load_dwordx2 %0, %1, off sc0 sc1\n\ts_waitcnt vmcnt(0)"
                     : "=&v"(value) : "v"(address) : "memory");
    if constexpr(lanes == 4)
        asm volatile("global_load_dwordx4 %0, %1, off sc0 sc1\n\ts_waitcnt vmcnt(0)"
                     : "=&v"(value) : "v"(address) : "memory");
    if constexpr(lanes == 1) return Packet<1>{value};
    else return value;
}

template<unsigned lanes>
__device__ __forceinline__ Packet<lanes> readFour(const Packet<lanes>* address, unsigned plane) {
    std::conditional_t<lanes == 1, float, Packet<lanes>> first, second, third, fourth;
#define READ_FOUR(op) \
    asm volatile(op " %0, %4, off sc0 sc1\n\t" op " %1, %5, off sc0 sc1\n\t" \
                 op " %2, %6, off sc0 sc1\n\t" op " %3, %7, off sc0 sc1\n\ts_waitcnt vmcnt(0)" \
                 : "=&v"(first), "=&v"(second), "=&v"(third), "=&v"(fourth) \
                 : "v"(address), "v"(address + plane), "v"(address + 2 * plane), "v"(address + 3 * plane) : "memory")
    if constexpr(lanes == 1) READ_FOUR("global_load_dword");
    if constexpr(lanes == 2) READ_FOUR("global_load_dwordx2");
    if constexpr(lanes == 4) READ_FOUR("global_load_dwordx4");
#undef READ_FOUR
    if constexpr(lanes == 1) return Packet<1>{first + second + third + fourth};
    else return first + second + third + fourth;
}

template<unsigned parts, unsigned lanes, unsigned bytes>
__global__ void exchange(Buffers buffers, unsigned tiles, unsigned packets, unsigned salt, unsigned join) {
    using Payload = Packet<lanes>;
    using Narrow = _Float16 __attribute__((ext_vector_type(lanes)));
    const unsigned part = __builtin_amdgcn_readfirstlane(blockIdx.x / tiles);
    const unsigned tile = blockIdx.x - part * tiles;
    const unsigned wave = __builtin_amdgcn_readfirstlane(threadIdx.x / 64);
    const unsigned plane = tiles * threads * packets;
    const unsigned base = tile * threads * packets + threadIdx.x;
    auto* workspace = reinterpret_cast<Payload*>(buffers.workspace);
    auto* ticket = buffers.tickets + tile + wave * tiles;
    const bool local = parts == 2 && part == 1;
    bool winner = false;
    if(!join || !local) {
#pragma unroll 1
        for(unsigned step = 0; step < packets; ++step) {
            const unsigned index = base + step * threads;
            Payload value;
#pragma unroll
            for(unsigned word = 0; word < lanes; ++word)
                value[word] = partial(index * lanes + word, part, salt);
            writePartial<lanes>(workspace + part * plane + index, value);
        }
        if(join) {
            unsigned counter = parts - 1;
            asm volatile("s_waitcnt vmcnt(0) lgkmcnt(0) expcnt(0)\n\ts_atomic_dec %0, %1, 0 glc\n\ts_waitcnt lgkmcnt(0)"
                         : "+s"(counter) : "s"(ticket) : "memory");
            winner = parts != 2 && counter == 1;
        }
    } else {
        winner = consume(ticket);
        if(!winner) atomicOr(buffers.failed, 1u);
    }
    if(threadIdx.x % 64 == 0) buffers.winners[blockIdx.x * waves + wave] = winner;
    if(!winner) return;
#pragma unroll 1
    for(unsigned step = 0; step < packets; ++step) {
        const unsigned index = base + step * threads;
        Payload value;
        if constexpr(parts == 2) {
            value = readOne<lanes>(workspace + index);
#pragma unroll
            for(unsigned word = 0; word < lanes; ++word)
                value[word] += static_cast<float>(partial(index * lanes + word, 1, salt));
        } else {
            value = readFour<lanes>(workspace + index, plane);
            if constexpr(parts == 8) value += readFour<lanes>(workspace + index + 4 * plane, plane);
        }
        if constexpr(bytes == 4) static_cast<Payload*>(buffers.output)[index] = value;
        else static_cast<Narrow*>(buffers.output)[index] = __builtin_convertvector(value, Narrow);
    }
}

__global__ void verify(Buffers buffers, unsigned parts, unsigned bytes, unsigned tiles, unsigned words,
                       unsigned salt, unsigned join) {
    const unsigned slot = blockIdx.y;
    const unsigned index = blockIdx.x * threads + threadIdx.x;
    const unsigned plane = tiles * words * threads;
    const unsigned target = slot * plane + index;
    bool valid = true;
    for(unsigned part = 0; part < parts; ++part) {
        float value = buffers.workspace[(slot * parts + part) * plane + index];
        valid &= join && parts == 2 && part == 1 ? __float_as_uint(value) == 0xffffffffu
                                                 : value == partial(index, part, salt + slot);
    }
    unsigned expected = parts * partial(index, 0, salt + slot) + parts * (parts - 1) / 2;
    if(bytes == 4) {
        float result = static_cast<float*>(buffers.output)[target];
        valid &= join ? result == expected : __float_as_uint(result) == 0xffffffffu;
    } else {
        auto result = static_cast<_Float16*>(buffers.output)[target];
        valid &= join ? static_cast<float>(result) == expected : __builtin_bit_cast(unsigned short, result) == 65535;
    }
    if(index < waves * tiles) {
        unsigned tile = index / waves, wave = index % waves, winners = 0;
        valid &= buffers.tickets[slot * waves * tiles + wave * tiles + tile] == 0;
        for(unsigned part = 0; part < parts; ++part) {
            unsigned vote = buffers.winners[(slot * parts + part) * waves * tiles + index];
            valid &= vote <= 1 && (parts != 2 || vote == (join && part == 1));
            winners += vote;
        }
        valid &= winners == join;
    }
    if(!valid) atomicOr(buffers.failed, 2u);
}

template<unsigned parts, unsigned bytes>
static void* program(unsigned words) {
    if(words == 1) return reinterpret_cast<void*>(exchange<parts, 1, bytes>);
    if(words == 2) return reinterpret_cast<void*>(exchange<parts, 2, bytes>);
    return reinterpret_cast<void*>(exchange<parts, 4, bytes>);
}

static void* select(unsigned parts, unsigned bytes, unsigned words) {
    if(parts == 2) return bytes == 2 ? program<2, 2>(words) : program<2, 4>(words);
    if(parts == 4) return bytes == 2 ? program<4, 2>(words) : program<4, 4>(words);
    return bytes == 2 ? program<8, 2>(words) : program<8, 4>(words);
}

int main(int argc, char** argv) {
    require(argc == 4 && std::getenv("PT_GPU") && std::getenv("PT_SPLIT8_BUS"), "locked driver required");
    unsigned parts = std::atoi(argv[1]), bytes = std::atoi(argv[2]), tiles = std::atoi(argv[3]);
    unsigned gpu = std::atoi(std::getenv("PT_GPU"));
    require((parts == 2 || parts == 4 || parts == 8) && (bytes == 2 || bytes == 4) && tiles && parts * tiles <= 304
            && gpu <= 1, "unexpected shape");
    hipDeviceProp_t device{};
    int devices, runtime, driver;
    char bus[32];
    check(hipGetDeviceCount(&devices));
    check(hipGetDeviceProperties(&device, 0));
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    check(hipDeviceGetPCIBusId(bus, sizeof(bus), 0));
    require(devices == 1 && !strcasecmp(bus, std::getenv("PT_SPLIT8_BUS"))
            && !std::strncmp(device.gcnArchName, "gfx942", 6) && device.multiProcessorCount == 304
            && device.warpSize == 64, "wrong device");
    std::printf("DEVICE gfx942 304 %d %d %d\n", runtime, driver, device.clockRate);
    Buffers buffers;
    const unsigned capacity = hot * threads * tiles * 16;
    check(hipMalloc(&buffers.workspace, parts * capacity * sizeof(float)));
    check(hipMalloc(&buffers.output, capacity * bytes));
    check(hipMalloc(&buffers.tickets, hot * waves * tiles * sizeof(unsigned)));
    check(hipMalloc(&buffers.failed, sizeof(unsigned)));
    check(hipMalloc(&buffers.winners, hot * parts * waves * tiles));
    std::array<hipEvent_t, hot> begin, end;
    for(unsigned slot = 0; slot < hot; ++slot) {
        check(hipEventCreate(&begin[slot]));
        check(hipEventCreate(&end[slot]));
    }
    auto block = [&](unsigned visit, unsigned words, unsigned position, unsigned join, bool warm) {
        unsigned plane = tiles * threads * words, packets = words <= 4 ? 1 : words / 4;
        unsigned salt = (visit * 13 + words * 7) % 128;
        void* kernel = select(parts, bytes, words);
        check(hipMemset(buffers.workspace, 255, hot * parts * plane * sizeof(float)));
        check(hipMemset(buffers.output, 255, hot * plane * bytes));
        check(hipMemset(buffers.tickets, 0, hot * waves * tiles * sizeof(unsigned)));
        check(hipMemset(buffers.failed, 0, sizeof(unsigned)));
        check(hipMemset(buffers.winners, 255, hot * parts * waves * tiles));
        for(unsigned slot = 0; slot < hot; ++slot) {
            Buffers cell{buffers.workspace + slot * parts * plane,
                         static_cast<unsigned char*>(buffers.output) + slot * plane * bytes,
                         buffers.tickets + slot * waves * tiles, buffers.failed,
                         buffers.winners + slot * parts * waves * tiles};
            unsigned seed = salt + slot;
            void* args[] = {&cell, &tiles, &packets, &seed, &join};
            check(hipExtLaunchKernel(kernel, parts * tiles, threads, args, 0, nullptr,
                                     warm ? nullptr : begin[slot], warm ? nullptr : end[slot], 0));
        }
        verify<<<dim3(tiles * words, hot), threads>>>(buffers, parts, bytes, tiles, words, salt, join);
        check(hipGetLastError());
        unsigned status;
        check(hipMemcpy(&status, buffers.failed, sizeof(status), hipMemcpyDeviceToHost));
        require(status == 0, "partial output reset or progress guard");
        if(warm) return;
        std::printf("BLOCK %u %u %u %u %u %u %u", parts, bytes, tiles, words, visit, position, join);
        for(unsigned slot = 0; slot < hot; ++slot) {
            float elapsed;
            check(hipEventElapsedTime(&elapsed, begin[slot], end[slot]));
            require(std::isfinite(elapsed) && elapsed > 0, "event guard");
            std::printf(" %.9g", elapsed);
        }
        std::printf("\n");
    };
    for(unsigned visit = 0; visit < visits; ++visit) {
        for(unsigned step = 0; step < 5; ++step) {
            unsigned words = 1u << ((step + visit) % 5);
            if(!visit) for(unsigned join : {0u, 1u}) block(visit, words, 0, join, true);
            for(unsigned position = 0; position < 4; ++position)
                block(visit, words, position, ((position == 1 || position == 2) ^ ((visit + gpu) % 2)), false);
        }
    }
    for(unsigned slot = 0; slot < hot; ++slot) {
        check(hipEventDestroy(begin[slot]));
        check(hipEventDestroy(end[slot]));
    }
    check(hipFree(buffers.failed));
    check(hipFree(buffers.winners));
    check(hipFree(buffers.tickets));
    check(hipFree(buffers.output));
    check(hipFree(buffers.workspace));
    std::puts("PASS");
}
