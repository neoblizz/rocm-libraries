// Usage: chanphase.build appends this to the original tagged reader kernel and SDK callbacks.

struct Operands
{
    static constexpr unsigned pageBytes = 1u << 21;
    void* allocations[2]{};
    unsigned char* buffers[3]{};

    Operands()
    {
        for(unsigned pool = 0; pool < 2; ++pool)
        {
            require(hipMalloc(&allocations[pool], 2 * region) == hipSuccess, "operand allocation");
            auto base = (uintptr_t(allocations[pool]) + region - 1) & ~uintptr_t(region - 1);
            buffers[2 * pool] = reinterpret_cast<unsigned char*>(base);
        }
        buffers[1] = buffers[0] + region / 2;
        const auto left = uintptr_t(buffers[0]), right = uintptr_t(buffers[2]);
        require(left + region <= right || right + region <= left, "overlapping operands");
        std::printf("BUFFERS %lu %lu %lu\n", left % region, uintptr_t(buffers[1]) - left, right % region);
    }

    Operands(const Operands&) = delete;
    Operands& operator=(const Operands&) = delete;

    ~Operands()
    {
        for(void* allocation : allocations)
            require(hipFree(allocation) == hipSuccess, "operand cleanup");
    }

    void measure(const char* program, unsigned count)
    {
        FILE* input = std::fopen(program, "r");
        require(input != nullptr, "schedule");
        unsigned* device = nullptr;
        require(hipMalloc(&device, groups * sizeof(unsigned)) == hipSuccess, "output allocation");
        require(captured == 0 && count && count <= UINT32_MAX / repeat, "ordinal range");
        for(unsigned ordinal = 1; ordinal <= count; ++ordinal)
        {
            char role;
            unsigned page, within;
            require(std::fscanf(input, " %c %u %u", &role, &page, &within) == 3 && role >= 'A' && role <= 'C'
                        && page < (role == 'C' ? 128 : 64) && within < pageBytes && !(within % sizeof(unsigned)),
                    "site outside operand");
            auto* source = reinterpret_cast<unsigned*>(buffers[role - 'A'] + page * pageBytes + within);
            require(hipMemcpy(source, &ordinal, sizeof(ordinal), hipMemcpyHostToDevice) == hipSuccess, "tag");
            checked(rocprofiler_start_context(context));
            usotail_map<<<groups, 64>>>(source, device);
            require(hipGetLastError() == hipSuccess && hipDeviceSynchronize() == hipSuccess, "launch");
            checked(rocprofiler_stop_context(context));
            require(captured == ordinal, "dispatch sequence");
            unsigned result[groups]{};
            require(hipMemcpy(result, device, sizeof(result), hipMemcpyDeviceToHost) == hipSuccess, "copy back");
            for(unsigned value : result)
                require(value == ordinal * repeat, "wrong output");
            std::printf("CHECK %c %u %u %u\n", role, page, within, result[0]);
        }
        require(std::fgetc(input) == '\n' && std::fgetc(input) == EOF && std::feof(input) && !std::fclose(input),
                "extra sites");
        require(hipFree(device) == hipSuccess && !std::fflush(logFile), "reader cleanup");
    }
};
