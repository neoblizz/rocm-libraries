// Usage: tools/cov12b/auxpool.sh run (independent synthetic calibration; only through ptq).
#include <hip/hip_runtime.h>
#include <hip/hip_fp8.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <strings.h>

constexpr unsigned elements = 32768;
constexpr unsigned capacity = 304;
constexpr unsigned visits = 15;
constexpr unsigned warm = 8;
constexpr unsigned hot = 32;

static void require(bool ok, const char* message)
{
    if(!ok)
    {
        std::printf("REJECT %s\n", message);
        std::exit(1);
    }
}

static void check(hipError_t result)
{
    require(result == hipSuccess, hipGetErrorString(result));
}

template <unsigned width, bool auxiliary>
__global__ void writer(void* dest, _Float16* aux, unsigned salt)
{
    const unsigned start = blockIdx.x * elements + threadIdx.x;
#pragma clang loop vectorize(disable) interleave(disable) unroll(disable)
    for(unsigned offset = 0; offset < elements; offset += blockDim.x)
    {
        const unsigned index = start + offset;
        float value = float(int((index ^ salt) & 7) - 4);
        if constexpr(auxiliary)
        {
            aux[index] = _Float16(value);
            value = fmaxf(value, 0.0f);
        }
        if constexpr(width == 1)
            static_cast<unsigned char*>(dest)[index]
                = __hip_cvt_float_to_fp8(value, __HIP_SATFINITE, __HIP_E4M3_FNUZ);
        else
            static_cast<_Float16*>(dest)[index] = _Float16(value);
    }
}

__global__ void verify(const void* dest, const unsigned short* aux, unsigned salt, unsigned width,
                       bool auxiliary, unsigned* errors)
{
    constexpr unsigned halves[] = {0xc400, 0xc200, 0xc000, 0xbc00, 0, 0x3c00, 0x4000, 0x4200};
    constexpr unsigned bytes[]  = {0xd0, 0xcc, 0xc8, 0xc0, 0, 0x40, 0x48, 0x4c};
    const unsigned index = blockIdx.x * blockDim.x + threadIdx.x;
    const unsigned before = (index ^ salt) & 7;
    const unsigned after = auxiliary && before < 4 ? 4 : before;
    const bool correct = width == 1 ? static_cast<const unsigned char*>(dest)[index] == bytes[after]
                                    : static_cast<const unsigned short*>(dest)[index] == halves[after];
    if(!correct || aux[index] != (auxiliary ? halves[before] : 0xffffu))
        atomicOr(errors, 1u);
}

int main(int argc, char** argv)
{
    require(argc == 3 && std::getenv("PT_GPU") && std::getenv("PT_SPLIT8_BUS"), "locked driver required");
    const unsigned width = std::atoi(argv[1]);
    const unsigned threads = std::atoi(argv[2]);
    require((width == 1 || width == 2) && (threads == 256 || (threads == 128 && width == 1)), "writer");
    hipDeviceProp_t device{};
    int runtime, driver, devices;
    char bus[32];
    check(hipGetDeviceCount(&devices));
    check(hipGetDeviceProperties(&device, 0));
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    check(hipDeviceGetPCIBusId(bus, sizeof(bus), 0));
    require(devices == 1 && !strcasecmp(bus, std::getenv("PT_SPLIT8_BUS")) && device.warpSize == 64
            && !std::strncmp(device.gcnArchName, "gfx942", 6) && device.multiProcessorCount == capacity, "device");
    std::printf("DEVICE gfx942 304 %d %d %d\n", runtime, driver, device.clockRate);
    void* dest{};
    _Float16* aux{};
    unsigned* errors{};
    check(hipMalloc(&dest, capacity * elements * width));
    check(hipMalloc(&aux, capacity * elements * sizeof(*aux)));
    check(hipMalloc(&errors, sizeof(*errors)));
    hipEvent_t begin, end;
    check(hipEventCreate(&begin));
    check(hipEventCreate(&end));
    auto launch = [&](bool dual, unsigned groups, unsigned salt) {
        if(width == 1 && dual)       writer<1, true><<<groups, threads>>>(dest, aux, salt);
        else if(width == 1)          writer<1, false><<<groups, threads>>>(dest, aux, salt);
        else if(dual)                writer<2, true><<<groups, threads>>>(dest, aux, salt);
        else                         writer<2, false><<<groups, threads>>>(dest, aux, salt);
    };
    auto gate = [&](unsigned groups, unsigned salt) {
        for(unsigned dual = 0; dual < 2; ++dual)
        {
            check(hipMemset(errors, 0, sizeof(*errors)));
            check(hipMemset(dest, 0xff, groups * elements * width));
            check(hipMemset(aux, 0xff, groups * elements * sizeof(*aux)));
            launch(dual, groups, salt);
            verify<<<groups * elements / 256, 256>>>(dest, reinterpret_cast<unsigned short*>(aux),
                                                      salt, width, dual, errors);
            check(hipGetLastError());
            unsigned failed;
            check(hipMemcpy(&failed, errors, sizeof(failed), hipMemcpyDeviceToHost));
            require(!failed, "poison or conversion");
        }
    };
    constexpr unsigned counts[] = {1, 16, 128, 256, 304};
    for(unsigned groups : counts)
        gate(groups, 7);
    for(unsigned visit = 0; visit < visits; ++visit)
    {
        for(unsigned step = 0; step < 5; ++step)
        {
            const unsigned groups = counts[(step + visit) % 5];
            std::printf("CELL %u %u %u %u", width, threads, groups, visit);
            for(unsigned slot = 0; slot < 4; ++slot)
            {
                const unsigned dual = (slot == 1 || slot == 2) ^ (visit & 1u);
                for(unsigned iter = 0; iter < warm; ++iter)
                    launch(dual, groups, iter);
                check(hipEventRecord(begin));
                for(unsigned iter = 0; iter < hot; ++iter)
                    launch(dual, groups, iter);
                check(hipEventRecord(end));
                check(hipEventSynchronize(end));
                check(hipGetLastError());
                float elapsed;
                check(hipEventElapsedTime(&elapsed, begin, end));
                require(elapsed > 0, "event span");
                std::printf(" %u %.10g", dual, elapsed * 1000.0 / hot);
            }
            std::puts("");
        }
    }
    for(unsigned groups : counts)
        gate(groups, 2);
    check(hipEventDestroy(end));
    check(hipEventDestroy(begin));
    check(hipFree(errors));
    check(hipFree(aux));
    check(hipFree(dest));
    std::puts("END");
}
