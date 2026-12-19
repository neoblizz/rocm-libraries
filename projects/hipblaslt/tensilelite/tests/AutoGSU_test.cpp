// Copyright Advanced Micro Devices, Inc., or its affiliates.
// SPDX-License-Identifier: MIT

#include <gtest/gtest.h>

#include <Tensile/AMDGPU.hpp>
#include <Tensile/ContractionProblem.hpp>
#include <Tensile/ContractionSolution.hpp>

#include <array>
#include <cstdint>

namespace
{
    using namespace TensileLite;

    struct Shape
    {
        uint32_t rows, columns, batches;
    };

    struct Kernel
    {
        uint32_t tileRows, tileColumns, depth, threads;
        uint32_t synchronizer = 0;
        int      groupSize    = 0;
        int      packBatch    = 0;
        bool     alongBatch   = false;
    };

    uint32_t split(Shape shape, Kernel kernel, int computeUnits, uint32_t reduction)
    {
        auto problem = ContractionProblemGemm::GEMM(false,
                                                    false,
                                                    shape.rows,
                                                    shape.columns,
                                                    reduction,
                                                    shape.rows,
                                                    reduction,
                                                    shape.rows,
                                                    1.0,
                                                    false,
                                                    shape.batches);
        problem.setGroupedGemm(kernel.groupSize != 0);
        problem.setGroupedGemmCount(kernel.groupSize);
        AMDGPU              gpu(AMDGPU::Processor::gfx942, computeUnits, "gfx942");
        ContractionSolution solution;
        auto&               mapping   = solution.sizeMapping;
        mapping.macroTile             = TensileLite::dim3(kernel.tileRows, kernel.tileColumns, 1);
        mapping.depthU                = kernel.depth;
        mapping.workGroupSize         = TensileLite::dim3(kernel.threads / 8, 4, 2);
        mapping.globalSplitU          = -1;
        mapping.globalAccumulation    = kernel.synchronizer ? 3 : 0;
        mapping.synchronizerSizePerWG = kernel.synchronizer;
        mapping.packBatchDims         = kernel.packBatch;
        mapping.persistentKernelAlongBatch = kernel.alongBatch;
        return solution.calculateAutoGSU(problem, &gpu);
    }

    TEST(AutoGSU, KnownSplitsAcrossReductionSizes)
    {
        // Each column holds the original launch decision for one reduction size.
        static constexpr std::array reductions
            = {1, 95, 96, 191, 192, 383, 384, 960, 2048, 4096, 8192, 16384, 32768, 65536};
        struct Example
        {
            Shape                                   shape;
            Kernel                                  kernel;
            int                                     computeUnits;
            std::array<uint32_t, reductions.size()> expected;
        };
        constexpr Example examples[] = {
            {{0, 32, 1}, {16, 32, 64, 256}, 304, {1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1}},
            {{16, 32, 1},
             {16, 32, 64, 256},
             304,
             {1, 1, 1, 1, 1, 1, 2, 5, 10, 21, 42, 85, 170, 304}},
            {{17, 32, 1},
             {16, 32, 64, 256},
             304,
             {1, 1, 1, 1, 1, 1, 2, 5, 10, 21, 42, 85, 152, 152}},
            {{17, 33, 1}, {16, 32, 64, 256}, 304, {1, 1, 1, 1, 1, 1, 2, 5, 10, 21, 42, 76, 76, 76}},
            {{64, 1, 5}, {16, 32, 64, 256}, 304, {1, 1, 1, 1, 1, 1, 2, 5, 10, 15, 15, 15, 15, 15}},
            {{65, 1, 5}, {16, 32, 64, 256}, 304, {1, 1, 1, 1, 1, 1, 2, 5, 10, 12, 12, 12, 12, 12}},
            {{1, 33, 2}, {16, 32, 64, 256}, 38, {1, 1, 1, 1, 1, 1, 2, 5, 9, 9, 9, 9, 9, 9}},
            {{48, 384, 3},
             {32, 128, 32, 128},
             228,
             {1, 1, 1, 1, 2, 3, 4, 10, 12, 12, 12, 12, 12, 12}},
            {{256, 256, 8}, {32, 16, 16, 128}, 120, {1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1}},
            {{2, 5888, 1}, {16, 96, 512, 256, 24}, 304, {1, 1, 1, 1, 1, 1, 1, 1, 1, 2, 4, 4, 4, 4}},
            {{8, 11264, 1}, {16, 80, 512, 256}, 304, {1, 1, 1, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2}},
            {{1088, 1, 1}, {32, 16, 256, 256, 8}, 304, {1, 1, 1, 1, 1, 1, 1, 1, 2, 5, 8, 8, 8, 8}},
            {{2944, 8, 1}, {32, 16, 256, 256, 8}, 304, {1, 1, 1, 1, 1, 1, 1, 1, 2, 3, 3, 3, 3, 3}},
        };
        for(auto const& example : examples)
        {
            SCOPED_TRACE(::testing::Message() << example.shape.rows << 'x' << example.shape.columns
                                              << " batch " << example.shape.batches);
            for(size_t column = 0; column < reductions.size(); ++column)
                EXPECT_EQ(
                    split(example.shape, example.kernel, example.computeUnits, reductions[column]),
                    example.expected[column])
                    << "K = " << reductions[column];
        }
    }

    TEST(AutoGSU, BatchPackingChangesTheWorkgroupCount)
    {
        Kernel kernel{16, 32, 64, 256};
        for(auto expected : {9u, 19u, 12u, 12u})
        {
            EXPECT_EQ(split({1, 33, 2}, kernel, 38, 4096), expected) << kernel.packBatch;
            ++kernel.packBatch;
        }
    }

    TEST(AutoGSU, SynchronizerCapacityAndGroupSlots)
    {
        Shape  shape{400, 32, 2};
        Kernel kernel{16, 16, 64, 256, 65536};
        EXPECT_EQ(split(shape, kernel, 304, 4096), 3u);
        EXPECT_EQ(split({401, 32, 2}, kernel, 304, 4096), 1u);
        kernel.alongBatch = true;
        EXPECT_EQ(split(shape, kernel, 304, 4096), 1u);

        kernel = {16, 16, 64, 256, 4096, 16};
        EXPECT_EQ(split(shape, kernel, 304, 4096), 3u);
        ++kernel.synchronizer;
        EXPECT_EQ(split(shape, kernel, 304, 4096), 1u);
        --kernel.synchronizer;
        ++kernel.groupSize;
        EXPECT_EQ(split(shape, kernel, 304, 4096), 1u);
    }

    TEST(AutoGSU, WorkgroupAndGridLimits)
    {
        // A synthetic CU count lets the workgroup and grid limits bind first.
        constexpr int manyUnits = 1 << 30;
        EXPECT_EQ(split({1024, 512, 2}, {1, 1, 16, 64}, manyUnits, 65536), 16u);
        EXPECT_EQ(split({1024, 512, 2}, {1, 1, 16, 1024}, manyUnits, 65536), 3u);
        EXPECT_EQ(split({2048, 2048, 1}, {1, 1, 16, 1024}, manyUnits, 65536), 1u);
        EXPECT_EQ(split({65536, 65536, 1}, {1, 1, 16, 1024}, manyUnits, 65536), 1u);
    }

    TEST(AutoGSU, ReductionRoundsToSinglePrecisionBeforeDivision)
    {
        Shape  shape{16, 32, 1};
        Kernel kernel{16, 32, 65536, 256};
        EXPECT_EQ(split(shape, kernel, 304, 16908286), 85u);
        EXPECT_EQ(split(shape, kernel, 304, 16908287), 86u);
        EXPECT_EQ(split(shape, kernel, 304, 16908288), 86u);
    }
}
