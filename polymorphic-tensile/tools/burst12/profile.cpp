// Usage: profile (only via profile.py run, inside the locked allocation).
#include "exposed.hpp"
#include <cstring>

int main()
{
    require(std::getenv("PT_PERFWAVE_FROZEN") && std::getenv("PT_PERFWAVE_BUS"), "locked driver");
    int count, runtime, driver, wall, blocks;
    char bus[32];
    hipDeviceProp_t device{};
    check(hipGetDeviceCount(&count));
    check(hipGetDeviceProperties(&device, 0));
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    check(hipDeviceGetAttribute(&wall, hipDeviceAttributeWallClockRate, 0));
    check(hipDeviceGetPCIBusId(bus, sizeof(bus), 0));
    check(hipOccupancyMaxActiveBlocksPerMultiprocessor(&blocks, matrix, width, shared_bytes));
    require(count == 1 && !strcasecmp(bus, std::getenv("PT_PERFWAVE_BUS")) && wall > 0 && blocks > 0
                && std::string(device.gcnArchName).substr(0, std::strcspn(device.gcnArchName, ":")) == "gfx950"
                && runtime == 70253211 && driver == runtime && device.multiProcessorCount == capacity,
            "binding");
    std::printf("DEVICE gfx950 256 %d %d %d %d %d\n", runtime, driver, device.clockRate, wall, blocks);
    float* output;
    Stamp* trace;
    check(hipMalloc(&output, sizeof(float) * width * capacity));
    check(hipMalloc(&trace, sizeof(Stamp) * capacity));
    constexpr unsigned loops = 1024, sizes[] = {16, 64, 128, 256};
    hipEvent_t begin, end;
    check(hipEventCreate(&begin));
    check(hipEventCreate(&end));
    auto empty = [&] { launch_control<<<1, width>>>(output); };
    for(unsigned groups : sizes)
    {
        matrix<<<groups, width, shared_bytes>>>(output, trace, loops);
        validate(output, groups, loops);
    }
    empty();
    float delivered;
    check(hipMemcpy(&delivered, output, sizeof(float), hipMemcpyDeviceToHost));
    require(delivered == 1, "empty launch check");
    std::puts("GATES PASS");
    for(unsigned block = 0; block < 9; ++block)
        for(unsigned step = 0; step < 4; ++step)
        {
            const unsigned groups = sizes[(step + block) % 4];
            std::vector<Stamp> stamps(groups);
            for(unsigned copy = 0; copy < 2; ++copy)
            {
                for(unsigned warm = 0; warm < 8; ++warm) empty();
                check(hipEventRecord(begin));
                for(unsigned hot = 0; hot < 48; ++hot) empty();
                check(hipEventRecord(end));
                check(hipEventSynchronize(end));
                float milliseconds;
                check(hipEventElapsedTime(&milliseconds, begin, end));
                require(milliseconds > 0, "launch duration");
                for(unsigned warm = 0; warm < 32; ++warm)
                    matrix<<<groups, width, shared_bytes>>>(output, trace, loops);
                check(hipMemset(trace, 0, groups * sizeof(Stamp)));
                matrix<<<groups, width, shared_bytes>>>(output, trace, loops);
                check(hipMemcpy(stamps.data(), trace, groups * sizeof(Stamp), hipMemcpyDeviceToHost));
                validate(output, groups, loops);
                unsigned long long cycles = 0, ticks = 0;
                for(const auto& stamp : stamps)
                {
                    require(stamp.cycles && stamp.ticks, "empty stamp");
                    cycles += stamp.cycles;
                    ticks += stamp.ticks;
                }
                std::printf("STAMP %u %u %u %llu %llu %.9f\n", block, groups, copy, cycles, ticks,
                            milliseconds * 1000. / 48);
            }
        }
    check(hipEventDestroy(begin));
    check(hipEventDestroy(end));
    check(hipFree(output));
    check(hipFree(trace));
    std::puts("END");
}
