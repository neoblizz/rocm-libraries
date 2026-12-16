#!/usr/bin/env bash
# Usage: codex_review_static.sh [--packets] [release-build] (CPU only; --packets reads the forecast frame)
set -euo pipefail
cd "$(dirname "$0")/../.."
mode=${1:-}
if [[ $mode == --packets ]]; then shift; fi
build=${1:-$HOME/pt-build/gfx1201/release}
host=projects/hipblaslt/tensilelite
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
"${CXX:-/opt/rocm/llvm/bin/amdclang++}" -std=c++20 -D__HIP_PLATFORM_AMD__ -DORIGAMI_STATIC \
    -I"$host/include" -I"$host/rocisa" -I"$build/tensilelite/include" -isystem /opt/rocm/include \
    -Ishared/origami/include -I"$build/origami/include" -Ishared/mxdatagenerator/lib/include \
    -x c++ - -Wl,-rpath,"$build/tensilelite" -L"$build/tensilelite" -ltensilelite-host \
    -o "$work/check" <<'CPP'
#include <Tensile/StreamK.hpp>
#include <iostream>
#include <stdexcept>

using Stream = TensileLite::StreamK;
using Static = Stream::Static;
using Reduction = origami::reduction_t;

void require(bool passed, const char* test)
{
    if(!passed)
        throw std::runtime_error(test);
}

void checkDynamic(std::string const& id, size_t tiles, size_t iters, size_t workers, size_t tileBytes,
                  size_t expectedFactor)
{
    using Dynamic = Stream::Dynamic;
    Dynamic::SplitInputs input;
    input.totalTiles = tiles;
    input.itersPerTile = iters;
    input.residentGrid = workers;
    input.flagSlots = 2048 - 8 * 128 / sizeof(uint32_t);
    input.partialTileBytes = tileBytes;
    input.allowSplit = true;
    input.allowParallel = false;
    input.unevenParts = true;
    input.staticGrid = tiles * expectedFactor;
    input.workspaceBytes = input.staticGrid * tileBytes;
    require(!Stream::exceedsTreeFixupBounds(tiles, iters, input.staticGrid, 1024), "tree bounds");
    const auto packed = Dynamic::computeSplit(input);
    require(!packed.parallel && packed.tiles == tiles && packed.split == expectedFactor,
            "SK4 arrival not full split");
    require(packed.totalItems == input.staticGrid && packed.grid == packed.totalItems
            && packed.partialSlots() == packed.totalItems, "SK4 worker count");
    size_t cursor = 0;
    for(size_t part = 0; part < packed.split; ++part)
    {
        const auto range = Dynamic::partIterRange(packed, iters, 1, part);
        const size_t span = iters / expectedFactor + (part < iters % expectedFactor);
        require(range.start == cursor && range.end == cursor + span, "SK4 part boundaries");
        cursor = range.end;
    }
    require(cursor == iters, "incomplete SK4 cover");
    std::cout << id << " SK4-if-supported grid=items=" << packed.grid << " split=" << packed.split
              << " per-part=" << packed.itersPerWI << " extra=" << iters % expectedFactor
              << " workspace=" << input.workspaceBytes << " bytes";
    --input.workspaceBytes;
    const auto shortfall = Dynamic::computeSplit(input);
    require(!shortfall.parallel && shortfall.totalItems == tiles && shortfall.grid == tiles
            && shortfall.partialSlots() == 0 && shortfall.split == 2, "SK4 shortfall");
    std::cout << " shortfall-grid=" << shortfall.grid << "\n";
}

int packets()
{
    using Dynamic = Stream::Dynamic;
    Dynamic::SplitInputs input;
    input.allowSplit = true;
    input.allowParallel = false;
    input.unevenParts = true;
    input.flagSlots = 1792;
    size_t items, tiles, split, base, grid, count = 0, shortfalls = 0;
    while(std::cin >> input.totalTiles >> input.staticGrid >> input.residentGrid >> input.partialTileBytes
                   >> input.itersPerTile >> items >> tiles >> split >> base >> grid)
    {
        input.workspaceBytes = tiles * split * input.partialTileBytes;
        const auto wire = Dynamic::computeSplit(input);
        require(!wire.parallel && wire.totalItems == items && wire.tiles == tiles && wire.split == split
                && wire.itersPerWI == base && wire.grid == grid && wire.partialSlots() == tiles * split,
                "forecast packet");
        require(grid >= std::min(items, size_t{8}), "uncovered queue");
        if(tiles)
        {
            --input.workspaceBytes;
            const auto fallback = Dynamic::computeSplit(input);
            require(!fallback.parallel && !fallback.tiles && !fallback.partialSlots() && fallback.split == 2
                    && fallback.totalItems == input.totalTiles && fallback.itersPerWI == input.itersPerTile / 2
                    && fallback.grid == std::min(input.totalTiles, input.residentGrid), "shortfall packet");
            ++shortfalls;
        }
        ++count;
    }
    require(std::cin.eof() && count == 27 && shortfalls == 14, "forecast frame");
    std::cout << "host packets=" << count << " shortfalls=" << shortfalls << "\n";
    return 0;
}

int main(int argc, char** argv)
{
    if(argc == 2 && std::string(argv[1]) == "--packets")
        return packets();
    std::string id, kind;
    size_t tiles, iters, grid, slot, count = 0;
    size_t workers, tileBytes, expectedFactor;
    while(std::cin >> id >> tiles >> iters >> grid >> kind >> slot >> workers >> tileBytes >> expectedFactor)
    {
        require(tiles && grid > tiles && !(grid % tiles), "not all partials");
        const size_t factor = grid / tiles;
        const bool parallel = kind == "parallel";
        require(parallel || kind == "tree", "unknown reduction");
        const auto reduction = parallel ? Reduction::parallel : Reduction::tree;
        require(!Static::uniformOrderDataParallel(true, tiles, grid), "unexpected DP");
        const auto args = Static::calculateKernelArgs(tiles, iters, grid, reduction, 1, true, false);
        require(args.grid == grid && args.totalIters == tiles * iters && args.skTiles == slot
                && args.itersPerWG == iters / factor && args.itersPerWG >= 8, "packing");
        if(parallel)
        {
            require(slot == factor, "parallel slot is F");
            require(Stream::isParallelReductionRowUniform(reduction, grid, 0, true, tiles), "parallel");
            require(!Stream::isParallelReductionRowUniform(reduction, grid - 1, 0, true, tiles)
                    && !Stream::isParallelReductionRowUniform(reduction, grid, 1, true, tiles), "negative");
        }
        else
        {
            const auto split = Static::computeSplit(tiles, iters, grid, 1, false);
            require(slot == tiles && split.extraIters == 0, "tree split");
            require(Static::isRowUniform(split, tiles, iters, grid, false, true), "tree");
        }
        size_t cursor = 0;
        for(size_t rank = 0; rank < grid; ++rank)
        {
            const auto range = Static::workgroupIterRange(rank, tiles, iters, grid, true, true);
            const size_t part = rank % factor;
            const size_t end = cursor + iters / factor + (part < iters % factor);
            require(range.start == cursor && range.end == end, "per-tile reference range");
            if(part + 1 == factor)
                require(end == (rank / factor + 1) * iters, "tile boundary");
            cursor = end;
        }
        require(cursor == tiles * iters, "incomplete cover");
        std::cout << id << " " << kind << " grid=" << grid << " tiles=" << tiles << " F=" << factor
                  << " slot=" << slot << " per-part=" << iters / factor << " extra=" << iters % factor
                  << " DP=0 uniform-split=1\n";
        checkDynamic(id, tiles, iters, workers, tileBytes, expectedFactor);
        ++count;
    }
    require(std::cin.eof() && count == 7, "missing rows");
}
CPP
if [[ $mode == --packets ]]; then
    "$work/check" --packets
    exit
fi
python3 - <<'PY' | "$work/check"
import csv
from pathlib import Path
import subprocess

for arch, expected in [(942, {6: (32, 1024, 288), 11: (8, 100, 96), 12: (16, 40, 64), 15: (2, 20, 4)}),
                       (950, {11: (64, 64, 256), 25: (64, 64, 256), 26: (64, 64, 256)})]:
    frozen = Path(f'polymorphic-tensile/data/feature_enable_p2_frozen_gfx{arch}.csv')
    if frozen.read_bytes() != subprocess.check_output(['git', 'show', f'0327e72904d:{frozen}']):
        raise ValueError(f'not the audited frozen table: {frozen}')
    with frozen.open(newline='') as source:
        inputs = list(csv.DictReader(source, strict=True))
    path = Path(f'polymorphic-tensile/data/feature_enable_p2_measured_gfx{arch}.csv')
    if path.read_bytes() != subprocess.check_output(['git', 'show', f'0327e72904d:{path}']):
        raise ValueError(f'not the audited phase-2 table: {path}')
    with path.open(newline='') as handle:
        for row in csv.DictReader(handle, strict=True):
            if row['guard'] != 'enable':
                continue
            cell = int(row['cell'])
            shape = tuple(int(row[key]) for key in ('tiles', 'iters', 'edit_final'))
            if (shape != expected.pop(cell) or row['edit_effective'] != 'StaticGrid' or row['arm'] != 'sk3'
                    or row['edit_dpOnly'] != 'no' or row['inc_valid'] != 'pass' or row['edit_valid'] != 'pass'):
                raise ValueError((arch, cell))
            original, = [item for item in inputs if int(item['cell']) == cell]
            if any(original[field] != row[field] for field in ('file', 'solution', 'M', 'N', 'K', 'B', 'tiles', 'iters')):
                raise ValueError((arch, cell, 'pin'))
            tile_bytes = int(original['mt0']) * int(original['mt1']) * int(original['ws_bpe'])
            factor = {6: 8, 11: 12, 12: 4, 15: 2}[cell] if arch == 942 else 4
            print(f'{arch}:{cell}', *shape, row['reduction'], int(row['edit_skTiles']),
                  int(original['cu']), tile_bytes, factor)
    if expected:
        raise ValueError(expected)
PY
