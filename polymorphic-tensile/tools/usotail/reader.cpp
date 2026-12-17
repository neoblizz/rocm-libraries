// Usage: hipcc --offload-arch=gfx942 -std=c++17 -O3 reader.cpp -lrocprofiler-sdk -o frame
#include <hip/hip_runtime.h>
#include <rocprofiler-sdk/registration.h>
#include <rocprofiler-sdk/rocprofiler.h>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <strings.h>
#include <vector>

static constexpr unsigned groups = 304, repeat = 512, region = 1U << 28;
static rocprofiler_context_id_t context{};
static rocprofiler_counter_config_id_t config{};
static rocprofiler_counter_info_v1_t features[2]{};
static std::atomic_uint captured{0};
static FILE* logFile;

static void require(bool valid, const char* what)
{
    if(!valid)
    {
        std::printf("REJECT %s\n", what);
        std::fflush(stdout);
        std::_Exit(1);
    }
}

static void checked(rocprofiler_status_t code)
{
    require(code == ROCPROFILER_STATUS_SUCCESS, "profiling API");
}

static void selectCounters(rocprofiler_dispatch_counting_service_data_t event,
                           rocprofiler_counter_config_id_t* selected, rocprofiler_user_data_t*, void*)
{
    const auto& info = event.dispatch_info;
    require(info.grid_size.x == groups * 64 && info.grid_size.y == 1 && info.grid_size.z == 1
                && info.workgroup_size.x == 64 && info.workgroup_size.y == 1 && info.workgroup_size.z == 1,
            "non-reader dispatch");
    if(!features[0].name)
    {
        auto inventory = [](rocprofiler_agent_id_t, rocprofiler_counter_id_t* ids, size_t count, void*) {
            for(size_t entry = 0; entry < count; ++entry)
            {
                rocprofiler_counter_info_v0_t candidate{};
                checked(rocprofiler_query_counter_info(ids[entry], ROCPROFILER_COUNTER_INFO_VERSION_0, &candidate));
                for(unsigned metric = 0; metric < 2; ++metric)
                    if(!std::strcmp(candidate.name, metric ? "TCC_REQ" : "TCC_READ"))
                    {
                        auto& feature = features[metric];
                        require(!feature.name, "duplicate metric");
                        checked(rocprofiler_query_counter_info(ids[entry], ROCPROFILER_COUNTER_INFO_VERSION_1, &feature));
                        std::fprintf(logFile, "METRIC %s", feature.name);
                        for(size_t axis = 0; axis < feature.dimensions_count; ++axis)
                        {
                            const auto& dim = *feature.dimensions[axis];
                            std::fprintf(logFile, " %s:%zu", dim.name, dim.instance_size);
                        }
                        std::fprintf(logFile, "\n");
                    }
            }
            return ROCPROFILER_STATUS_SUCCESS;
        };
        checked(rocprofiler_iterate_agent_supported_counters(info.agent_id, inventory, nullptr));
        require(features[0].name && features[1].name, "missing metric");
        rocprofiler_counter_id_t counters[2] = {features[0].id, features[1].id};
        checked(rocprofiler_create_counter_config(info.agent_id, counters, 2, &config));
    }
    *selected = config;
}

static void receive(rocprofiler_dispatch_counting_service_data_t event, rocprofiler_counter_record_t* records,
                    size_t length, rocprofiler_user_data_t, void*)
{
    const auto& info = event.dispatch_info;
    require(length == 256, "wrong record count");
    std::fprintf(logFile, "DISPATCH %lu %lu %lu %lu\n", info.dispatch_id, info.kernel_id,
                 info.queue_id.handle, info.agent_id.handle);
    for(const auto& feature : features)
    {
        std::fprintf(logFile, "%s", feature.name);
        for(size_t entry = 0; entry < length; ++entry)
        {
            const auto& reading = records[entry];
            rocprofiler_counter_id_t counter{};
            checked(rocprofiler_query_record_counter_id(reading.id, &counter));
            if(counter.handle != feature.id.handle)
                continue;
            require(reading.counter_value >= 0 && reading.counter_value == std::floor(reading.counter_value),
                    "bad count");
            std::fputc(' ', logFile);
            for(size_t axis = 0; axis < feature.dimensions_count; ++axis)
            {
                size_t position;
                checked(rocprofiler_query_record_dimension_position(reading.id, feature.dimensions[axis]->id, &position));
                std::fprintf(logFile, "%zu:", position);
            }
            std::fprintf(logFile, "%.0f", reading.counter_value);
        }
        std::fputc('\n', logFile);
    }
    ++captured;
}

static int initialize(rocprofiler_client_finalize_t, void*)
{
    checked(rocprofiler_create_context(&context));
    checked(rocprofiler_configure_callback_dispatch_counting_service(context, selectCounters, nullptr, receive, nullptr));
    return 0;
}

static rocprofiler_tool_configure_result_t* configure(uint32_t, const char*, uint32_t, rocprofiler_client_id_t* id)
{
    id->name = "usotail-reader";
    static rocprofiler_tool_configure_result_t tool{sizeof(tool), initialize, [](void*) {}, nullptr};
    return &tool;
}

extern "C" __global__ void usotail_map(const unsigned* input, unsigned* output)
{
    unsigned sum = 0;
    for(unsigned iter = 0; iter < repeat; ++iter)
    {
        unsigned value;
        asm volatile("global_load_dword %0, %1, off sc0 sc1\n\ts_waitcnt vmcnt(0)"
                     : "=v"(value) : "v"(input) : "memory");
        sum += value;
    }
    if(threadIdx.x == 0)
        output[blockIdx.x] = sum;
}

int main(int argc, char** argv)
{
    const char* expected = std::getenv("PT_USOTAIL_BUS");
    require(argc == 2 && expected && std::getenv("PT_USOTAIL_LOCKED"), "worker");
    logFile = std::fopen(argv[1], "wx");
    require(logFile != nullptr, "counter file");
    checked(rocprofiler_force_configure(configure));
    int count = 0, runtime = 0;
    char bus[64]{};
    require(hipGetDeviceCount(&count) == hipSuccess && count == 1, "single");
    require(hipDeviceGetPCIBusId(bus, sizeof(bus), 0) == hipSuccess && !strcasecmp(bus, expected), "PCI");
    hipDeviceProp_t properties{};
    require(hipGetDeviceProperties(&properties, 0) == hipSuccess && properties.warpSize == 64
                && properties.multiProcessorCount == groups && hipRuntimeGetVersion(&runtime) == hipSuccess
                && std::string(properties.gcnArchName).substr(0, std::strcspn(properties.gcnArchName, ":")) == "gfx942",
            "architecture");
    std::printf("SINGLE 1 BUS_MATCH 1\nREADER gfx942 304 64 %d\n", runtime);
    std::vector<unsigned> offsets{0};
    for(unsigned bit = 2; bit <= 27; ++bit)
        offsets.push_back(1u << bit);
    for(unsigned first = 2; first <= 27; ++first)
        for(unsigned next = first + 1; next <= 27; ++next)
            offsets.push_back((1u << first) | (1u << next));
    unsigned seed = 94206;
    for(unsigned trial = 0; trial < 128; ++trial)
    {
        seed = seed * 1664525u + 1013904223u;
        offsets.push_back((seed >> 4) & ~3u);
    }
    unsigned* device;
    require(hipMalloc(&device, groups * sizeof(unsigned)) == hipSuccess, "output allocation");
    unsigned* pools[2];
    unsigned ordinal = 0;
    for(unsigned attempt = 0; attempt < 2; ++attempt)
    {
        require(hipMalloc(&pools[attempt], region * 2) == hipSuccess, "input allocation");
        auto aligned = (uintptr_t(pools[attempt]) + region - 1) & ~uintptr_t(region - 1);
        std::printf("ORIGIN %u %lu\n", attempt, aligned % region);
        for(unsigned offset : offsets)
        {
            unsigned* source = reinterpret_cast<unsigned*>(aligned + offset);
            const unsigned sample = 1 + offset / 4 + attempt * 17;
            require(hipMemcpy(source, &sample, sizeof(unsigned), hipMemcpyHostToDevice) == hipSuccess, "initialize");
            checked(rocprofiler_start_context(context));
            usotail_map<<<groups, 64>>>(source, device);
            require(hipGetLastError() == hipSuccess && hipDeviceSynchronize() == hipSuccess, "launch");
            checked(rocprofiler_stop_context(context));
            require(captured == ++ordinal, "dispatch sequence");
            unsigned result[groups]{};
            require(hipMemcpy(result, device, sizeof(result), hipMemcpyDeviceToHost) == hipSuccess, "copy back");
            for(unsigned value : result)
                require(value == sample * repeat, "wrong output");
            std::printf("CHECK %u %u %u\n", attempt, offset, sample * repeat);
        }
    }
    require(captured == 2 * offsets.size() && !std::fclose(logFile), "partial counters");
    require(hipFree(device) == hipSuccess && hipFree(pools[0]) == hipSuccess && hipFree(pools[1]) == hipSuccess,
            "cleanup");
    std::printf("END\n");
}
