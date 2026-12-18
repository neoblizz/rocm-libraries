// Usage: tools/fabric12/pool.sh run 24|22 (ptq locked MI300X only).
#include <hip/hip_runtime.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <strings.h>
#include <vector>

static void require(bool ok, const char* message) {
    if(!ok) {
        std::fprintf(stderr, "%s\n", message);
        std::exit(1);
    }
}

static void check(hipError_t status) {
    require(status == hipSuccess, hipGetErrorString(status));
}

constexpr unsigned width = 256;
constexpr unsigned pack = 4;

__global__ void produce(float4* buffer, unsigned vectors, float first_scale) {
    const unsigned index = blockIdx.x * blockDim.x + threadIdx.x;
    const float scale = index < vectors ? first_scale : .75f;
    const unsigned start = (index & (vectors - 1)) & 0xfffffu;
    buffer[index] = make_float4(scale * (4 * start + 1), scale * (4 * start + 2),
                                scale * (4 * start + 3), scale * (4 * start + 4));
}

__global__ void consume(const float4* __restrict__ partial, float4* output, unsigned vectors) {
    const unsigned index = blockIdx.x * blockDim.x + threadIdx.x;
    const float4 first = partial[index];
    const float4 second = partial[index + vectors];
    output[index] = make_float4(first.x + second.x, first.y + second.y,
                                first.z + second.z, first.w + second.w);
}

struct Chain {
    unsigned elements;
    float4* partial;
    float4* output;

    void dispatch(bool split) const {
        const unsigned vectors = elements / pack;
        const unsigned groups = vectors / width;
        if(split) {
            produce<<<2 * groups, width>>>(partial, vectors, .25f);
            consume<<<groups, width>>>(partial, output, vectors);
        } else {
            produce<<<groups, width>>>(output, vectors, 1.f);
        }
    }

    void gate() const {
        std::vector<float> host(elements);
        auto validate = [&](const float4* source, float scale) {
            check(hipMemcpy(host.data(), source, elements * sizeof(float), hipMemcpyDeviceToHost));
            for(unsigned index = 0; index < elements; ++index)
                require(host[index] == scale * ((index & 0x3fffffu) + 1), "exact FP32 gate failed");
        };
        for(bool split : {false, true}) {
            check(hipMemset(output, 0, elements * sizeof(float)));
            check(hipMemset(partial, 0, 2 * elements * sizeof(float)));
            dispatch(split);
            check(hipGetLastError());
            if(split) {
                validate(partial, .25f);
                validate(partial + elements / pack, .75f);
            }
            validate(output, 1.f);
        }
        std::printf("EXACT %u\n", 4 * elements);
    }

    void events() const {
        hipEvent_t begin, end;
        check(hipEventCreate(&begin));
        check(hipEventCreate(&end));
        for(unsigned block = 0; block < 12; ++block) {
            const char* order = block % 2 ? "TSST" : "STTS";
            for(unsigned slot = 0; slot < 4; ++slot) {
                const bool split = order[slot] == 'T';
                for(unsigned trial = 0; trial < 8; ++trial) dispatch(split);
                check(hipGetLastError());
                check(hipDeviceSynchronize());
                check(hipEventRecord(begin));
                for(unsigned trial = 0; trial < 48; ++trial) dispatch(split);
                check(hipEventRecord(end));
                check(hipGetLastError());
                check(hipEventSynchronize(end));
                float elapsed = 0;
                check(hipEventElapsedTime(&elapsed, begin, end));
                std::printf("EVENT %u %u %c %.12g\n", block, slot, order[slot], elapsed * 1000. / 48.);
            }
        }
        check(hipEventDestroy(begin));
        check(hipEventDestroy(end));
    }

    void counters() const {
        for(unsigned block = 0; block < 6; ++block) {
            for(unsigned slot = 0; slot < 2; ++slot) {
                const bool split = (block + slot) % 2;
                for(unsigned trial = 0; trial < 5; ++trial) dispatch(split);
                check(hipGetLastError());
                check(hipDeviceSynchronize());
                std::printf("COUNT %u %u %c 5\n", block, slot, split ? 'T' : 'S');
            }
        }
    }
};

int main(int argc, char** argv) {
    require(argc == 3 && (!std::strcmp(argv[2], "24") || !std::strcmp(argv[2], "22")), "mode and exponent");
    const char* lane = std::getenv("PT_GPU");
    const char* visible = std::getenv("HIP_VISIBLE_DEVICES");
    const char* expected = std::getenv("PT_FABRIC_BUS");
    require(lane && (!std::strcmp(lane, "2") || !std::strcmp(lane, "3")) && expected && visible
                && !std::strcmp(lane, visible), "missing builder lane");
    int count, runtime, driver;
    hipDeviceProp_t device{};
    char bus[64]{};
    check(hipGetDeviceCount(&count));
    require(count == 1, "unmasked devices");
    check(hipGetDeviceProperties(&device, 0));
    check(hipDeviceGetPCIBusId(bus, sizeof(bus), 0));
    require(!strncasecmp(bus, expected, sizeof(bus)) && !std::strncmp(device.gcnArchName, "gfx942", 6)
                && device.multiProcessorCount == 304, "unexpected device");
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    Chain chain{1u << (std::strcmp(argv[2], "24") == 0 ? 24 : 22), nullptr, nullptr};
    check(hipMalloc(&chain.output, chain.elements * sizeof(float)));
    check(hipMalloc(&chain.partial, 2 * chain.elements * sizeof(float)));
    std::printf("DEVICE gfx942 304 %d %d %d\n", runtime, driver, device.clockRate);
    std::printf("GRID %u %u %u %u\n", width, chain.elements / 1024, chain.elements / 512, chain.elements / 1024);
    if(!std::strcmp(argv[1], "gate")) chain.gate();
    else if(!std::strcmp(argv[1], "events")) chain.events();
    else if(!std::strcmp(argv[1], "counters")) chain.counters();
    else require(false, "unknown mode");
    check(hipFree(chain.output));
    check(hipFree(chain.partial));
    std::puts("END");
}
