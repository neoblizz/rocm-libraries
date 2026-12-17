// Usage: run via phase.sh run strided on an idle gfx1201.
#include <hip/hip_runtime.h>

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

__global__ void strided(const uint4* input, const uint4* common, uint32_t* output,
                        unsigned rows, unsigned pitch, unsigned width, unsigned steps,
                        unsigned mask) {
  const unsigned start = blockIdx.x & mask;
  const auto* panel = input + blockIdx.x * rows * pitch;
  uint32_t sum = 0;
  for (unsigned step = 0; step < steps; ++step) {
    const unsigned first = ((start + step) & (steps - 1)) * width;
    for (unsigned pos = threadIdx.x; pos < rows * width; pos += threads) {
      const unsigned index = (pos / width) * pitch + first + pos % width;
      const auto data = panel[index];
      sum += data.x + data.y + data.z + data.w;
      if (common) {
        const auto shared = common[index];
        sum += shared.x + shared.y + shared.z + shared.w;
      }
    }
  }
  output[blockIdx.x * threads + threadIdx.x] = sum;
}

void experiment(unsigned bytes, unsigned rows, unsigned groups, unsigned chunk, unsigned pad) {
  const unsigned pitch = (bytes + pad) / sizeof(uint4);
  const unsigned width = chunk / sizeof(uint4);
  const unsigned length = rows * pitch;
  const unsigned steps = bytes / chunk;
  std::vector<uint4> input(length * (groups + 1));
  std::vector<uint32_t> expected(threads * (groups + 1)), output(threads * groups);
  uint32_t state = 1234567;
  for (unsigned index = 0; index < input.size(); ++index) {
    state ^= state << 13;
    state ^= state >> 17;
    state ^= state << 5;
    const auto data = make_uint4(state, ~index, state ^ index, state * index);
    input[index] = data;
    if (index % pitch >= steps * width) continue;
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
  for (unsigned shared : {0u, 1u}) {
    auto launch = [&](unsigned mask) {
      const uint4* common = shared ? source + groups * length : nullptr;
      strided<<<groups, threads>>>(source, common, sink, rows, pitch, width, steps, mask);
    };
    for (unsigned mask : {0u, 31u}) {
      check(hipMemset(sink, 0, output.size() * sizeof(uint32_t)));
      launch(mask);
      check(hipGetLastError());
      check(hipMemcpy(output.data(), sink, output.size() * sizeof(uint32_t), hipMemcpyDeviceToHost));
      for (unsigned index = 0; index < output.size(); ++index) {
        const auto extra = shared ? expected[groups * threads + index % threads] : 0;
        if (output[index] != expected[index] + extra) throw std::runtime_error("invalid reduction");
      }
      std::printf("verified %u %u %u %u %u %u %u\n", bytes, rows, groups, chunk, pad, shared, mask);
    }
    for (unsigned block = 0; block < 7; ++block) {
      for (unsigned slot = 0; slot < 4; ++slot) {
        const unsigned mask = ((slot == 1 || slot == 2) != (block % 2 != 0)) ? 0 : 31;
        for (unsigned warm = 0; warm < 2; ++warm) launch(mask);
        check(hipEventRecord(begin));
        for (unsigned pass = 0; pass < 4; ++pass) launch(mask);
        check(hipEventRecord(end));
        check(hipGetLastError());
        check(hipEventSynchronize(end));
        float ms;
        check(hipEventElapsedTime(&ms, begin, end));
        if (!std::isfinite(ms) || ms <= 0) throw std::runtime_error("invalid event");
        std::printf("slot %u %u %u %u %u %u %.9f\n", bytes, pad, shared, block, slot, mask,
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
  int version, driver;
  check(hipGetDeviceProperties(&device, 0));
  check(hipRuntimeGetVersion(&version));
  check(hipDriverGetVersion(&driver));
  const std::string arch = device.gcnArchName;
  if (arch.substr(0, arch.find(':')) != "gfx1201" || device.warpSize != 32 ||
      device.multiProcessorCount != 32) throw std::runtime_error("wrong device");
  std::printf("device gfx1201 32 %d %d %d %d %d\n", version, driver, device.clockRate,
              device.memoryClockRate, device.l2CacheSize);
  constexpr unsigned groups[] = {64, 64, 32, 64, 32, 64};
  for (unsigned index = 0; index < 6; ++index) {
    const unsigned bytes = 2048u << index;
    const unsigned rows = ((index < 3 ? 32u : 256u) << 20) / (bytes * groups[index]);
    for (unsigned pad : {0u, 128u}) experiment(bytes, rows, groups[index], 64u << (index % 3), pad);
  }
  std::puts("complete");
}
