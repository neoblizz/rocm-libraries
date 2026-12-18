// Usage: e3-device --locked-lane (only from the gated worker), or --link-only (CPU).
#include <hip/hip_runtime_api.h>

#include <cstdlib>
#include <cstring>
#include <iostream>

int main(int argc, char** argv) {
    if (argc == 2 && std::strcmp(argv[1], "--link-only") == 0) return 0;
    const char* physical = std::getenv("PT_GPU");
    const char* visible = std::getenv("HIP_VISIBLE_DEVICES");
    if (argc != 2 || std::strcmp(argv[1], "--locked-lane") != 0 || !physical || !visible ||
        std::strlen(physical) != 1 || physical[0] < '0' || physical[0] > '7' ||
        std::strcmp(physical, visible) != 0)
        return 2;

    int count = 0;
    hipDeviceProp_t properties{};
    char bus[64]{};
    if (hipGetDeviceCount(&count) != hipSuccess || count != 1 ||
        hipGetDeviceProperties(&properties, 0) != hipSuccess ||
        hipDeviceGetPCIBusId(bus, sizeof(bus), 0) != hipSuccess)
        return 3;
    std::cout << properties.gcnArchName << '\t' << properties.multiProcessorCount << '\t' << bus
              << '\n';
    return 0;
}
