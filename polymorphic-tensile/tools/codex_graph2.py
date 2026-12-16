#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph2.py  (print the pre-measurement probe predictions).

Service graph for same-incumbent latency changes. Inputs are launch geometry,
hardware rates and independently identifiable services, never a GEMM time.
"""

import json
import math
from dataclasses import asdict, dataclass, replace
from functools import cache
from statistics import median

from codex_graph_evidence import Regime, check
from codex_graph_model import CLASS, CACHE, address_state, coincidence, rdna_service, span, widths


@dataclass(frozen=True)
class Services:
    collision: float = 0.5
    replay: float = 1.0
    dispatch_us: float = 2.0
    dependent_us: float = 256 / 2100
    ticket_us: float = (256 + 38 * 2) / 2100

    def __post_init__(self):
        check(all(type(value) in (float, int) and math.isfinite(value) and value >= 0
                  for value in asdict(self).values()), 'invalid physical constant')
        check(min(self.dispatch_us, self.dependent_us, self.ticket_us) > 0, 'missing device service')


PRIOR = Services()
IDENTIFY = {
    'collision': (Regime(4352, 128, 16384, 'f16', '64x64x64'), 'clamp'),
    'replay': (Regime(3968, 128, 15872, 'f16', '64x64x64'), 'b8rt'),
}
SPLITS = {'b4': 4, 'b4c': 4, 'b8': 8, 'b8rt': 8, 'b16': 16}


@dataclass(frozen=True)
class Price:
    path: str
    lower: float
    upper: float

    def __post_init__(self):
        check(0 < self.lower <= self.upper and math.isfinite(self.upper), 'invalid time ratio')

    @property
    def pct(self):
        return 100 * (min(self.upper, max(1.0, self.lower)) - 1)


def volume(cell):
    left, right, dest = widths(cell.dtype)
    return (cell.rows * cell.depth * left, cell.cols * cell.depth * right, cell.rows * cell.cols * dest)


def positive(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def validate(cell):
    sizes = (*cell.tile, cell.rows, cell.cols, cell.depth, cell.gsu, cell.ws_bytes)
    check(all(positive(value) for value in sizes), 'invalid launch geometry')
    check(cell.batch == 1 and cell.layout in ('NN', 'TN', 'NT', 'TT'), 'unsupported GEMM')
    check(cell.cu == {'gfx1201': 64, 'gfx942': 304, 'gfx950': 256}.get(cell.arch), 'wrong device')
    check(cell.dtype and cell.dtype.count('/') <= 1 and len(widths(cell.dtype)) == 3, 'invalid dtype')
    if cell.arch == 'gfx1201':
        check(cell.gsu == 1 and cell.layout == 'TN' and cell.mapping in (0, 1), 'unsupported placement')
        check(cell.shift >= 0 and cell.stagger >= 0 and not cell.stagger & (cell.stagger - 1),
              'invalid stagger')
    else:
        check(positive(cell.grid), 'missing worker grid')


def issue_floor(cell):
    height, width, step = cell.tile
    slots = math.ceil(cell.tiles / cell.cu) * cell.cu
    issued = 2 * slots * height * width * step * cell.iters
    balance = cell.cu * 2 * 512 * 2.97 / 640
    return issued / (balance * sum(volume(cell)))


@cache
def address_terms(cell, state):
    """Forced and possible coincidence, shared reload and non-overlapped layout work."""
    lower = rdna_service(cell, state, footprint=True)
    upper = rdna_service(cell, state, footprint=True, possible=True)
    active = address_state(cell, state.split('+')[0])
    lag = min(cell.depth, (span(active) - 1) * (cell.tile[2] << active.shift))
    sizes = volume(cell)
    reload = min(math.expm1(upper.reuse), lag / cell.depth * sizes[1 - active.mapping] / sum(sizes))
    cold = min(1.0, max(sizes[:2]) / CACHE)
    return cold * lower.pressure, cold * upper.pressure, reload, math.exp(lower.locality + lower.traffic)


def address_price(cell, edit, services):
    if edit == 'extent_rule':
        edit = 'clamp' if cell.cols > 16 else 'keep'
    if edit in ('keep', 'clamp', 'map0', 'map1', 'column', 'shift0', 'shift2', 'shift3'):
        changed = address_state(cell, edit)
        if changed == cell or span(changed) == span(cell) == 1:
            return Price('identity', 1, 1)
    else:
        check(edit in ('panel', 'strip', 'pitch', 'strip+withA', 'pitch+withB', 'pitch+withAB'),
              'unsupported layout edit')
    math_floor = issue_floor(cell)

    def bounds(state):
        forced, possible, reload, serial = address_terms(cell, state)
        return (max(math_floor, 1 + services.collision * forced) * serial,
                max(math_floor, 1 + services.collision * possible + reload) * serial)

    base_low, base_high = bounds('keep')
    post_low, post_high = bounds(edit)
    return Price('address', post_low / base_high, post_high / base_low)


def split_terms(cell, edit):
    """A common row phase across splits, not an assumption of simultaneous residency."""
    parts = 1 if edit == 'keep' else SPLITS[edit]
    height, width, step = cell.tile
    check(cell.iters >= parts and cell.depth % step == 0, 'unsupported split depth')
    counts = math.ceil(cell.rows / height), math.ceil(cell.cols / width)
    sizes = volume(cell)
    total = sum(sizes)
    coalesced = edit == 'b4c'
    stride = math.ceil(cell.iters / parts) if coalesced else 1
    debt, at_risk = 0.0, 0.0
    for axis, word in enumerate(widths(cell.dtype)[:2]):
        origins = []
        for tile in range(min(cell.cu, counts[axis])):
            start = (tile % span(cell)) << cell.shift if axis == cell.mapping and parts == 1 else 0
            base = tile * cell.tile[axis] * cell.depth
            origins.extend(word * (base + (start + part * stride) * step) for part in range(parts))
        opposite = counts[1 - axis]
        debt += sizes[axis] / total * coincidence(origins) / opposite
        if parts > 1 and not coalesced and opposite > 1 and parts * step * word > 2 * CLASS:
            at_risk += sizes[axis] / total
    extra = 2 * parts * cell.rows * cell.cols * cell.ws_bytes / total if parts > 1 else 0.0
    return debt * min(1.0, max(sizes[:2]) / CACHE), at_risk, extra


def split_price(cell, edit, services):
    check(cell.tile == (64, 64, 64) and widths(cell.dtype) == (2, 2, 2) and cell.ws_bytes == 4,
          'no matched multiple-buffer mechanism')
    math_floor = issue_floor(cell)

    def cost(state):
        debt, at_risk, extra = split_terms(cell, state)
        return max(math_floor, 1 + services.collision * debt + services.replay * at_risk) + extra

    ratio = cost(edit) / cost('keep')
    return Price('split', ratio, ratio)


@dataclass(frozen=True)
class Device:
    clock: float
    hbm: float
    l2: float
    mall: float
    rates: dict


DEVICES = {
    'gfx942': Device(2.1, 5300, 34400, 17200,
                     dict(f16=1307.4, f32=163.4, f64=81.7, f8=2614.9)),
    'gfx950': Device(2.4, 8000, 39300, 17200,
                     dict(f16=2516.6, f32=157.3, f64=78.6, f8=5033.2)),
}


def peak(device, cell):
    inputs = cell.dtype.split('->')[0].split('/')
    by_size = {1: 'f8', 2: 'f16', 4: 'f32', 8: 'f64'}
    if inputs[0] in ('c32', 'c64'):
        return device.rates['f' + inputs[0][1:]] / 4
    return device.rates[by_size[max(widths(cell.dtype)[:2])]]


def queue_path(items, grid, steal):
    """Unit-duration service at eight XCDs; no service skew or free steal credit."""
    check(0 < grid <= items, 'invalid queue capacity')

    def dist(total, queue):
        return total // 8 + int(queue % 8 < total % 8)

    check(min(grid, 8) == min(items, 8), 'queue has no home worker')
    rounds = max(math.ceil(dist(items, queue) / dist(grid, queue)) for queue in range(min(grid, 8)))
    tickets = max(dist(items, queue) + dist(grid, queue) + steal * dist(grid, queue - 1)
                  for queue in range(8))
    return rounds, tickets


@dataclass(frozen=True)
class Schedule:
    steps: int
    segments: int
    levels: int
    rounds: int = 0
    tickets: int = 0


def schedule(cell, mode, parts=1):
    total, iters, grid = cell.tiles, cell.iters, cell.grid
    if mode == 'keep':
        waves = math.ceil(total * cell.gsu / cell.cu)
        return Schedule(waves * math.ceil(iters / cell.gsu), waves, 0)
    if mode in ('queue', 'steal'):
        check(positive(parts) and parts <= iters, 'invalid decomposition')
        rounds, tickets = queue_path(total * parts, grid, mode == 'steal')
        return Schedule(rounds * math.ceil(iters / parts), rounds, parts - 1, rounds, tickets)
    check(mode in ('sk3', 'hybrid_static'), 'wrong work assignment')
    waves = math.ceil(grid / cell.cu)
    length = math.ceil(total * iters / grid)
    segments = math.ceil(total / grid)
    pieces = math.ceil(grid / total) if grid >= total else 1 + int(total % grid != 0)
    return Schedule(waves * length, waves * segments, math.ceil(math.log2(min(iters, pieces))))


def stream_terms(cell, mode, services, parts=1):
    """Microseconds: competing resources, then serial tails on the same path."""
    device = DEVICES[cell.arch]
    height, width, step = cell.tile
    left, right, dest = widths(cell.dtype)
    panel = step * (height * left + width * right)
    output = height * width * dest
    partial = height * width * cell.ws_bytes
    local_rate = min(64 * device.clock, device.l2 / cell.cu) * 1000
    cycle_scale = DEVICES['gfx942'].clock / device.clock
    load = services.dependent_us * cycle_scale
    step_us = max(2 * height * width * step * cell.cu / (peak(device, cell) * 1e6),
                  panel / local_rate, load / 2)
    route = schedule(cell, mode, parts)
    lane = route.steps * step_us + route.segments * output / local_rate
    fabric = max(sum(volume(cell)) / (1000 * device.hbm),
                 cell.tiles * (cell.iters * panel + output) / (1000 * device.l2))
    launch = services.dispatch_us
    reduction = 0.0
    if mode == 'keep' and cell.gsu > 1:
        reduction = launch + 2 * cell.gsu * cell.tiles * partial / (1000 * device.mall)
    elif route.levels:
        reduction = route.levels * (load + 2 * partial / local_rate)
    book = route.segments * (16 + 202) / (1000 * device.clock) if mode != 'keep' else 0.0
    ticket = 0.0
    if route.rounds:
        pops = route.rounds + 1 + int(mode == 'steal')
        ticket = max(pops * load, services.ticket_us * cycle_scale * route.tickets / 38)
    return dict(dispatch=launch, lane=lane, fabric=fabric, reduction=reduction, book=book,
                tickets=ticket, time=launch + max(lane, fabric) + reduction + book + ticket)


@cache
def predict(cell, edit, services=PRIOR, parts=1):
    validate(cell)
    if cell.arch == 'gfx1201':
        if edit in SPLITS:
            return split_price(cell, edit, services)
        return address_price(cell, edit, services)
    ref, post = ('queue', 'steal') if edit == 'steal_increment' else ('keep', edit)
    base = stream_terms(cell, ref, services, parts)['time']
    ratio = stream_terms(cell, post, services, parts)['time'] / base
    return Price('static' if edit in ('sk3', 'hybrid_static') else edit, ratio, ratio)


def identify_rdna(ratios):
    """Triangular inversion at two predeclared memory-bound points; no optimizer."""
    check(set(ratios) == set(IDENTIFY), 'incomplete identification')
    cell, edit = IDENTIFY['collision']
    forced = address_terms(cell, edit)[0]
    _, possible, reload, _ = address_terms(cell, 'keep')
    ratio = ratios['collision']
    check(issue_floor(cell) <= 1 and ratio > 1 and forced > ratio * possible, 'collision not identified')
    collision = (ratio * (1 + reload) - 1) / (forced - ratio * possible)
    cell, edit = IDENTIFY['replay']
    on = split_terms(cell, 'keep')[0]
    debt, at_risk, extra = split_terms(cell, edit)
    check(issue_floor(cell) <= 1 and at_risk > 0, 'no replay exposure')
    replay = (ratios['replay'] * (1 + collision * on) - 1 - collision * debt - extra) / at_risk
    check(replay > 0, 'nonpositive replay residual')
    return replace(PRIOR, collision=collision, replay=replay)


def identify_cdna(blocks, services=PRIOR):
    """One dispatch, one dependent read, one 38-worker bank round per difference."""
    check(len(blocks) == 9, 'incomplete service probe')

    def estimate(long, short):
        return median((block[long] - block[short]) / 64 for block in blocks)

    return replace(services, dispatch_us=median(block['empty'] for block in blocks),
                   dependent_us=estimate('chain128', 'chain64'), ticket_us=estimate('pop128', 'pop64'))


def probe_predictions():
    times = {'empty': PRIOR.dispatch_us}
    for count in (64, 128):
        times[f'chain{count}'] = PRIOR.dispatch_us + count * PRIOR.dependent_us
        times[f'pop{count}'] = PRIOR.dispatch_us + count * PRIOR.ticket_us
    return dict(priors=asdict(PRIOR), rdna_pct={key: predict(*point).pct for key, point in IDENTIFY.items()},
                cdna_us=times, cdna_pct={key: 100 * (times[key + '128'] / times[key + '64'] - 1)
                                         for key in ('chain', 'pop')})


if __name__ == '__main__':
    print(json.dumps(probe_predictions(), indent=2))
