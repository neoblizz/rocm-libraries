// Usage: python3 polymorphic-tensile/tools/demand/probe.py build
#include <hip/hip_runtime.h>

#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
constexpr unsigned groups = 304, threads = 256, rows = 128, width = 8;
constexpr unsigned workers = groups * threads;
constexpr unsigned pageMask = 4096 / sizeof(uint4) - 1;
constexpr unsigned checks[2] = {16384, 262144};
constexpr unsigned intensity[3] = {0, 32, 384};

void check(hipError_t status) {
  if (status != hipSuccess) throw std::runtime_error(hipGetErrorString(status));
}

struct Math {
  float acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;

  __device__ __forceinline__ void issue(unsigned packets) {
    const float scale = 1 + (threadIdx.x & 1);
    const float factor = 1;
#pragma unroll 1
    for (unsigned packet = 0; packet < packets; ++packet) {
#pragma unroll
      for (unsigned repeat = 0; repeat < 16; ++repeat) {
        asm volatile("v_fmac_f32 %0, %4, %5\n\t"
                     "v_fmac_f32 %1, %4, %5\n\t"
                     "v_fmac_f32 %2, %4, %5\n\t"
                     "v_fmac_f32 %3, %4, %5"
                     : "+v"(acc0), "+v"(acc1), "+v"(acc2), "+v"(acc3)
                     : "v"(scale), "v"(factor)
                     : "memory");
      }
    }
  }

  __device__ unsigned sum() const { return static_cast<unsigned>(acc0 + acc1 + acc2 + acc3); }
};

struct Trace {
  unsigned long long cycles, ticks;
  unsigned xcd;

  __device__ __forceinline__ void sample() {
    asm volatile("s_memtime %0\n\ts_memrealtime %1\n\ts_waitcnt lgkmcnt(0)"
                 : "=s"(cycles), "=s"(ticks) : : "memory");
  }

  __device__ __forceinline__ void finish(Trace* trace) const {
    Trace end;
    end.sample();
    if (threadIdx.x == 0) {
      const auto domain = __builtin_amdgcn_s_getreg((3 << 11) | 20);
      trace[blockIdx.x] = {end.cycles - cycles, end.ticks - ticks, domain};
    }
  }
};

__global__ void calibrate(unsigned* output, unsigned packets, Trace* trace) {
  Trace start;
  start.sample();
  Math math;
  math.issue(packets);
  output[blockIdx.x * threads + threadIdx.x] = math.sum();
  start.finish(trace);
}

__host__ __device__ unsigned checksum(uint4 value) {
  return value.x + value.y + value.z + value.w;
}

template <unsigned Burst>
__device__ __forceinline__ unsigned consume(const uint4* source, unsigned panels, unsigned pitch,
                                            unsigned steps, unsigned shift, unsigned mask,
                                            unsigned packets) {
  Math math;
  unsigned total = 0;
  for (unsigned panel = 0; panel < panels; ++panel) {
    const unsigned first = (panel * groups + blockIdx.x) * rows * pitch;
    for (unsigned step = 0; step < steps; ++step) {
      const unsigned col = ((step + (blockIdx.x & shift)) & (steps - 1)) * width;
#pragma unroll 1
      for (unsigned start = threadIdx.x; start < width * rows; start += Burst * threads) {
        uint4 batch[Burst];
#pragma unroll
        for (unsigned item = 0; item < Burst; ++item) {
          const unsigned pos = start + item * threads;
          batch[item] = source[(first + pos / width * pitch + col + pos % width) & mask];
        }
        asm volatile("" ::: "memory");
        math.issue(packets * Burst);
#pragma unroll
        for (unsigned item = 0; item < Burst; ++item) total += checksum(batch[item]);
        asm volatile("" : "+v"(total) : : "memory");
      }
    }
  }
  return total + math.sum();
}

__global__ void reader(const uint4* source, unsigned* output, unsigned panels, unsigned pitch,
                       unsigned steps, unsigned shift, unsigned mask, unsigned packets,
                       unsigned burst, Trace* trace) {
  Trace start;
  start.sample();
  output[blockIdx.x * threads + threadIdx.x] =
      burst == 4 ? consume<4>(source, panels, pitch, steps, shift, mask, packets)
                 : consume<1>(source, panels, pitch, steps, shift, mask, packets);
  start.finish(trace);
}

void placement(Trace* trace, unsigned launches, bool timed) {
  std::array<Trace, groups * 4> records{};
  check(hipMemcpy(records.data(), trace, launches * groups * sizeof(Trace), hipMemcpyDeviceToHost));
  std::string assignment;
  unsigned long long cycles = 0, ticks = 0;
  for (unsigned index = 0; index < groups * launches; ++index) {
    const auto& record = records[index];
    if (record.xcd >= 8 || record.cycles == 0 || record.ticks == 0)
      throw std::runtime_error("invalid XCD or clock");
    assignment.push_back('0' + record.xcd);
    cycles += record.cycles;
    ticks += record.ticks;
  }
  if (timed) std::printf(" %llu %llu", cycles, ticks);
  std::printf(" %s\n", assignment.c_str());
}

template <typename Function>
void measure(Function launch, hipEvent_t begin, hipEvent_t finish, Trace* trace) {
  for (int warm = 0; warm < 2; ++warm) launch(trace);
  check(hipEventRecord(begin));
  for (int repeat = 0; repeat < 4; ++repeat) launch(trace + repeat * groups);
  check(hipEventRecord(finish));
  check(hipGetLastError());
  check(hipEventSynchronize(finish));
  float elapsed;
  check(hipEventElapsedTime(&elapsed, begin, finish));
  if (!std::isfinite(elapsed) || elapsed <= 0) throw std::runtime_error("invalid time");
  std::printf(" %.9f", 1000.0 * elapsed / 4);
  placement(trace, 4, true);
}

void window(unsigned mib, unsigned bytes, bool profile) {
  const unsigned steps = mib == 19 ? 4 : mib == 152 ? 32 : bytes / 128;
  const unsigned vectors = (mib << 20) / sizeof(uint4);
  const unsigned panels = vectors / (groups * rows * steps * width);
  if (!panels || panels * groups * rows * steps * width != vectors)
    throw std::runtime_error("panel count");
  const unsigned stride = bytes / sizeof(uint4);
  std::vector<uint4> input(panels * groups * rows * (stride + width));
  unsigned state = 235711;
  for (unsigned index = 0; index < input.size(); ++index) {
    state ^= state << 13;
    state ^= state >> 17;
    state ^= state << 5;
    input[index] = make_uint4(state, state * index, state ^ index, ~index);
  }
  std::array<std::array<unsigned, workers>, 3> sums{};
  for (unsigned index = 0; index < vectors; ++index) {
    const unsigned row = index / (steps * width), col = index % (steps * width);
    const unsigned group = row / rows % groups;
    const unsigned lane = (row * width + col % width) % threads;
    const unsigned target = group * threads + lane;
    const unsigned addr = row * stride + col;
    sums[0][target] += checksum(input[addr]);
    sums[1][target] += checksum(input[addr + row * width]);
    sums[2][target] += checksum(input[addr & pageMask]);
  }
  uint4* source;
  unsigned* output;
  Trace* trace;
  std::array<unsigned, workers> actual;
  check(hipMalloc(&trace, 4 * groups * sizeof(Trace)));
  check(hipMalloc(&source, input.size() * sizeof(uint4)));
  check(hipMalloc(&output, sizeof(actual)));
  check(hipMemcpy(source, input.data(), input.size() * sizeof(uint4), hipMemcpyHostToDevice));
  auto launch = [&](unsigned burst, unsigned flops, unsigned arm, Trace* record) {
    const unsigned pitch = stride + (arm == 2 || arm == 3 ? width : 0);
    reader<<<groups, threads>>>(source, output, panels, pitch, steps, arm % 2 ? 0 : 31,
                                arm == 4 ? pageMask : ~0u, flops / 8, burst, record);
  };
  auto validate = [&](unsigned instructions, int layout) {
    check(hipGetLastError());
    check(hipMemcpy(actual.data(), output, sizeof(actual), hipMemcpyDeviceToHost));
    for (unsigned index = 0; index < workers; ++index) {
      const unsigned baseline = layout < 0 ? 0 : sums[layout][index];
      if (actual[index] != baseline + instructions * (1 + (index & 1)))
        throw std::runtime_error("checksum");
    }
  };
  for (auto count : checks) {
    check(hipMemset(output, 0xff, sizeof(actual)));
    calibrate<<<groups, threads>>>(output, count / 64, trace);
    validate(count, -1);
    std::printf("calibrated-check %u %u", count, workers);
    placement(trace, 1, false);
  }
  for (unsigned burst : {1u, 4u}) {
    for (unsigned flops : intensity) {
      for (unsigned arm = 0; arm < 5; ++arm) {
        check(hipMemset(output, 0xff, sizeof(actual)));
        launch(burst, flops, arm, trace);
        validate(vectors / workers * flops * 8, arm / 2);
        std::printf("verified %u %u %u %u", burst, flops, arm, workers);
        placement(trace, 1, false);
      }
    }
  }
  hipEvent_t begin, finish;
  check(hipEventCreate(&begin));
  check(hipEventCreate(&finish));
  if (profile) {
    for (unsigned burst : {1u, 4u}) {
      for (unsigned flops : intensity) {
        for (unsigned arm = 0; arm < 5; ++arm) {
          for (unsigned pass = 0; pass < 3; ++pass) launch(burst, flops, arm, trace + groups * pass);
          check(hipGetLastError());
          std::printf("profile %u %u %u", burst, flops, arm);
          placement(trace, 3, false);
        }
      }
    }
  }
  for (unsigned block = 0; !profile && block < 9; ++block) {
    for (unsigned pos = 0; pos < 4; ++pos) {
      const unsigned count = checks[(block + (pos == 1 || pos == 2)) % 2];
      std::printf("clock %u %u %u", block, pos, count);
      measure([&](Trace* record) { calibrate<<<groups, threads>>>(output, count / 64, record); },
              begin, finish, trace);
    }
    for (unsigned pos = 0; pos < 6; ++pos) {
      const unsigned pair = (block + pos) % 6;
      const unsigned burst = pair % 2 ? 4 : 1, flops = intensity[pair / 2];
      for (unsigned slot = 0; slot < 10; ++slot) {
        const unsigned arm = ((slot < 5 ? slot : 9 - slot) + block + pos) % 5;
        std::printf("slot %u %u %u %u %u", block, burst, flops, slot, arm);
        measure([&](Trace* record) { launch(burst, flops, arm, record); }, begin, finish, trace);
      }
    }
  }
  check(hipEventDestroy(begin));
  check(hipEventDestroy(finish));
  check(hipFree(source));
  check(hipFree(output));
  check(hipFree(trace));
}
}

int main(int argc, char** argv) {
  if (argc != 4 || (std::string(argv[3]) != "time" && std::string(argv[3]) != "profile")) return 2;
  const unsigned mib = std::stoul(argv[1]), bytes = std::stoul(argv[2]);
  if ((mib != 19 && mib != 152 && mib != 1216) ||
      (bytes != 4096 && bytes != 8192 && bytes != 16384)) return 2;
  hipDeviceProp_t device{};
  int runtime, driver, wall;
  check(hipGetDeviceProperties(&device, 0));
  check(hipRuntimeGetVersion(&runtime));
  check(hipDriverGetVersion(&driver));
  check(hipDeviceGetAttribute(&wall, hipDeviceAttributeWallClockRate, 0));
  const std::string arch = device.gcnArchName;
  if (arch.substr(0, arch.find(':')) != "gfx942" || device.warpSize != 64 ||
      device.multiProcessorCount != 304 || device.l2CacheSize <= 0)
    throw std::runtime_error("device");
  std::printf("device gfx942 304 %d %d %d %d %d %d %u %u %s\n", runtime, driver, device.clockRate,
              device.memoryClockRate, device.l2CacheSize, wall, mib, bytes, argv[3]);
  window(mib, bytes, std::string(argv[3]) == "profile");
  std::puts("complete");
}
