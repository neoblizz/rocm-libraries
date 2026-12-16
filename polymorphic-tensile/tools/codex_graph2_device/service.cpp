// Usage: bash service.sh on an allocated, idle MI300X; no GEMMs.
#include <hip/hip_runtime.h>

#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

static void require(bool valid, const char* reason)
{
    if(!valid)
    {
        std::fprintf(stderr, "Probe failed: %s\n", reason);
        std::exit(1);
    }
}

static void check(hipError_t status)
{
    require(status == hipSuccess, hipGetErrorString(status));
}

static constexpr unsigned workers = 304, banks = 8, stride = 32, lines = 8192;

__global__ void depend(const volatile uint32_t* next, unsigned steps, uint32_t* result)
{
    if(threadIdx.x == 0)
    {
        unsigned position = 1;
        for(unsigned turn = 0; turn < steps; ++turn)
            position = next[stride * position];
        result[0] = position;
    }
}

__global__ void tickets(uint32_t* counters, unsigned steps, uint32_t* result)
{
    if(threadIdx.x == 0)
    {
        unsigned bank = blockIdx.x % banks;
        unsigned sum = 0;
        for(unsigned turn = 0; turn < steps; ++turn)
        {
            unsigned value = atomicAdd(counters + stride * bank, 1u);
            sum += value;
            bank = (bank + (value >> 31)) % banks;
        }
        result[blockIdx.x] = sum;
    }
}

struct Probe
{
    const char* name;
    unsigned grid;
    unsigned steps;
};

static const std::array<Probe, 5> plan{{{"empty", 1, 0},
                                        {"chain64", 1, 64},
                                        {"chain128", 1, 128},
                                        {"pop64", workers, 64},
                                        {"pop128", workers, 128}}};

int main()
{
    int runtime, driver, devices;
    check(hipGetDeviceCount(&devices));
    require(devices == 1, "isolate one device");
    hipDeviceProp_t prop{};
    check(hipGetDeviceProperties(&prop, 0));
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    const std::string arch = prop.gcnArchName;
    const auto memory = prop.totalGlobalMem;
    require(prop.multiProcessorCount == workers && arch.substr(0, arch.find(':')) == "gfx942"
                && prop.warpSize == 64 && prop.clockRate == 2100000 && memory >= (191ULL << 30)
                && memory <= (192ULL << 30), "not a 304-CU, 192-GiB gfx942");
    std::printf("DEVICE gfx942 %d %d %d %d\n", prop.multiProcessorCount, runtime, driver, prop.clockRate);
    std::printf("CAPACITY %d %zu\n", prop.warpSize, memory);
    uint32_t *next, *counters, *result;
    std::vector<uint32_t> pointers(lines * stride);
    for(unsigned index = 0; index < lines; ++index)
        pointers[index * stride] = (index * 1664525u + 1013904223u) % lines;
    check(hipMalloc(&next, pointers.size() * sizeof(uint32_t)));
    check(hipMalloc(&counters, banks * stride * sizeof(uint32_t)));
    check(hipMalloc(&result, workers * sizeof(uint32_t)));
    check(hipMemcpy(next, pointers.data(), pointers.size() * sizeof(uint32_t), hipMemcpyHostToDevice));
    hipEvent_t first, last;
    check(hipEventCreate(&first));
    check(hipEventCreate(&last));
    auto launch = [&](const Probe& probe) {
        if(probe.grid == 1)
            depend<<<1, 64>>>(next, probe.steps, result);
        else
            tickets<<<workers, 64>>>(counters, probe.steps, result);
        check(hipGetLastError());
    };
    auto verify = [&](const Probe& probe, unsigned repeats) {
        std::array<uint32_t, workers> observed;
        check(hipMemcpy(observed.data(), result, sizeof(observed), hipMemcpyDeviceToHost));
        if(probe.grid == 1)
        {
            unsigned expected = 1;
            for(unsigned step = 0; step < probe.steps; ++step)
                expected = pointers[expected * stride];
            require(observed[0] == expected, "dependent chain output");
            return uint64_t(expected);
        }
        std::array<uint32_t, banks * stride> count;
        check(hipMemcpy(count.data(), counters, sizeof(count), hipMemcpyDeviceToHost));
        const uint64_t perBank = probe.steps * (workers / banks);
        uint64_t total = 0;
        for(unsigned bank = 0; bank < banks; ++bank)
        {
            require(count[bank * stride] == perBank * repeats, "queue length");
            uint64_t sum = 0;
            for(unsigned index = bank; index < workers; index += banks)
                sum += observed[index];
            require(sum == perBank * ((2 * repeats - 1) * perBank - 1) / 2, "returned tickets");
            total += sum;
        }
        return total;
    };
    for(const auto& probe : plan)
    {
        check(hipMemset(counters, 0, banks * stride * sizeof(uint32_t)));
        check(hipMemset(result, 255, workers * sizeof(uint32_t)));
        launch(probe);
        const auto output = verify(probe, 1);
        std::printf("GATE %s %u %u %lu\n", probe.name, probe.grid, probe.steps, output);
    }
    constexpr unsigned repeats = 64;
    for(unsigned block = 0; block < 9; ++block)
        for(unsigned slot = 0; slot < 10; ++slot)
        {
            const auto& probe = plan[(block + (slot < 5 ? slot : 9 - slot)) % 5];
            for(unsigned warm = 0; warm < 8; ++warm)
                launch(probe);
            check(hipMemset(counters, 0, banks * stride * sizeof(uint32_t)));
            check(hipEventRecord(first));
            for(unsigned iteration = 0; iteration < repeats; ++iteration)
                launch(probe);
            check(hipEventRecord(last));
            check(hipEventSynchronize(last));
            float ms;
            check(hipEventElapsedTime(&ms, first, last));
            const auto output = verify(probe, repeats);
            std::printf("SLOT %u %u %s %u %u %u %lu %.9f\n", block, slot, probe.name, probe.grid,
                        probe.steps, repeats, output, 1000.0 * ms / repeats);
        }
    check(hipEventDestroy(last));
    check(hipEventDestroy(first));
    check(hipFree(result));
    check(hipFree(counters));
    check(hipFree(next));
    std::puts("END 90");
}
