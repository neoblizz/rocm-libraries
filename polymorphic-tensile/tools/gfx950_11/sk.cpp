// Usage: ./pack . <inputs.txt (masked compute only, see build.sh)
#include <Tensile/ContractionSolution.hpp>
#include <Tensile/SolutionLibrary.hpp>
#include <Tensile/Tensile.hpp>
#include <Tensile/hip/HipHardware.hpp>
#include <openssl/sha.h>

#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <stdexcept>

using namespace TensileLite;

static std::string hexBytes(const void* data, size_t count)
{
    const auto* bytes = static_cast<const unsigned char*>(data);
    std::string result;
    for(size_t offset = 0; offset < count; ++offset)
    {
        char digits[3];
        std::snprintf(digits, sizeof(digits), "%02x", unsigned(bytes[offset]));
        result += digits;
    }
    return result;
}

static std::string hashName(const std::string& name)
{
    unsigned char digest[SHA256_DIGEST_LENGTH];
    SHA256(reinterpret_cast<const unsigned char*>(name.data()), name.size(), digest);
    return hexBytes(digest, sizeof(digest));
}

int main(int argc, char** argv)
{
    if(argc != 2 || !std::getenv("PT_CPU_ONLY") || std::string(std::getenv("PT_CPU_ONLY")) != "1"
       || !std::getenv("HIP_VISIBLE_DEVICES") || std::string(std::getenv("HIP_VISIBLE_DEVICES")) != "-1"
       || !std::getenv("ROCR_VISIBLE_DEVICES") || std::string(std::getenv("ROCR_VISIBLE_DEVICES")) != "")
        return 2;
    using Problem = ContractionProblemGemm;
    using Library = SolutionLibrary<Problem, ContractionSolution>;
    using HardwareRow = origami::hardware_t;
    TensileLite::hip::HipAMDGPU device{};
    static_cast<AMDGPU&>(device) = AMDGPU(AMDGPU::Processor::gfx950, 256, "gfx950", 0x75a3);
    std::snprintf(device.properties.gcnArchName, sizeof(device.properties.gcnArchName), "gfx950");
    device.properties.multiProcessorCount = 256;
    device.analyticalHardware = std::make_shared<HardwareRow>(HardwareRow::get_hardware_for_arch(
        HardwareRow::architecture_t::gfx950, 256, 163840, 524288, 4194304, 2400000, 0x75a3));
    if(device.deviceId != -1 || device.pciChipId() != 0x75a3 || device.analyticalHardware->N_CU != 256
       || device.analyticalHardware->NUM_XCD != 8 || device.skTiles != -1 || device.skSplit != -1
       || device.persistentDynamicGrid != 6 || device.persistentFixedGrid || device.persistentMaxCUs)
        return 3;
    std::shared_ptr<Library> library;
    int logic, index;
    uint64_t uid;
    unsigned depth;
    std::string prefix, expected, arm;
    unsigned rowsRead = 0;
    while(std::cin >> logic >> prefix >> depth >> index >> uid >> expected >> arm)
    {
        if(!library)
            library = LoadLibraryFile<Problem, ContractionSolution>(
                std::string(argv[1]) + "/PlainI8/" + prefix + ".dat.zlib");
        if(!library || (arm != "ample" && arm != "zero" && arm != "queue")
           || !((logic == 37 && depth == 128) || (logic == 49 && depth == 8192)))
            return 4;
        const auto solution = library->getSolutionByIndex(device, index);
        if(!solution || solution->index != index || solution->solutionUid != uid
           || hashName(solution->kernelName) != expected || !solution->sizeMapping.hasHybridAssignment()
           || solution->sizeMapping.globalSplitU != 0 || solution->internalArgsSupport.gsu)
            return 5;
        constexpr auto inputType = rocisa::DataType::Int8;
        constexpr auto outputType = rocisa::DataType::Int32;
        const auto& abi = solution->problemType;
        if(abi.transA || !abi.transB || abi.aType != inputType || abi.bType != inputType
           || abi.cType != outputType || abi.dType != outputType || abi.computeType != outputType
           || abi.useGradient || abi.useE || abi.useBias || abi.useScaleAlphaVec || !abi.useScaleAB.empty()
           || abi.useScaleCD || abi.groupedGemm || !abi.stridedBatched)
            return 6;
        ++rowsRead;
        try
        {
            const size_t budget = arm == "zero" ? 0 : 256ULL << 20;
            auto problem = Problem::GEMM_Strides(false, true, inputType, inputType, outputType, outputType,
                                                 128, 128, depth, 1, 128, 128 * depth, 128, 128 * depth,
                                                 128, 128 * 128, 128, 128 * 128, 0.0);
            problem.setComputeInputTypeA(inputType);
            problem.setComputeInputTypeB(inputType);
            problem.setAlphaType(outputType);
            problem.setBetaType(outputType);
            problem.setHighPrecisionAccumulate(true);
            problem.setWorkspaceSize(budget);
            auto& params = problem.setParams();
            params.setUniformSummationOrder(1);
            params.setSmCountTarget(0);
            params.setGSU(0);
            params.setStreamKTileSchedulingMode(arm == "queue" ? 1 : 0);
            const auto natural = solution->calculateAutoGSU(problem, &device);
            const auto launch = solution->resolvePersistentSettings(problem, device);
            const size_t required = solution->requiredWorkspaceSize(problem, device);
            if(natural || !solution->streamKDynamicQueueSupported(problem, device)
               || !solution->uniformSummationOrderSupported(problem, device))
                throw std::runtime_error("split, queue or USO filter refused");
            if(required != launch.workspaceBytes || required > budget)
                throw std::runtime_error("workspace query disagrees with resolved settings");
            ContractionInputs inputs{};
            inputs.alpha = int32_t{1};
            inputs.beta = int32_t{0};
            inputs.activationArgs = {int32_t{0}, int32_t{0}};
            inputs.a = reinterpret_cast<void*>(1);
            inputs.b = reinterpret_cast<void*>(2);
            inputs.c = inputs.d = reinterpret_cast<void*>(3);
            inputs.ws = budget ? reinterpret_cast<void*>(4) : nullptr;
            inputs.workspaceSize = budget;
            inputs.Synchronizer = reinterpret_cast<void*>(6);
            const auto calls = solution->solve(problem, inputs, device);
            if(calls.empty() || calls.front().kernelName != solution->kernelName)
                throw std::runtime_error("solve did not preserve the main");
            std::cout << logic << ' ' << arm << " OK " << uid << ' ' << natural << ' ' << required << ' '
                      << launch.grid << ' ' << launch.dynamicSplit.has_value() << ' '
                      << (launch.reduction == origami::reduction_t::tree ? "tree" :
                          launch.reduction == origami::reduction_t::parallel ? "parallel" : "other")
                      << ' ' << calls.size();
            for(const auto& call : calls)
                std::cout << ' ' << call.numWorkGroups.x << ' ' << call.numWorkGroups.y << ' '
                          << call.numWorkGroups.z << ' ' << call.workGroupSize.x << ' '
                          << hashName(call.kernelName) << ' ' << hexBytes(call.args.data(), call.args.size());
            std::cout << '\n';
        }
        catch(const std::exception& error)
        {
            std::cerr << "CPU refusal: " << logic << ' ' << arm << ": " << error.what() << '\n';
            std::cout << logic << ' ' << arm << " REFUSED\n";
        }
    }
    return std::cin.eof() && rowsRead == 6 ? 0 : 7;
}
