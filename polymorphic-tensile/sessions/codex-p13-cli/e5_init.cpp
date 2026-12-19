[[maybe_unused]] constexpr const char* usage =
    "Usage: link with e1_trace.cpp for E5 bench witnesses only";

#include <dlfcn.h>

#include <cstdio>
#include <cstdlib>
#include <hipblaslt/hipblaslt-ext.hpp>

namespace hipblaslt_ext {
hipblasStatus_t GemmInstance::initialize(const hipblasLtMatmulAlgo_t& algo, GemmTuning& tuning,
                                         void* workspace, bool userArgs, hipStream_t stream) {
    using Initialize = hipblasStatus_t (*)(GemmInstance*, const hipblasLtMatmulAlgo_t&, GemmTuning&,
                                           void*, bool, hipStream_t);
    static auto next = reinterpret_cast<Initialize>(
        dlsym(RTLD_NEXT,
              "_ZN13hipblaslt_ext12GemmInstance10initializeERK22_hipblasLtMatmulAlgo_tRNS_"
              "10GemmTuningEPvbP12ihipStream_t"));
    if (!next) std::_Exit(78);
    const auto status = next(this, algo, tuning, workspace, userArgs, stream);
    auto copy = algo;
    const int index = getIndexFromAlgo(copy);
    const auto uid = getUidFromAlgo(m_handle, algo);
    if (std::fprintf(stderr, "\nE5_INIT\t%d\t%llu\t%d\n", index,
                     static_cast<unsigned long long>(uid), static_cast<int>(status)) < 0 ||
        std::fflush(stderr) != 0)
        std::_Exit(79);
    return status;
}
}  // namespace hipblaslt_ext
