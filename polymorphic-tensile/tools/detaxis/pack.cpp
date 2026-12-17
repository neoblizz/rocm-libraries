// Usage: HIP_VISIBLE_DEVICES=-1 ./pack DEVICE_ROOT axis|column < cohort.in
#include <Tensile/AMDGPU.hpp>
#include <Tensile/ContractionSolution.hpp>
#include <Tensile/SolutionLibrary.hpp>
#include <Tensile/Tensile.hpp>
#include <openssl/sha.h>

#include <cstdio>
#include <iostream>
#include <map>
#include <stdexcept>

using namespace TensileLite;

int main(int argc, char** argv)
{
    if(argc != 3)
        return 2;
    using Problem = ContractionProblemGemm;
    using Library = SolutionLibrary<Problem, ContractionSolution>;
    std::map<std::string, std::shared_ptr<Library>> libraries;
    AMDGPU device(AMDGPU::Processor::gfx942, 304, "gfx942");
    std::string id, release, table, layout, dtype, symbol;
    unsigned rows, cols, depth, grid, threads, calls, bias;
    int index;
    uint64_t uid;
    while(std::cin >> id >> release >> table >> rows >> cols >> depth >> layout >> dtype >> index
                   >> uid >> symbol >> grid >> threads >> calls >> bias)
    {
        auto path = std::string(argv[1]) + '/' + release + "/Tensile/library/gfx942/" + table + ".dat.zlib";
        auto& library = libraries[path];
        if(!library)
            library = LoadLibraryFile<Problem, ContractionSolution>(path);
        if(!library)
            throw std::runtime_error("library not loaded");
        auto solution = library->getSolutionByIndex(device, index);
        if(!solution || solution->index != index || solution->solutionUid != uid)
            throw std::runtime_error("solution not bound");
        const auto& name = solution->kernelName;
        unsigned char digest[SHA256_DIGEST_LENGTH];
        SHA256(reinterpret_cast<const unsigned char*>(name.data()), name.size(), digest);
        std::string fingerprint;
        for(unsigned byte : digest)
        {
            char hex[3];
            std::snprintf(hex, sizeof(hex), "%02x", byte);
            fingerprint += hex;
        }
        if(fingerprint != symbol)
            throw std::runtime_error("wrong symbol");
        auto type = dtype == "f16" ? rocisa::DataType::Half : rocisa::DataType::BFloat16;
        bool transA = layout[0] == 'T', transB = layout[1] == 'T';
        auto problem = Problem::GEMM_Strides(transA, transB, type, type, type, type, rows, cols, depth, 1,
                                             transA ? depth : rows, rows * depth, transB ? cols : depth,
                                             cols * depth, rows, rows * cols, rows, rows * cols, 0.0);
        problem.setComputeInputTypeA(type);
        problem.setComputeInputTypeB(type);
        problem.setAlphaType(rocisa::DataType::Float);
        problem.setBetaType(rocisa::DataType::Float);
        problem.setHighPrecisionAccumulate(true);
        problem.setWorkspaceSize(128ULL << 20);
        if(bias)
        {
            problem.setUseBias(1);
            problem.setBias(type, rows, 0);
        }
        ContractionInputs inputs{};
        inputs.alpha = 0x1p-10f;
        inputs.beta = 0.0f;
        inputs.activationArgs = {0.0f, 0.0f};
        int modes = std::string(argv[2]) == "column" ? 3 : 2;
        for(int mode = 0; mode < modes; ++mode)
        {
            problem.setParams().setUniformSummationOrder(mode);
            auto launch = solution->resolvePersistentSettings(problem, device);
            const auto gsu = solution->calculateAutoGSU(problem, &device);
            if(gsu > 1)
                throw std::runtime_error("not a single partition");
            GSUSettings settings{problem.getAccumulation(device, solution->sizeMapping, gsu)};
            auto invocation = solution->generateSingleCall<false>(problem, inputs, device, launch, settings);
            if(invocation.kernelName != name || invocation.numWorkItems.x != grid * threads
               || invocation.numWorkItems.y != 1 || invocation.numWorkItems.z != 1)
                throw std::runtime_error("wrong packed geometry");
            std::printf("PACK %s %d %d %llu %s %u %u ", id.c_str(), mode, index,
                        static_cast<unsigned long long>(uid), fingerprint.c_str(), grid, threads);
            auto bytes = static_cast<const unsigned char*>(invocation.args.data());
            for(size_t offset = 0; offset < invocation.args.size(); ++offset)
                std::printf("%02x", unsigned(bytes[offset]));
            std::puts("");
        }
    }
    return std::cin.eof() && !libraries.empty() ? 0 : 1;
}
