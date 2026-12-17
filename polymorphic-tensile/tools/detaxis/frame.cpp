// Usage: append to the shared packet capture with assemble.sh; detaxis.worker under gpu-lock.sh only.
#include <hip/hip_bfloat16.h>
#include <strings.h>

static float sample(uint32_t value)
{
    value ^= value >> 16;
    value *= 0x7feb352dU;
    value ^= value >> 15;
    value *= 0x846ca68bU;
    value ^= value >> 16;
    return (int(value >> 16) - 32768) * 0x1p-15f * float(1U << (value % 10)) * 0x1p-4f;
}

static void fill(Buffer& target, unsigned outer, unsigned depth, bool contiguous, bool exact,
                 bool repeated, unsigned salt, bool bf16)
{
    std::vector<uint16_t> data(size_t(outer) * depth);
    for(size_t index = 0; index < data.size(); ++index)
    {
        unsigned inner = contiguous ? index % depth : index / outer;
        float value = exact ? 1.0f : sample((repeated ? inner : unsigned(index)) ^ salt);
        if(bf16)
        {
            hip_bfloat16 encoded(value);
            std::memcpy(&data[index], &encoded, 2);
        }
        else
        {
            Half encoded = Half(value);
            std::memcpy(&data[index], &encoded, 2);
        }
    }
    check(hipMemcpy(target.ptr, data.data(), data.size() * 2, hipMemcpyHostToDevice));
}

static std::string normalize(const Packet& packet, void* bias, void* output)
{
    auto data = packet.bytes;
    auto blank = [&](unsigned offset) { std::fill_n(data.begin() + offset, 8, 0); };
    require(data.size() == (bias ? 172 : 136) || data.size() == (bias ? 192 : 156), "wrong ABI");
    for(unsigned offset : {32U, 40U, 72U, 80U})
        blank(offset);
    if(bias)
    {
        require(packet.pointer(112) == bias, "bias pointer");
        blank(112);
    }
    if(data.size() == (bias ? 192 : 156))
    {
        unsigned offset = bias ? 140 : 104;
        require(packet.pointer(offset) == output && packet.word(offset + 16) == 0, "MBSK arguments");
        blank(offset);
        blank(offset + 8);
    }
    std::string image;
    for(unsigned byte : data)
    {
        char hex[3];
        std::snprintf(hex, sizeof(hex), "%02x", byte);
        image += hex;
    }
    return image;
}

static void timeBlocks(std::array<Packet, 3>& packets, unsigned calls)
{
    hipEvent_t begin, end;
    check(hipEventCreate(&begin));
    check(hipEventCreate(&end));
    const unsigned order[6][3] = {{0, 1, 2}, {1, 2, 0}, {2, 0, 1}, {2, 1, 0}, {0, 2, 1}, {1, 0, 2}};
    for(unsigned block = 0; block < 12; ++block)
        for(unsigned slot = 0; slot < 6; ++slot)
        {
            unsigned arm = order[block % 6][slot < 3 ? slot : 5 - slot];
            auto& packet = packets[arm];
            for(unsigned repeat = 0; repeat < 4; ++repeat)
                packet.replay();
            check(hipEventRecord(begin, packet.stream));
            auto first = std::chrono::steady_clock::now();
            for(unsigned repeat = 0; repeat < calls; ++repeat)
                packet.replay();
            auto last = std::chrono::steady_clock::now();
            check(hipEventRecord(end, packet.stream));
            check(hipEventSynchronize(end));
            float elapsed;
            check(hipEventElapsedTime(&elapsed, begin, end));
            double host = std::chrono::duration<double, std::micro>(last - first).count();
            std::printf("SLOT %u %u %u %u %.9f %.9f\n", block, slot, arm, calls,
                        elapsed * 1000.0 / calls, host / calls);
        }
    check(hipEventDestroy(end));
    check(hipEventDestroy(begin));
}

int main(int argc, char** argv)
{
    require((argc == 17 || argc == 18) && std::getenv("PT_USOTAIL_LOCKED"), "use locked driver");
    const std::string stage = argv[1], layout = argv[5], dtype = argv[6], prior = argv[argc - 1];
    const bool axis = stage == "axis", measure = stage == "time", bf16 = dtype == "bf16";
    const unsigned rows = std::stoul(argv[2]), cols = std::stoul(argv[3]), depth = std::stoul(argv[4]);
    const int expectedIndex = std::stoi(argv[7]);
    const uint64_t expectedUid = std::stoull(argv[8]);
    const std::string symbol = argv[9];
    const unsigned grid = std::stoul(argv[10]), threads = std::stoul(argv[11]), calls = std::stoul(argv[12]);
    const bool withBias = std::stoi(argv[13]) == 1;
    const unsigned arms = argc - 15;
    require((axis || ((measure || stage == "column") && arms == 3)) && (measure ? prior.size() == 64 : prior == "-")
                && (bf16 || dtype == "f16") && layout.size() == 2 && layout.find_first_not_of("NT") == std::string::npos
                && rows > 1 && cols > 1 && depth > 0 && calls >= 4 && calls <= 128, "registration");
    int visible = 0;
    char bus[64]{};
    check(hipGetDeviceCount(&visible));
    check(hipDeviceGetPCIBusId(bus, sizeof(bus), 0));
    auto expectedBus = std::getenv("PT_USOTAIL_BUS");
    require(visible == 1 && expectedBus && !strcasecmp(bus, expectedBus), "visible GPU mismatch");
    std::printf("SINGLE 1 BUS_MATCH 1\n");
    hipDeviceProp_t properties{};
    int runtime, driver;
    check(hipGetDeviceProperties(&properties, 0));
    check(hipRuntimeGetVersion(&runtime));
    check(hipDriverGetVersion(&driver));
    require(std::string(properties.gcnArchName).substr(0, std::strcspn(properties.gcnArchName, ":")) == "gfx942"
                && properties.multiProcessorCount == 304, "device");
    std::printf("DEVICE gfx942 304 %d %d %d\n", runtime, driver, properties.clockRate);
    hipStream_t stream;
    check(hipStreamCreate(&stream));
    hipblasLtHandle_t handle;
    check(hipblasLtCreate(&handle));
    bool transA = layout[0] == 'T', transB = layout[1] == 'T';
    const auto type = bf16 ? HIP_R_16BF : HIP_R_16F;
    hipblasLtMatrixLayout_t left, right, output;
    check(hipblasLtMatrixLayoutCreate(&left, type, transA ? depth : rows, transA ? rows : depth, transA ? depth : rows));
    check(hipblasLtMatrixLayoutCreate(&right, type, transB ? cols : depth, transB ? depth : cols, transB ? cols : depth));
    check(hipblasLtMatrixLayoutCreate(&output, type, rows, cols, rows));
    auto stride = [](hipblasLtMatrixLayout_t matrix, int64_t elements) {
        check(hipblasLtMatrixLayoutSetAttribute(matrix, HIPBLASLT_MATRIX_LAYOUT_STRIDED_BATCH_OFFSET,
                                                 &elements, sizeof(elements)));
    };
    stride(left, int64_t(rows) * depth);
    stride(right, int64_t(cols) * depth);
    stride(output, int64_t(rows) * cols);
    Buffer bias(withBias ? rows * 2 : 0);
    if(withBias)
        check(hipMemset(bias.ptr, 0, rows * 2));
    hipblasOperation_t operationA = transA ? HIPBLAS_OP_T : HIPBLAS_OP_N;
    hipblasOperation_t operationB = transB ? HIPBLAS_OP_T : HIPBLAS_OP_N;
    std::vector<hipblasLtMatmulDesc_t> descriptor(axis ? 2 : 3);
    for(int32_t mode = 0; mode < int32_t(descriptor.size()); ++mode)
    {
        auto& desc = descriptor[mode];
        check(hipblasLtMatmulDescCreate(&desc, HIPBLAS_COMPUTE_32F, HIP_R_32F));
        check(hipblasLtMatmulDescSetAttribute(desc, HIPBLASLT_MATMUL_DESC_TRANSA, &operationA, sizeof(operationA)));
        check(hipblasLtMatmulDescSetAttribute(desc, HIPBLASLT_MATMUL_DESC_TRANSB, &operationB, sizeof(operationB)));
        if(withBias)
        {
            const auto biasEpilogue = HIPBLASLT_EPILOGUE_BIAS;
            check(hipblasLtMatmulDescSetAttribute(desc, HIPBLASLT_MATMUL_DESC_EPILOGUE,
                                                   &biasEpilogue, sizeof(biasEpilogue)));
            check(hipblasLtMatmulDescSetAttribute(desc, HIPBLASLT_MATMUL_DESC_BIAS_DATA_TYPE, &type, sizeof(type)));
            check(hipblasLtMatmulDescSetAttribute(desc, HIPBLASLT_MATMUL_DESC_BIAS_POINTER, &bias.ptr, sizeof(bias.ptr)));
        }
        check(hipblasLtMatmulDescSetAttribute(desc, HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT,
                                               &mode, sizeof(mode)));
    }
    hipblasLtMatmulPreference_t pref;
    check(hipblasLtMatmulPreferenceCreate(&pref));
    uint64_t budget = 128ULL << 20;
    check(hipblasLtMatmulPreferenceSetAttribute(pref, HIPBLASLT_MATMUL_PREF_MAX_WORKSPACE_BYTES,
                                               &budget, sizeof(budget)));
    hipblasLtMatmulHeuristicResult_t incumbent{};
    int returned = 0;
    check(hipblasLtMatmulAlgoGetHeuristic(handle, descriptor[0], left, right, output, output, pref, 1,
                                           &incumbent, &returned));
    require(returned == 1, "no OFF incumbent");
    auto& algo = incumbent.algo;
    int index = hipblaslt_ext::getIndexFromAlgo(algo);
    auto uid = hipblaslt_ext::getUidFromAlgo(handle, algo);
    auto name = hipblaslt_ext::getKernelNameFromAlgo(handle, algo);
    auto fingerprint = digest(name.data(), name.size());
    std::printf("PICK %d %llu %s\n", index, static_cast<unsigned long long>(uid), fingerprint.c_str());
    require(index == expectedIndex && uid == expectedUid && fingerprint == symbol, "OFF pick mismatch");
    float alpha = 0x1p-10f, beta = 0;
    size_t scratch = 0;
    for(auto desc : descriptor)
    {
        size_t needed = 0;
        check(hipblaslt_ext::matmulIsAlgoSupported(handle, desc, &alpha, left, right, &beta, output, output,
                                                    algo, needed));
        scratch = std::max(scratch, needed);
    }
    require(scratch <= budget, "workspace");
    const size_t elements = size_t(rows) * cols, bytes = elements * 2;
    Buffer inputA(size_t(rows) * depth * 2), inputB(size_t(cols) * depth * 2), result(bytes), workspace(scratch);
    std::vector<uint16_t> actual(elements), replay(elements);
    std::array<Packet, 3> packets;
    std::string validation;
    for(const std::string pattern : {"exact", "rows", "cols", "general"})
    {
        fill(inputA, rows, depth, transA, pattern == "exact", pattern == "rows", 0xd035U, bf16);
        fill(inputB, cols, depth, !transB, pattern == "exact", pattern == "cols", 0xbb13U, bf16);
        for(unsigned arm = 0; arm < arms; ++arm)
        {
            check(hipMemsetAsync(result.ptr, 0xff, bytes, stream));
            Packet current;
            if(axis && arm == 2)
            {
                current = packets[0];
                current.bytes[7] ^= 0x20;
                require(normalize(current, bias.ptr, result.ptr) == argv[16], "wrong flip");
                current.replay();
            }
            else
            {
                capture = &current;
                check(hipblasLtMatmul(handle, descriptor[arm], &alpha, inputA.ptr, left, inputB.ptr, right,
                                      &beta, result.ptr, output, result.ptr, output, &algo, workspace.ptr, scratch, stream));
                capture = nullptr;
            }
            check(hipStreamSynchronize(stream));
            require(current.function && current.stream == stream && current.flags == 0 && current.shared == 0
                        && current.shape == std::array<unsigned, 6>{grid * threads, 1, 1, threads, 1, 1}, "geometry");
            auto launched = hipKernelNameRef(current.function);
            require(launched && digest(launched, std::strlen(launched)) == symbol, "launched symbol");
            require(current.pointer(32) == inputA.ptr && current.pointer(40) == inputB.ptr
                        && current.pointer(72) == result.ptr && current.pointer(80) == result.ptr, "buffer mismatch");
            if(pattern == "exact")
            {
                auto image = normalize(current, bias.ptr, result.ptr);
                require(image == argv[14 + arm], "unexpected argument bytes");
                std::printf("BIND %u %u %u %s\n", arm, grid, threads, image.c_str());
                validation += image;
                packets[arm] = current;
            }
            require(current.sameLaunch(packets[arm]) && current.bytes == packets[arm].bytes, "unstable packet");
            if(arm)
                require(current.sameLaunch(packets[0])
                            && std::equal(current.bytes.begin(), current.bytes.begin() + 6, packets[0].bytes.begin())
                            && std::equal(current.bytes.begin() + 8, current.bytes.end(), packets[0].bytes.begin() + 8),
                        "non-stagger difference");
            check(hipMemcpy(actual.data(), result.ptr, bytes, hipMemcpyDeviceToHost));
            check(hipMemsetAsync(result.ptr, 0x55, bytes, stream));
            packets[arm].replay();
            check(hipStreamSynchronize(stream));
            check(hipMemcpy(replay.data(), result.ptr, bytes, hipMemcpyDeviceToHost));
            require(actual == replay, "nonidentical replay");
            size_t differences = 0, nonzero = 0;
            for(size_t pos = 0; pos < elements; ++pos)
            {
                auto bits = actual[pos];
                auto mask = bf16 ? 0x7f80 : 0x7c00;
                require((bits & mask) != mask, "nonfinite output");
                nonzero += (bits & 0x7fff) != 0;
                if(pattern == "exact")
                {
                    unsigned wide = unsigned(bits) << 16;
                    float full;
                    Half half;
                    std::memcpy(&full, &wide, sizeof(full));
                    std::memcpy(&half, &bits, sizeof(half));
                    require((bf16 ? full : float(half)) == depth * alpha, "exact output");
                }
                if(pattern == "rows")
                    differences += bits != actual[pos / rows * rows];
                if(pattern == "cols")
                    differences += bits != actual[pos % rows];
            }
            auto hash = digest(actual.data(), bytes);
            std::printf("GATE %s %u %zu %zu %s\n", pattern.c_str(), arm, differences, nonzero, hash.c_str());
            validation += hash;
            require(nonzero && (!measure || !differences || (arm == 0 && pattern == "cols")
                                || (arm == 2 && pattern == "rows")),
                    "empty result or lost timing gate");
        }
    }
    auto identity = digest(validation.data(), validation.size());
    std::printf("IDENTITY %s\n", identity.c_str());
    if(measure)
    {
        require(prior == identity, "gate drift");
        timeBlocks(packets, calls);
    }
    check(hipblasLtMatmulPreferenceDestroy(pref));
    for(auto desc : descriptor)
        check(hipblasLtMatmulDescDestroy(desc));
    for(auto matrix : {left, right, output})
        check(hipblasLtMatrixLayoutDestroy(matrix));
    check(hipblasLtDestroy(handle));
    check(hipStreamDestroy(stream));
    std::printf("END\n");
}
