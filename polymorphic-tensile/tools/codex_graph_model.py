#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_model.py [--check | --explain STUDY/CELL/EDIT]

Analytical edit paths, problem-purged back-test and matched recovery decisions.
No GPU or external packages. See notes/codex-graph.md for units and assumptions.
"""

import argparse
import json
import math
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, replace
from functools import cache
from statistics import mean, median

from codex_graph_evidence import OUT, ROOT, Regime, check, collect, publish, table
from codex_graph_schema import projection


PERIOD = 4096
CLASS = 256
CACHE = 64 * 1024**2
LINE = 128
XCD = 8
PRIOR = 0.5
WIDTH = {'f16': 2, 'bf16': 2, 'f8': 1, 'bf8': 1, 'f8n': 1, 'bf8n': 1,
         'f32': 4, 'f64': 8, 'c32': 8, 'c64': 16, 'i8': 1, 'i32': 4}
EDITS = {
    'clamp': ('remove_node', 'USO > cut StaggerU > K_START_SPREAD > collisions'),
    'extent_rule': ('rewire_edge', 'extent > column-risk gate > USO > K_START_SPREAD'),
    'column': ('rewire_edge', 'column USO > StaggerUMapping=0 > spread + opposite-panel reuse'),
    'map0': ('rewire_edge', 'free0 > StaggerUMapping=0 > spread + opposite-panel reuse'),
    'map1': ('rewire_edge', 'free1 > StaggerUMapping=1 > spread + opposite-panel reuse'),
    'panel': ('add_node', 'USO > PanelPitchA > physical spread + boundary traffic'),
    'strip': ('add_node', 'USO > PanelPitchA > K-step strips > spread + wave locality'),
    'pitch': ('add_node', 'USO > PanelPitchA + pitchB > spread + stride waste'),
    'split': ('rewire_edge', 'USO > GSU/GSUC > split starts + workspace traffic'),
    'sk3': ('add_node', 'StreamK > StaticGrid > critical tail + partial reduction'),
    'hybrid_static': ('add_node', 'Hybrid > StaticGrid > critical tail + partial reduction'),
    'queue': ('add_node', 'StreamK > DynamicWorkQueue > critical tail + fixup + claims'),
    'steal': ('add_node', 'StreamK > DynamicWorkQueue > WorkQueueStealing > neighbour probes'),
    'steal_increment': ('rewire_edge', 'DynamicWorkQueue > WorkQueueStealing > neighbour probes'),
    'history': ('baseline_only', 'DepthU + MacroTile > padded work + fill; other kernel'),
    'shift': ('rewire_edge', 'strideShift > effective StaggerU > address classes'),
    'keep': ('identity', 'incumbent'),
}


def operation(edit):
    if edit.startswith('b'):
        return EDITS['split']
    if edit.startswith('su0_'):
        return EDITS['history']
    if edit.startswith('shift'):
        return EDITS['shift']
    kind, path = EDITS[edit.split('+')[0]]
    if '+' in edit:
        path += ' + ' + edit.split('+')[1] + ' per-call packing traffic'
    return kind, path


def widths(dtype):
    if '/' not in dtype:
        return (WIDTH[dtype],) * 3
    inputs, result = dtype.split('->')
    return tuple(WIDTH[name] for name in [*inputs.split('/'), result])


def effective(regime):
    """Power-of-two clamp from declareStaggerParms for the studied launches."""
    stagger = regime.stagger
    loops = regime.depth // regime.tile[2] // regime.gsu
    while stagger and (stagger << regime.shift) > loops:
        stagger //= 2
    return stagger


def span(regime):
    extent = (regime.rows, regime.cols)[regime.mapping]
    return max(1, min(effective(regime), math.ceil(extent / regime.tile[regime.mapping])))


def coincidence(addresses):
    """Probability of drawing a same-residue pair *without* replacement."""
    histogram = Counter((addr % PERIOD) // CLASS for addr in addresses)
    total = sum(histogram.values())
    return (sum(count * (count - 1) for count in histogram.values()) / (total * (total - 1))
            if total > 1 else 0.0)


@cache
def class_mask(origin, row_stride, rows, run_bytes):
    """Union of byte classes over all rows and the first contiguous K run, with wraparound."""
    phases = 0
    classes = PERIOD // CLASS
    if run_bytes >= PERIOD:
        return (1 << classes) - 1
    distinct = min(rows, PERIOD // math.gcd(row_stride, PERIOD))
    for index in range(distinct):
        start = (origin + index * row_stride) % PERIOD
        for bucket in range(start // CLASS, (start + run_bytes - 1) // CLASS + 1):
            phases |= 1 << (bucket % classes)
    return phases


def coincidence_bounds(addresses, row_stride, rows, run_bytes):
    """Pairwise necessary and possible coincidences, not necessarily simultaneous extrema."""
    check(min(row_stride, rows, run_bytes) > 0, 'empty read footprint')
    total = len(addresses)
    if total < 2:
        return 0.0, 0.0
    counts = Counter(class_mask(address % PERIOD, row_stride % PERIOD, rows, run_bytes) for address in addresses)
    forced = sum(count * (count - 1) for mask, count in counts.items() if mask.bit_count() == 1)
    possible = sum(left * right for first, left in counts.items() for second, right in counts.items()
                   if first & second) - total
    pairs = total * (total - 1)
    return forced / pairs, possible / pairs


def forced_coincidence(addresses, row_stride, rows, run_bytes):
    return coincidence_bounds(addresses, row_stride, rows, run_bytes)[0]


@dataclass(frozen=True)
class Path:
    """A log-time path: the fitted exposure multiplies only collision work."""

    pressure: float = 0.0
    reuse: float = 0.0
    locality: float = 0.0
    traffic: float = 0.0
    critical: float = 0.0
    tickets: float = 0.0

    def __sub__(self, other):
        return Path(*(getattr(self, key) - getattr(other, key) for key in self.__dataclass_fields__))

    def log_ratio(self, exposure):
        return (self.pressure * exposure + self.reuse + self.locality + self.traffic
                + self.critical + self.tickets)

    def delta(self, exposure=PRIOR):
        return 100 * math.expm1(self.log_ratio(exposure))


def address_state(regime, kind):
    if kind in ('map0', 'map1', 'column'):
        return replace(regime, mapping=int(kind == 'map1'))
    if kind.startswith('shift'):
        return replace(regime, shift=int(kind[-1]))
    if kind in ('clamp', 'panel', 'strip', 'pitch') or kind.startswith('b'):
        return replace(regime, stagger=0)
    check(kind == 'keep', f'unknown RDNA state {kind}')
    return regime


def rdna_service(regime, state, *, footprint=False, possible=False):
    """Trace the affected physical reads; logical order is a separate constraint."""
    left, right, dest = widths(regime.dtype)
    height, width, step = regime.tile
    rows, cols, depth = regime.rows, regime.cols, regime.depth
    horizontal, vertical = math.ceil(rows / height), math.ceil(cols / width)
    sizes = rows * depth * left, cols * depth * right
    total = sum(sizes) + rows * cols * dest
    kind, _, conversion = state.partition('+')
    packed = kind in ('panel', 'strip', 'pitch')
    split = int(kind[1:].rstrip('crt')) if kind.startswith('b') else 1
    regime = address_state(regime, kind)
    starts = span(regime)
    pressure = 0.0
    for axis, (extent, opposite, size, word) in enumerate([
        (horizontal, vertical, height, left), (vertical, horizontal, width, right)
    ]):
        row_stride = depth * word + (CLASS if kind == 'pitch' and axis == 1 else 0)
        alignment = math.gcd(row_stride, PERIOD) / PERIOD
        split_step = step * (math.ceil(regime.iters / split) if kind.endswith('c') else 1)
        addresses = []
        for tile in range(min(extent, regime.cu)):
            panel = CLASS * tile if packed and axis == 0 else 0
            offset = (tile % starts) * (step << regime.shift) if axis == regime.mapping else 0
            for part in range(split):
                addresses.append(tile * size * row_stride + panel + (offset + part * split_step) * word)
        if footprint:
            local_stride = step * word if kind == 'strip' and axis == 0 else row_stride
            pairs = coincidence_bounds(addresses, local_stride, size, step * word)[int(possible)]
        else:
            pairs = alignment * coincidence(addresses)
        pressure += sizes[axis] / total * pairs / opposite
    shared = sizes[1 - regime.mapping]
    reuse = (shared / total * min(1, (starts - 1) * shared / CACHE)
             / math.ceil(regime.tiles / regime.cu))
    boundary = (horizontal - math.ceil(horizontal * CLASS / PERIOD)) * PERIOD if packed else 0
    saving = sizes[0] / regime.iters if kind == 'strip' else 0
    padding = (cols - 1) * CLASS if kind == 'pitch' else 0
    extra = 2 * split * rows * cols * regime.ws_bytes if split > 1 else 0
    if 'A' in conversion:
        extra += 2 * sizes[0]
    if 'B' in conversion:
        extra += 2 * sizes[1]
    return Path(pressure, math.log1p(reuse), math.log1p((boundary - saving + padding) / total),
                math.log1p(extra / total))


def stream_service(regime, state):
    """Critical bytes on one serial lane of work, plus busiest-queue requests."""
    height, width, step = regime.tile
    left, right, dest = widths(regime.dtype)
    total, iters, cu = regime.tiles, regime.iters, regime.cu
    panel = step * (height * left + width * right)
    output = height * width * dest
    partial = height * width * regime.ws_bytes
    queue = state in ('queue', 'steal')
    check(state in ('keep', 'sk3', 'hybrid_static', 'queue', 'steal'), f'unknown CDNA state {state}')
    grid = total * regime.gsu if state == 'keep' else regime.grid
    check(grid > 0, 'positive worker count required')
    waves = math.ceil(total / cu)
    parts = math.ceil(grid / total) if grid >= total else (2 if total % grid else 1)
    if queue and grid < total:
        path = math.ceil(total / min(grid, cu)) * iters
        parts = 1
    else:
        path = math.ceil(grid / cu) * math.ceil(total * iters / grid)
    traffic = path * panel + waves * output
    if parts > 1:
        stages = parts + 1 if queue or state == 'keep' else 2 * math.ceil(math.log2(parts))
        traffic += waves * stages * partial
    tickets = 0
    if queue:
        claims = math.ceil(total * parts / XCD) + math.ceil(grid / XCD)
        if state == 'steal':
            claims += math.ceil(grid / XCD)
        tickets = claims * LINE
    return Path(critical=math.log(traffic), tickets=math.log1p(tickets / traffic))


def historical_work(regime):
    height, width, step = regime.tile
    return math.ceil(regime.tiles / regime.cu) * height * width * step * regime.iters


@cache
def trace(regime, edit):
    if edit == 'keep':
        return Path()
    if regime.arch in ('gfx942', 'gfx950'):
        if edit == 'steal_increment':
            return stream_service(regime, 'steal') - stream_service(regime, 'queue')
        return stream_service(regime, edit) - stream_service(regime, 'keep')
    check(regime.arch == 'gfx1201' and regime.layout == 'TN', 'unsupported address contract')
    base = rdna_service(regime, 'keep')
    if edit == 'extent_rule':
        edit = 'clamp' if regime.cols > 16 else 'keep'
    if edit.startswith('su0_'):
        changed = replace(regime, mt=regime.alternative_mt)
        delta = rdna_service(changed, 'clamp') - base
        return replace(delta, critical=math.log(historical_work(changed) / historical_work(regime)))
    return rdna_service(regime, edit) - base


@dataclass(frozen=True)
class Overlap:
    """Services in compulsory-byte-time units; serial costs in log time."""

    compute: float
    native: float
    edited: float
    serial_log: float

    def delta(self):
        ratio = max(self.compute, self.edited) / max(self.compute, self.native)
        return 100 * math.expm1(math.log(ratio) + self.serial_log)


@cache
def overlap(regime, edit, *, footprint=False, limit=None):
    """No-fit structural alternative: only an exposed address delay reaches latency."""
    check(limit is None or (footprint and limit in ('lower', 'upper')), 'unrecognized exposure bound')
    if regime.arch in ('gfx942', 'gfx950'):
        return Overlap(0, 1, 1, trace(regime, edit).log_ratio(PRIOR))
    check(regime.arch == 'gfx1201' and regime.layout == 'TN' and regime.batch == regime.gsu == 1,
          'unsupported overlap regime')
    if edit == 'extent_rule':
        edit = 'clamp' if regime.cols > 16 else 'keep'
    left, right, dest = widths(regime.dtype)
    height, width, step = regime.tile
    inputs = regime.rows * left, regime.cols * right
    volume = sum(inputs) * regime.depth + regime.rows * regime.cols * dest
    balance = regime.cu * 2 * 512 * 2.97e9 / 640e9
    slots = math.ceil(regime.tiles / regime.cu) * regime.cu
    compute = 2 * slots * height * width * step * regime.iters / (volume * balance)

    def memory(state):
        cell = address_state(regime, state.split('+')[0])
        path = rdna_service(regime, state, footprint=footprint, possible=limit == 'upper')
        lag = min(cell.depth, (span(cell) - 1) * (step << cell.shift))
        shared_window = lag * inputs[1 - cell.mapping]
        reuse = 0.0 if limit == 'lower' else min(math.expm1(path.reuse), shared_window / volume)
        return 1 + PRIOR * path.pressure + reuse, path.locality + path.traffic

    native, before = memory('keep')
    edited, after = memory(edit)
    return Overlap(compute, native, edited, after - before)


@dataclass(frozen=True)
class Envelope:
    lower_pct: float
    upper_pct: float

    def delta(self):
        return min(self.upper_pct, max(0, self.lower_pct))


def envelope(regime, edit):
    """Conservative signed forecast under uncertain vector issue and shared-panel reuse."""
    low = overlap(regime, edit, footprint=True, limit='lower')
    high = overlap(regime, edit, footprint=True, limit='upper')
    check(low.native <= high.native and low.edited <= high.edited and low.compute == high.compute
          and low.serial_log == high.serial_log, 'inconsistent service interval')
    if regime.arch == 'gfx1201':
        kind = ('clamp' if regime.cols > 16 else 'keep') if edit == 'extent_rule' else edit
        if kind in ('keep', 'clamp', 'map0', 'map1', 'column') or kind.startswith('shift'):
            changed = address_state(regime, kind)
            if changed == regime or span(changed) == span(regime) == 1:
                return Envelope(0.0, 0.0)
    return Envelope(replace(low, native=high.native).delta(), replace(high, native=low.native).delta())


def strata(regime):
    occupancy = regime.tiles / regime.cu
    fill = 'under' if occupancy < 1 else 'one-to-four' if occupancy < 4 else 'four-plus'
    depth = 'short' if regime.iters <= 16 else 'medium' if regime.iters <= 64 else 'long'
    tokens = ('not-token' if regime.arch != 'gfx1201' else 'small' if regime.cols < 256 else
              'transition' if regime.cols < 1024 else 'large')
    return {'occupancy': fill, 'depth': depth, 'token': tokens, 'joint': ':'.join([fill, depth, tokens])}


def calibrate(rows):
    """One slope through the origin; large offsets are not learnable from identities."""
    cross, square = 0.0, 0.0
    for row in rows:
        path = trace(row.regime, row.edit)
        cross += path.pressure * (math.log1p(row.delta_pct / 100) - path.log_ratio(0))
        square += path.pressure**2
    return min(1, max(0, cross / square)) if square else PRIOR


def fit_fold(all_rows, held, axis, name):
    """Disjoint problems even across different dtypes, edit labels and acquisitions."""
    problems = {item.regime.problem for item in held}
    allowed = [item for item in all_rows if item.study == 'r2' and item.edit == 'clamp'
               and item.scope == 'test' and item.regime.problem not in problems
               and (item.case if axis == 'case' else strata(item.regime)[axis]) != name]
    check(not problems.intersection(item.regime.problem for item in allowed), 'problem leak')
    return calibrate(allowed), allowed


def ranks(values):
    ordered = sorted(range(len(values)), key=values.__getitem__)
    result = [None] * len(values)
    start = 0
    while start < len(ordered):
        end = start + 1
        while end < len(ordered) and values[ordered[end]] == values[ordered[start]]:
            end += 1
        for index in ordered[start:end]:
            result[index] = (start + end + 1) / 2
        start = end
    return result


def spearman(left, right):
    if len(set(left)) < 2 or len(set(right)) < 2:
        return None
    centre = (len(left) + 1) / 2
    first, second = [[value - centre for value in ranks(values)] for values in (left, right)]
    return sum(one * two for one, two in zip(first, second, strict=True)) / math.sqrt(
        sum(value**2 for value in first) * sum(value**2 for value in second))


def metrics(rows, predicted):
    actual = [row.delta_pct for row in rows]
    errors = [abs(math.log1p(pred / 100) - math.log1p(obs / 100))
              for pred, obs in zip(predicted, actual, strict=True)]
    noise = [abs(row.delta_pct - pred) <= row.noise_pct for row, pred in zip(rows, predicted)
             if row.noise_pct is not None]
    return dict(n=len(rows), groups=len({row.regime.problem for row in rows}),
                rho=spearman(predicted, actual), med_abs_log=median(errors), factor=math.exp(median(errors)),
                within_noise=mean(noise) if noise else None, n_noise=len(noise),
                within_1pp=mean(abs(obs - pred) <= 1 for obs, pred in zip(actual, predicted)),
                zero_med_abs_log=median(abs(math.log1p(obs / 100)) for obs in actual),
                zero_within_1pp=mean(abs(obs) <= 1 for obs in actual))


def folds(observations):
    """Score the original forecast cohorts, including unmatched grids as intent only."""
    scores, predictions = [], []
    eligible = [item for item in observations if item.scope in ('test', 'intent') or
                (item.scope in ('history', 'repeat') and item.regime.alternative_mt)]
    for axis in ('case', 'occupancy', 'depth', 'token', 'joint'):
        splits = defaultdict(list)
        for row in eligible:
            if axis != 'case' and row.scope not in ('test', 'intent'):
                continue
            splits[row.case if axis == 'case' else strata(row.regime)[axis]].append(row)
        for name, held in sorted(splits.items()):
            exposure, training = fit_fold(observations, held, axis, name)
            paths = [trace(row.regime, row.edit) for row in held]
            fitted = [path.delta(exposure) for path in paths]
            structural = [path.delta() for path in paths]
            for model, values in [('purged', fitted), ('no-fit', structural)]:
                scores.append(dict(axis=axis, fold=name, model=model,
                                   train_n=len(training) if model == 'purged' else 0,
                                   exposure=exposure if model == 'purged' else PRIOR, **metrics(held, values)))
            if axis == 'case':
                for row, path, pred, pure in zip(held, paths, fitted, structural, strict=True):
                    predictions.append(dict(key=row.key, case=name, scope=row.scope, **strata(row.regime),
                                            exposure=exposure, **asdict(path), predicted_pct=pred,
                                            no_fit_pct=pure, observed_pct=row.delta_pct, noise_pct=row.noise_pct))
    return scores, predictions


SUBSTITUTIONS = {
    'both': ('clamp', 'panel', 'strip', 'pitch', 'pitch+withB', 'pitch+withAB', 'strip+withA',
             'b4', 'b4c', 'b8', 'b16'),
    'column': ('clamp', 'column', 'map0'),
    'row': ('clamp', 'map1'),
    'policy': ('clamp', 'extent_rule'),
    'optional': ('keep', 'sk3', 'hybrid_static', 'queue', 'steal'),
    'increment': ('keep', 'steal_increment'),
}


def propose(regime: Regime, requirement, available, exposure=PRIOR):
    """Rank an admissible graph neighbourhood without access to outcome records."""
    allowed = SUBSTITUTIONS[requirement]
    check(regime.arch == 'gfx1201' if requirement not in ('optional', 'increment')
          else regime.arch in ('gfx942', 'gfx950'), 'wrong architecture for requirement')
    actions = [edit for edit in allowed if edit in available]
    check(actions, 'empty admissible set')
    return sorted(((edit, trace(regime, edit).delta(exposure)) for edit in actions), key=lambda pair: pair[1])


def menus(frame):
    """Define comparisons by protocol, not the measured best arm or its noise."""
    if 'extent_rule' in frame:
        yield 'policy', 'policy', {'clamp', 'extent_rule'}
    if 'column' in frame or 'map0' in frame:
        primary = 'column' if 'column' in frame else 'map0'
        yield 'column', 'column', {'clamp', primary}
    if 'map1' in frame:
        yield 'column', 'row', {'clamp', 'map1'}
    if 'b4' in frame:
        yield 'split', 'both', {'clamp', 'b4', 'b4c', 'b8', 'b16'} & frame.keys()
    if 'panel' in frame and 'clamp' in frame:
        yield 'remap', 'both', {'clamp', 'panel', 'pitch', 'strip'} & frame.keys()
    for arm in ('strip+withA', 'pitch+withB', 'pitch+withAB'):
        if arm in frame:
            yield 'remap', 'both', {'clamp', arm}
    if 'sk3' in frame or 'queue' in frame:
        yield 'stream', 'optional', {'keep'} | (frame.keys() & {'sk3', 'hybrid_static', 'queue', 'steal'})
    if 'steal_increment' in frame:
        yield 'stream', 'increment', {'keep', 'steal_increment'}


def context(regime, requirement, actions):
    if requirement in ('column', 'row'):
        wanted = int(requirement == 'row')
        if wanted == regime.mapping:
            return 'mapping identity'
        return 'axis repair' if span(regime) > 1 else 'previously safe flip'
    if requirement == 'policy':
        return 'clamp bypass' if regime.cols <= 16 else 'repeated clamp'
    if requirement == 'increment':
        return 'steal vs queue'
    if requirement == 'optional':
        if 'queue' in actions:
            return 'queue vs DP'
        return 'auto/explicit GSU' if regime.gsu > 1 else 'unsplit DP'
    if 'b4' in actions:
        return 'explicit split'
    return 'pack per call' if any('+' in arm for arm in actions) else 'prepacked'


def decisions(observations, scores):
    scales = {item['fold']: item['exposure'] for item in scores
              if item['axis'] == 'case' and item['model'] == 'purged'}
    frames = defaultdict(dict)
    for row in observations:
        if row.scope in ('test', 'control'):
            frames[row.study, row.cell][row.edit] = row
    for (study, cell), frame in sorted(frames.items()):
        for family, requirement, actions in menus(frame):
            regimes = {frame[action].regime for action in actions - {'keep'}}
            check(len(regimes) == 1, 'mismatched geometry')
            regime = regimes.pop()
            baseline = 'keep' if 'keep' in actions else 'clamp'
            for fold in ([family, 'removal'] if baseline == 'clamp' and family != 'policy' else [family]):
                ranking = propose(regime, requirement, actions, scales[fold])
                check(len(ranking) == len(actions) >= 2, f'incomplete menu: {study}/{cell}')
                choice, predicted = ranking[0]
                observed = {arm: 0.0 if arm == 'keep' else frame[arm].delta_pct for arm, _ in ranking}
                winner = min(observed, key=observed.get)
                best_rank = list(observed).index(winner) + 1
                signal = observed[baseline] - observed[winner]
                regret = observed[choice] - observed[winner]
                error = abs(predicted - observed[choice])
                null_fail = any('null CI fails' in frame[arm].detail for arm in actions - {'keep'})
                floor = frame[choice].noise_pct if choice != 'keep' else None
                yield dict(fold=fold, study=study, cell=cell, requirement=requirement,
                           context=context(regime, requirement, actions),
                           ranked='>'.join(observed), tie=ranking[0][1] == ranking[1][1],
                           choice=choice, predicted_pct=predicted, observed_pct=observed[choice],
                           best=winner, best_rank=best_rank, best_pct=observed[winner],
                           baseline=baseline, available_pp=signal, regret_pp=regret,
                           improvement=signal > 1, null_failed=null_fail, choice_noise_pct=floor,
                           hit_noise=floor is not None and signal > 1 and regret <= 1 and error <= floor
                           and not null_fail,
                           hit_1pp=choice != 'keep' and signal > 1 and regret <= 1 and error <= 1
                           and not null_fail)


def pattern(item):
    regime, edit = item.regime, item.edit
    if item.scope == 'repeat':
        return 'repeat clamp'
    if item.scope == 'intent':
        return 'grid mismatch'
    if edit in ('column', 'map0', 'map1'):
        return context(regime, 'row' if edit == 'map1' else 'column', {edit})
    if edit == 'clamp':
        return 'live removal' if span(regime) > 1 else 'inert removal'
    if edit == 'extent_rule':
        return context(regime, 'policy', {edit})
    if edit == 'sk3':
        return 'auto GSU' if regime.auto_gsu and regime.gsu > 1 else 'static edit'
    return edit


def graph_record(rows, predictions):
    """Compact edge catalogue; exact per-cell deltas and evidence keyed into the CSVs."""
    by_key = {pred['key']: pred for pred in predictions}
    groups = defaultdict(list)
    for item in rows:
        if item.key in by_key:
            groups[item.edit, pattern(item)].append(item)
    records = []
    for (edit, role), frame in sorted(groups.items()):
        kind, path = operation(edit)
        if role == 'repeat clamp':
            path = 'Repeated incumbent with StaggerU off; no solution change'
        recoveries = [row.vs_clamp_pct for row in frame if row.vs_clamp_pct is not None]
        costs = [row.pack_us for row in frame if row.pack_us is not None]
        values = [by_key[item.key]['predicted_pct'] for item in frame]
        evidence = {'edit': edit, 'regime_filter': role, 'op': kind, 'path': path, 'scope': frame[0].scope,
                    'n': len(frame), 'predicted_pct': round(median(values), 4),
                    'measured_pct': round(median(item.delta_pct for item in frame), 4),
                    'measured_range_pct': [round(func(item.delta_pct for item in frame), 4)
                                           for func in (min, max)]}
        if recoveries and edit != 'clamp':
            evidence['median_vs_clamp_pct'] = round(median(recoveries), 4)
        if costs:
            evidence['median_standalone_pack_us'] = round(median(costs), 4)
        records.append(evidence)
    return {
        'session': 'codex-graph', 'scope': 'retrospective independent back-test, no new timings',
        'unit': 'latency percent vs declared reference, negative faster; medians are not paired effects',
        'evidence': {'measurements': 'graph/codex/measurements.csv', 'predictions': 'graph/codex/predictions.csv',
                     'join': 'key=study/cell/edit; source contains raw file:lines; regime_filter=pattern(row)',
                     'replication': 'graph/codex/p3-replay.csv; edit_id -> edits.id; separate panel, never pool',
                     'rankings': 'graph/codex/decisions.csv', 'derivation': 'tools/codex_graph_model.py:trace',
                     'recovery': 'graph/codex/recovery-prices.csv; decision_line -> rankings; pattern -> patterns.id',
                     'recovery_folds': 'graph/codex/recovery-folds.csv; axis,fold -> folds.csv (purged)',
                     'reachability': 'graph/codex/recovery-bounds.csv; necessary exposure intervals, not estimates'},
        'admissible_edit_templates': SUBSTITUTIONS,
        'caution': 'Proposal only. Keep failed nulls visible. Historical selection is not a substitution.',
        **projection(groups, records, rows, by_key, trace),
    }


def build(observations, verify):
    scores, predictions = folds(observations)
    rankings = list(decisions(observations, scores))
    for name, content in [('folds', scores), ('predictions', predictions), ('decisions', rankings)]:
        publish(OUT / f'{name}.csv', table(content), verify)
    record = graph_record(observations, predictions)
    publish(ROOT / 'graph/edits/codex-graph-recovery.json', json.dumps(record, indent=2) + '\n', verify)
    print(f'{len(scores) // 2} folds x 2 models; {len(predictions)} predictions; {len(rankings)} decisions')
    for result in scores:
        if result['axis'] == 'case' and result['model'] == 'purged':
            print(result['fold'], 'n', result['n'], 'rho', result['rho'],
                  'med|log|', round(result['med_abs_log'], 4), 'in noise', result['within_noise'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true', help='validate committed output byte-for-byte')
    mode.add_argument('--explain', metavar='STUDY/CELL/EDIT', help='explain one case-held prediction')
    args = parser.parse_args()
    observations = collect()
    publish(OUT / 'measurements.csv', table([item.record() for item in observations]), True)
    if args.explain:
        target = next((row for row in observations if row.key == args.explain), None)
        if not target or target.scope != 'test':
            parser.error('use a test row from graph/codex/predictions.csv')
        held = [row for row in observations if row.case == target.case and row.scope in ('test', 'intent')]
        exposure, training = fit_fold(observations, held, 'case', target.case)
        path = trace(target.regime, target.edit)
        print(json.dumps(dict(regime=asdict(target.regime), operation=operation(target.edit),
                              path=asdict(path), exposure=exposure, train=len(training),
                              predicted_pct=path.delta(exposure), measured_pct=target.delta_pct,
                              noise_pct=target.noise_pct, evidence=target.source), indent=2))
    else:
        build(observations, args.check)


if __name__ == '__main__':
    main()
