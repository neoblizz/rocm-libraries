// Usage: bash polymorphic-tensile/tools/origami_ext/exposure.sh build then run.
#include <hip/hip_runtime.h>

#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <string>
#include <vector>

constexpr unsigned groups  = 32;
constexpr unsigned threads = 128;
constexpr unsigned rows    = 16;
constexpr unsigned width   = threads / rows;

void check(hipError_t status) {
  if (status != hipSuccess) throw std::runtime_error(hipGetErrorString(status));
}

__global__ void exposure(const uint4* input, uint32_t* output, unsigned tiles, unsigned pitch,
                         unsigned steps, unsigned mask, unsigned rounds) {
  const float scale = static_cast<float>(1 + (threadIdx.x & 1));
  const float two   = 2;
  const unsigned offset = (threadIdx.x / width) * pitch + threadIdx.x % width;
  float acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;
  uint32_t sum = 0;
  for (unsigned tile = 0; tile < tiles; ++tile) {
    const unsigned base = (tile * groups + blockIdx.x) * rows * pitch + offset;
    for (unsigned step = 0; step < steps; ++step) {
      const unsigned index = base + (((blockIdx.x & mask) + step) & (steps - 1)) * width;
      const uint4 value = input ? input[index] : make_uint4(0, 0, 0, 0);
      for (unsigned repeat = 0; repeat < rounds; ++repeat) {
        asm volatile("v_fmac_f32 %0, %4, %5\n\t"
                     "v_fmac_f32 %1, %4, %5\n\t"
                     "v_fmac_f32 %2, %4, %5\n\t"
                     "v_fmac_f32 %3, %4, %5"
                     : "+v"(acc0), "+v"(acc1), "+v"(acc2), "+v"(acc3)
                     : "v"(scale), "v"(two)
                     : "memory");
      }
      sum += value.x + value.y + value.z + value.w;
    }
  }
  output[blockIdx.x * threads + threadIdx.x] =
      sum + static_cast<uint32_t>(acc0 + acc1 + acc2 + acc3);
}

void experiment(unsigned mib, unsigned bytes, unsigned pad) {
  const unsigned pitch = (bytes + pad) / sizeof(uint4);
  const unsigned steps = bytes / (width * sizeof(uint4));
  const unsigned tiles = (mib << 20) / (groups * rows * bytes);
  const unsigned launches = mib == 4 ? 16 : mib == 32 ? 4 : 1;
  std::vector<uint4> data(tiles * groups * rows * pitch);
  std::vector<uint32_t> expected(groups * threads), output(groups * threads);
  uint32_t state = 1234567;
  for (unsigned index = 0; index < data.size(); ++index) {
    state ^= state << 13;
    state ^= state >> 17;
    state ^= state << 5;
    const auto value = make_uint4(state, ~index, state ^ index, state * index);
    data[index] = value;
    if (index % pitch >= steps * width) continue;
    const unsigned lane = (index / pitch * width + index % pitch % width) % (groups * threads);
    expected[lane] += value.x + value.y + value.z + value.w;
  }
  uint4* source;
  uint32_t* sink;
  check(hipMalloc(&source, data.size() * sizeof(uint4)));
  check(hipMalloc(&sink, output.size() * sizeof(uint32_t)));
  check(hipMemcpy(source, data.data(), data.size() * sizeof(uint4), hipMemcpyHostToDevice));
  hipEvent_t begin, end;
  check(hipEventCreate(&begin));
  check(hipEventCreate(&end));
  auto launch = [&](unsigned arm, unsigned intensity) {
    exposure<<<groups, threads>>>(arm == 2 ? nullptr : source, sink, tiles, pitch, steps,
                                  arm == 0 ? 31 : 0, 2 * intensity);
  };
  constexpr std::array<unsigned, 3> intensities{0, 16, 128};
  for (unsigned intensity : intensities) {
    for (unsigned arm = 0; arm < 3; ++arm) {
      check(hipMemset(sink, 0xff, output.size() * sizeof(uint32_t)));
      launch(arm, intensity);
      check(hipGetLastError());
      check(hipMemcpy(output.data(), sink, output.size() * sizeof(uint32_t), hipMemcpyDeviceToHost));
      for (unsigned index = 0; index < output.size(); ++index) {
        const unsigned extra = tiles * steps * 2 * intensity * 4 * 2 * (1 + (index & 1));
        if (output[index] != (arm == 2 ? 0 : expected[index]) + extra)
          throw std::runtime_error("invalid sum");
      }
      std::printf("verified %u %u %u %u %u\n", mib, bytes, pad, intensity, arm);
    }
  }
  for (unsigned block = 0; block < 7; ++block) {
    for (unsigned position = 0; position < 3; ++position) {
      const unsigned intensity = intensities[(position + block) % 3];
      for (unsigned slot = 0; slot < 6; ++slot) {
        const unsigned arm = ((slot < 3 ? slot : 5 - slot) + block + position) % 3;
        for (unsigned warm = 0; warm < 2; ++warm) launch(arm, intensity);
        check(hipEventRecord(begin));
        for (unsigned pass = 0; pass < launches; ++pass) launch(arm, intensity);
        check(hipEventRecord(end));
        check(hipGetLastError());
        check(hipEventSynchronize(end));
        float ms;
        check(hipEventElapsedTime(&ms, begin, end));
        if (!std::isfinite(ms) || ms <= 0) throw std::runtime_error("invalid duration");
        std::printf("slot %u %u %u %u %u %u %u %.9f\n", mib, bytes, pad, block, intensity,
                    slot, arm, 1000.0 * ms / launches);
      }
    }
  }
  check(hipEventDestroy(begin));
  check(hipEventDestroy(end));
  check(hipFree(sink));
  check(hipFree(source));
}

int main() {
  hipDeviceProp_t device{};
  int runtime, driver;
  check(hipGetDeviceProperties(&device, 0));
  check(hipRuntimeGetVersion(&runtime));
  check(hipDriverGetVersion(&driver));
  const std::string arch = device.gcnArchName;
  if (arch.substr(0, arch.find(':')) != "gfx1201" || device.warpSize != 32 ||
      device.multiProcessorCount != 32) throw std::runtime_error("unexpected device");
  std::printf("device gfx1201 32 %d %d %d %d %d\n", runtime, driver, device.clockRate,
              device.memoryClockRate, device.l2CacheSize);
  for (unsigned mib : {4u, 32u, 256u})
    for (unsigned pitch : {4096u, 8192u})
      for (unsigned pad : {0u, 128u}) experiment(mib, pitch, pad);
  std::puts("complete");
}
