// Usage: tools/cover11/cpu.sh tools/cov12/ranked.sh; then via python3 -B -m cov12.freesize
#include "directory.inc"

static Data type(const std::string& code)
{
    if(code == "f8n")
        return Data::Float8_fnuz;
    if(code == "bf16")
        return Data::BFloat16;
    if(code == "f16")
        return Data::Half;
    if(code == "f32")
        return Data::Float;
    throw std::runtime_error("unknown storage");
}

static GemmProblem query(std::string left, std::string right, std::string dest, std::string layout,
                         bool bias, bool scaled, bool cd, size_t rows, size_t cols, size_t depth)
{
    auto inputA = type(left), inputB = type(right), output = type(dest);
    bool transA = layout.at(0) == 'T', transB = layout.at(1) == 'T';
    auto problem = GemmProblem::GEMM_Strides(transA, transB, inputA, inputB, output, output, rows, cols, depth, 1,
                                             transA ? depth : rows, rows * depth, transB ? cols : depth, cols * depth,
                                             rows, rows * cols, rows, rows * cols, 0.0);
    problem.setComputeInputTypeA(inputA == inputB ? inputA : Data::Half);
    problem.setComputeInputTypeB(inputA == inputB ? inputB : Data::Half);
    problem.setAlphaType(Data::Float);
    problem.setBetaType(Data::Float);
    problem.setHighPrecisionAccumulate(true);
    problem.setUseDeviceUserArguments(false);
    problem.setStridedBatched(true);
    problem.setCEqualsD(true);
    problem.setActivationType(ActivationType::None);
    problem.setActivationComputeType(Data::Float);
    problem.setUseScaleAlphaVec(0);
    problem.setScaleAlphaVec(Data::Float, rows);
    problem.setUseGradient(false);
    problem.setUseScaleAB(scaled ? "Scalar" : "");
    problem.setUseScaleCD(cd);
    if(scaled)
    {
        problem.setScaleA(Data::Float, 1);
        problem.setScaleB(Data::Float, 1);
    }
    if(cd)
    {
        problem.setScaleC(Data::Float);
        problem.setScaleD(Data::Float);
    }
    if(bias)
    {
        problem.setUseBias(1);
        problem.setBias(Data::Float, rows, 0);
    }
    problem.setWorkspaceSize(256ULL << 20);
    problem.setParams().setUniformSummationOrder(1);
    problem.setParams().setSmCountTarget(0);
    problem.setParams().setGSU(0);
    problem.setParams().setStreamKTileSchedulingMode(0);
    return problem;
}

int main(int argc, char** argv)
{
    if(argc != 2 || !std::getenv("HIP_VISIBLE_DEVICES") || std::string(std::getenv("HIP_VISIBLE_DEVICES")) != "-1"
       || !std::getenv("ROCR_VISIBLE_DEVICES") || std::string(std::getenv("ROCR_VISIBLE_DEVICES")) != "")
        return 2;
#include "device.inc"
    auto library = LoadLibraryFile<GemmProblem, ContractionSolution>(argv[1]);
    auto master = std::dynamic_pointer_cast<MasterSolutionLibrary<GemmProblem, ContractionSolution>>(library);
    if(!master || !master->initLibraryMapping(argv[1]))
        throw std::runtime_error("missing master");
    master->materializeAllSolutions();
    bindDirectory(library, device.computeUnitCount);
    std::string id, left, right, dest, layout;
    bool bias, scaled, cd;
    size_t rows, cols, depth;
    while(std::cin >> id >> left >> right >> dest >> layout >> bias >> scaled >> cd >> rows >> cols >> depth)
    {
        auto problem = query(left, right, dest, layout, bias, scaled, cd, rows, cols, depth);
        auto top = library->findTopSolutions(problem, device, 1);
        if(top.empty())
        {
            std::cout << id << " EMPTY" << std::endl;
            continue;
        }
        const auto& solution = *top.front();
        Task task(device, problem, solution);
        if(top.size() != 1 || !(*solution.hardwarePredicate)(device) || !(*solution.problemPredicate)(problem)
           || !softwarePredicate(SolutionLibrarySearchType::DEFAULT, task, device, solution, problem)
           || !solution.uniformSummationOrderSupported(problem, device)
           || !solution.streamKDynamicQueueSupported(problem, device)
           || solution.requiredWorkspaceSize(problem, device) > problem.workspaceSize())
            throw std::runtime_error("unchecked ranked witness");
        ContractionInputs inputs{};
        inputs.alpha = 1.0f;
        inputs.beta = 0.0f;
        inputs.a = reinterpret_cast<void*>(1);
        inputs.b = reinterpret_cast<void*>(2);
        inputs.c = inputs.d = reinterpret_cast<void*>(3);
        inputs.ws = reinterpret_cast<void*>(4);
        inputs.workspaceSize = problem.workspaceSize();
        if(bias)
            inputs.bias = reinterpret_cast<void*>(5);
        inputs.Synchronizer = reinterpret_cast<void*>(6);
        if(scaled)
        {
            inputs.scaleA = reinterpret_cast<void*>(7);
            inputs.scaleB = reinterpret_cast<void*>(8);
        }
        if(cd)
        {
            inputs.scaleC = reinterpret_cast<void*>(9);
            inputs.scaleD = reinterpret_cast<void*>(10);
        }
        inputs.activationArgs = {0.0f, 0.0f};
        auto calls = solution.solve(problem, inputs, device);
        if(calls.empty() || calls.front().kernelName != solution.kernelName)
            throw std::runtime_error("missing ranked main");
        std::ostringstream packet;
        for(const auto& call : calls)
            packet << call.numWorkGroups.x << ' ' << call.numWorkGroups.y << ' ' << call.numWorkGroups.z
                   << ' ' << call.workGroupSize.x << ' ' << call.workGroupSize.y << ' ' << call.workGroupSize.z
                   << ' ' << hexBytes(call.args.data(), call.args.size()) << '\n';
        std::cout << id << " RANKED " << solution.index << ' ' << solution.solutionUid << ' '
                  << solution.calculateAutoGSU(problem, &device) << ' ' << solution.requiredWorkspaceSize(problem, device)
                  << ' ' << calls.size() << ' ' << digest(packet.str()) << std::endl;
    }
    return std::cin.eof() ? 0 : 4;
}
