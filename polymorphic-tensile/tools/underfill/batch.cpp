// Usage: appended to the patched splitx launch guard by build.sh, via underfill.collect only.
#ifdef PT_PRIMARY
#include "busy.hpp"
#endif

static void measure(std::vector<std::unique_ptr<Arm>>& arms, bool probe)
{
    const unsigned levels = probe ? 7 : 2;
    const unsigned hot = probe ? 24 : 48;
    for(auto& arm : arms)
    {
        if(!arm->binding.edit)
            arm->binding.problem.fill("general");
        arm->run();
        check(hipStreamSynchronize(arm->binding.problem.stream));
    }
    hipEvent_t begin, end;
    check(hipEventCreate(&begin));
    check(hipEventCreate(&end));
    for(unsigned block = 0; block < (probe ? 7 : 8); ++block)
        for(unsigned slot = 0; slot < 2 * levels; ++slot)
        {
            const auto role = (block + std::min(slot, 2 * levels - slot - 1)) % levels;
            auto& arm = *arms[role];
            const auto stream = arm.binding.problem.stream;
            for(unsigned warm = 0; warm < 4; ++warm)
                arm.run();
            check(hipEventRecord(begin, stream));
            const auto first = std::chrono::steady_clock::now();
            for(unsigned iter = 0; iter < hot; ++iter)
                arm.run();
            const auto last = std::chrono::steady_clock::now();
            check(hipEventRecord(end, stream));
            check(hipEventSynchronize(end));
            float elapsed;
            check(hipEventElapsedTime(&elapsed, begin, end));
            const double host = std::chrono::duration<double, std::micro>(last - first).count();
            std::printf("SLOT %u %u %u %u %u %u %.9f %.9f\n", block, slot, role, hot, arm.binding.main.count,
                        arm.binding.post.count, elapsed * 1000.0 / hot, host / hot);
#ifdef PT_PRIMARY
            if(slot < levels)
                busy::capture(arm, block, slot, role);
#endif
        }
    check(hipEventDestroy(end));
    check(hipEventDestroy(begin));
}

int main(int argc, char** argv)
{
    std::setvbuf(stdout, nullptr, _IOLBF, 0);
    require((argc == 24 || argc == 162) && std::getenv("PT_UNDERFILL_LOCKED"), "locked batch required");
    const bool timed = std::string(argv[1]) == "measure";
    const bool probe = argc == 162;
    const std::string arch = argv[2];
#ifdef PT_PRIMARY
    require(arch == "gfx942", "arch");
    if(timed)
        busy::checked(rocprofiler_force_configure(busy::configure));
#else
    require(arch == "gfx1201", "arch");
#endif
    hipDeviceProp_t properties{};
    int runtime, driver, devices;
    check(hipGetDeviceCount(&devices));
    check(hipGetDeviceProperties(&properties, 0));
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    require(devices == 1 && arch == std::string(properties.gcnArchName).substr(0, std::strcspn(properties.gcnArchName, ":"))
            && properties.multiProcessorCount == (arch == "gfx942" ? 304 : 32), "device");
#ifdef PT_PRIMARY
    const char* expected = std::getenv("PT_UNDERFILL_BUS");
    char bus[64]{};
    check(hipDeviceGetPCIBusId(bus, sizeof(bus), 0));
    require(expected && !strcasecmp(bus, expected), "PCI mismatch");
    std::puts("SINGLE 1 BUS_MATCH 1");
#endif
    std::printf("DEVICE %s %d %d %d %d\n", arch.c_str(), properties.multiProcessorCount,
                runtime, driver, properties.clockRate);
    std::vector<std::unique_ptr<Problem>> problems;
    std::vector<std::unique_ptr<Arm>> arms;
    for(int offset = 0; offset < argc - 1; offset += 23)
    {
        auto& problem = *problems.emplace_back(std::make_unique<Problem>(argv + offset));
        require(problem.probe == probe && problem.arch == arch && problem.measure == timed
                && problem.uid == problems.front()->uid && problem.depth == problems.front()->depth, "series");
        arms.emplace_back(std::make_unique<Arm>(problem, false));
        if(!probe)
            arms.emplace_back(std::make_unique<Arm>(problem, true));
    }
    if(timed)
        measure(arms, probe);
    else
        for(const auto* pattern : {"exact", "rows", "cols"})
            for(auto& arm : arms)
            {
                if(!arm->binding.edit)
                    arm->binding.problem.fill(pattern);
                arm->gate(pattern);
            }
    for(const auto& arm : arms)
        std::printf("END %u %u\n", arm->binding.main.count, arm->binding.post.count);
}
