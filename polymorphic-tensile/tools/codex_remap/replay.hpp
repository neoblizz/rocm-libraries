#include <hip/hip_ext.h>
#include <openssl/sha.h>

#include <sstream>

static std::string digest(const void* buffer, size_t length)
{
    unsigned char hash[SHA256_DIGEST_LENGTH];
    require(SHA256(static_cast<const unsigned char*>(buffer), length, hash), "SHA256 failed");
    std::ostringstream text;
    text << std::hex << std::setfill('0');
    for(auto byte : hash)
        text << std::setw(2) << unsigned(byte);
    return text.str();
}

struct Module
{
    hipModule_t module;
    hipFunction_t function;

    Module(const std::string& folder, const std::string& symbol)
    {
        std::ifstream file(folder + "/selected.hsaco", std::ios::binary | std::ios::ate);
        require(file.good() && file.tellg() > 0, "missing module");
        std::vector<char> code(file.tellg());
        file.seekg(0);
        file.read(code.data(), code.size());
        require(file.good(), "short module");
        std::cout << "IMAGE " << digest(code.data(), code.size()) << std::endl;
        check(hipModuleLoadData(&module, code.data()));
        check(hipModuleGetFunction(&function, module, symbol.c_str()));
    }

    Module(const Module&) = delete;
    Module& operator=(const Module&) = delete;
    ~Module() { (void)hipModuleUnload(module); }
};

struct Arguments
{
    alignas(16) std::array<unsigned char, 208> bytes{};
    size_t length;

    Arguments(const std::string& hex, Buffer& weights, Buffer& inputs, Buffer& output, size_t length)
        : length(length)
    {
        require(hex.size() == 2 * length && length <= bytes.size(), "wrong kernarg length");
        for(size_t index = 0; index < length; ++index)
            bytes[index] = std::stoul(hex.substr(2 * index, 2), nullptr, 16);
        std::cout << "ARGS " << digest(bytes.data(), length) << std::endl;
        static_assert(sizeof(Half*) == 8);
        for(auto [offset, pointer] : {std::pair{32, weights.data}, {40, inputs.data},
                                     {72, output.data}, {80, output.data}})
        {
            require(reinterpret_cast<uintptr_t>(pointer) % 8192 == 0, "bad pointer");
            std::memcpy(bytes.data() + offset, &pointer, sizeof(pointer));
        }
    }

    void launch(const Module& image, int groups, int threads, hipStream_t stream)
    {
        size_t size = length;
        void* parameters[] = {HIP_LAUNCH_PARAM_BUFFER_POINTER, bytes.data(),
                              HIP_LAUNCH_PARAM_BUFFER_SIZE, &size, HIP_LAUNCH_PARAM_END};
        check(hipExtModuleLaunchKernel(image.function, groups * threads, 1, 1, threads, 1, 1,
                                       0, stream, nullptr, parameters, nullptr, nullptr));
    }
};

static void replay(hipStream_t stream, const std::string& stage, int rows, int tokens, int depth,
                   int height, size_t unroll, const std::string& symbol, const std::string& folder,
                   const std::string& onHex, const std::string& offHex)
{
    const bool verify = stage == "verify", cost = stage == "cost";
    const char* root = std::getenv("REMAP_MODULES");
    require(root && (verify || cost || stage == "bench"), "use strip.sh");
    const int groups = (rows / height) * (tokens / (height == 256 ? 256 : rows == 4096 ? 64 : 128));
    const int threads = height == 256 ? 512 : 128;
    std::cout << "SYMBOL " << digest(symbol.data(), symbol.size()) << ' ' << groups << ' '
              << threads << std::endl;
    const Module base(std::string(root) + "/release/Tensile", symbol);
    const Module panel(std::string(root) + "/panel", symbol);
    const Module strip(std::string(root) + "/strip", symbol);
    require(base.function != panel.function && base.function != strip.function
                && panel.function != strip.function, "duplicate module function");

    const size_t width = size_t(height) * depth, padding = 256 / sizeof(Half);
    const size_t extent = size_t(rows) * depth + (rows / height - 1) * padding;
    const size_t bytes = extent * sizeof(Half), elements = size_t(rows) * tokens;
    std::vector<Half> hostA(size_t(rows) * depth), hostB(size_t(tokens) * depth);
    std::vector<Half> observed(elements), expected(elements);
    Buffer dense(extent), panels(extent), strips(extent);
    Buffer weights(extent), inputs(hostB.size()), output(elements);
    const size_t length = height == 256 ? 204 : 208;
    Arguments on(onHex, weights, inputs, output, length), off(offHex, weights, inputs, output, length);
    const Packing panelPack{rows / height, width, padding, dense, panels};
    const Packing stripPack{rows / height, width, padding, dense, strips, size_t(height), unroll};
    const Packing livePack{rows / height, width, padding, dense, weights, size_t(height), unroll};
    auto restore = [&](const std::string& arm) {
        auto* source = arm == "strip" ? strips.data : arm == "panel" ? panels.data : dense.data;
        check(hipMemcpyAsync(weights.data, source, bytes, hipMemcpyDeviceToDevice, stream));
    };
    auto launch = [&](const std::string& arm) {
        auto& args = arm == "on" || arm == "null" ? on : off;
        const auto& image = arm == "strip" ? strip : arm == "panel" ? panel : base;
        args.launch(image, groups, threads, stream);
    };
    std::cout << "BOUND" << std::endl;
    std::string command;
    require(bool(std::cin >> command) && command == "check", "module bindings not confirmed");
    check(hipMemset(dense.data, 0xff, bytes));
    size_t offset = 0;
    for(const std::string mode : {"integer", "row", "col", "general"})
    {
        const size_t outputBytes = elements * sizeof(Half);
        if(verify || mode == "general")
        {
            fillInputs(mode, rows, tokens, depth, hostA, hostB);
            panelPack.upload(hostA, true, verify, stream);
            stripPack.upload(hostA, true, verify, stream);
            check(hipMemcpy(inputs.data, hostB.data(), hostB.size() * sizeof(Half), hipMemcpyHostToDevice));
            for(const std::string arm : {"on", "null", "off", "panel", "strip"})
            {
                std::ifstream reference(folder + "/" + arm + ".bin", std::ios::binary);
                reference.seekg(offset);
                restore(arm);
                for(int trial = 0; trial < (verify ? 2 : 1); ++trial)
                {
                    check(hipMemsetAsync(output.data, trial ? 0x7e : 0xff, outputBytes, stream));
                    launch(arm);
                    check(hipStreamSynchronize(stream));
                    check(hipMemcpy(observed.data(), output.data, outputBytes, hipMemcpyDeviceToHost));
                    reference.read(reinterpret_cast<char*>(expected.data()), outputBytes);
                    require(reference.good() && !std::memcmp(expected.data(), observed.data(), outputBytes),
                            "module mismatch: " + arm + " " + mode);
                    std::cout << "MATCH " << arm << ' ' << mode << ' ' << trial << std::endl;
                }
            }
        }
        offset += 2 * outputBytes;
    }
    if(verify)
        return;

    std::array<hipEvent_t, 8> events;
    for(auto& event : events)
        check(hipEventCreate(&event));
    std::vector<Half> offline(cost ? extent : 0), devicePack(cost ? extent : 0);
    if(cost)
    {
        std::memset(offline.data(), 0xff, bytes);
        check(hipMemcpy(devicePack.data(), strips.data, bytes, hipMemcpyDeviceToHost));
    }
    std::cout << std::setprecision(10) << "READY" << std::endl;
    std::string arm, task;
    int iterations;
    while(std::cin >> arm >> task >> iterations && iterations > 0)
    {
        require(arm == "on" || arm == "null" || arm == "off" || arm == "panel" || arm == "strip",
                "unknown module");
        if(task == "host")
        {
            require(cost && arm == "strip" && iterations == 1, "unexpected host request");
            const auto start = std::chrono::steady_clock::now();
            stripPack.host(hostA.data(), offline.data());
            const auto end = std::chrono::steady_clock::now();
            require(!std::memcmp(offline.data(), devicePack.data(), bytes), "host pack mismatch");
            std::cout << "TIME strip host 1 "
                      << std::chrono::duration<double, std::micro>(end - start).count() << std::endl;
            continue;
        }
        const bool pack = task == "packA" || task == "withA";
        require(task == "gemm" || (cost && arm == "strip" && pack), "invalid task");
        restore(arm);
        timeSlot(events, stream, iterations, arm + " " + task, [&] {
            for(int iteration = 0; iteration < iterations; ++iteration)
            {
                if(pack)
                    livePack.device(stream);
                if(task != "packA")
                    launch(arm);
            }
        });
    }
    for(auto event : events)
        check(hipEventDestroy(event));
}
