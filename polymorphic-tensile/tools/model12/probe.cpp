// Usage: tools/model12/pool.sh run TAG 0,1 (ptq-locked synthetic calibration only).
#include <hip/hip_ext.h>
#include <hip/hip_runtime.h>

#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <strings.h>

using Pair = double __attribute__((ext_vector_type(2)));
using Quad = double __attribute__((ext_vector_type(4)));
constexpr unsigned hot = 8, visits = 15, width = 256;
constexpr unsigned mainGrids[] = {1, 8, 32, 76}, helperGrids[] = {1, 8, 38, 152, 304, 1216, 4864};
constexpr unsigned planes[] = {4, 16, 76};

static void require(bool valid, const char* reason) {
    if(!valid) {
        std::printf("REJECT %s\n", reason);
        std::exit(1);
    }
}

static void check(hipError_t result) {
    require(result == hipSuccess, hipGetErrorName(result));
}

__device__ double value(unsigned index) {
    return 1 + index % 31;
}

__global__ void fill(double* data) {
    unsigned index = blockIdx.x * blockDim.x + threadIdx.x;
    data[index] = value(index);
}

extern "C" __global__ void matrix(double* output, const double*, unsigned loops) {
    unsigned worker = blockIdx.x * blockDim.x + threadIdx.x;
    double seed = 3 + (worker / 64) % 11;
    double left[2] = {seed, -2 * seed}, right[2] = {3, -5};
    Quad accum[4]{};
#pragma unroll 1
    for(unsigned iter = 0; iter < loops; ++iter) {
#pragma unroll
        for(unsigned step = 0; step < 4; ++step) {
#pragma unroll
            for(unsigned chain = 0; chain < 4; ++chain) {
                unsigned pair = (step + chain) % 4;
                accum[chain] = __builtin_amdgcn_mfma_f64_16x16x4f64(
                    left[pair / 2], right[pair % 2], accum[chain], 0, 0, 0);
            }
        }
    }
    output[worker] = accum[0][0] + accum[1][1] + accum[2][2] + accum[3][3];
}

extern "C" __global__ void stage(double* output, const Pair* input, unsigned loops) {
    extern __shared__ Pair buffer[];
    unsigned lane = threadIdx.x, threads = blockDim.x;
    unsigned peer = (lane + 1) & (threads - 1);
    Pair sum[8]{};
#pragma unroll 1
    for(unsigned iter = 0; iter < loops; ++iter) {
        unsigned base = ((iter % 64) * gridDim.x + blockIdx.x) * 8 * threads;
#pragma unroll
        for(unsigned part = 0; part < 8; ++part)
            buffer[part * threads + lane] = input[base + part * threads + lane];
        __syncthreads();
#pragma unroll
        for(unsigned part = 0; part < 8; ++part)
            sum[part] += buffer[part * threads + peer];
        __syncthreads();
    }
    double result = 0;
#pragma unroll
    for(unsigned part = 0; part < 8; ++part)
        result += sum[part][0] + sum[part][1];
    output[blockIdx.x * threads + lane] = result;
}

template<class Packet>
__device__ __forceinline__ void reducePlanes(Packet* output, const Packet* input, unsigned parts) {
    unsigned worker = blockIdx.x * blockDim.x + threadIdx.x;
    Packet result{};
#pragma unroll 1
    for(unsigned plane = 0; plane < parts; ++plane)
        result += input[worker + plane * gridDim.x * blockDim.x];
    output[worker] = result;
}

extern "C" __global__ void reduce1(double* output, const double* input, unsigned parts) {
    reducePlanes(output, input, parts);
}

extern "C" __global__ void reduce2(Pair* output, const Pair* input, unsigned parts) {
    reducePlanes(output, input, parts);
}

__global__ void verify(const double* output, unsigned kind, unsigned work, unsigned* error) {
    unsigned worker = blockIdx.x * blockDim.x + threadIdx.x;
    double expected = 0;
    if(kind == 0) {
        expected = 32 * work * (3 + (worker / 64) % 11);
    } else if(kind == 1) {
        unsigned peer = (threadIdx.x + 1) % blockDim.x;
        for(unsigned step = 0; step < 64; ++step)
            for(unsigned part = 0; part < 8; ++part) {
                unsigned panel = (step * gridDim.x + blockIdx.x) * 8 + part;
                unsigned index = 2 * (panel * blockDim.x + peer);
                expected += value(index) + value(index + 1);
            }
        expected *= work / 64;
    } else {
        for(unsigned plane = 0; plane < work; ++plane)
            expected += value(worker + plane * gridDim.x * blockDim.x);
    }
    if(output[worker] != expected) atomicOr(error, 1u);
}

int main(int argc, char** argv) {
    require(argc == 2 && std::getenv("PT_GPU") && std::getenv("PT_SPLIT8_BUS"), "missing pool lock");
    const std::string mode = argv[1];
    unsigned kind = mode == "matrix" ? 0 : mode == "stage" ? 1 : 2;
    require(kind != 2 || mode == "helper", "bad mode");
    hipDeviceProp_t properties{};
    int devices, runtime, driver;
    char bus[32];
    check(hipGetDeviceCount(&devices));
    check(hipGetDeviceProperties(&properties, 0));
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    check(hipDeviceGetPCIBusId(bus, sizeof(bus), 0));
    require(devices == 1 && !strcasecmp(bus, std::getenv("PT_SPLIT8_BUS"))
            && !std::strncmp(properties.gcnArchName, "gfx942", 6) && properties.multiProcessorCount == 304
            && properties.warpSize == 64, "wrong device");
    std::printf("DEVICE gfx942 304 %d %d %d\n", runtime, driver, properties.clockRate);
    unsigned outputSize = kind == 2 ? 4864 * width * 2 : 76 * width;
    unsigned inputSize = kind == 2 ? outputSize * 76 : outputSize * 64 * 16;
    double *input, *output;
    unsigned* error;
    check(hipMalloc(&input, inputSize * sizeof(double)));
    check(hipMalloc(&output, outputSize * sizeof(double)));
    check(hipMalloc(&error, sizeof(unsigned)));
    fill<<<inputSize / width, width>>>(input);
    check(hipGetLastError());
    std::array<hipEvent_t, hot> begin, end;
    for(unsigned slot = 0; slot < hot; ++slot) {
        check(hipEventCreate(&begin[slot]));
        check(hipEventCreate(&end[slot]));
    }
    auto visit = [&](unsigned block, unsigned size, unsigned groups, unsigned work) {
        unsigned threads = kind == 2 ? width : size;
        unsigned vectors = kind == 2 ? size : 1;
        unsigned bytes = vectors * threads * groups * sizeof(double);
        unsigned shared = kind == 1 ? 8 * sizeof(Pair) * threads : 0;
        void* function = kind == 0 ? reinterpret_cast<void*>(matrix) : kind == 1 ? reinterpret_cast<void*>(stage)
            : vectors == 1 ? reinterpret_cast<void*>(reduce1) : reinterpret_cast<void*>(reduce2);
        void* args[] = {&output, &input, &work};
        auto dispatch = [&](hipEvent_t start, hipEvent_t finish) {
            check(hipExtLaunchKernel(function, groups, threads, args, shared, nullptr, start, finish, 0));
        };
        auto gate = [&] {
            check(hipMemset(error, 0, sizeof(unsigned)));
            verify<<<groups * vectors, threads>>>(output, kind, work, error);
            check(hipGetLastError());
            unsigned status;
            check(hipMemcpy(&status, error, sizeof(status), hipMemcpyDeviceToHost));
            require(status == 0, "exact sentinel");
        };
        check(hipMemset(output, 0xff, bytes));
        dispatch(nullptr, nullptr);
        gate();
        check(hipMemset(output, 0x55, bytes));
        for(unsigned warm = 0; warm < 8; ++warm) dispatch(nullptr, nullptr);
        for(unsigned slot = 0; slot < hot; ++slot) dispatch(begin[slot], end[slot]);
        check(hipEventSynchronize(end.back()));
        gate();
        std::printf("VISIT %u %u %u %u", block, size, groups, work);
        for(unsigned slot = 0; slot < hot; ++slot) {
            float milliseconds;
            check(hipEventElapsedTime(&milliseconds, begin[slot], end[slot]));
            require(std::isfinite(milliseconds) && milliseconds > 0, "invalid interval");
            std::printf(" %.9g", 1000. * milliseconds);
        }
        std::puts("");
    };
    for(unsigned block = 0; block < visits; ++block) {
        if(kind == 2) {
            for(unsigned vectors : {1u, 2u})
                for(unsigned step = 0; step < std::size(helperGrids); ++step)
                    for(unsigned index = 0; index < std::size(planes); ++index)
                        visit(block, vectors, helperGrids[(step + block) % std::size(helperGrids)],
                              planes[(index + block) % std::size(planes)]);
        } else {
            for(unsigned threads : {64u, 128u, 256u})
                for(unsigned step = 0; step < std::size(mainGrids); ++step)
                    for(unsigned pair = 0; pair < 2; ++pair)
                        visit(block, threads, mainGrids[(step + block) % std::size(mainGrids)],
                              (pair + block) % 2 ? 256 : 64);
        }
    }
    for(unsigned slot = 0; slot < hot; ++slot) {
        check(hipEventDestroy(begin[slot]));
        check(hipEventDestroy(end[slot]));
    }
    check(hipFree(input));
    check(hipFree(output));
    check(hipFree(error));
    std::puts("END");
}
