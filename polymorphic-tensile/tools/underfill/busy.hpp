// Usage: included by batch.cpp only for the gfx942 driver.
#include <rocprofiler-sdk/registration.h>
#include <rocprofiler-sdk/rocprofiler.h>
#include <cmath>
#include <condition_variable>
#include <mutex>
#include <strings.h>

namespace busy {
static rocprofiler_context_id_t context{};
static rocprofiler_counter_config_id_t config{};
static rocprofiler_counter_info_v1_t metric{};
static std::mutex guard;
static std::condition_variable completion;

struct Dispatch
{
    uint64_t id{}, agent{}, queue{}, kernel{}, begin{}, end{};
    unsigned groups{}, width{};
    std::array<uint64_t, 8> cycles{};
};

static Dispatch records[2];
static unsigned expected{}, submitted{}, completed{};
static uint64_t sequence{};

static void checked(rocprofiler_status_t status)
{
    require(status == ROCPROFILER_STATUS_SUCCESS, "profiling API");
}

static rocprofiler_status_t inventory(rocprofiler_agent_id_t, rocprofiler_counter_id_t* ids,
                                      size_t count, void*)
{
    for(size_t index = 0; index < count; ++index)
    {
        rocprofiler_counter_info_v0_t candidate{};
        checked(rocprofiler_query_counter_info(ids[index], ROCPROFILER_COUNTER_INFO_VERSION_0, &candidate));
        if(std::strcmp(candidate.name, "GRBM_GUI_ACTIVE"))
            continue;
        require(!metric.name, "duplicate busy metric");
        checked(rocprofiler_query_counter_info(ids[index], ROCPROFILER_COUNTER_INFO_VERSION_1, &metric));
        unsigned domains = 0;
        for(size_t axis = 0; axis < metric.dimensions_count; ++axis)
        {
            const auto& dim = *metric.dimensions[axis];
            if(dim.instance_size == 1)
                continue;
            require(dim.instance_size == 8 && (!strcasecmp(dim.name, "XCC") ||
                    !strcasecmp(dim.name, "DIMENSION_XCC")), "busy dimension");
            ++domains;
        }
        require(domains == 1, "expected eight domains");
    }
    return ROCPROFILER_STATUS_SUCCESS;
}

static void select(rocprofiler_dispatch_counting_service_data_t event,
                   rocprofiler_counter_config_id_t* selected, rocprofiler_user_data_t* user, void*)
{
    std::lock_guard lock(guard);
    require(submitted < expected, "extra profiled launch");
    const auto& info = event.dispatch_info;
    auto& entry = records[submitted];
    require(info.grid_size.x == entry.groups * entry.width && info.workgroup_size.x == entry.width
            && info.grid_size.y == 1 && info.grid_size.z == 1 && info.workgroup_size.y == 1
            && info.workgroup_size.z == 1, "busy grid");
    if(!metric.name)
    {
        checked(rocprofiler_iterate_agent_supported_counters(info.agent_id, inventory, nullptr));
        require(metric.name, "missing GRBM_GUI_ACTIVE");
        checked(rocprofiler_create_counter_config(info.agent_id, &metric.id, 1, &config));
    }
    entry.id = info.dispatch_id;
    entry.agent = info.agent_id.handle;
    entry.queue = info.queue_id.handle;
    entry.kernel = info.kernel_id;
    user->value = sequence + submitted++;
    *selected = config;
}

static void receive(rocprofiler_dispatch_counting_service_data_t event, rocprofiler_counter_record_t* samples,
                    size_t length, rocprofiler_user_data_t user, void*)
{
    std::lock_guard lock(guard);
    const auto& info = event.dispatch_info;
    require(user.value >= sequence && user.value - sequence < submitted && length == 8, "busy sequence");
    auto& entry = records[user.value - sequence];
    require(!entry.end && entry.id == info.dispatch_id && entry.agent == info.agent_id.handle
            && entry.queue == info.queue_id.handle && entry.kernel == info.kernel_id, "callback identity");
    entry.begin = event.start_timestamp;
    entry.end = event.end_timestamp;
    require(entry.begin && entry.end > entry.begin, "busy interval");
    unsigned mask = 0;
    for(size_t index = 0; index < length; ++index)
    {
        auto& reading = samples[index];
        rocprofiler_counter_id_t counter{};
        checked(rocprofiler_query_record_counter_id(reading.id, &counter));
        require(counter.handle == metric.id.handle && reading.counter_value >= 0 && reading.counter_value < 1.e12
                && std::floor(reading.counter_value) == reading.counter_value, "invalid busy count");
        size_t domain = 8;
        for(size_t axis = 0; axis < metric.dimensions_count; ++axis)
            if(metric.dimensions[axis]->instance_size == 8)
                checked(rocprofiler_query_record_dimension_position(reading.id, metric.dimensions[axis]->id, &domain));
        require(domain < 8 && !(mask & (1U << domain)), "duplicate domain");
        mask |= 1U << domain;
        entry.cycles[domain] = reading.counter_value;
    }
    require(mask == 255, "missing domain");
    ++completed;
    completion.notify_one();
}

static int initialize(rocprofiler_client_finalize_t, void*)
{
    checked(rocprofiler_create_context(&context));
    checked(rocprofiler_configure_callback_dispatch_counting_service(context, select, nullptr, receive, nullptr));
    return 0;
}

static rocprofiler_tool_configure_result_t* configure(uint32_t, const char*, uint32_t, rocprofiler_client_id_t* id)
{
    id->name = "underfill-busy";
    static rocprofiler_tool_configure_result_t tool{sizeof(tool), initialize, [](void*) {}, nullptr};
    return &tool;
}

static void capture(Arm& arm, unsigned block, unsigned slot, unsigned role)
{
    const auto& problem = arm.binding.problem;
    {
        std::lock_guard lock(guard);
        expected = 1 + arm.binding.edit;
        submitted = completed = 0;
        records[0] = Dispatch{};
        records[0].width = problem.threads;
        records[0].groups = problem.tiles * (arm.binding.edit ? problem.parts : 1);
        records[1] = Dispatch{};
        records[1].width = 256;
        records[1].groups = (problem.rows * problem.cols + 1023) / 1024;
    }
    checked(rocprofiler_start_context(context));
    arm.run();
    check(hipStreamSynchronize(problem.stream));
    {
        std::unique_lock lock(guard);
        require(completion.wait_for(lock, std::chrono::seconds(5), [] { return completed == expected; }),
                "missing counter callback");
    }
    checked(rocprofiler_stop_context(context));
    std::lock_guard lock(guard);
    require(completed == submitted && submitted == expected, "partial dispatch");
    for(unsigned part = 0; part < expected; ++part)
    {
        const auto& entry = records[part];
        std::printf("BUSY %u %u %u %u %lu %lu %lu %lu %lu %lu %lu %u %u", block, slot, role, part,
                    sequence++, entry.id, entry.agent, entry.queue, entry.kernel, entry.begin, entry.end,
                    entry.groups, entry.width);
        for(auto value : entry.cycles)
            std::printf(" %lu", value);
        std::puts("");
    }
    expected = 0;
}
}
