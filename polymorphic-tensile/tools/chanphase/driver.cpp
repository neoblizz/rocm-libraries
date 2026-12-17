// Usage: chanphase.build creates frame; launch only via chanphase.run on a locked MI300X.

int main(int argc, char** argv)
{
    const char* expected = std::getenv("PT_USOTAIL_BUS");
    require(argc == 3 && expected && std::getenv("PT_USOTAIL_LOCKED"), "worker");
    logFile = std::fopen(argv[1], "wx");
    require(logFile != nullptr, "counter file");
    checked(rocprofiler_force_configure(configure));
    int count = 0, runtime = 0;
    char bus[64]{};
    require(hipGetDeviceCount(&count) == hipSuccess && count == 1, "single");
    require(hipDeviceGetPCIBusId(bus, sizeof(bus), 0) == hipSuccess && !strcasecmp(bus, expected), "PCI");
    hipDeviceProp_t properties{};
    require(hipGetDeviceProperties(&properties, 0) == hipSuccess && properties.warpSize == 64
                && properties.multiProcessorCount == groups && hipRuntimeGetVersion(&runtime) == hipSuccess
                && runtime == 70226015
                && std::string(properties.gcnArchName).substr(0, std::strcspn(properties.gcnArchName, ":")) == "gfx942",
            "architecture");
    std::printf("SINGLE 1 BUS_MATCH 1\nREADER gfx942 304 64 %d\n", runtime);
    {
        Operands operands;
        operands.measure(argv[2], 5824);
    }
    require(!std::fclose(logFile), "counter close");
    std::printf("END\n");
}
