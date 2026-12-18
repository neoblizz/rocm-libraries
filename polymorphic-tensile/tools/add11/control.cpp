// Usage: under ptq timed via add11.capture, control copy|launch.
#include <hip/hip_runtime.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <strings.h>
#include <vector>

static void require(bool ok, const char* reason)
{
    if(!ok)
    {
        std::fprintf(stderr, "REJECT %s\n", reason);
        std::exit(1);
    }
}

static void check(hipError_t status)
{
    require(status == hipSuccess, hipGetErrorName(status));
}

constexpr unsigned width = 256;

template <typename Word>
__global__ void copy(const Word* __restrict__ source, Word* __restrict__ dest)
{
    const unsigned index = blockIdx.x * blockDim.x + threadIdx.x;
    dest[index] = source[index];
}

template <typename Word>
static void transfer(void* source, void* dest, unsigned bytes)
{
    const unsigned groups = bytes / sizeof(Word) / width;
    check(hipMemset(dest, 0x55, bytes));
    for(unsigned trial = 0; trial < 8; ++trial)
        copy<<<groups, width>>>(static_cast<const Word*>(source), static_cast<Word*>(dest));
    check(hipGetLastError());
    std::vector<unsigned char> data(bytes);
    check(hipMemcpy(data.data(), dest, bytes, hipMemcpyDeviceToHost));
    for(auto value : data)
        require(value == 0x3a, "copy mismatch");
    std::printf("COPY %u %zu %u 8\n", bytes, sizeof(Word), groups);
}

struct Packet
{
    unsigned* dest;
    unsigned words[30];
};
static_assert(sizeof(Packet) == 128);

__global__ void dispatch(Packet packet)
{
    if(!threadIdx.x)
        *packet.dest = packet.words[29];
}

static void launch(unsigned* dest)
{
    Packet packet{dest, {}};
    hipEvent_t begin, end;
    check(hipEventCreate(&begin));
    check(hipEventCreate(&end));
    for(unsigned block = 0; block < 9; ++block)
    {
        packet.words[29] = block + 1;
        for(unsigned warm = 0; warm < 8; ++warm)
            dispatch<<<1, width>>>(packet);
        check(hipEventRecord(begin));
        for(unsigned hot = 0; hot < 48; ++hot)
            dispatch<<<1, width>>>(packet);
        check(hipEventRecord(end));
        check(hipEventSynchronize(end));
        float ms;
        check(hipEventElapsedTime(&ms, begin, end));
        unsigned result;
        check(hipMemcpy(&result, dest, sizeof(result), hipMemcpyDeviceToHost));
        require(result == block + 1 && ms > 0, "control mismatch");
        std::printf("LAUNCH %u 48 %.9f\n", block, ms * 1000. / 48);
    }
    check(hipEventDestroy(end));
    check(hipEventDestroy(begin));
}

int main(int argc, char** argv)
{
    require(argc == 2 && std::getenv("PT_GPU") && std::getenv("PT_PERFWAVE_FROZEN")
                && std::getenv("PT_PERFWAVE_BUS"), "ptq required");
    int devices, runtime, driver;
    hipDeviceProp_t props{};
    char bus[32];
    check(hipGetDeviceCount(&devices));
    check(hipGetDeviceProperties(&props, 0));
    check(hipDeviceGetPCIBusId(bus, sizeof(bus), 0));
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    require(devices == 1 && !strcasecmp(bus, std::getenv("PT_PERFWAVE_BUS"))
                && !std::strncmp(props.gcnArchName, "gfx942", 6) && props.multiProcessorCount == 304, "device");
    std::printf("DEVICE gfx942 304 %d %d %d\n", runtime, driver, props.clockRate);
    unsigned *source, *dest;
    check(hipMalloc(&source, 16 << 20));
    check(hipMalloc(&dest, 16 << 20));
    if(!std::strcmp(argv[1], "launch"))
        launch(dest);
    else
    {
        require(!std::strcmp(argv[1], "copy"), "unknown control");
        check(hipMemset(source, 0x3a, 16 << 20));
        for(unsigned bytes : {1U << 20, 16U << 20})
        {
            transfer<unsigned>(source, dest, bytes);
            transfer<uint4>(source, dest, bytes);
        }
    }
    check(hipFree(source));
    check(hipFree(dest));
    std::puts("END");
}
