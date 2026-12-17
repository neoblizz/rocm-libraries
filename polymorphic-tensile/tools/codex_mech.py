#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech.py  # frozen design, no GPU or outcome files.

Unit of work: one DepthU panel for static Stream-K, compulsory bytes for
runtime splits. A processor's idle service is not a second copy of the work.
"""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
import json
from math import ceil, gcd, isfinite


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def positive(*values):
    require(all(type(value) is int and value > 0 for value in values), 'positive integers required')


@dataclass(frozen=True)
class Services:
    rdna_private: float = 0.5
    cdna_private: float = 0.5
    setup_us: float = 0.0
    peer_us: float = 0.1263920858125
    dispatch_us: float = 4.882718669

    def __post_init__(self):
        require(all(type(value) in (int, float) and isfinite(value) and value >= 0
                    for value in asdict(self).values()), 'nonphysical service')
        require(max(self.rdna_private, self.cdna_private) <= 1 and self.dispatch_us > 0,
                'invalid exposure or dispatch')


PRIOR = Services()


@dataclass(frozen=True)
class Tile:
    rows: int
    cols: int
    depth: int
    height: int
    width: int
    step: int
    left: int
    right: int

    def __post_init__(self):
        positive(*asdict(self).values())

    @property
    def tiles(self):
        return ceil(self.rows / self.height) * ceil(self.cols / self.width)

    @property
    def iters(self):
        return ceil(self.depth / self.step)

    @property
    def panel(self):
        return self.step * (self.height * self.left + self.width * self.right)

    @property
    def partial(self):
        return 4 * self.height * self.width


def split_terms(tile, occupancy, parts, coalesced=False, wgm=8, starts=1, shift=0):
    """Common equal-row issue phase, TN f16, mapping 0, MB and no packing."""
    positive(occupancy, parts, wgm, starts)
    require(type(shift) is int and shift >= 0 and type(coalesced) is bool, 'bad placement')
    require(tile.left == tile.right == 2 and parts <= tile.iters and not starts & (starts - 1),
            'unsupported split or dtype')
    require(parts == 1 or starts == 1, 'split contract requires the clamp')
    require(not coalesced or tile.iters % parts == 0, 'uneven coalesced chunks')
    slots = min(64, 32 * occupancy)
    shortfall = max(0.0, slots / (tile.tiles * parts) - 1)
    jump = (1 if coalesced else parts) * tile.step * 2
    period = 4096 // gcd(jump, 4096)
    replay = (max(0.0, 1 - period / wgm) if tile.tiles >= slots and parts > 1 else 0.0)
    stride = tile.iters // parts if coalesced else 1
    count = Counter()
    for panel in range(ceil(tile.rows / tile.height)):
        start = (panel % starts) << shift
        for part in range(parts):
            origin = panel * tile.height * tile.depth + (start + part * stride) * tile.step
            count[(origin * 2 % 4096) // 256] += 1
    size = count.total()
    pairs = sum(value * (value - 1) for value in count.values()) / max(1, size * (size - 1))
    left = 2 * tile.rows * tile.depth
    volume = left + 2 * tile.cols * (tile.depth + tile.rows)
    cold = min(1.0, left / (64 * 2**20))
    post = 8 * parts * tile.rows * tile.cols if parts > 1 else 0
    service = volume + left * (cold * pairs / 2 + replay)
    return dict(slots=slots, shortfall=shortfall, period=period, replay=replay, pairs=pairs,
                cold=cold, post=post, service=service, serial=service + post,
                idle=service * shortfall)


def split_ratio(base, edit, params=PRIOR):
    def service(state):
        return state['serial'] + params.rdna_private * state['idle']
    return service(edit) / service(base)


def static_work(tile, grid, packed_tiles, split, reduction):
    """USO off, one-iteration granularity, static SK3, SKFTR0. No dynamic queues."""
    positive(grid, packed_tiles, split)
    total, steps = tile.tiles, tile.iters
    require(grid <= 304, 'not a single resident grid')
    unit = tile.partial / tile.panel
    if reduction == 'parallel(DP)':
        require(grid == total * split and packed_tiles == split and 1 < split <= steps,
                'incorrect parallel packing')
        return dict(cuts=total * (split - 1), transfers=grid, segments=grid, peak_segments=1,
                    rounds=0, parallel=1, raw=ceil(steps / split),
                    longest=ceil(steps / split) + unit * (1 + split))
    require(reduction == 'tree' and split == 1 and packed_tiles <= total,
            'incorrect static packing')
    waves, left = divmod(total - packed_tiles, grid)
    require(not left, 'fractional data-parallel wave')
    length, extras = divmod(packed_tiles * steps, grid)
    require(length > 0, 'empty worker')
    boundaries = [worker * length + min(extras, worker) for worker in range(grid + 1)]
    leaders = {}
    ready = defaultdict(list)
    paths, segments = [], []
    for worker, (start, end) in enumerate(zip(boundaries[:-1], boundaries[1:], strict=True)):
        first, offset = divmod(start, steps)
        last = (end - 1) // steps
        segments.append(last - first + 1 + waves)
        if offset:
            ready[leaders[first]].append(min(end - start, steps - offset) + unit)
        if end % steps and (not offset or last > first):
            leaders[last] = worker
        paths.append(end - start + unit * bool(offset))
    for owner, peers in ready.items():
        for release in peers:
            paths[owner] = max(paths[owner], release) + unit
    cuts = sum(len(peers) for peers in ready.values())
    require(sum(segments) == total + cuts and boundaries[-1] == packed_tiles * steps,
            'lost work or fragment')
    return dict(cuts=cuts, transfers=cuts, segments=sum(segments), peak_segments=max(segments),
                rounds=max(map(len, ready.values()), default=0), parallel=0,
                raw=waves * steps + length + int(extras > 0), longest=waves * steps + max(paths))


def stream_terms(tile, grid, packed_tiles, split, reduction):
    """One DP group per output tile, no incumbent split or queue."""
    work = static_work(tile, grid, packed_tiles, split, reduction)
    service = tile.tiles * tile.iters / 304
    fix_bytes = 2 * work['transfers'] * tile.partial
    return dict(**work, fix_bytes=fix_bytes, avg_dp=service,
                longest_dp=ceil(tile.tiles / 304) * tile.iters,
                avg_sk=service + fix_bytes / tile.panel / 304)


def mix(avg, longest, fraction):
    return avg + fraction * (longest - avg)


def stream_ratio(work, anchor, params=PRIOR):
    """Scale only the part of the incumbent left after common dispatch."""
    require(type(anchor) in (float, int) and isfinite(anchor) and anchor > params.dispatch_us,
            'no positive work after dispatch')
    private = params.cdna_private
    ratio = (mix(work['avg_sk'], work['longest'], private)
             / mix(work['avg_dp'], work['longest_dp'], private))
    fixed = (params.dispatch_us * (1 + work['parallel']) + params.setup_us
             + params.peer_us * work['rounds'])
    return (fixed + (anchor - params.dispatch_us) * ratio) / anchor


def structural_anchor(tile, work, peak, dest, params=PRIOR):
    """Unanchored alternative: peak in TFLOP/s, rates in bytes/us."""
    positive(dest)
    require(isfinite(peak) and peak > 0, 'invalid peak')
    groups = tile.tiles * tile.iters
    issue = groups * 2 * tile.height * tile.width * tile.step / (peak * 1e6)
    panels = groups * tile.panel / 34.4e6
    memory = ((tile.left * tile.rows + tile.right * tile.cols) * tile.depth
              + dest * tile.rows * tile.cols) / 5.3e6
    dp = mix(work['avg_dp'], work['longest_dp'], params.cdna_private)
    return params.dispatch_us + max(issue, panels, memory) * dp / work['avg_dp']


LOCAL = Tile(1536, 128, 14592, 96, 128, 64, 2, 2)
WHOLE = Tile(16, 19456, 4352, 16, 64, 16, 1, 2)
SKINNY = Tile(16, 9728, 4352, 16, 64, 16, 1, 2)


def probes():
    base, edit = [split_terms(LOCAL, 2, parts) for parts in (1, 2)]
    yield dict(cell='R', shape=asdict(LOCAL), arm='uso1+g2 / uso1', base=base, edit=edit,
               pred_pct=100 * (split_ratio(base, edit) - 1))
    for label, tile in [('W', WHOLE), ('S', SKINNY)]:
        work = stream_terms(tile, 304, tile.tiles, 1, 'tree')
        anchor = structural_anchor(tile, work, 1307.4, 1)
        yield dict(cell=label, shape=asdict(tile), arm='sk3 / inc', work=work,
                   structural_anchor_us=anchor, pred_pct=100 * (stream_ratio(work, anchor) - 1))


if __name__ == '__main__':
    print(json.dumps(list(probes()), indent=2, allow_nan=False))
