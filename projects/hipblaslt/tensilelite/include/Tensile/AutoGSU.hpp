// Copyright Advanced Micro Devices, Inc., or its affiliates.
// SPDX-License-Identifier: MIT

#pragma once

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <optional>
#include <utility>

namespace TensileLite
{
    // A grouped reduction has one private slot per problem. An ordinary GEMM
    // may use the entire allocation. Keep these bounds in sync with the handle.
    constexpr uint32_t GsuSynchronizerElements  = 409600;
    constexpr uint32_t SynchronizerGroupedSlots = 16;

    namespace AutoGSU
    {
        struct Problem
        {
            uint32_t rows, columns, batch, reduction;
            bool     grouped   = false;
            int      groupSize = 0;
        };

        struct Kernel
        {
            uint32_t              tileRows, tileColumns, depthU, threads;
            std::optional<size_t> synchronizerSizePerWG;
        };

        // The runtime counts workgroups in size_t but computes its final grid
        // limit in uint32_t. Preserve both arithmetic widths.
        template <typename Size>
        inline Size tileCount(Size rows, Size columns, Size tileRows, Size tileColumns)
        {
            return ((rows + (tileRows - 1)) / tileRows)
                   * ((columns + (tileColumns - 1)) / tileColumns);
        }

        inline uint32_t workGroupCount(size_t rows,
                                       size_t columns,
                                       size_t batch,
                                       size_t tileRows,
                                       size_t tileColumns,
                                       bool   transposeC01)
        {
            if(transposeC01)
                std::swap(rows, columns);
            return tileCount(rows, columns, tileRows, tileColumns) * batch;
        }

        // The synchronizer uses the problem's untransposed tile count. Compute
        // it only when a multi-buffer reduction can actually split the work.
        template <typename CountTiles>
        inline uint32_t calculate(Problem const& problem,
                                  Kernel const&  kernel,
                                  uint32_t       computeUnits,
                                  uint32_t       workGroups,
                                  CountTiles     countSynchronizerTiles)
        {
            if(workGroups == 0)
                return 1;

            // The first division deliberately rounds to float before division by three.
            float const loops = static_cast<float>(problem.reduction) / kernel.depthU;
            uint32_t    split
                = std::min(computeUnits / workGroups, static_cast<uint32_t>(loops / 3.0));
            if(split <= 1)
                return 1;

            constexpr uint32_t maxWorkGroups = 16777216;
            float const        rows = std::ceil(static_cast<float>(problem.rows) / kernel.tileRows);
            float const        columns
                = std::ceil(static_cast<float>(problem.columns) / kernel.tileColumns);
            split = std::min(split,
                             static_cast<uint32_t>(maxWorkGroups / rows / columns / problem.batch));
            if(split > 1)
                split = std::min(split, static_cast<uint32_t>(std::ceil(loops)));

            if(split > 1 && kernel.synchronizerSizePerWG)
            {
                uint32_t const usage
                    = *kernel.synchronizerSizePerWG * countSynchronizerTiles() * problem.batch;
                if(problem.grouped
                   && static_cast<uint32_t>(problem.groupSize) > SynchronizerGroupedSlots)
                    return 1;
                auto const slots = problem.grouped ? 1u : SynchronizerGroupedSlots;
                if(usage > GsuSynchronizerElements * slots)
                    return 1;
            }

            uint32_t const tiles
                = tileCount(problem.rows, problem.columns, kernel.tileRows, kernel.tileColumns)
                  * problem.batch;
            auto const gridLimit = (std::numeric_limits<uint32_t>::max() / kernel.threads) / tiles;
            return std::max(1u, std::min(split, gridLimit));
        }
    }
}
