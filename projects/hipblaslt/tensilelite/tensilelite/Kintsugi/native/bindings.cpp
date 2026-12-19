// Copyright Advanced Micro Devices, Inc., or its affiliates.
// SPDX-License-Identifier: MIT

#include <Tensile/AutoGSU.hpp>
#include <nanobind/nanobind.h>
#include <nanobind/stl/optional.h>

#include <cstdint>
#include <limits>
#include <optional>
#include <stdexcept>

namespace
{
    // Exact GEMM rows have one free dimension per operand and one batch
    // dimension. Packed and persistent grids need more information than that.
    uint32_t calculate(uint32_t              rows,
                       uint32_t              columns,
                       uint32_t              batch,
                       uint32_t              reduction,
                       uint32_t              tileRows,
                       uint32_t              tileColumns,
                       uint32_t              depthU,
                       uint32_t              threads,
                       uint32_t              computeUnits,
                       std::optional<size_t> synchronizer,
                       bool                  transposeC01)
    {
        namespace Split = TensileLite::AutoGSU;
        if(!tileRows || !tileColumns || !depthU || !threads || !computeUnits)
            throw std::invalid_argument("Launch geometry and CU count must be positive");

        constexpr auto limit = std::numeric_limits<uint32_t>::max();
        if(rows > limit - (tileRows - 1) || columns > limit - (tileColumns - 1))
            throw std::invalid_argument("Rounded tile extent exceeds the launch limit");

        auto const groups
            = Split::workGroupCount(rows, columns, batch, tileRows, tileColumns, transposeC01);
        auto const tiles = Split::tileCount<size_t>(rows, columns, tileRows, tileColumns);
        if(groups && !static_cast<uint32_t>(tiles * batch))
            throw std::invalid_argument("Tile count exceeds the launch limit");
        return Split::calculate({rows, columns, batch, reduction},
                                {tileRows, tileColumns, depthU, threads, synchronizer},
                                computeUnits,
                                groups,
                                [tiles] { return tiles; });
    }
}

NB_MODULE(_tensilelite_gsu, module)
{
    using namespace nanobind::literals;
    module.def("calculate",
               &calculate,
               "rows"_a,
               "columns"_a,
               "batch"_a,
               "reduction"_a,
               "tile_rows"_a,
               "tile_columns"_a,
               "depth_u"_a,
               "threads"_a,
               "compute_units"_a,
               "synchronizer"_a  = nanobind::none(),
               "transpose_c01"_a = false);
}
