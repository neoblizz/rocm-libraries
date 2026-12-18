// Usage: HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES='' ./pack TABLE.dat.zlib < cases.txt
#include <Tensile/AMDGPU.hpp>
#include <Tensile/ContractionProblemPredicates.hpp>
#include <Tensile/ContractionSolution.hpp>
#include <Tensile/MasterSolutionLibrary.hpp>
#include <Tensile/SolutionLibrary.hpp>
#include <Tensile/hip/HipHardware.hpp>
#include <openssl/sha.h>

#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <sstream>
#include <stdexcept>

using namespace TensileLite;
using GemmProblem = ContractionProblemGemm;
using Library = SolutionLibrary<GemmProblem, ContractionSolution>;
using Data = rocisa::DataType;

static std::string hexBytes(const void* source, size_t count)
{
    auto bytes = static_cast<const unsigned char*>(source);
    std::string result;
    for(size_t offset = 0; offset < count; ++offset)
    {
        char digits[3];
        std::snprintf(digits, sizeof(digits), "%02x", unsigned(bytes[offset]));
        result += digits;
    }
    return result;
}

static std::string digest(const std::string& name)
{
    unsigned char hash[SHA256_DIGEST_LENGTH];
    SHA256(reinterpret_cast<const unsigned char*>(name.data()), name.size(), hash);
    return hexBytes(hash, sizeof(hash));
}

static void bindDirectory(std::shared_ptr<Library> library, size_t units)
{
    using Xcc = Predicates::Contraction::WorkgroupMappingXCCCheck;
    auto master = std::dynamic_pointer_cast<MasterSolutionLibrary<GemmProblem, ContractionSolution>>(library);
    if(!master || master->solutions.empty())
        throw std::runtime_error("no predicate directory");
    for(auto const& [index, candidate] : master->solutions)
    {
        auto conjunction = std::dynamic_pointer_cast<Predicates::And<GemmProblem>>(candidate->problemPredicate);
        if(!conjunction || conjunction->value.empty())
            throw std::runtime_error("not a predicate conjunction");
        for(auto& test : conjunction->value)
            if(auto xcc = std::dynamic_pointer_cast<Xcc>(test))
                test = std::make_shared<Xcc>(xcc->value, units);
    }
}

static std::string endpoint(Library& library, const ContractionSolution& solution,
                            TensileLite::hip::HipAMDGPU& device, size_t rows, size_t cols, size_t depth,
                            size_t budget)
{
    const auto& abi = solution.problemType;
    const auto input = abi.aType;
    const auto output = abi.dType;
    const auto compute = abi.computeType;
    const bool wide = compute == Data::Double;
    if(input != abi.bType || input != output || output != abi.cType || abi.useGradient || abi.useE
       || !abi.useScaleAB.empty() || abi.useScaleCD || abi.groupedGemm || !abi.stridedBatched
       || (wide && (input != Data::Double || abi.useBias || abi.useScaleAlphaVec))
       || (!wide && (compute != Data::Float || (input != Data::BFloat16 && input != Data::Float))))
        throw std::runtime_error("ABI");
    auto problem = GemmProblem::GEMM_Strides(abi.transA, abi.transB, input, input, output, output,
                                         rows, cols, depth, 1, abi.transA ? depth : rows, rows * depth,
                                         abi.transB ? cols : depth, cols * depth, rows, rows * cols,
                                         rows, rows * cols, 0.0);
    problem.setComputeInputTypeA(input);
    problem.setComputeInputTypeB(input);
    problem.setAlphaType(compute);
    problem.setBetaType(compute);
    problem.setHighPrecisionAccumulate(input == Data::BFloat16);
    problem.setUseDeviceUserArguments(false);
    problem.setStridedBatched(true);
    problem.setCEqualsD(true);
    problem.setActivationType(ActivationType::None);
    problem.setActivationComputeType(compute);
    problem.setUseScaleAlphaVec(0);
    problem.setScaleAlphaVec(compute, rows);
    problem.setUseGradient(false);
    problem.setWorkspaceSize(budget);
    auto& params = problem.setParams();
    params.setUniformSummationOrder(1);
    params.setSmCountTarget(0);
    params.setGSU(0);
    params.setStreamKTileSchedulingMode(0);
    const bool hardware = (*solution.hardwarePredicate)(device);
    const bool initial = (*solution.problemPredicate)(problem);
    auto top = library.findTopSolutions(problem, device, 1);
    int picked = top.empty() ? -1 : top.front()->index;
    const bool final = (*solution.problemPredicate)(problem);
    Task task(device, problem, solution);
    const bool software = softwarePredicate(SolutionLibrarySearchType::DEFAULT, task, device,
                                             solution, problem);
    const bool uso = solution.uniformSummationOrderSupported(problem, device);
    const bool queue = solution.streamKDynamicQueueSupported(problem, device);
    std::ostringstream outputLine;
    outputLine << picked << ' ' << hardware << initial << final << software << uso << queue;
    if(!initial || !final)
    {
        auto tests = std::dynamic_pointer_cast<Predicates::And<GemmProblem>>(solution.problemPredicate);
        for(const auto& test : tests->value)
            if(!(*test)(problem))
                outputLine << ':' << test->type();
    }
    if(picked != solution.index || top.front()->solutionUid != solution.solutionUid
       || top.front()->kernelName != solution.kernelName || !hardware || !initial || !final
       || !software || !uso || !queue)
        return outputLine.str() + " REFUSED";
    const auto natural = solution.calculateAutoGSU(problem, &device);
    const auto launch = solution.resolvePersistentSettings(problem, device);
    const auto required = solution.requiredWorkspaceSize(problem, device);
    if(natural || launch.dynamicSplit.has_value() || required != launch.workspaceBytes || required > budget)
        return outputLine.str() + " UNRESOLVED";
    ContractionInputs inputs{};
    if(wide)
    {
        inputs.alpha = 1.0;
        inputs.beta = 0.0;
        inputs.activationArgs = {0.0, 0.0};
    }
    else
    {
        inputs.alpha = 1.0f;
        inputs.beta = 0.0f;
        inputs.activationArgs = {0.0f, 0.0f};
    }
    inputs.a = reinterpret_cast<void*>(1);
    inputs.b = reinterpret_cast<void*>(2);
    inputs.c = inputs.d = reinterpret_cast<void*>(3);
    inputs.ws = budget ? reinterpret_cast<void*>(4) : nullptr;
    inputs.workspaceSize = budget;
    inputs.Synchronizer = reinterpret_cast<void*>(6);
    const auto calls = solution.solve(problem, inputs, device);
    if(calls.empty() || calls.front().kernelName != solution.kernelName)
        return outputLine.str() + " MAIN_CHANGED";
    outputLine << " OK " << solution.solutionUid << ' ' << natural << ' ' << required << ' '
               << launch.grid << ' ' << (launch.reduction == origami::reduction_t::tree ? "tree" :
                                        launch.reduction == origami::reduction_t::parallel ? "parallel" : "other")
               << ' ' << calls.size();
    for(const auto& call : calls)
        outputLine << ' ' << call.numWorkGroups.x << ' ' << call.numWorkGroups.y << ' ' << call.numWorkGroups.z
                   << ' ' << call.workGroupSize.x << ' ' << call.workGroupSize.y << ' ' << call.workGroupSize.z
                   << ' ' << digest(call.kernelName) << ' ' << hexBytes(call.args.data(), call.args.size());
    return outputLine.str();
}

int main(int argc, char** argv)
{
    if(argc != 2 || !std::getenv("HIP_VISIBLE_DEVICES") || std::string(std::getenv("HIP_VISIBLE_DEVICES")) != "-1"
       || !std::getenv("ROCR_VISIBLE_DEVICES") || std::string(std::getenv("ROCR_VISIBLE_DEVICES")) != "")
        return 2;
    using Row = origami::hardware_t;
    TensileLite::hip::HipAMDGPU device{};
    static_cast<AMDGPU&>(device) = AMDGPU(AMDGPU::Processor::gfx942, 304, "gfx942");
    std::snprintf(device.properties.gcnArchName, sizeof(device.properties.gcnArchName), "gfx942");
    device.properties.multiProcessorCount = 304;
    device.analyticalHardware = std::make_shared<Row>(Row::get_hardware_for_arch(
        Row::architecture_t::gfx942, 304, 65536, 524288, 4194304, 2100000));
    if(device.deviceId != -1 || device.analyticalHardware->N_CU != 304 || device.analyticalHardware->NUM_XCD != 8
       || device.skTiles != -1 || device.skSplit != -1 || device.persistentDynamicGrid != 6
       || device.persistentFixedGrid || device.persistentMaxCUs || device.persistentGridMultiplier > 1)
        return 3;
    auto library = LoadLibraryFile<GemmProblem, ContractionSolution>(argv[1]);
    bindDirectory(library, device.computeUnitCount);
    int index;
    uint64_t uid;
    size_t rows, cols, depth, count = 0;
    std::string id, symbol;
    while(std::cin >> id >> index >> uid >> symbol >> rows >> cols >> depth)
    {
        auto solution = library->getSolutionByIndex(device, index);
        if(!solution || solution->index != index || solution->solutionUid != uid
           || digest(solution->kernelName) != symbol || !solution->sizeMapping.hasStaticAssignment()
           || !solution->sizeMapping.isStreamK() || solution->sizeMapping.globalSplitU != 0
           || solution->internalArgsSupport.gsu)
            return 4;
        ++count;
        for(const auto arm : {"S", "T"})
        {
            std::cout << id << ' ' << arm << ' ';
            try
            {
                std::cout << endpoint(*library, *solution, device, rows, cols, depth, *arm == 'S' ? 256ULL << 20 : 0);
            }
            catch(const std::exception& error)
            {
                std::cerr << id << ' ' << arm << ' ' << error.what() << '\n';
                std::cout << "-1 ------ EXCEPTION";
            }
            std::cout << '\n';
        }
    }
    return std::cin.eof() && count ? 0 : 5;
}
