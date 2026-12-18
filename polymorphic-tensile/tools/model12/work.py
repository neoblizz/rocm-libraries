"""Usage: tools/cover11/cpu.sh python3 -B -m model12.work --check-refusal (no service table was admitted)."""

from collections import Counter
from itertools import product
from math import isclose, isfinite, log
import sys

from busyrate9 import neighbors, predict, reduction
from eval10 import panel
from graph_origami import backend, extensions
from graph_origami.evidence import encode, parse, require, sha, unique, verified
from model12 import ga4, pricing, replay, work_probe, work_rates
from perfwave9.forecast import graph_input
from perfwave9.panel import compact


OUTPUT_BYTES = {'fp8': 1, 'bf8': 1, 'f16': 2, 'bf16': 2, 'f32': 4}
LAUNCH = 9900
CLOCK = 2.1
METHODS = ['Fp8', 'Fp8+W', 'zero']
REFUSAL = '9e6707c833d16dcd9179dbdc6f7a417db5c7ee68'


class WorkService:
    def __init__(self, cells):
        keys = ('parts', 'threads', 'output_bytes', 'tiles', 'words')
        self.rates = unique((tuple(cell[key] for key in keys), tuple(cell[role] for role in work_rates.ROLES))
                            for cell in cells)
        require(self.rates.keys() == {(count, threads, width, tiles, words) for count in work_probe.SPLITS
                for threads, width, tiles, words in product(work_probe.THREADS, work_probe.BYTES,
                                                           work_probe.counts(count), work_probe.WORDS)}
                and all(isfinite(rate) for rates in self.rates.values() for rate in rates), 'invalid work service')

    def lookup(self, shape):
        parts, width, dest = (shape[key] for key in ('parts', 'threads', 'output_bytes'))
        require(width in work_probe.THREADS and dest in work_probe.BYTES, 'unsupported wave or output width')
        return {name: ga4.interpolate(work_probe.counts(parts), shape['tiles'], lambda tiles: ga4.interpolate(
                work_probe.WORDS, shape['words'], lambda words: self.rates[parts, width, dest, tiles, words][index]))
                for index, name in enumerate(work_rates.ROLES)}


def schedule(row, kernel, pair):
    cell, recipe = row['cell'], kernel['recipe']
    size = recipe['size']
    require(row['arch'] == recipe['arch'] == 'gfx942' and cell['batch'] == 1 and kernel['static'] is True
            and row['ga'] == size['globalAccumulation'] == 3 and kernel['mbsk'] == 0
            and row['scale_ab'] == kernel['scale_ab'] == 'Scalar'
            and {cell['dtype'], cell['dtypeB']} <= pricing.FP8 and row['out'] == kernel['out'] in OUTPUT_BYTES
            and not any(backend.cache_hint(size, side) for side in 'AB')
            and set(pair) == {'S', 'T'} and all(len(arm['launches']) == 1 for arm in pair.values()),
            'outside the X1 inline work contract')
    split, single = (pair[arm]['launches'][0] for arm in 'ST')
    for arm, launch in zip('ST', (split, single), strict=True):
        packed = launch['raw']
        require(packed[1] == pair[arm]['control'] and packed[1] & 0x3fff == pair[arm]['gsu'] == launch['gsu']
                and packed[3] == launch['groups'] and packed[4:8] == [cell['M'], cell['N'], 1, cell['K']]
                and launch['symbol'] == row['symbol'] and launch['width'] == kernel['threads'], 'unbound main')
    threads = split['width']
    grid, tiles = split['groups'], single['groups']
    parts = split['raw'][1] & 0x3fff
    words, remainder = divmod(cell['MT0'] * cell['MT1'], threads)
    waves = threads // 64
    require(parts == row['natural'] > 1 and single['gsu'] == row['parts'] == 1
            and 0 < tiles == row['tiles'] and grid == tiles * parts
            and size['WavefrontSize'] == 64 and size['waveNum'] == waves and threads == waves * 64
            and size['macroTile'] == [cell['MT0'], cell['MT1'], 1]
            and split['space'] == grid * cell['MT0'] * cell['MT1'] * 4 and single['space'] == 0, 'schedule drift')
    if parts not in work_probe.SPLITS or threads not in work_probe.THREADS:
        return 'unmeasured split count or thread width'
    if grid > 304:
        return 'outside single-round support'
    if remainder or not work_probe.WORDS[0] <= words <= work_probe.WORDS[-1]:
        return 'noninteger or unmeasured words per lane'
    planes = 1 if parts == 2 else parts
    return dict(parts=parts, threads=threads, output_bytes=OUTPUT_BYTES[row['out']], tiles=tiles,
                grid=grid, words=words, waves=waves, tickets=tiles * waves, producer_waves=tiles * planes * waves,
                nonterminal_waves=(grid - tiles) * waves, terminal_waves=tiles * waves, partial_reads=planes,
                adds=parts - 1, strategy='fixed-last' if parts == 2 else 'election')


def native_charge(row, recipe, item, baseline, fp8, control):
    graph, rates = pricing.inputs()[2:]
    api = backend.binding(predict.NATIVE)
    cell, _ = graph_input(row, recipe, item, graph, predict.NATIVE)
    spec = backend.arguments(recipe, cell)
    launch = control['launch']
    require(sha(encode(spec)) == control['spec'] and launch['grid'] == item['launches'][0]['groups']
            and cell['uso'] == 1 and cell['GA'] == 3 and cell['GSU'] == item['gsu'] == launch['parts']
            and fp8['pressure'] == pricing.fnuz.pressure(row, control['misses']), 'changed Fp8 input')
    arguments = backend.native(spec, revision=predict.NATIVE)
    options = extensions.options(api, launch, 'all')
    options.compute_clocks_ghz = neighbors.rates(rates, fp8['pressure'])
    active = api.estimate_with_mechanisms(*arguments, options)
    require(active.cycles == baseline and active.compute_clock_ghz == fp8['ghz'] and active.grid == launch['grid']
            and active.rounds == 1 and not active.fixup_cycles and not active.queue_cycles, 'different Fp8 state')
    if item['gsu'] == 1:
        return 0.
    original = reduction.native()[0].service(*arguments, options, item['launches'][0]['width'], 0, 0., 0.)
    charge = dict(zip(reduction.FIELDS, original, strict=True))
    require(charge['original'] == baseline and 0 < charge['old'] <= charge['epilogue'] < baseline
            and charge['store_floor'] == 0, 'native tree work not isolated')
    return charge['old']


def replace(shape, baseline, clocks, old, rates):
    grid, tiles = shape['grid'], shape['tiles']
    before, after = baseline['S'], baseline['T']
    require(all(isfinite(value) and value > 0 for value in (*clocks.values(), *baseline.values()))
            and 0 < old < before - LAUNCH, 'invalid native work')
    extra = {role: shape[role + '_waves'] * rates[role] for role in work_rates.ROLES}
    work = sum(extra.values())
    increment = work / grid * CLOCK / clocks['S']
    source = before - old + increment
    q_source = (before - LAUNCH - old) * grid * clocks['S'] / CLOCK + work
    q_target = (after - LAUNCH) * tiles * clocks['T'] / CLOCK
    require(backend.valid_cost(source) and isfinite(q_source) and isfinite(q_target) and min(q_source, q_target) > 0
            and isclose((source - LAUNCH) * grid * clocks['S'] / CLOCK, q_source, rel_tol=1e-12),
            'invalid replacement or Q closure')
    cycles = dict(S={'Fp8': before, 'Fp8+W': source}, T={'Fp8': after, 'Fp8+W': after})
    delta = {method: 100 * (after / cost - 1) for method, cost in cycles['S'].items()}
    delta['zero'] = 0.
    return dict(cycles=cycles, delta_pct=delta, sign={key: (value > 0) - (value < 0) for key, value in delta.items()},
                work=dict(schedule=shape, rates=rates, increment_by_role=extra, old=old, replacement=increment,
                          ghz=clocks, Qhat_S=q_source, Qhat_T=q_target, log_Q_ratio=log(q_target / q_source)))


def calculate(frame, traces, service, *, power_cap_w, cus):
    """M9/M10 algebra only. No service table passed the gate; never substitute a partial one."""
    require(frame['abi'] == 'abi1' and frame.get('extension', 'x1') == 'x1' and (power_cap_w, cus) == (750, 304),
            'expected the X1 device contract')
    roster = unique((row['id'], row) for row in frame['rows'])
    require(roster and roster.keys() == traces.keys(), 'different request and packet set')
    shapes = {case: schedule(row, frame['kernels'][row['uid']], traces[case]) for case, row in roster.items()}
    result, allowed = {}, []
    for case, shape in shapes.items():
        row = roster[case]
        if isinstance(shape, str):
            identity = {key: row[key] for key in ('uid', 'body', 'problem', 'ga', 'natural', 'parts')}
            result[case] = dict(identity, packets_sha256=sha(compact(traces[case])), abstain=shape,
                                cycles=None, delta_pct=None, sign=None, work=None)
        else:
            allowed.append(row)
    if not allowed:
        return result
    require(isinstance(service, WorkService), 'no admitted wave-work calibration')
    bound = {row['id']: traces[row['id']] for row in allowed}
    for case, current, bills, controls in pricing.calculate(dict(frame, rows=allowed), bound,
                                                           power_cap_w=power_cap_w, cus=cus):
        row = roster[case]
        recipe = frame['kernels'][row['uid']]['recipe']
        require(current['default'] == 'Fp8' and not current['native_fallback']
                and current['packets_sha256'] == sha(compact(traces[case])), 'not an incumbent Fp8 pair')
        baseline = {arm: current['cycles'][arm]['Fp8'] for arm in 'ST'}
        clocks = {arm: bills[arm]['fp8']['ghz'] for arm in 'ST'}
        charges = {arm: native_charge(row, recipe, traces[case][arm], baseline[arm], bills[arm]['fp8'], controls[arm])
                   for arm in 'ST'}
        require(charges['T'] == 0., 'unsplit reduction')
        price = replace(shapes[case], baseline, clocks, charges['S'], service.lookup(shapes[case]))
        require(price['delta_pct']['Fp8'] == current['predicted_delta'], 'P1 changed')
        identity = {key: current[key] for key in ('uid', 'body', 'problem', 'ga', 'natural', 'parts', 'packets_sha256')}
        result[case] = dict(price, abstain=None, **identity)
    require(result.keys() == roster.keys(), 'partial price set')
    return result


def verify_refusal():
    decision = parse(verified('graph/edits/codex-model12-work-refusal.json', REFUSAL))
    evidence = decision['evidence']
    pin = decision['predicted_delta']['pin']
    raw = verified(work_rates.LEDGER, REFUSAL)
    require(sha(raw) == evidence['sha256'] and decision['measured_delta'] is None
            and decision['coverage']['admitted_cells'] == 0, 'refusal record drift')
    records = [parse(line) for line in raw.splitlines()]
    failed = records[evidence['line'] - 1]
    require(failed['kind'] == 'busyrate9-capture' and failed['id'] == evidence['capture']
            and failed['gpu'] == evidence['gpu'] and failed['rc'] == 1 and records[0]['commit'] == pin
            and records[-1]['codes'] == evidence['exit_codes'] and sum(item['kind'] == 'busyrate9-capture'
                and item['rc'] == 0 for item in records) == decision['coverage']['complete_captures'], 'changed refusal')
    fields, reason = failed['stdout'][-1].split('REJECT ')
    require(reason == evidence['error'] and len(fields.split()) == 4 + 3 * 5
            and fields.split()[:4] == ['VISIT', '76', '4', '5'], 'different failed slot')
    try:
        work_rates.archive(pin)
    except ValueError as error:
        require(str(error) == 'incomplete work tranche', 'unexpected refusal')
    else:
        raise ValueError('admitted the rejected calibration')
    require(not work_rates.RATES.exists() and not work_rates.RESULT.exists(), 'unexpected service artifact')
    return 'work1: incomplete work tranche, 27/36 captures, slot BAAB[3], no rates or prices'


def historical_counts():
    counts = Counter()
    for group in ('L3', 'L4'):
        frame = parse(replay.artifact(group, 'plan.json'))
        panel.attach_kernels(frame, replay.artifact(group, 'kernels.json'))
        traces = pricing.bind(frame, replay.artifact(group, 'packets.tsv').decode('ascii'))
        for row in frame['rows']:
            if row['ga'] == 3 and row['natural'] > 1:
                shape = schedule(row, frame['kernels'][row['uid']], traces[row['id']])
                require(isinstance(shape, dict) and shape['threads'] == 256 and
                        row['cell']['K'] % (row['cell']['DU'] * shape['parts']) == 0, 'historical geometry drift')
                counts[shape['parts']] += 1
    require(counts == {2: 686, 4: 213, 8: 101}, 'wrong L3/L4 removals')
    return counts


if __name__ == '__main__':
    if sys.argv[1:] != ['--check-refusal']:
        sys.exit('P2b refused: no admitted wave-work calibration. No input opened. Use --check-refusal.')
    print(verify_refusal())
    print('L3/L4 method-0 schedules only:', historical_counts())
