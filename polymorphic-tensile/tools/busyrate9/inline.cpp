// Usage: ptq timed via busyrate9.acquire with frozen id:M:N:MT0:MT1:threads:type arguments, gfx942 only.
#include <hip/hip_fp16.h>
#include <hip/hip_runtime.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <strings.h>
#include <vector>

using Tick = unsigned long long;

static void require(bool condition, const char* reason) {
    if (!condition) {
        std::fprintf(stderr, "%s\n", reason);
        std::exit(1);
    }
}

static void check(hipError_t status) {
    require(status == hipSuccess, hipGetErrorString(status));
}

struct Shape {
    unsigned id, rows, cols, mt0, mt1, width, type;
    __host__ __device__ unsigned along() const { return (rows + mt0 - 1) / mt0; }
    __host__ __device__ unsigned tiles() const { return along() * ((cols + mt1 - 1) / mt1); }
    __host__ __device__ unsigned count() const { return rows * cols; }
    __host__ __device__ unsigned turns() const { return (mt0 * mt1 + width - 1) / width; }
};

struct Record {
    Tick write, ticket, tail, read, add, store, empty, elapsed_wall;
    unsigned winner, polls, die, seen, invalid;
};

struct Stamp {
    Tick cycles, wall;
};

struct Buffers {
    float* partial;
    void* output;
    unsigned* tickets;
    unsigned* errors;
    Record* records;
};

enum Phase : unsigned { writers, elect, complete };

__device__ __forceinline__ Stamp stamp() {
    Stamp time;
    asm volatile("s_waitcnt vmcnt(0) lgkmcnt(0)\n\ts_barrier\n\ts_memtime %0\n\ts_memrealtime %1\n\ts_waitcnt lgkmcnt(0)"
                 : "=s"(time.cycles), "=s"(time.wall) : : "memory");
    return time;
}

__device__ __forceinline__ unsigned short bits(float value, unsigned type) {
    return type == 1 ? __half_as_ushort(__float2half_rn(value)) : __float_as_uint(value) >> 16;
}

__device__ __forceinline__ float partial(unsigned location, unsigned part, unsigned salt) {
    return 1 + part + ((location ^ salt) & 3);
}

__device__ __forceinline__ unsigned position(Shape shape, unsigned tile, unsigned turn) {
    const unsigned offset = turn * blockDim.x + threadIdx.x;
    const unsigned row = (tile % shape.along()) * shape.mt0 + offset % shape.mt0;
    const unsigned col = (tile / shape.along()) * shape.mt1 + offset / shape.mt0;
    return offset < shape.mt0 * shape.mt1 && row < shape.rows && col < shape.cols
               ? row + shape.rows * col : shape.count();
}

template<unsigned parts, bool fixed, unsigned trace>
__global__ void inline_tail(Shape shape, Buffers data, Phase phase, unsigned salt) {
    const unsigned tile = blockIdx.x % shape.tiles();
    const unsigned part = blockIdx.x / shape.tiles();
    const unsigned count = shape.count();
    const bool last = fixed && part == parts - 1;
    const Stamp start = trace ? stamp() : Stamp{};
    if (!last || phase == writers) {
        for (unsigned turn = 0; turn < shape.turns(); ++turn) {
            const unsigned index = position(shape, tile, turn);
            if (index < count) data.partial[part * count + index] = partial(index, part, salt);
        }
    }
    if (phase == writers) return;
    __syncthreads();
    const Stamp wrote = trace ? stamp() : Stamp{};
    __shared__ unsigned winner;
    unsigned polls = 0;
    if (threadIdx.x == 0) {
        auto ticket = data.tickets + tile;
        if (last) {
            while (!(__hip_atomic_load(ticket, __ATOMIC_ACQUIRE, __HIP_MEMORY_SCOPE_AGENT) & 1u)
                   && ++polls < 32768) {}
            if (polls == 32768) atomicAdd(data.errors, 1u);
            __hip_atomic_store(ticket, 0u, __ATOMIC_RELEASE, __HIP_MEMORY_SCOPE_AGENT);
            winner = polls < 32768;
        } else {
            const unsigned old = __hip_atomic_fetch_sub(ticket, 1u, __ATOMIC_ACQ_REL, __HIP_MEMORY_SCOPE_AGENT);
            winner = !fixed && (old & (parts - 1)) == 1;
        }
    }
    __syncthreads();
    const Stamp elected = trace ? stamp() : Stamp{};
    Tick read = 0, add = 0, store = 0, empty = 0;
    unsigned seen = 0, invalid = 0;
    if (phase == complete && winner) {
        for (unsigned turn = 0; turn < shape.turns(); ++turn) {
            const unsigned index = position(shape, tile, turn);
            const Stamp begin = trace == 2 ? stamp() : Stamp{};
            float values[parts];
#pragma unroll
            for (unsigned source = 0; source < parts; ++source) {
                values[source] = fixed && source == parts - 1 ? partial(index, part, salt)
                                 : index < count ? data.partial[source * count + index] : 0.f;
            }
            const Stamp loaded = trace == 2 ? stamp() : Stamp{};
            if constexpr (trace == 2) {
#pragma unroll
                for (unsigned source = 0; source < parts; ++source)
                    asm volatile("" : "+v"(values[source]) : "s"(loaded.cycles) : "memory");
            }
            float result = values[0];
#pragma unroll
            for (unsigned source = 1; source < parts; ++source) result += values[source];
            if constexpr (trace == 2) asm volatile("" : "+v"(result) : : "memory");
            const Stamp summed = trace == 2 ? stamp() : Stamp{};
            if (index < count) {
                if (!shape.type) static_cast<float*>(data.output)[index] = result;
                else static_cast<unsigned short*>(data.output)[index] = bits(result, shape.type);
            }
            if constexpr (trace == 2) {
                const Stamp written = stamp();
                const Stamp control = stamp();
                read += loaded.cycles - begin.cycles;
                add += summed.cycles - loaded.cycles;
                store += written.cycles - summed.cycles;
                empty += control.cycles - written.cycles;
                invalid |= !(begin.cycles < loaded.cycles && loaded.cycles < summed.cycles &&
                             summed.cycles < written.cycles && written.cycles < control.cycles &&
                             begin.wall <= loaded.wall && loaded.wall <= summed.wall &&
                             summed.wall <= written.wall && written.wall <= control.wall);
                seen |= (loaded.wall > begin.wall) | ((summed.wall > loaded.wall) << 1) |
                        ((written.wall > summed.wall) << 2) | ((control.wall > written.wall) << 3);
            }
        }
    }
    if constexpr (trace != 0) {
        const Stamp finish = stamp();
        if (!threadIdx.x)
            data.records[blockIdx.x] = {wrote.cycles - start.cycles, elected.cycles - wrote.cycles,
                                        finish.cycles - elected.cycles, read, add, store, empty,
                                        finish.wall - start.wall, winner, polls,
                                        __builtin_amdgcn_s_getreg((3 << 11) | 20), seen, invalid};
    }
}

__global__ void verify(Shape shape, Buffers data, unsigned parts, bool fixed, Phase phase, unsigned salt) {
    const unsigned index = blockIdx.x * blockDim.x + threadIdx.x;
    if (index >= shape.count()) return;
    bool correct = true;
    for (unsigned source = 0; source < parts; ++source) {
        const float actual = data.partial[source * shape.count() + index];
        const bool skipped = fixed && source == parts - 1 && phase != writers;
        correct &= skipped ? __float_as_uint(actual) == 0xffffffffu : actual == partial(index, source, salt);
    }
    const float expected = parts * (1 + ((index ^ salt) & 3)) + parts * (parts - 1) / 2;
    if (!shape.type) {
        const float value = static_cast<float*>(data.output)[index];
        correct &= phase == complete ? value == expected : __float_as_uint(value) == 0xffffffffu;
    } else {
        const auto value = static_cast<unsigned short*>(data.output)[index];
        correct &= value == (phase == complete ? bits(expected, shape.type) : 0xffffu);
    }
    if (index < shape.tiles()) correct &= (data.tickets[index] & (parts - 1)) == 0;
    if (!correct) atomicAdd(data.errors, 1u);
}

static hipEvent_t begin_event, end_event;

template<unsigned parts, bool fixed, unsigned trace>
static float dispatch(Shape shape, Buffers data, Phase phase, unsigned salt, unsigned warm, unsigned hot) {
    for (unsigned call = 0; call < warm + hot; ++call) {
        if (call == warm) check(hipEventRecord(begin_event));
        inline_tail<parts, fixed, trace><<<shape.tiles() * parts, shape.width>>>(shape, data, phase, salt + call);
    }
    check(hipGetLastError());
    check(hipEventRecord(end_event));
    check(hipEventSynchronize(end_event));
    float millis;
    check(hipEventElapsedTime(&millis, begin_event, end_event));
    require(millis > 0 && std::isfinite(millis), "bad event duration");
    return millis * 1000 / hot;
}

template<unsigned parts, bool fixed, unsigned trace>
static void gate(Shape shape, Buffers data, Phase phase, unsigned salt) {
    check(hipMemset(data.partial, 255, shape.count() * parts * sizeof(float)));
    check(hipMemset(data.output, 255, shape.count() * sizeof(float)));
    check(hipMemset(data.tickets, 0, shape.tiles() * sizeof(unsigned)));
    dispatch<parts, fixed, trace>(shape, data, phase, salt, 0, 1);
    verify<<<(shape.count() + 255) / 256, 256>>>(shape, data, parts, fixed, phase, salt);
    unsigned errors;
    check(hipMemcpy(&errors, data.errors, sizeof(errors), hipMemcpyDeviceToHost));
    require(!errors, "gate, counter or poll budget");
}

static Tick percentile(std::vector<Tick>& values, unsigned percent) {
    require(!values.empty(), "no stage readings");
    std::sort(values.begin(), values.end());
    return values[(values.size() - 1) * percent / 100];
}

struct ClockFailure {
    unsigned trace, repeat, attempt, count, block;
    float elapsed;
    Record first;
};

static bool valid_time(const Record& row, unsigned trace) {
    if (!row.write || !row.ticket || !row.tail || !row.elapsed_wall ||
        std::max({row.write, row.ticket, row.tail, row.elapsed_wall}) >= (1ull << 32)) return false;
    if (trace == 1 || !row.winner) return true;
    return !row.invalid && row.read && row.add && row.store && row.empty &&
           std::max({row.read, row.add, row.store, row.empty}) <= row.tail &&
           row.tail >= row.read + row.add + row.store + row.empty;
}

template<unsigned parts, bool fixed>
static void measure(Shape shape, Buffers data) {
    gate<parts, fixed, 0>(shape, data, writers, 0);
    gate<parts, fixed, 0>(shape, data, elect, 1);
    gate<parts, fixed, 0>(shape, data, complete, 2);
    gate<parts, fixed, 1>(shape, data, complete, 3);
    gate<parts, fixed, 2>(shape, data, complete, 0);
    std::printf("CASE %u %u %u", shape.id, parts, unsigned(fixed));
    constexpr Phase slots[] = {writers, elect, complete, complete, elect, writers};
    for (unsigned block = 0; block < 7; ++block) {
        for (unsigned slot = 0; slot < 6; ++slot) {
            const Phase phase = slots[(slot + (block % 2) * 3) % 6];
            const float elapsed = dispatch<parts, fixed, 0>(shape, data, phase, block + slot, 4, 12);
            std::printf(" %.7g", elapsed);
        }
    }
    std::vector<Record> records(shape.tiles() * parts);
    std::vector<ClockFailure> rejected;
    std::array<std::vector<Tick>, 9> stages;
    std::vector<Tick> winner(shape.tiles());
    std::array<unsigned, 4> ties{};
    Tick winner_totals[2][2]{};
    unsigned cross = 0;
    for (unsigned trace = 1; trace <= 2; ++trace) {
        for (unsigned repeat = 0; repeat < 3; ++repeat) {
            for (unsigned attempt = 0;; ++attempt) {
                const float elapsed = trace == 1 ? dispatch<parts, fixed, 1>(shape, data, complete, repeat, 1, 1)
                                                 : dispatch<parts, fixed, 2>(shape, data, complete, repeat, 1, 1);
                check(hipMemcpy(records.data(), data.records, records.size() * sizeof(Record), hipMemcpyDeviceToHost));
                std::fill(winner.begin(), winner.end(), 0);
                unsigned bad = 0, first = 0;
                for (unsigned block = 0; block < records.size(); ++block) {
                    const auto& row = records[block];
                    require(row.die < 8 && row.winner <= 1 && row.seen < 16 && row.polls < 32768, "invalid record");
                    if (row.winner) {
                        require(!fixed || block >= shape.tiles(), "wrong designated reducer");
                        winner[block % shape.tiles()]++;
                    }
                    if (!valid_time(row, trace)) {
                        if (!bad) first = block;
                        ++bad;
                    }
                }
                require(std::all_of(winner.begin(), winner.end(), [](Tick count) { return count == 1; }), "election");
                if (!bad) {
                    std::printf(" %.7g", elapsed);
                    break;
                }
                rejected.push_back({trace, repeat, attempt, bad, first, elapsed, records[first]});
                require(attempt < 2, "stamp retry limit");
            }
            for (unsigned block = 0; block < records.size(); ++block) {
                const auto& row = records[block];
                const unsigned tile = block % shape.tiles();
                if (trace == 1 && (!fixed || block < shape.tiles())) stages[0].push_back(row.write);
                if (trace == 1 && !row.winner) stages[1].push_back(row.ticket);
                if (!row.winner) continue;
                winner_totals[trace - 1][0] += row.write + row.ticket + row.tail;
                winner_totals[trace - 1][1] += row.elapsed_wall;
                if (trace == 1) {
                    stages[2].push_back(row.ticket);
                    stages[3].push_back(row.tail);
                    stages[4].push_back(row.polls);
                    for (unsigned other = tile; other < records.size(); other += shape.tiles())
                        cross += records[other].die != row.die;
                } else {
                    for (unsigned field = 0; field < ties.size(); ++field)
                        ties[field] += !(row.seen & (1u << field));
                    stages[5].push_back(row.read);
                    stages[6].push_back(row.add);
                    stages[7].push_back(row.store);
                    stages[8].push_back(row.empty);
                }
            }
        }
    }
    for (auto& values : stages) std::printf(" %llu %llu", percentile(values, 50), percentile(values, 90));
    for (unsigned count : ties) std::printf(" %u", count);
    for (auto& totals : winner_totals) std::printf(" %llu %llu", totals[0], totals[1]);
    gate<parts, fixed, 0>(shape, data, complete, 1);
    std::printf(" %u PASS\n", cross);
    for (const auto& failure : rejected) {
        const auto& row = failure.first;
        std::printf("CLOCK %u %u %u %u %u %u %u %u %.7g %llu %llu %llu %llu %llu %llu %llu %llu %u %u %u\n",
                    shape.id, parts, unsigned(fixed), failure.trace, failure.repeat, failure.attempt,
                    failure.count, failure.block, failure.elapsed, row.write, row.ticket, row.tail, row.elapsed_wall,
                    row.read, row.add, row.store, row.empty, row.winner, row.die, row.invalid);
    }
    std::fflush(stdout);
}

int main(int argc, char** argv) {
    require(argc > 1 && std::getenv("PT_GPU") && std::getenv("PT_SPLIT8_BUS"), "locked driver required");
    hipDeviceProp_t device{};
    int runtime, driver, wall, devices;
    char bus[32];
    check(hipGetDeviceCount(&devices));
    check(hipGetDeviceProperties(&device, 0));
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    check(hipDeviceGetAttribute(&wall, hipDeviceAttributeWallClockRate, 0));
    check(hipDeviceGetPCIBusId(bus, sizeof(bus), 0));
    require(devices == 1 && !strcasecmp(bus, std::getenv("PT_SPLIT8_BUS")) && wall > 0 &&
            !std::strncmp(device.gcnArchName, "gfx942", 6) && device.multiProcessorCount == 304, "device");
    std::printf("DEVICE gfx942 304 %d %d %d %d\n", runtime, driver, device.clockRate, wall);
    check(hipEventCreate(&begin_event));
    check(hipEventCreate(&end_event));
    Buffers data{};
    check(hipMalloc(&data.partial, 512u << 20));
    check(hipMalloc(&data.output, 64u << 20));
    check(hipMalloc(&data.tickets, 1024 * sizeof(unsigned)));
    check(hipMalloc(&data.errors, sizeof(unsigned)));
    check(hipMalloc(&data.records, 8192 * sizeof(Record)));
    check(hipMemset(data.errors, 0, sizeof(unsigned)));
    for (int index = 1; index < argc; ++index) {
        Shape shape{};
        require(std::sscanf(argv[index], "%u:%u:%u:%u:%u:%u:%u", &shape.id, &shape.rows, &shape.cols,
                            &shape.mt0, &shape.mt1, &shape.width, &shape.type) == 7 && shape.rows && shape.cols &&
                shape.mt0 && shape.mt1 && shape.rows <= 65536 && shape.cols <= 65536 && shape.mt0 <= 1024 &&
                shape.mt1 <= 1024 && (shape.width == 128 || shape.width == 256) && shape.type < 3 &&
                size_t(shape.rows) * shape.cols <= (1u << 24) && shape.tiles() <= 1024, "unsupported geometry");
        switch (shape.id % 4) {
        case 0: measure<2, true>(shape, data); measure<2, false>(shape, data); measure<4, false>(shape, data); measure<8, false>(shape, data); break;
        case 1: measure<2, false>(shape, data); measure<4, false>(shape, data); measure<8, false>(shape, data); measure<2, true>(shape, data); break;
        case 2: measure<4, false>(shape, data); measure<8, false>(shape, data); measure<2, true>(shape, data); measure<2, false>(shape, data); break;
        case 3: measure<8, false>(shape, data); measure<2, true>(shape, data); measure<2, false>(shape, data); measure<4, false>(shape, data); break;
        }
    }
    std::puts("END");
    check(hipFree(data.partial));
    check(hipFree(data.output));
    check(hipFree(data.tickets));
    check(hipFree(data.errors));
    check(hipFree(data.records));
    check(hipEventDestroy(begin_event));
    check(hipEventDestroy(end_event));
}
