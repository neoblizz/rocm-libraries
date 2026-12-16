#!/usr/bin/env bash
# Usage: codex_review_static.sh [release-build]  (CPU only; phase-2 static split predicates, not USO output)
set -euo pipefail
cd "$(dirname "$0")/../.."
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

int main()
{
    std::string id, kind;
    size_t tiles, iters, grid, slot, count = 0;
    while(std::cin >> id >> tiles >> iters >> grid >> kind >> slot)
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
        ++count;
    }
    require(std::cin.eof() && count == 7, "missing rows");
}
CPP
python3 - <<'PY' | "$work/check"
import csv
from pathlib import Path
import subprocess

for arch, expected in [(942, {6: (32, 1024, 288), 11: (8, 100, 96), 12: (16, 40, 64), 15: (2, 20, 4)}),
                       (950, {11: (64, 64, 256), 25: (64, 64, 256), 26: (64, 64, 256)})]:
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
            print(f'{arch}:{cell}', *shape, row['reduction'], int(row['edit_skTiles']))
    if expected:
        raise ValueError(expected)
PY
