// Copyright Advanced Micro Devices, Inc., or its affiliates.
// SPDX-License-Identifier: MIT

#pragma once

#include "uniform_check.hpp"
#include <hipblaslt/hipblaslt.h>
#include <hipblaslt_benchmark/benchmark_stats.hpp>
#include <iosfwd>
#include <optional>
#include <string>

struct Arguments;

namespace hipblaslt_bench
{
    struct MeasuredSolution
    {
        int32_t             index;
        uint64_t            uid;
        std::string         name;
        std::string         kernelName;
        std::string         launchNames;
        int32_t             splitK;
        int32_t             wgm;
        const TimingResult& timing;
        int32_t             coldIters;
        double              gflops;
        double              gbytes;
    };

    struct Validation
    {
        double              cpuUs;
        double              norm;
        double              atol;
        double              rtol;
        double              maxUlp;
        double              avgUlp;
        UniformCheckResult  uniform;
        int64_t             failures;
        std::optional<bool> relaunchesMatch;
    };

    class JsonOutput
    {
    public:
        explicit JsonOutput(std::ostream& output)
            : m_output(output)
        {
        }

        void begin(const Arguments& arg, const hipDeviceProp_t& device);
        void measured(const Arguments&        arg,
                      const MeasuredSolution& solution,
                      const Validation&       checks);
        void rejectedTuning(const Arguments&               arg,
                            const std::string&             message,
                            std::optional<hipblasStatus_t> status = {});
        void error(const std::string& message, std::optional<hipblasStatus_t> status = {});
        void finish();

    private:
        void writeFailure(const char*                    outcome,
                          const std::string&             message,
                          std::optional<hipblasStatus_t> status);

        std::ostream&                  m_output;
        std::string                    m_problem;
        std::string                    m_device;
        std::string                    m_requested;
        std::string                    m_reason;
        std::optional<hipblasStatus_t> m_status;
        bool                           m_reported = false;
    };

    inline JsonOutput* json_output = nullptr;
}
