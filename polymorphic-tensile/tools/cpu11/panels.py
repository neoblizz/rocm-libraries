"""Usage: tools/cpu11/replay.sh wgm --check. Distinct panel sectors, not a price."""

from collections import defaultdict
from functools import lru_cache
from math import gcd

from graph_core import BPE, ceil_div, effective_su, stagger_j, wgm_tile
from graph_origami.evidence import ROOT, encode, require, sha


BASE = '268675db651c93441d66d8cce1babe4f32e12e74'
ARCHIVE = ROOT / 'graph/gfx1201-10'
OUT = ROOT / 'graph/cpu11'
WORK = OUT / 'wgm-work.jsonl'
SECTOR = 64


def sectors(base, stride, count, span):
    """Origami operand_t::access with its sector rounding, not cache-line rounding."""
    period = SECTOR // gcd(stride, SECTOR)
    return SECTOR * sum(ceil_div((base + row * stride) % SECTOR + span, SECTOR)
                        * ceil_div(count - row, period) for row in range(min(count, period)))


def operand(extent, width, size_k, depth_u, element, inner):
    """Return the sector demand of all whole slices and of the unrotated tail per dense panel."""
    full, tail = divmod(size_k, depth_u)
    pitch = (size_k if inner else extent) * element

    @lru_cache(maxsize=None)
    def slices(index):
        rows = min(width, extent - index * width)

        def access(iteration, depth):
            offset = iteration * depth_u
            if inner:
                return sectors(index * width * pitch + offset * element, pitch, rows, depth * element)
            return sectors(offset * pitch + index * width * element, pitch, depth, rows * element)

        return sum(access(step, depth_u) for step in range(full)), access(full, tail) if tail else 0

    return slices


def footprint(case, wgm, live):
    """At a given tick two full slices coincide iff both panel index and rotation coincide."""
    tile_m, tile_n, depth = case['mt']
    size_m, size_n, size_k = (case[key] for key in ('M', 'N', 'K'))
    tiles_m, tiles_n = ceil_div(size_m, tile_m), ceil_div(size_n, tile_n)
    grid = tiles_m * tiles_n
    require(case['grid'] == grid and 0 < live <= grid and wgm in (8, 1), 'wrong grid or resident cohort')
    require(case['sum'] in (0, 1) and case['dtype'] in ('bf16', 'f16'), 'unsupported mapping or operand')
    count = effective_su(case['su'], case['shift'], size_k, depth, 1, case['pgr'])
    require(count == case['effective'], 'wrong post-clamp stagger')
    element = BPE[case['dtype']]
    demand = [operand(size_m, tile_m, size_k, depth, element, case['layout'][0] == 'T'),
              operand(size_n, tile_n, size_k, depth, element, case['layout'][1] == 'N')]
    order = [wgm_tile(rank, tiles_m, tiles_n, wgm) for rank in range(grid)]
    require(len(set(order)) == grid, 'not a tile permutation')
    requested = [0, 0]
    distinct = [0, 0]
    for first in range(0, grid, live):
        rotations = [defaultdict(set), defaultdict(set)]
        for tile in order[first:first + live]:
            start = stagger_j(*tile, case['sum'], count - 1, tiles_m) << case['shift']
            require(start < max(1, size_k // depth), 'bad K phase')
            for side, index in enumerate(tile):
                rotations[side][index].add(start)
                requested[side] += sum(demand[side](index))
        for side, seen in enumerate(rotations):
            for index, starts in seen.items():
                full, tail = demand[side](index)
                distinct[side] += len(starts) * full + tail
    require(all(0 < net <= gross for net, gross in zip(distinct, requested, strict=True)), 'panel accounting')
    return dict(requested=requested, distinct=distinct, dispatch=sha(encode(order)))
