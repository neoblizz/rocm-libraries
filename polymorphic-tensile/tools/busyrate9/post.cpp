// Usage: ptq timed via busyrate9.acquire post; synthetic workspace only, no GEMM or selection.
#include <hip/hip_ext.h>
#include <hip/hip_runtime.h>
#include <openssl/sha.h>

#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <strings.h>

constexpr unsigned width = 256, rows = 1024, hot = 32;
using vector_t = float __attribute__((ext_vector_type(4)));
using packet_t = std::array<uint32_t, 32>;

static void require(bool ok, const char* message) {
    if(!ok) {
        std::printf("REJECT %s\n", message);
        std::exit(1);
    }
}

static void check(hipError_t status) {
    require(status == hipSuccess, hipGetErrorName(status));
}

static std::string digest(const void* data, size_t bytes) {
    unsigned char hash[SHA256_DIGEST_LENGTH];
    SHA256(static_cast<const unsigned char*>(data), bytes, hash);
    std::string hex;
    for(unsigned value : hash) {
        char part[3];
        std::snprintf(part, 3, "%02x", value);
        hex += part;
    }
    return hex;
}

__global__ void writePlanes(vector_t* partial) {
    const unsigned index = blockIdx.x * width + threadIdx.x;
    const float value = 1 + index % 31;
    partial[index] = vector_t{value, -value, value - 1, 1 - value};
}

__global__ void verify(const void* output, unsigned format, unsigned elements, unsigned parts, unsigned* error) {
    const unsigned index = blockIdx.x * width + threadIdx.x;
    float expected = 0;
    for(unsigned plane = 0; plane < parts; ++plane)
        expected += (index / 4 + plane * (elements / 4)) % 31 + ((index & 2) ? 0 : 1);
    if(index & 1) expected = -expected;
    const float observed = format == 0 ? static_cast<const float*>(output)[index]
                         : format == 1 ? float(static_cast<const _Float16*>(output)[index])
                                       : __uint_as_float(uint32_t(static_cast<const uint16_t*>(output)[index]) << 16);
    if(observed != expected) atomicOr(error, 1u);
}

static packet_t packed(unsigned columns, unsigned parts) {
    const unsigned elements = rows * columns;
    return {3, 0, 4, 0, 3, 0, 5, 0, 0, 0, 0x3f800000, 0, 0, 0, 0, rows, elements, rows, elements,
            rows, elements, 0, rows, columns, 1, parts, 0, 0, 0, 0, 0, 0};
}

int main(int argc, char** argv) {
    require(argc == 5 && std::getenv("PT_GPU") && std::getenv("PT_SPLIT8_BUS")
            && std::getenv("HIPBLASLT_TENSILE_LIBPATH"), "locked driver required");
    const std::string dtype = argv[1];
    const unsigned format = dtype == "f32" ? 0 : dtype == "f16" ? 1 : 2;
    require(format < 2 || dtype == "bf16", "output type");
    hipDeviceProp_t device{};
    int runtime, driver, devices;
    char bus[32];
    check(hipGetDeviceCount(&devices));
    check(hipGetDeviceProperties(&device, 0));
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    check(hipDeviceGetPCIBusId(bus, sizeof(bus), 0));
    require(devices == 1 && !strcasecmp(bus, std::getenv("PT_SPLIT8_BUS"))
            && !std::strncmp(device.gcnArchName, "gfx942", 6) && device.multiProcessorCount == 304, "device");
    std::printf("DEVICE gfx942 304 %d %d %d\n", runtime, driver, device.clockRate);
    hipModule_t module;
    const std::string image = std::string(std::getenv("HIPBLASLT_TENSILE_LIBPATH")) + "/Kernels.so-000-gfx942.hsaco";
    check(hipModuleLoad(&module, image.c_str()));
    vector_t* partial;
    void *output, *bias;
    unsigned* status;
    check(hipMalloc(&partial, 128 << 20));
    check(hipMalloc(&output, 64 << 20));
    check(hipMalloc(&bias, 4 * rows));
    check(hipMemset(bias, 0, 4 * rows));
    check(hipMalloc(&status, sizeof(unsigned)));
    std::array<hipEvent_t, hot> begin, end;
    for(unsigned index = 0; index < hot; ++index) {
        check(hipEventCreate(&begin[index]));
        check(hipEventCreate(&end[index]));
    }
    constexpr unsigned levels[] = {1, 4, 16, 32, 64, 128};
    for(unsigned parts = 2; parts <= 8; ++parts) {
        const auto symbol = argv[parts == 2 ? 2 : parts <= 4 ? 3 : 4];
        hipFunction_t function;
        check(hipModuleGetFunction(&function, module, symbol));
        const auto resolved = hipKernelNameRef(function);
        require(resolved && !std::strcmp(symbol, resolved), "helper identity");
        std::printf("BIND %u %s %s\n", parts, dtype.c_str(), digest(resolved, std::strlen(resolved)).c_str());
        for(unsigned block = 0; block < 7; ++block) {
            for(unsigned step = 0; step < std::size(levels); ++step) {
                const unsigned level = levels[(step + block) % std::size(levels)];
                const unsigned columns = (level << 20) / (4 * parts * rows);
                const unsigned elements = rows * columns;
                const unsigned groups = elements / (width * 4);
                auto packet = packed(columns, parts);
                const auto token = digest(packet.data(), sizeof(packet));
                std::memcpy(packet.data(), &output, 8);
                std::memcpy(packet.data() + 2, &partial, 8);
                std::memcpy(packet.data() + 4, &output, 8);
                std::memcpy(packet.data() + 6, &bias, 8);
                size_t bytes = sizeof(packet);
                void* extra[] = {HIP_LAUNCH_PARAM_BUFFER_POINTER, packet.data(), HIP_LAUNCH_PARAM_BUFFER_SIZE,
                                 &bytes, HIP_LAUNCH_PARAM_END};
                auto dispatch = [&](hipEvent_t start, hipEvent_t stop) {
                    writePlanes<<<groups * parts, width>>>(partial);
                    check(hipGetLastError());
                    check(hipExtModuleLaunchKernel(function, groups * width, 1, 1, width, 1, 1, 0, nullptr,
                                                   nullptr, extra, start, stop, 0));
                };
                auto gate = [&] {
                    check(hipMemset(status, 0, sizeof(unsigned)));
                    verify<<<4 * groups, width>>>(output, format, elements, parts, status);
                    check(hipGetLastError());
                    unsigned error;
                    check(hipMemcpy(&error, status, sizeof(error), hipMemcpyDeviceToHost));
                    require(error == 0, "partial reference");
                };
                check(hipMemset(output, 0xff, elements * (format ? 2 : 4)));
                dispatch(nullptr, nullptr);
                gate();
                check(hipMemset(output, 0x55, elements * (format ? 2 : 4)));
                for(unsigned warm = 0; warm < 8; ++warm) dispatch(nullptr, nullptr);
                for(unsigned slot = 0; slot < hot; ++slot) dispatch(begin[slot], end[slot]);
                check(hipEventSynchronize(end.back()));
                double total = 0;
                for(unsigned slot = 0; slot < hot; ++slot) {
                    float milliseconds;
                    check(hipEventElapsedTime(&milliseconds, begin[slot], end[slot]));
                    require(milliseconds > 0, "invalid helper interval");
                    total += 1000. * milliseconds;
                }
                gate();
                std::printf("POST %u %u %u %u %s %.9f\n", block, level, parts, groups, token.c_str(), total / hot);
            }
        }
    }
    for(unsigned index = 0; index < hot; ++index) {
        check(hipEventDestroy(end[index]));
        check(hipEventDestroy(begin[index]));
    }
    check(hipFree(status));
    check(hipFree(bias));
    check(hipFree(output));
    check(hipFree(partial));
    check(hipModuleUnload(module));
    std::puts("END");
}
