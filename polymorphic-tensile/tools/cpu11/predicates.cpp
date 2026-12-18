// Usage: tools/cpu11/predicates.sh --check (CPU only, exact incumbent by index).
#include <Tensile/AMDGPU.hpp>
#include <Tensile/ContractionProblemPredicates.hpp>
#include <Tensile/ContractionSolution.hpp>
#include <Tensile/SolutionLibrary.hpp>
#include <Tensile/Task.hpp>
#include <Tensile/Tensile.hpp>
#include <iostream>
#include <map>
#include <stdexcept>

using namespace TensileLite;
using Gemm = ContractionProblemGemm;
using Library = SolutionLibrary<Gemm, ContractionSolution>;
using Xcc = Predicates::Contraction::WorkgroupMappingXCCCheck;

Gemm makeProblem(unsigned rows, unsigned cols, unsigned depth, const std::string& layout,
                 const std::string& dtype, const std::string& dest) {
    using Type = rocisa::DataType;
    auto input = dtype == "f16" ? Type::Half : Type::BFloat16;
    auto output = dest == "f32" ? Type::Float : input;
    bool transA = layout.at(0) == 'T', transB = layout.at(1) == 'T';
    auto problem =
        Gemm::GEMM_Strides(transA, transB, input, input, output, output, rows, cols, depth, 1,
                           transA ? depth : rows, rows * depth, transB ? cols : depth, cols * depth,
                           rows, rows * cols, rows, rows * cols, 0.0);
    problem.setComputeInputTypeA(input);
    problem.setComputeInputTypeB(input);
    problem.setAlphaType(Type::Float);
    problem.setBetaType(Type::Float);
    problem.setHighPrecisionAccumulate(true);
    problem.setWorkspaceSize(128ULL << 20);
    problem.setStridedBatched(true);
    problem.setGroupedGemm(false);
    problem.setUseDeviceUserArguments(false);
    problem.setActivationComputeType(Type::Float);
    problem.setUseBias(1);
    problem.setBias(Type::Float, rows, 0);
    problem.setParams().setBiasEnum(Type::Float);
    problem.setParams().setUniformSummationOrder(0);
    return problem;
}

int main(int argc, char** argv) {
    if (argc != 2) return 2;
    std::map<std::string, std::shared_ptr<Library>> libraries;
    AMDGPU device(AMDGPU::Processor::gfx1201, 32, "gfx1201");
    std::string key, table, layout, dtype, dest;
    unsigned rows, cols, depth;
    int index;
    while (std::cin >> key >> table >> rows >> cols >> depth >> layout >> dtype >> dest >> index) {
        auto& library = libraries[table];
        if (!library)
            library =
                LoadLibraryFile<Gemm, ContractionSolution>(std::string(argv[1]) + '/' + table);
        if (!library) throw std::runtime_error("missing W release");
        auto solution = library->getSolutionByIndex(device, index);
        if (!solution || solution->index != index) throw std::runtime_error("missing W solution");
        auto tree = std::dynamic_pointer_cast<Predicates::And<Gemm>>(solution->problemPredicate);
        if (!tree) throw std::runtime_error("unexpected predicate composition");
        auto problem = makeProblem(rows, cols, depth, layout, dtype, dest);
        Task task(device, problem, *solution);
        std::cout << key << ' ' << solution->index << ' ' << solution->solutionUid << ' '
                  << solution->kernelName << ' ' << (*solution->hardwarePredicate)(device) << ' '
                  << (*solution->taskPredicate)(task);
        for (const auto& term : tree->value) {
            if (term->type() == Xcc::Type()) {
                auto check = std::dynamic_pointer_cast<Xcc>(term);
                if (!check || check->value != std::array<int, 2>{1, -1})
                    throw std::runtime_error("unproved XCC condition");
                std::cout << " WorkgroupMappingXCCCheck:positive_count";
            } else
                std::cout << ' ' << term->type() << ':' << (*term)(problem);
        }
        std::cout << '\n';
    }
    return std::cin.eof() ? 0 : 1;
}
