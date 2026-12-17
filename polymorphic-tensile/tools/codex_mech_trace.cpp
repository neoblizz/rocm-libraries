// Usage: build with codex_mech_remote.py build; preload only in the four pinned call types.
#include <dlfcn.h>
#include <hip/hip_ext.h>
#include <hip/hip_runtime_api.h>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace
{
    using Packet = std::array<unsigned, 15>;
    Packet packet{};
    char symbol[4096]{};
    unsigned calls = 0;
    hipFunction_t first = nullptr;
    int runtime = 0, driver = 0;

    void require(bool valid, unsigned line = __builtin_LINE())
    {
        if(!valid)
        {
            std::fprintf(stderr, "observer contract failed: line %u\n", line);
            std::_Exit(71);
        }
    }

    void report()
    {
        auto* file = std::fopen(std::getenv("MECH_TRACE"), "wx");
        require(file);
        std::fprintf(file, "{\"calls\":%u,\"runtime\":%d,\"driver\":%d,\"symbol\":\"%s\",\"packet\":[",
                     calls, runtime, driver, symbol);
        for(size_t index = 0; index < packet.size(); ++index)
            std::fprintf(file, "%s%u", index ? "," : "", packet[index]);
        std::fprintf(file, "]}\n");
        require(std::fclose(file) == 0);
    }
}

extern "C" hipError_t hipExtModuleLaunchKernel(hipFunction_t function,
                                               uint32_t globalX, uint32_t globalY, uint32_t globalZ,
                                               uint32_t localX, uint32_t localY, uint32_t localZ,
                                               size_t shared, hipStream_t stream, void** params,
                                               void** extra, hipEvent_t start, hipEvent_t stop, uint32_t flags)
{
    static auto launch = reinterpret_cast<decltype(&hipExtModuleLaunchKernel)>(
        dlsym(RTLD_NEXT, "hipExtModuleLaunchKernel"));
    require(launch && function && !params && extra && extra[0] == HIP_LAUNCH_PARAM_BUFFER_POINTER
            && extra[1] && extra[2] == HIP_LAUNCH_PARAM_BUFFER_SIZE && extra[3]
            && extra[4] == HIP_LAUNCH_PARAM_END && localX == 64 && localY == 1 && localZ == 1
            && globalY == 1 && globalZ == 1 && globalX % localX == 0);
    if(!calls)
    {
        const char* name = hipKernelNameRef(function);
        require(name && *name && std::strlen(name) < sizeof(symbol));
        std::strcpy(symbol, name);
        first = function;
        int units = 0;
        require(hipDeviceGetAttribute(&units, hipDeviceAttributeMultiprocessorCount, 0) == hipSuccess
                && units == 304 && hipRuntimeGetVersion(&runtime) == hipSuccess
                && hipDriverGetVersion(&driver) == hipSuccess && std::getenv("MECH_TRACE")
                && std::atexit(report) == 0);
    }
    const auto size = *static_cast<const size_t*>(extra[3]);
    const bool sk = std::strstr(symbol, "_TPSSK_");
    if(size != (sk ? 244 : 204))
        std::fprintf(stderr, "packet size %zu, static %d\n", size, int(sk));
    require(first == function && size == (sk ? 244 : 204));
    auto word = [&](size_t offset) {
        uint32_t value;
        std::memcpy(&value, static_cast<char*>(extra[1]) + offset, sizeof(value));
        return value;
    };
    auto present = [&](size_t offset) -> unsigned { return word(offset) || word(offset + 4); };
    Packet current{unsigned(size), globalX / localX, word(0), word(4), word(12), word(16), word(20),
                   word(24), word(28), sk ? word(72) : 0, sk ? word(84) : 0, sk ? word(88) : 0,
                   sk ? word(92) : 0, sk ? present(64) : 0, sk ? present(104) : 0};
    if(sk)
        require(!(word(80) & (1u << 29)));
    require(!calls || packet == current);
    packet = current;
    auto result = launch(function, globalX, globalY, globalZ, localX, localY, localZ, shared, stream,
                         params, extra, start, stop, flags);
    require(result == hipSuccess);
    ++calls;
    return result;
}
