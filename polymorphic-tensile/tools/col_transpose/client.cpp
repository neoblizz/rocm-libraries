// Usage: build.sh client; run.py verify|bench. The probe and fills come from col_ring.
#include "probe_support.hpp"

#include <map>

struct Dispatch
{
    const Image&   image;
    const Problem& problem;
    Bytes          packet;
    std::string    receipt;

    Dispatch(const Image&   image,
             const Problem& problem,
             const Inputs&  tensors,
             char           arm,
             std::string    hex)
        : image(image)
        , problem(problem)
    {
        require(hex.size() == 416 && hex.find_first_not_of("0123456789abcdef") == std::string::npos,
                "packet encoding");
        for(size_t offset = 0; offset < hex.size(); offset += 2)
            packet.push_back(std::stoul(hex.substr(offset, 2), nullptr, 16));
        const bool hot = problem.name == "kv8192";
        const bool native = arm == 'A' || arm == 'N';
        const bool shortStep = hot && (arm == 'P' || arm == 'V');
        const bool fp8 = problem.dtype != "hh";
        const unsigned shift = fp8 || shortStep ? 1 : 2;
        const unsigned mask = arm == 'T' || (!native && fp8) ? 8 : 32;
        const unsigned stagger = 1u | (mask << 16) | (shift << 24) | (unsigned(native) << 29);
        const unsigned mapping = hot && arm == 'P' ? 0x08010001 : 0x08010008;
        std::array<uint32_t, 8> expected{1, stagger, mapping, unsigned(problem.groups()),
                                         unsigned(problem.rows), unsigned(problem.columns), 1,
                                         unsigned(problem.depth)};
        require(!std::memcmp(packet.data(), expected.data(), sizeof(expected)), "incorrect path");
        std::ostringstream fields;
        fields << arm << ' ' << (native ? 0 : 2) << ' ' << problem.index << ' ' << problem.uid << ' '
               << image.observed << ' ' << image.hash << ' ' << sha(packet) << ' ' << stagger << ' '
               << problem.groups() << ' ' << problem.threads;
        auto binding = fields.str();
        receipt = sha(binding.data(), binding.size());
        std::cout << "DISPATCH " << binding << std::endl;
        static_assert(sizeof(void*) == 8);
        for(auto [offset, value] : {std::pair{32, tensors.left.pointer}, {40, tensors.right.pointer},
                                   {72, tensors.output.pointer}, {80, tensors.output.pointer}})
            std::memcpy(packet.data() + offset, &value, sizeof(value));
    }

    void launch(hipStream_t stream)
    {
        size_t length = packet.size();
        void* extra[] = {HIP_LAUNCH_PARAM_BUFFER_POINTER, packet.data(), HIP_LAUNCH_PARAM_BUFFER_SIZE,
                         &length, HIP_LAUNCH_PARAM_END};
        check(hipExtModuleLaunchKernel(image.function, problem.groups() * problem.threads, 1, 1,
                                       problem.threads, 1, 1, 0, stream, nullptr, extra, nullptr, nullptr));
    }
};

static void replay(const Problem& problem, Inputs& inputs, char** args, bool verify)
{
    const Image base(args[14], problem.symbol), square(args[15], problem.symbol);
    require(base.function != square.function && base.hash != square.hash, "aliased control");
    const int chunk = std::stoi(args[16]);
    const int launches = std::stoi(args[17]);
    const bool hot = problem.name == "kv8192";
    require(verify ? chunk == -1 : chunk >= 0 && chunk < 32, "wrong stage");
    require(launches == (hot ? 4 : problem.dtype == "hh" ? 12 : 64), "launch count");
    const std::string arms = hot ? "AENTP" : "AENT";
    const std::string checked = verify ? (hot ? "AENTPV" : "AENTP") : arms;
    std::map<char, Dispatch> calls;
    for(size_t index = 0; index < checked.size(); ++index)
    {
        const char arm = checked[index];
        calls.try_emplace(arm, arm == 'T' ? square : base, problem, inputs, arm, args[18 + index]);
    }
    for(std::string fillName : {"exact", "columns", "general"})
    {
        if(!verify && fillName != "general")
            continue;
        inputs.prepare(problem, fillName);
        std::map<char, Bytes> references;
        for(char arm : checked)
        {
            const char group = arm == 'N' ? 'A' : arm == 'T' || (!hot && arm == 'P') ? 'E'
                                              : arm == 'V' ? 'P' : arm;
            for(int trial = 0; trial < (verify ? 3 : 1); ++trial)
            {
                Bytes result = inputs.validate(problem, fillName, arm, trial,
                                               [&] { calls.at(arm).launch(inputs.stream); });
                auto& reference = references[fillName == "exact" ? 'A' : group];
                if(reference.empty())
                    reference = std::move(result);
                else
                    require(result == reference, "different bytes for the same order");
            }
        }
        if(fillName == "columns")
            require(references.at('A') != references.at('E'), "insensitive control");
    }
    if(verify)
        return;

    std::array<hipEvent_t, 8> events;
    for(auto& event : events)
        check(hipEventCreate(&event));
    const int blocks = int(arms.size()) * 2;
    for(int local = 0; local < blocks; ++local)
    {
        std::string order = arms.substr(local / 2) + arms.substr(0, local / 2);
        if(local % 2)
            std::reverse(order.begin(), order.end());
        order += std::string(order.rbegin(), order.rend());
        for(size_t slot = 0; slot < order.size(); ++slot)
        {
            auto& call = calls.at(order[slot]);
            for(int warm = 0; warm < 2 * launches; ++warm)
                call.launch(inputs.stream);
            for(size_t position = 0; position < events.size(); ++position)
            {
                check(hipEventRecord(events[position], inputs.stream));
                if(position + 1 != events.size())
                    for(int repeat = 0; repeat < launches; ++repeat)
                        call.launch(inputs.stream);
            }
            check(hipEventSynchronize(events.back()));
            std::cout << "SLOT " << blocks * chunk + local << ' ' << slot << ' ' << order[slot]
                      << ' ' << call.receipt << ' ' << launches;
            for(size_t position = 1; position < events.size(); ++position)
            {
                float elapsed;
                check(hipEventElapsedTime(&elapsed, events[position - 1], events[position]));
                require(std::isfinite(elapsed) && elapsed > 0, "bad event");
                std::cout << ' ' << std::fixed << std::setprecision(9) << 1000.0 * elapsed / launches;
            }
            std::cout << std::endl;
        }
    }
    for(auto event : events)
        check(hipEventDestroy(event));
}

int main(int argc, char** argv)
try
{
    require(std::getenv("PANEL_UNDER_LOCK") && std::string(std::getenv("PANEL_UNDER_LOCK")) == "1",
            "use run.py");
    require(argc >= 15, "bad CLI");
    const std::string action = argv[1];
    const Problem problem{argv[2], argv[3], argv[4], std::stoi(argv[5]), std::stoi(argv[6]),
                          std::stoi(argv[7]), std::stoi(argv[8]), std::stoi(argv[9]), std::stoi(argv[10]),
                          std::stoi(argv[11]), std::stoi(argv[12]), std::stoull(argv[13])};
    problem.guard();
    const int slots = problem.name == "kv8192" ? 5 : 4;
    require((action == "probe" && argc == 15) || (action == "verify" && argc == 19 + slots)
                || (action == "bench" && argc == 18 + slots), "wrong task");
    int runtime, driver, device;
    hipDeviceProp_t properties{};
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    check(hipGetDevice(&device));
    check(hipGetDeviceProperties(&properties, device));
    require(std::string(properties.gcnArchName).starts_with("gfx1201"), "wrong device");
    std::cout << "DEVICE " << properties.gcnArchName << ' ' << properties.multiProcessorCount << ' '
              << runtime << ' ' << driver << ' ' << properties.clockRate << std::endl;
    std::cout << "START " << action << ' ' << problem.name << ' ' << problem.dtype << ' '
              << problem.rows << ' ' << problem.columns << ' ' << problem.depth << ' ' << problem.index
              << ' ' << problem.uid << std::endl;
    Inputs inputs(problem);
    if(action == "probe")
        probe(problem, inputs, argv[14][0]);
    else
        replay(problem, inputs, argv, action == "verify");
    check(hipDeviceSynchronize());
    std::cout << "COMPLETE " << action << ' ' << problem.name << std::endl;
    return 0;
}
catch(const std::exception& error)
{
    std::cerr << "FAILED " << error.what() << '\n';
    return 1;
}
