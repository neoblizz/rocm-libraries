// Usage: build as launch.so and preload only in the single-solution bench processes in run.py.
#include <hip/hip_ext.h>
#include <hip/hip_runtime_api.h>
#include <dlfcn.h>

#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace
{
    void require(bool ok, const char* message)
    {
        if(!ok)
        {
            std::fprintf(stderr, "Launch observer: %s\n", message);
            std::_Exit(71);
        }
    }

    void check(hipError_t status)
    {
        require(status == hipSuccess, hipGetErrorString(status));
    }

    using Prefix = std::array<uint32_t, 8 * 32>;
    struct Trace
    {
        hipFunction_t function = nullptr;
        hipFunction_t probe    = nullptr;
        hipModule_t   image    = nullptr;
        uint32_t      calls    = 0;
        char          symbol[4096]{};
        bool          queue = false;
        std::array<uint32_t, 6> launch{};
        std::array<uint32_t, 4> shape{};
        std::array<uint32_t, 6> packet{};
        size_t                  bytes = 0;
        int                     runtime = 0;
        int                     units = 0;
        bool                    workspace = false;
        const void*             counters = nullptr;
        Prefix                  snapshots[2]{};
    } trace;

    Prefix snapshot(const void* counters, hipStream_t stream)
    {
        Prefix values{};
        check(hipStreamSynchronize(stream));
        check(hipMemcpy(values.data(), counters, sizeof(values), hipMemcpyDeviceToHost));
        return values;
    }

    template <size_t Count>
    void numbers(FILE* file, const std::array<uint32_t, Count>& values)
    {
        std::fputc('[', file);
        for(size_t index = 0; index < Count; ++index)
            std::fprintf(file, "%s%u", index ? "," : "", values[index]);
        std::fputc(']', file);
    }

    void report()
    {
        auto file = std::fopen(std::getenv("WS_TRACE"), "wx");
        require(file, "trace exists or cannot be opened");
        std::fprintf(file, "{\"kernel\":\"%s\",\"calls\":%u,\"bytes\":%zu,\"runtime\":%d,\"cu\":%d,\"launch\":",
                     trace.symbol, trace.calls, trace.bytes, trace.runtime, trace.units);
        numbers(file, trace.launch);
        std::fprintf(file, ",\"shape\":");
        numbers(file, trace.shape);
        std::fprintf(file, ",\"packet\":");
        if(trace.queue)
            numbers(file, trace.packet);
        else
            std::fprintf(file, "null");
        std::fprintf(file, ",\"flags\":%s,\"workspace\":%s,\"snapshots\":[",
                     trace.counters ? "true" : "false", trace.workspace ? "true" : "false");
        if(trace.probe)
        {
            require(trace.calls == 2, "require exactly two observer launches");
            numbers(file, trace.snapshots[0]);
            std::fputc(',', file);
            numbers(file, trace.snapshots[1]);
        }
        std::fprintf(file, "]}\n");
        require(std::fclose(file) == 0, "writing trace");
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
            && extra[4] == HIP_LAUNCH_PARAM_END, "unexpected HIP packet");
    auto bytes = *static_cast<const size_t*>(extra[3]);
    auto args = static_cast<const char*>(extra[1]);
    std::array<uint32_t, 6> dims{globalX, globalY, globalZ, localX, localY, localZ};
    if(!trace.calls)
    {
        auto name = hipKernelNameRef(function);
        require(name && *name && std::strlen(name) < sizeof(trace.symbol), "no kernel name");
        require(std::getenv("WS_KERNEL") && !std::strcmp(name, std::getenv("WS_KERNEL")),
                "wrong HIP kernel symbol");
        std::strcpy(trace.symbol, name);
        check(hipRuntimeGetVersion(&trace.runtime));
        check(hipDeviceGetAttribute(&trace.units, hipDeviceAttributeMultiprocessorCount, 0));
        require(trace.units == 304, "not full gfx942");
        trace.function = function;
        trace.launch = dims;
        trace.queue = std::strstr(name, "_WADWQ_");
        require(bytes >= (trace.queue ? 112 : 32), "short argument buffer");
        trace.bytes = bytes;
        std::memcpy(trace.shape.data(), args + 16, sizeof(trace.shape));
        if(trace.queue)
        {
            std::memcpy(trace.packet.data(), args + 72, sizeof(trace.packet));
            std::memcpy(&trace.counters, args + 64, sizeof(trace.counters));
            require(trace.counters, "null queue flags");
        }
        if(auto image = std::getenv("WS_WITNESS"))
        {
            require(trace.queue && !std::strcmp(std::strrchr(name, '_'), "_WQS1"), "not the stealing arm");
            check(hipModuleLoad(&trace.image, image));
            check(hipModuleGetFunction(&trace.probe, trace.image, trace.symbol));
            require(trace.probe && trace.probe != function, "missing separate probe");
        }
        require(std::getenv("WS_TRACE") && std::atexit(report) == 0, "trace setup");
    }
    require(trace.function == function && trace.launch == dims && trace.bytes == bytes
            && std::memcmp(trace.shape.data(), args + 16, sizeof(trace.shape)) == 0, "changed launch");
    if(trace.queue)
    {
        const void* workspace = nullptr;
        std::memcpy(&workspace, args + 104, sizeof(workspace));
        require(!trace.calls || trace.workspace == bool(workspace), "workspace changed");
        trace.workspace = workspace;
        require(std::memcmp(trace.packet.data(), args + 72, sizeof(trace.packet)) == 0
                && std::memcmp(&trace.counters, args + 64, sizeof(trace.counters)) == 0, "queue packet changed");
    }
    if(trace.probe)
    {
        require(trace.calls < 2, "too many probe calls");
        require(snapshot(trace.counters, stream) == (trace.calls ? trace.snapshots[0] : Prefix{}),
                "nonzero initial state or intervening reset");
    }
    auto status = launch(trace.probe ? trace.probe : function, globalX, globalY, globalZ,
                         localX, localY, localZ, shared, stream, params, extra, start, stop, flags);
    check(status);
    if(trace.probe)
        trace.snapshots[trace.calls] = snapshot(trace.counters, stream);
    ++trace.calls;
    return status;
}
