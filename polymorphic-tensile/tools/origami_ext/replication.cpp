// Usage: bash polymorphic-tensile/tools/origami_ext/replication.sh build
#include <hip/hip_runtime.h>

#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <string>
#include <vector>

constexpr unsigned threads = 256;

void check(hipError_t status) {
  if (status != hipSuccess) throw std::runtime_error(hipGetErrorString(status));
}

__global__ void private_reader(const uint4* input, uint32_t* output, unsigned rows, unsigned pitch,
                               unsigned width, unsigned steps, unsigned mask, unsigned rounds) {
  const unsigned start = blockIdx.x & mask;
  const auto* panel = input ? input + blockIdx.x * rows * pitch : nullptr;
  const float scale = static_cast<float>(1 + (threadIdx.x & 1));
  const float two = 2;
  float acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;
  uint32_t sum = 0;
  for (unsigned step = 0; step < steps; ++step) {
    const unsigned first = ((start + step) & (steps - 1)) * width;
    for (unsigned pos = threadIdx.x; pos < rows * width; pos += threads) {
      const unsigned index = (pos / width) * pitch + first + pos % width;
      const auto data = panel ? panel[index] : make_uint4(0, 0, 0, 0);
      for (unsigned repeat = 0; repeat < rounds; ++repeat) {
        asm volatile("v_fmac_f32 %0, %4, %5\n\t"
                     "v_fmac_f32 %1, %4, %5\n\t"
                     "v_fmac_f32 %2, %4, %5\n\t"
                     "v_fmac_f32 %3, %4, %5"
                     : "+v"(acc0), "+v"(acc1), "+v"(acc2), "+v"(acc3)
                     : "v"(scale), "v"(two)
                     : "memory");
      }
      sum += data.x + data.y + data.z + data.w;
    }
  }
  output[blockIdx.x * threads + threadIdx.x] =
      sum + static_cast<uint32_t>(acc0 + acc1 + acc2 + acc3);
}

void experiment(unsigned bytes, unsigned rows, unsigned groups, unsigned chunk, unsigned pad) {
  const unsigned pitch = (bytes + pad) / sizeof(uint4);
  const unsigned width = chunk / sizeof(uint4);
  const unsigned length = rows * pitch;
  const unsigned steps = bytes / chunk;
  const unsigned vectors = rows * width / threads;
  if (rows * width % threads || (steps & (steps - 1)) || vectors * steps * 256 * 16 > (1u << 24))
    throw std::runtime_error("invalid reader geometry");
  std::vector<uint4> input(length * (groups + 1));
  std::vector<uint32_t> expected(threads * groups), output(threads * groups);
  uint32_t state = 1234567;
  for (unsigned index = 0; index < input.size(); ++index) {
    state ^= state << 13;
    state ^= state >> 17;
    state ^= state << 5;
    const auto data = make_uint4(state, ~index, state ^ index, state * index);
    input[index] = data;
    if (index >= groups * length || index % pitch >= steps * width) continue;
    const unsigned lane = (index / pitch * width + index % pitch % width) % threads;
    expected[index / length * threads + lane] += data.x + data.y + data.z + data.w;
  }
  uint4* source;
  uint32_t* sink;
  check(hipMalloc(&source, input.size() * sizeof(uint4)));
  check(hipMalloc(&sink, output.size() * sizeof(uint32_t)));
  check(hipMemcpy(source, input.data(), input.size() * sizeof(uint4), hipMemcpyHostToDevice));
  hipEvent_t begin, end;
  check(hipEventCreate(&begin));
  check(hipEventCreate(&end));
  auto launch = [&](unsigned arm, unsigned intensity) {
    private_reader<<<groups, threads>>>(arm == 2 ? nullptr : source, sink, rows, pitch, width, steps,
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
        const unsigned extra = vectors * steps * 2 * intensity * 4 * 2 * (1 + (index & 1));
        if (output[index] != (arm == 2 ? 0 : expected[index]) + extra)
          throw std::runtime_error("invalid sum");
      }
      std::printf("verified %u %u %u %u %u %u %u\n", bytes, rows, groups, chunk, pad, intensity, arm);
    }
  }
  for (unsigned block = 0; block < 7; ++block) {
    for (unsigned position = 0; position < 3; ++position) {
      const unsigned intensity = intensities[(position + block) % 3];
      for (unsigned slot = 0; slot < 6; ++slot) {
        const unsigned arm = ((slot < 3 ? slot : 5 - slot) + block + position) % 3;
        for (unsigned warm = 0; warm < 2; ++warm) launch(arm, intensity);
        check(hipEventRecord(begin));
        for (unsigned pass = 0; pass < 4; ++pass) launch(arm, intensity);
        check(hipEventRecord(end));
        check(hipGetLastError());
        check(hipEventSynchronize(end));
        float ms;
        check(hipEventElapsedTime(&ms, begin, end));
        if (!std::isfinite(ms) || ms <= 0) throw std::runtime_error("invalid duration");
        std::printf("slot %u %u %u %u %u %u %.9f\n", bytes, pad, block, intensity, slot, arm,
                    1000.0 * ms / 4);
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
  constexpr unsigned groups[] = {64, 64, 32, 64, 32, 64};
  for (unsigned index = 0; index < 6; ++index) {
    const unsigned bytes = 2048u << index;
    const unsigned rows = ((index < 3 ? 32u : 256u) << 20) / (bytes * groups[index]);
    for (unsigned pad : {0u, 128u}) experiment(bytes, rows, groups[index], 64u << (index % 3), pad);
  }
  std::puts("complete");
}
