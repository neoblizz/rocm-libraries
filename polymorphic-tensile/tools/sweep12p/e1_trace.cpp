// Usage: compile as a shared object; preload only during the E1 untimed dispatch witness.
#include <hip/hip_ext.h>
#include <dlfcn.h>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <mutex>
#include <string>

namespace {
    std::mutex lock;
    std::map<hipModule_t, std::string> paths;
    std::map<hipFunction_t, std::pair<std::string, std::string>> kernels;
    size_t workspace = SIZE_MAX;
}

extern "C" int supported(void*, void*, void*, size_t*)
    asm("_ZN13hipblaslt_ext12GemmInstance15isAlgoSupportedER22_hipblasLtMatmulAlgo_tRNS_10GemmTuningERm");

extern "C" int supported(void* instance, void* algo, void* tuning, size_t* bytes)
{
    auto original = reinterpret_cast<decltype(&supported)>(dlsym(RTLD_NEXT,
        "_ZN13hipblaslt_ext12GemmInstance15isAlgoSupportedER22_hipblasLtMatmulAlgo_tRNS_10GemmTuningERm"));
    const int result = original(instance, algo, tuning, bytes);
    if(result == 0)
        workspace = *bytes;
    return result;
}

extern "C" hipError_t hipModuleLoad(hipModule_t* module, const char* file)
{
    auto load = reinterpret_cast<decltype(&hipModuleLoad)>(dlsym(RTLD_NEXT, "hipModuleLoad"));
    auto result = load(module, file);
    if(result == hipSuccess)
    {
        std::lock_guard<std::mutex> guard(lock);
        paths[*module] = file;
    }
    return result;
}

extern "C" hipError_t hipModuleGetFunction(hipFunction_t* function, hipModule_t module, const char* name)
{
    auto lookup = reinterpret_cast<decltype(&hipModuleGetFunction)>(dlsym(RTLD_NEXT, "hipModuleGetFunction"));
    auto result = lookup(function, module, name);
    if(result == hipSuccess)
    {
        std::lock_guard<std::mutex> guard(lock);
        kernels[*function] = {paths[module], name};
    }
    return result;
}

extern "C" hipError_t hipExtModuleLaunchKernel(hipFunction_t function,
    uint32_t globalX, uint32_t globalY, uint32_t globalZ,
    uint32_t localX, uint32_t localY, uint32_t localZ, size_t shared,
    hipStream_t stream, void** params, void** extra, hipEvent_t start, hipEvent_t stop, uint32_t flags)
{
    static auto launch = reinterpret_cast<decltype(&hipExtModuleLaunchKernel)>(
        dlsym(RTLD_NEXT, "hipExtModuleLaunchKernel"));
    static unsigned calls = 0;
    static hipFunction_t mainFunction = function;
    if(calls && function == mainFunction)
        std::_Exit(calls == std::strtoul(std::getenv("E1_LIMIT"), nullptr, 10) ? 76 : 77);
    if(!function || params || !extra || extra[0] != HIP_LAUNCH_PARAM_BUFFER_POINTER
       || !extra[1] || extra[2] != HIP_LAUNCH_PARAM_BUFFER_SIZE || !extra[3]
       || extra[4] != HIP_LAUNCH_PARAM_END || start || stop)
        std::_Exit(71);
    const auto size = *static_cast<const size_t*>(extra[3]);
    if(size > 4096)
        std::_Exit(72);
    const auto result = launch(function, globalX, globalY, globalZ, localX, localY, localZ,
                               shared, stream, params, extra, start, stop, flags);
    if(result != hipSuccess || hipStreamSynchronize(stream) != hipSuccess)
        std::_Exit(73);
    std::lock_guard<std::mutex> guard(lock);
    const auto& entry = kernels[function];
    auto* file = std::fopen(std::getenv("E1_CAPTURE"), calls ? "a" : "wx");
    if(!file)
        std::_Exit(74);
    std::fprintf(file, "%s\t%s\t%u %u %u %u %u %u %zu %u\t", entry.first.c_str(), entry.second.c_str(),
                 globalX, globalY, globalZ, localX, localY, localZ, shared, flags);
    for(size_t index = 0; index < size; ++index)
        std::fprintf(file, "%02x", static_cast<unsigned char*>(extra[1])[index]);
    std::fprintf(file, "\t%zu\n", workspace);
    if(std::fclose(file))
        std::_Exit(75);
    ++calls;
    return result;
}
