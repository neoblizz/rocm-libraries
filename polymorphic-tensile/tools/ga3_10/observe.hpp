// Usage: included by the measurement-only perfwave9 probe through observe.patch.
#include <fstream>
#include <iterator>

struct Observer
{
    static constexpr size_t bytesPerGroup = 4 * 8 * sizeof(uint32_t);
    Buffer ticks{4096 * bytesPerGroup};
    hipModule_t module{};
    hipFunction_t copy{};

    explicit Observer(const std::string& id)
    {
        std::ifstream input(std::string(std::getenv("PT_GA3_COPIES")) + "/" + id + ".hsaco", std::ios::binary);
        require(input.good(), "missing observer");
        std::vector<char> image((std::istreambuf_iterator<char>(input)), std::istreambuf_iterator<char>());
        const auto original = digest(image.data(), image.size());
        const auto address = reinterpret_cast<uint64_t>(ticks.ptr);
        const uint32_t signature[] = {0xbe8400ffu, 0xaa4337ccu, 0xbe8500ffu, 0xbbfedc21u};
        unsigned sites = 0;
        for(size_t offset = 0; offset + sizeof(signature) <= image.size(); offset += 4)
            if(!std::memcmp(image.data() + offset, signature, sizeof(signature)))
            {
                std::memcpy(image.data() + offset + 4, &address, 4);
                std::memcpy(image.data() + offset + 12, reinterpret_cast<const char*>(&address) + 4, 4);
                ++sites;
            }
        require(sites == 2 || sites == 3, "observer address sites");
        check(hipModuleLoadData(&module, image.data()));
        check(hipModuleGetFunction(&copy, module, "observer"));
        std::printf("OBSERVER %s %u\n", original.c_str(), sites);
    }

    ~Observer() { check(hipModuleUnload(module)); }

    void launch(Arm& arm, bool instrumented)
    {
        auto& packet = arm.binding.main;
        auto& shape = arm.binding.config.main;
        size_t bytes = packet.raw.size() * 4;
        require(bytes == 192 && packet.function && shape.groups <= 4096 && (shape.width == 128 || shape.width == 256)
                    && arm.passed, "invalid replay");
        void* args[] = {HIP_LAUNCH_PARAM_BUFFER_POINTER, packet.raw.data(), HIP_LAUNCH_PARAM_BUFFER_SIZE, &bytes,
                        HIP_LAUNCH_PARAM_END};
        check(hipModuleLaunchKernel(instrumented ? copy : packet.function, shape.groups, 1, 1, shape.width, 1, 1, 0,
                                    arm.binding.problem.stream, nullptr, args));
    }

    void gate(Arm& arm, Pattern pattern)
    {
        const auto& problem = arm.binding.problem;
        auto status = static_cast<unsigned*>(problem.status.ptr);
        check(hipMemsetAsync(status, 0, problem.status.bytes, problem.stream));
        for(unsigned trial = 0; trial < 2; ++trial)
        {
            for(const auto* buffer : {&problem.output, &problem.workspace})
                if(buffer->bytes)
                    check(hipMemsetAsync(buffer->ptr, trial ? 0x55 : 0xff, buffer->bytes, problem.stream));
            launch(arm, true);
            hipLaunchKernelGGL(compare, dim3((problem.rows * problem.cols + 255) / 256), dim3(256), 0, problem.stream,
                               problem.output.ptr, problem.previous.ptr, status + trial * 2, problem.outputType,
                               problem.rows, problem.cols, problem.exactCount(), pattern);
            check(hipGetLastError());
        }
        unsigned result[4];
        check(hipMemcpyAsync(result, status, sizeof(result), hipMemcpyDeviceToHost, problem.stream));
        check(hipStreamSynchronize(problem.stream));
        std::printf("COPY %c %d %u %u %u %u\n", arm.binding.config.arm, int(pattern), result[0], result[1], result[2],
                    result[3]);
        require(result[0] == 8 && result[2] == 8 && result[1] == result[3], "not bitwise");
    }

    void observe(const std::vector<Config>& configs, std::map<char, std::unique_ptr<Arm>>& arms, FILE* output)
    {
        require(configs.size() == 4 && output, "not four arms");
        hipEvent_t begin, end;
        check(hipEventCreate(&begin));
        check(hipEventCreate(&end));
        std::vector<char> host(ticks.bytes);
        for(unsigned block = 0; block < 8; ++block)
            for(unsigned slot = 0; slot < 8; ++slot)
            {
                const auto& config = configs[(block + (slot < 4 ? slot : 7 - slot)) % 4];
                auto& arm = *arms.at(config.arm);
                const auto stream = arm.binding.problem.stream;
                double times[2];
                for(unsigned turn = 0; turn < 2; ++turn)
                {
                    const bool instrumented = (turn + slot + block) % 2;
                    for(unsigned warm = 0; warm < 4; ++warm)
                        launch(arm, instrumented);
                    check(hipEventRecord(begin, stream));
                    for(unsigned hot = 0; hot < 16; ++hot)
                        launch(arm, instrumented);
                    check(hipEventRecord(end, stream));
                    check(hipEventSynchronize(end));
                    float elapsed;
                    check(hipEventElapsedTime(&elapsed, begin, end));
                    times[instrumented] = elapsed * 1000. / 16;
                }
                const size_t bytes = bytesPerGroup * config.main.groups;
                check(hipMemsetAsync(ticks.ptr, 0, bytes, stream));
                launch(arm, true);
                check(hipMemcpyAsync(host.data(), ticks.ptr, bytes, hipMemcpyDeviceToHost, stream));
                check(hipStreamSynchronize(stream));
                require(std::fwrite(host.data(), 1, bytes, output) == bytes, "stage write");
                std::printf("EVENT %u %u %c %.9f %.9f %zu %s\n", block, slot, config.arm, times[0], times[1], bytes,
                            digest(host.data(), bytes).c_str());
            }
        check(hipEventDestroy(end));
        check(hipEventDestroy(begin));
    }
};
