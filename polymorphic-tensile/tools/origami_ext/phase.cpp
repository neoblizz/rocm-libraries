// Usage: run through phase.sh on the idle local gfx1201.
#include <hip/hip_runtime.h>

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <string>
#include <vector>

void check(hipError_t status) {
  if (status != hipSuccess) throw std::runtime_error(hipGetErrorString(status));
}

constexpr unsigned lanes = 32, lines = 32, threads = 256;

__global__ void page_read(const uint32_t* input, uint32_t* result, unsigned phase_mask) {
  const unsigned tid = blockIdx.x * blockDim.x + threadIdx.x;
  const unsigned page = tid / lanes;
  const unsigned start = blockIdx.x & phase_mask;
  uint32_t sum = 0;
#pragma unroll 1
  for (unsigned step = 0; step < lines; ++step) {
    const unsigned line = (start + step) % lines;
    sum += input[(page * lines + line) * lanes + tid % lanes];
  }
  result[tid] = sum;
}

void measure(unsigned mib) {
  const unsigned words = (mib << 20) / sizeof(uint32_t);
  const unsigned groups = words / (threads * lines);
  std::vector<uint32_t> input(words), output(words / lines), expected(output.size());
  uint32_t state = 1234567;
  for (unsigned offset = 0; offset < words; ++offset) {
    state ^= state << 13;
    state ^= state >> 17;
    state ^= state << 5;
    input[offset] = state;
    expected[offset / (lanes * lines) * lanes + offset % lanes] += state;
  }
  uint32_t *source, *sink;
  check(hipMalloc(&source, words * sizeof(uint32_t)));
  check(hipMalloc(&sink, output.size() * sizeof(uint32_t)));
  check(hipMemcpy(source, input.data(), words * sizeof(uint32_t), hipMemcpyHostToDevice));
  auto launch = [&](unsigned mask) { page_read<<<groups, threads>>>(source, sink, mask); };
  for (unsigned mask : {0u, lines - 1}) {
    check(hipMemset(sink, 0, output.size() * sizeof(uint32_t)));
    launch(mask);
    check(hipGetLastError());
    check(hipMemcpy(output.data(), sink, output.size() * sizeof(uint32_t), hipMemcpyDeviceToHost));
    if (output != expected) throw std::runtime_error("invalid reduction");
    std::printf("verified %u %u %u %zu\n", mib, groups, mask, output.size());
  }
  hipEvent_t begin, end;
  check(hipEventCreate(&begin));
  check(hipEventCreate(&end));
  constexpr unsigned repeats = 16;
  for (unsigned block = 0; block < 9; ++block) {
    for (unsigned slot = 0; slot < 4; ++slot) {
      const unsigned mask = ((slot == 1 || slot == 2) != (block % 2 != 0)) ? 0 : lines - 1;
      for (unsigned pass = 0; pass < 4; ++pass) launch(mask);
      check(hipEventRecord(begin));
      for (unsigned pass = 0; pass < repeats; ++pass) launch(mask);
      check(hipEventRecord(end));
      check(hipGetLastError());
      check(hipEventSynchronize(end));
      float ms;
      check(hipEventElapsedTime(&ms, begin, end));
      if (!std::isfinite(ms) || ms <= 0) throw std::runtime_error("invalid time");
      std::printf("slot %u %u %u %u %.9f\n", mib, block, slot, mask, 1000.0 * ms / repeats);
    }
  }
  check(hipEventDestroy(begin));
  check(hipEventDestroy(end));
  check(hipFree(source));
  check(hipFree(sink));
}

int main() {
  hipDeviceProp_t device{};
  int version, driver;
  check(hipGetDeviceProperties(&device, 0));
  check(hipRuntimeGetVersion(&version));
  check(hipDriverGetVersion(&driver));
  const std::string arch = device.gcnArchName;
  if (arch.substr(0, arch.find(':')) != "gfx1201" || device.warpSize != lanes ||
      device.multiProcessorCount != 32)
    throw std::runtime_error("wrong architecture");
  std::printf("device gfx1201 32 %d %d %d %d %d\n", version, driver, device.clockRate,
              device.memoryClockRate, device.l2CacheSize);
  measure(32);
  measure(256);
  std::puts("complete");
}
