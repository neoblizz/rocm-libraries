#include <Tensile/AMDGPU.hpp>
#include <Tensile/ContractionSolution.hpp>

#include <cstring>
#include <iostream>
#include <stdexcept>
#include <vector>

using namespace TensileLite;

template <typename Value>
Value argument(KernelArguments const& args, std::string const& name)
{
    auto iter = KernelArguments::const_iterator(args, name);
    if(iter == args.end())
        throw std::runtime_error("missing " + name);
    auto [bytes, size] = *iter;
    if(size != sizeof(Value))
        throw std::runtime_error("wrong width for " + name);
    Value result;
    std::memcpy(&result, bytes, size);
    return result;
}

void reductions(ContractionSolution& solution, ContractionProblemGemm const& problem,
                AMDGPU const& device)
{
    solution.kernelName = "fixture";
    solution.kernelArgsLog = true;
    float left{}, right{}, initial{}, output{}, workspace{};
    uint32_t flag{};
    ContractionInputs inputs(&left, &right, &initial, &output, 1.0f, 0.0f);
    inputs.ws = &workspace;
    for(unsigned accumulation : {2, 3})
    {
        solution.sizeMapping.globalAccumulation = accumulation;
        for(bool present : {false, true})
        {
            inputs.Synchronizer = present ? &flag : nullptr;
            auto calls = solution.solve(problem, inputs, device);
            auto const& main = calls.at(0).args;
            bool hasSync = KernelArguments::const_iterator(main, "Synchronizer") != main.end();
            if(hasSync && argument<void const*>(main, "Synchronizer") != inputs.Synchronizer)
                throw std::runtime_error("wrong synchronizer");
            auto helperSplit = calls.size() > 1 ? argument<uint32_t>(calls.at(1).args, "gsu") : 0;
            std::cout << "solve " << accumulation << ' ' << present << ' ' << calls.size() << ' '
                      << argument<uint32_t>(main, "internalArgs") << ' ' << hasSync << ' '
                      << helperSplit << '\n';
        }
    }
}

void obstacles(ContractionSolution& solution, ContractionProblemGemm problem, AMDGPU const& device)
{
    problem.setGroupedGemm(true);
    auto& sizes = solution.sizeMapping;
    auto& info = solution.problemType;
    sizes.tileProcessingStrategy = TileProcessingStrategy::StreamK;
    sizes.globalAccumulation = 4;
    auto check = [&] {
        uniformSummationOrderSelectionTallyReset();
        bool accepted = solution.uniformSummationOrderSupported(problem, device);
        size_t examined{}, refused{};
        auto reason = uniformSummationOrderSelectionTallyReport(examined, refused);
        if(accepted || examined != 1 || refused != 1)
            throw std::runtime_error("expected a Stream-K refusal");
        std::cout << "obstacle " << reason << '\n';
    };
    sizes.streamKAtomic = 1;
    check();
    sizes.streamKAtomic = 0;
    info.useInitialStridesCD = true;
    check();
    info.useInitialStridesCD = false;
    for(unsigned packed : {1, 2})
    {
        sizes.packBatchDims = packed;
        check();
    }
    sizes.packBatchDims = 0;
    sizes.workGroupSize.z = 2;
    sizes.LocalSplitU = 1;
    check();
    sizes.workGroupSize.z = 1;
    info.mxBlockA = 16;
    info.mxScaleFormat = 0;
    check();
    info.mxScaleFormat = 1;
    check();
    info.mxBlockA = 32;
    check();
    info.mxBlockA = 0;
    check();
}

int main()
{
    AMDGPU device(AMDGPU::Processor::gfx1250, 256, "gfx1250");
    device.fixedStaggerUMapping     = 1;
    device.fixedStaggerU            = 16;
    device.fixedStaggerUStrideShift = 2;
    auto type = rocisa::DataType::Float;
    auto problem = ContractionProblemGemm::GEMM_Strides(false, false, type, type, type, type,
                                                        1024, 128, 4096, 1, 1024, 4194304,
                                                        4096, 524288, 1024, 131072, 1024, 131072, 0.0);
    problem.setComputeInputTypeA(type);
    problem.setComputeInputTypeB(type);
    problem.setAlphaType(type);
    problem.setBetaType(type);
    ContractionSolution solution;
    auto& sizes = solution.sizeMapping;
    sizes.macroTile = TensileLite::dim3(64, 64, 1);
    sizes.threadTile = TensileLite::dim3(1, 1, 1);
    sizes.workGroupSize = TensileLite::dim3(256, 1, 1);
    sizes.depthU = 32;
    sizes.matrixInstruction = {16, 16, 4, 1};
    sizes.workspaceSizePerElemC = sizeof(float);
    sizes.workGroupMapping = 8;
    sizes.workGroupMappingXCC = 1;
    sizes.workGroupMappingXCCGroup = 1;
    sizes.CUOccupancy = 1;
    solution.internalArgsSupport.version = 3;
    auto& info = solution.problemType;
    info.aType = info.bType = info.cType = info.dType = type;
    info.computeInputTypeA = info.computeInputTypeB = type;

    for(unsigned split : {1, 4})
    {
        sizes.globalSplitU = split;
        sizes.globalSplitUCoalesced = sizes.globalSplitUWorkGroupMappingRoundRobin = split > 1;
        for(unsigned mode : {0, 1, 2})
        {
            problem.setParams().setUniformSummationOrder(mode);
            auto [mapping, count, shift] = solution.calculateAutoStaggerU(problem, &device, 0, 8);
            uint32_t first = 0, second = 0;
            solution.calculateInternalArgs<false>(first, second, &device, problem.getParams(),
                                                  8, 1, 0, 0, mapping, count, shift, split, {});
            std::cout << "packet " << split << ' ' << mode << ' ' << first << ' ' << second;
            for(unsigned accumulation : {0, 1, 2, 3, 4})
            {
                sizes.globalAccumulation = accumulation;
                std::cout << ' ' << solution.uniformSummationOrderSupported(problem, device);
            }
            std::cout << '\n';
        }
    }
    auto strict = problem;
    strict.setParams().setUniformSummationOrder(1);
    reductions(solution, strict, device);
    sizes.globalSplitU = 1;
    sizes.globalAccumulation = 2;
    auto off = problem;
    off.setParams().setUniformSummationOrder(0);
    auto column = problem;
    column.setParams().setUniformSummationOrder(2);
    for(auto const& pair : {std::vector{off, column}, std::vector{column, off},
                            std::vector{strict, column}, std::vector{column, strict}})
    {
        auto [mapping, count, shift] = solution.calculateGroupedAutoStaggerU(pair, &device, 8);
        std::cout << "group " << mapping << ' ' << count << ' ' << shift << '\n';
    }
    solution.customKernel.name = "fixture";
    solution.customKernel.generated = false;
    for(bool declares : {false, true})
        for(size_t compiled : {0, 16})
        {
            solution.customKernel.uniformSummationOrder = declares;
            sizes.staggerU = compiled;
            std::cout << "custom " << declares << ' ' << compiled << ' '
                      << solution.uniformSummationOrderSupported(strict, device) << '\n';
        }
    solution.customKernel.name.clear();
    obstacles(solution, strict, device);
}
