// Usage: include from clock.cpp or the split8 probe, on the locked gfx942 pool only.
#pragma once

#include <rocprofiler-sdk/registration.h>
#include <rocprofiler-sdk/rocprofiler.h>

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstring>
#include <mutex>
#include <set>
#include <strings.h>

namespace rates {
constexpr unsigned dies = 8;
constexpr const char* names[] = {"GRBM_COUNT", "GRBM_GUI_ACTIVE", "SQ_BUSY_CU_CYCLES", "SQ_WAVES"};
constexpr unsigned metrics = std::size(names);
static rocprofiler_context_id_t context{};
static rocprofiler_counter_config_id_t config{};
static rocprofiler_counter_info_v1_t metric[metrics]{};
static std::mutex guard;
static std::condition_variable completion;

struct Dispatch {
    unsigned groups{}, width{};
    uint64_t id{}, agent{}, queue{}, kernel{}, begin{}, end{};
    uint64_t counts[metrics][dies]{};
};

static Dispatch records[2];
static hipEvent_t start[2]{}, stop[2]{};
static unsigned expected{}, submitted{}, completed{};
static uint64_t sequence{};

static void checked(rocprofiler_status_t status) {
    if(status != ROCPROFILER_STATUS_SUCCESS)
        std::printf("SDK %d\n", int(status));
    require(status == ROCPROFILER_STATUS_SUCCESS, "profiling API");
}

static bool is_die(const char* name) {
    return !strcasecmp(name, "XCC") || !strcasecmp(name, "DIMENSION_XCC");
}

static rocprofiler_status_t inventory(rocprofiler_agent_id_t, rocprofiler_counter_id_t* ids,
                                      size_t count, void*) {
    for(size_t index = 0; index < count; ++index) {
        rocprofiler_counter_info_v0_t info{};
        checked(rocprofiler_query_counter_info(ids[index], ROCPROFILER_COUNTER_INFO_VERSION_0, &info));
        for(unsigned kind = 0; kind < metrics; ++kind) {
            if(std::strcmp(info.name, names[kind])) continue;
            auto& item = metric[kind];
            require(!item.name, "duplicate metric");
            checked(rocprofiler_query_counter_info(ids[index], ROCPROFILER_COUNTER_INFO_VERSION_1, &item));
            unsigned domains = 0;
            std::printf("METRIC %s", item.name);
            for(size_t axis = 0; axis < item.dimensions_count; ++axis) {
                const auto& dim = *item.dimensions[axis];
                std::printf(" %s:%lu", dim.name, size_t(dim.instance_size));
                if(is_die(dim.name) && dim.instance_size == dies) ++domains;
            }
            std::puts("");
            require(domains == 1, "expected eight domains");
        }
    }
    return ROCPROFILER_STATUS_SUCCESS;
}

static void select(rocprofiler_dispatch_counting_service_data_t event,
                   rocprofiler_counter_config_id_t* selected, rocprofiler_user_data_t* user, void*) {
    std::lock_guard lock(guard);
    require(submitted < expected, "extra profiled launch");
    const auto& info = event.dispatch_info;
    auto& entry = records[submitted];
    require(info.grid_size.x == entry.groups * entry.width && info.workgroup_size.x == entry.width
            && info.grid_size.y == 1 && info.grid_size.z == 1 && info.workgroup_size.y == 1
            && info.workgroup_size.z == 1, "counter grid");
    if(!metric[0].name) {
        checked(rocprofiler_iterate_agent_supported_counters(info.agent_id, inventory, nullptr));
        rocprofiler_counter_id_t ids[metrics];
        for(unsigned kind = 0; kind < metrics; ++kind) {
            require(metric[kind].name, "missing metric");
            ids[kind] = metric[kind].id;
        }
        checked(rocprofiler_create_counter_config(info.agent_id, ids, metrics, &config));
    }
    entry.id = info.dispatch_id;
    entry.agent = info.agent_id.handle;
    entry.queue = info.queue_id.handle;
    entry.kernel = info.kernel_id;
    user->value = sequence + submitted++;
    *selected = config;
}

static void receive(rocprofiler_dispatch_counting_service_data_t event, rocprofiler_counter_record_t* samples,
                    size_t length, rocprofiler_user_data_t user, void*) {
    std::lock_guard lock(guard);
    const auto& info = event.dispatch_info;
    require(user.value >= sequence && user.value - sequence < submitted, "counter sequence");
    auto& entry = records[user.value - sequence];
    require(!entry.end && entry.id == info.dispatch_id && entry.agent == info.agent_id.handle
            && entry.queue == info.queue_id.handle && entry.kernel == info.kernel_id, "callback identity");
    entry.begin = event.start_timestamp;
    entry.end = event.end_timestamp;
    require(entry.begin && entry.end > entry.begin, "counter interval");
    std::set<size_t> seen[metrics];
    for(size_t index = 0; index < length; ++index) {
        const auto& reading = samples[index];
        rocprofiler_counter_id_t counter{};
        checked(rocprofiler_query_record_counter_id(reading.id, &counter));
        unsigned kind = 0;
        while(kind < metrics && metric[kind].id.handle != counter.handle) ++kind;
        require(kind < metrics && reading.counter_value >= 0 && reading.counter_value < 1.e12
                && std::floor(reading.counter_value) == reading.counter_value, "counter value");
        const auto& item = metric[kind];
        size_t die = dies, flat = 0;
        for(size_t axis = 0; axis < item.dimensions_count; ++axis) {
            const auto& dim = *item.dimensions[axis];
            if(dim.instance_size == 1) continue;
            size_t position = dim.instance_size;
            checked(rocprofiler_query_record_dimension_position(reading.id, dim.id, &position));
            require(position < dim.instance_size, "out of range counter coordinate");
            if(is_die(dim.name)) die = position;
            flat = flat * dim.instance_size + position;
        }
        require(die < dies && seen[kind].insert(flat).second, "duplicate counter coordinate");
        entry.counts[kind][die] += static_cast<uint64_t>(reading.counter_value);
    }
    for(unsigned kind = 0; kind < metrics; ++kind) {
        size_t required = 1;
        for(size_t axis = 0; axis < metric[kind].dimensions_count; ++axis)
            required *= metric[kind].dimensions[axis]->instance_size;
        require(seen[kind].size() == required && (kind >= 2 || required == dies), "missing counter");
    }
    ++completed;
    completion.notify_one();
}

static int initialize(rocprofiler_client_finalize_t, void*) {
    checked(rocprofiler_create_context(&context));
    checked(rocprofiler_configure_callback_dispatch_counting_service(context, select, nullptr, receive, nullptr));
    return 0;
}

static rocprofiler_tool_configure_result_t* configure(uint32_t, const char*, uint32_t, rocprofiler_client_id_t* id) {
    id->name = "dispatch-rate";
    static rocprofiler_tool_configure_result_t tool{sizeof(tool), initialize, [](void*) {}, nullptr};
    return &tool;
}

template <class Launch>
static void capture(unsigned block, unsigned arm, unsigned groups, unsigned width,
                    unsigned helper_groups, hipStream_t stream, Launch launch) {
    check(hipStreamSynchronize(stream));
    {
        std::lock_guard lock(guard);
        expected = 1 + (helper_groups > 0);
        submitted = completed = 0;
        records[0] = Dispatch{groups, width};
        records[1] = Dispatch{helper_groups, 256};
    }
    for(unsigned part = 0; part < expected; ++part) {
        check(hipEventCreate(&start[part]));
        check(hipEventCreate(&stop[part]));
    }
    checked(rocprofiler_start_context(context));
    launch();
    check(hipStreamSynchronize(stream));
    {
        std::unique_lock lock(guard);
        require(completion.wait_for(lock, std::chrono::seconds(5), [] { return completed == expected; }),
                "missing counter callback");
    }
    checked(rocprofiler_stop_context(context));
    std::lock_guard lock(guard);
    require(completed == submitted && submitted == expected, "partial dispatch");
    for(unsigned part = 0; part < expected; ++part) {
        const auto& entry = records[part];
        float elapsed{};
        check(hipEventElapsedTime(&elapsed, start[part], stop[part]));
        check(hipEventDestroy(start[part]));
        check(hipEventDestroy(stop[part]));
        start[part] = stop[part] = nullptr;
        std::printf("COUNT %u %u %u %lu %lu %lu %lu %lu %lu %lu %u %u %.6f", block, arm, part,
                    sequence++, entry.id, entry.agent, entry.queue, entry.kernel, entry.begin, entry.end,
                    entry.groups, entry.width, elapsed * 1.e6);
        for(const auto& counts : entry.counts)
            for(auto value : counts) std::printf(" %lu", value);
        std::puts("");
    }
    expected = 0;
}
}
