#!/usr/bin/env python3
"""Usage: python3 -B polymorphic-tensile/tools/review13_e3.py {--self-test,--frozen,--d37 DIR}.

Independent statistics for 1d48cba7d55:E3.md and b505aa932f0:F1–F8.
No product, scorer or worker imports. Input times are in microseconds.
"""

import argparse
from collections import Counter
from fractions import Fraction
import json
from math import hypot, isfinite, log, sqrt
from pathlib import Path
from random import Random
from statistics import median

from review9_clock import blob, require, sha
from review13_receipts import ROOTS, digest, parse


FORECAST = 'e9fafa6d05f1a4d1c283aa5f12fb5988616397c0'
MANIFEST = '08dd957c02e4c838f0d9d2a73d00ceda284ca606069f89274c7bbb89462684bc'
SESSION = 'sessions/codex-p13-origami/'


def pinned(raw, checksum):
    require(sha(raw) == checksum, 'changed evidence file')
    return json.loads(raw)


def integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def frozen_panel():
    """Join the two independently frozen sets by index, identity and input digest."""
    def read(name, checksum):
        return pinned(blob(FORECAST, SESSION + name), checksum)

    def collect(index, prefix):
        rows = []
        for lane, item in enumerate(index['shards']):
            shard = read(prefix + item['path'], item['sha256'])
            require(shard['lane'] == lane and [row['index'] for row in shard['rows']] ==
                    list(range(lane, 400, 8)), 'bad shard order')
            rows.extend(shard['rows'])
        return sorted(rows, key=lambda row: row['index'])

    manifest = read('forecasts/manifest.json', MANIFEST)
    sample = read('e3-sample.json', manifest['sample_index_sha256'])
    forecasts = collect(manifest, 'forecasts/')
    require(digest(forecasts) == manifest['rows_sha256'], 'changed forecasts')
    panel = []
    for source, forecast in zip(collect(sample, ''), forecasts, strict=True):
        require(all(source[field] == forecast[field] for field in
                    ('index', 'lane', 'split', 'solution_uid')) and forecast['to'] == 1 and
                source['restricted_sha256'] == forecast['logic_sha256'], 'changed incumbent')
        panel.append(dict(source, edit_id=forecast['edit_id'], plan_sha256=forecast['plan_sha256'],
                          **forecast['scores']))
    require(digest([row['edit_id'] for row in panel]) == manifest['edit_ids_sha256'] and
            queues(panel) == manifest['orders'], 'changed IDs or queues')
    return panel


def commands(key, installed_index):
    """Rebuild the two invocations without using the product's argv builder."""
    base = ['hipblaslt-bench']
    for name in ('m', 'n', 'k', 'batch_count', 'transA', 'transB', 'a_type', 'b_type',
                 'c_type', 'd_type', 'compute_type'):
        base.extend([('-' if len(name) == 1 else '--') + name, str(key[name])])
    base.extend(['--alpha', '1', '--beta', '0', '--c_equal_d', '--api_method', 'cpp',
                 '--algo_method', 'index', '--solution_index', str(installed_index),
                 '--print_kernel_info', '--uniform_summation_order',
                 str(key['uniform_summation_order']), '--workspace', '268435456'])
    if key['bias_vector']:
        base.extend(['--bias_vector', '--bias_type', 'f32_r'])
    for scale in ('scaleA', 'scaleB', 'scaleC', 'scaleD'):
        if key[scale]:
            base.extend(['--' + scale, '1'])
    timing = ['-j', '4', '-i', '48', '--use_gpu_timer']
    return [base + timing, base + ['--splitk', '1'] + timing] * 5


def bound_row(run, case, identifier, span, manifest, manifest_hash, context):
    """Recreate the journal's initial identity and checkpoint binding from launch pins."""
    index = case['index']
    lane = str(index % 8)
    identity = case['identity']
    root = '$DATA/codex-detaxis/host/build-gfx942'
    release = f"$DATA/{ROOTS[identity['wire']]}/inputs/{identity['release']}"
    environment = dict(PT_GPU=lane, HIP_VISIBLE_DEVICES=lane, OMP_NUM_THREADS='1',
                       LD_PRELOAD=None, LD_AUDIT=None, HIPBLASLT_TENSILE_LIBPATH=release,
                       LD_LIBRARY_PATH=f'{root}/library:{root}/tensilelite:$ROCM/lib')
    initial = dict(schema='optgraph.verify/1', verifier='bench', edit_id=identifier,
                   index=index, lane=int(lane), case=case['case'], solution_uid=case['solution_uid'],
                   stage_digests=case['stage_digests'], verifier_git=manifest['verifier_git'],
                   label_source_sha256=manifest['label_source_sha256'], environment=environment,
                   provenance=manifest['provenance'], manifest_sha256=manifest_hash,
                   binary_sha256=manifest['binaries']['hipblaslt-bench'], context_sha256=context,
                   library_manifest_sha256=manifest['library_manifest_sha256'], bitwise_ok=None,
                   noise_floor_pct=0, repeats=5)
    journal = pinned((run / 'records' / f'{index:03}.json').read_bytes(), span['record_sha256'])
    require(span['index'] == index and digest({key: journal[key] for key in initial}) == digest(initial),
            'wrong row provenance')
    receipt = pinned((run / 'slots' / (identifier + '.json')).read_bytes(), journal['receipt_sha256'])
    checksum = receipt.pop('checkpoint_sha256')
    initial.update(argv=[], decision='error', s_median_us=None, t_median_us=None, ln_ratio=None)
    binding = dict(record=initial, commands=case['argv'][:2], kernel_name='', solution_name='',
                   stages=case['stage_digests'], retain_stdout=True)
    require(checksum == digest(receipt) and receipt['schema'] == 'optgraph.checkpoint/1' and
            receipt['binding_sha256'] == digest(binding), 'unbound checkpoint')
    key = case['key']
    bias_off = None if key['bias_vector'] else {2: 'f16_r', 14: 'bf16_r'}[key['bias_type']]
    return raw_slots(run, case, journal, receipt, bias_off)


def raw_slots(run, case, journal, receipt, bias_off_type=None):
    """Verify every successful prefix, including those before a failed call."""
    attempts = receipt['attempted']
    failure = receipt['failure']
    slots = receipt['slots']
    require(integer(attempts) and 1 <= attempts <= 10 and len(slots) == attempts and
            journal['pending'] is False and receipt['pending'] is None and
            journal['slots'] == slots and journal['argv'] == case['argv'][:attempts],
            'slot order or completion mismatch')
    directory = run / 'slots' / f"{case['index']:03}"
    expected = [f"{ordinal}-{'ST'[ordinal % 2]}.log" for ordinal in range(attempts)]
    require(sorted(path.name for path in directory.iterdir()) == expected, 'unexpected slot logs')
    times = []
    for ordinal, (slot, filename) in enumerate(zip(slots, expected, strict=True)):
        arm = 'ST'[ordinal % 2]
        raw = (directory / filename).read_bytes()
        require(slot['arm'] == arm and integer(slot['slot']) and slot['slot'] == ordinal and
                sha(raw) == slot['sha256'],
                'changed slot')
        if failure is not None and ordinal == attempts - 1:
            require(isinstance(failure, str) and failure and slot['us'] is None and
                    journal['decision'] == 'error' and journal['detail'] == failure and
                    journal['completed_us'] == receipt['samples'] == times, 'bad partial record')
            return None
        elapsed = parse(raw, case['argv'][ordinal], case['solution_uid'],
                        case['stage_digests'][arm], bias_off_type=bias_off_type)
        require(integer(slot['code']) and slot['code'] == 0 and positive(slot['us']) and
                slot['us'] == elapsed,
                'unconfirmed time')
        times.append(elapsed)
    measured = observation(times)
    require(times == receipt['samples'] and journal['pairs_us'] ==
            [dict(S=base, T=edit) for base, edit in zip(times[::2], times[1::2], strict=True)],
            'sample mismatch')
    require(journal['bitwise_ok'] is None and journal['noise_floor_pct'] == 0 and
            all(journal[key] == measured[key] for key in ('s_median_us', 't_median_us', 'ln_ratio')),
            'inconsistent sign journal')
    baseline, edited = measured['s_median_us'], measured['t_median_us']
    sign = 'win' if edited < baseline else 'loss' if edited > baseline else 'unresolved'
    require(journal['decision'] == sign, 'wrong journal sign')
    return measured


def rehearse(directory):
    """Exercise the raw reader on exposed D37 data only. Never join D37 times to E3."""
    prereg = json.loads(blob('56fa9f74a38', 'graph/claude-steer-12/e1c-freeze.json'))
    roster = pinned((directory / 'bench.json').read_bytes(), prereg['roster_sha256'])
    run = directory / 'run'
    counts = Counter()
    for index, identifier in enumerate(roster['order']):
        journal = json.loads((run / 'records' / f'{index:03}.json').read_bytes())
        receipt = pinned((run / 'slots' / (identifier + '.json')).read_bytes(),
                         journal['receipt_sha256'])
        counts[raw_slots(run, roster['cases'][identifier], journal, receipt)['decision']] += 1
    require(counts == dict(win=113, loss=130, unresolved=29), 'D37 regression')
    print('D37 rehearsal only:', dict(counts))


def positive(value):
    return type(value) in (int, float) and isfinite(value) and value > 0


def interval(event):
    start, end = event['start_ns'], event['end_ns']
    require(integer(start) and integer(end) and 0 <= start <= end, 'invalid interval')
    return start, end


def lane_cost(status, guard):
    """F7: include idle probes and gaps, not the pre-lane stagger."""
    previous, terminal = interval(status)
    events = list(guard['attempts'])
    require(events or 'halt' in guard, 'missing first attempt')
    if 'before' in guard:
        events.append(guard['before']['meta'])
    if 'device' in guard:
        events.append(guard['device'])
    if 'halt' in guard:
        require(status['state'] == 'prebench_refusal' and not status['spans'] and
                'after' not in status and 'device' not in guard and
                guard['halt']['reason'] == status['reason'] and
                status['reason'] in ('pool on hold', 'low disk'), 'invalid safety stop')
        events.append(guard['halt'])
    first = interval(events[0])[0]
    events.extend(status['spans'])
    if 'after' in status:
        events.append(status['after']['meta'])
    for event in events:
        start, end = interval(event)
        require(previous <= start and end <= terminal, 'event outside worker or out of order')
        previous = end
    return terminal - first


def observation(times):
    """Reconstruct the 1% decision from STST... log values, not a journal label."""
    require(len(times) == 10 and all(map(positive, times)), 'invalid five-pair observation')
    arms = times[::2], times[1::2]
    baseline, edited = map(median, arms)
    ratio = log(edited / baseline)

    def log_sd(arm):
        values = [Fraction.from_float(log(sample)) for sample in arm]
        variance = (sum(value * value for value in values) - sum(values)**2 / 5) / 4
        return sqrt(float(variance))

    dispersion = hypot(*map(log_sd, arms))
    change = 100 * (edited - baseline)
    decision = 'unresolved'
    if abs(ratio) > dispersion and abs(change) > baseline:
        decision = 'win' if change < 0 else 'loss'
    return dict(ln_ratio=ratio, decision=decision, dispersion_log=dispersion,
                s_median_us=baseline, t_median_us=edited)


def primary(differences):
    """Input in frozen index order. The order statistics in E3.md are one-based."""
    count = len(differences)
    if not count:
        return dict(n=0, median=None, interval=None, verdict=None)
    require(all(map(isfinite, differences)), 'nonfinite error')
    draw = Random(130304).randrange
    distribution = sorted(median([differences[draw(count)] for _ in range(count)])
                          for _ in range(20_000))
    low, high = distribution[499], distribution[19_499]
    return dict(n=count, median=median(differences), interval=[low, high],
                verdict=None if count < 100 else ('pass' if high < 0 else 'fail'))


def wilson(wins, count):
    if not count:
        return None
    critical = 1.959963984540054
    center = wins + critical**2 / 2
    width = critical * sqrt(wins * (count - wins) / count + critical**2 / 4)
    return [max(0., (center - width) / (count + critical**2)),
            min(1., (center + width) / (count + critical**2))]


def queues(rows):
    def structural(index):
        row = rows[index]
        return row['split'], row['key']['m'] * row['key']['n'], row['edit_id']

    def predicted(index):
        score = rows[index]['formocast']
        missing = score['status'] != 'ok'
        delta = 0 if missing else score['predicted_delta_pct']
        require(type(delta) in (int, float) and isfinite(delta), 'bad forecast')
        return missing, delta, structural(index)

    return {name: sorted(range(len(rows)), key=order)
            for name, order in [('structural', structural), ('formocast', predicted)]}


def summarize(rows, observations, lane_ns):
    """Observations maps verified indices to observation() outputs; never fill a missing row."""
    require([row['index'] for row in rows] == list(range(400)) and
            len({row['edit_id'] for row in rows}) == 400, 'invalid frozen order')
    require(set(observations) <= set(range(400)), 'unexpected observation')
    require(len(lane_ns) == 8 and all(integer(cost) and cost >= 0 for cost in lane_ns),
            'invalid lane costs')
    differences = []
    wins = set()
    statuses = Counter()
    for index in sorted(observations):
        observed = observations[index]
        if observed['decision'] == 'win':
            wins.add(index)
        score = rows[index]['formocast']
        statuses[score['status']] += 1
        if score['status'] == 'ok':
            require(positive(score['edit_us']) and positive(score['base_us']), 'invalid ok endpoints')
            forecast = log(score['edit_us'] / score['base_us'])
            actual = observed['ln_ratio']
            differences.append(abs(actual - forecast) - abs(actual))

    def capture(prefix):
        found = len(wins.intersection(prefix))
        return dict(wins=found, missing=len(set(prefix) - observations.keys()),
                    fraction=found / len(wins) if wins else None)

    verified = len(observations)
    seconds = sum(lane_ns) / 1e9
    return dict(q1=primary(differences), verified_formocast=dict(statuses),
                q2=dict(verified=verified, wins=len(wins), rate=len(wins) / verified if verified else None,
                        interval=wilson(len(wins), verified), seconds=seconds,
                        seconds_per_win=seconds / len(wins) if wins else None),
                q3={name: {limit: capture(order[:limit]) for limit in (40, 80)}
                    for name, order in queues(rows).items()})


def self_test():
    require(observation([100., 99.] * 5)['decision'] == 'unresolved', 'strict floor')
    require(observation([100., 98.] * 4 + [100., 40.])['decision'] == 'unresolved', 'spread')
    require(observation([100., 102.] * 5)['decision'] == 'loss', 'slowdown')
    require(primary([])['interval'] is None and primary([-1.] * 99)['verdict'] is None, 'F2')
    require(primary([0.] * 100)['verdict'] == 'fail', 'strict endpoint')
    score = dict(status='ok', base_us=100., edit_us=90., predicted_delta_pct=-10.)
    rows = [dict(index=index, edit_id=f'{index:03}', split=2, key=dict(m=1, n=2),
                 formocast=score) for index in range(400)]
    rows[0]['formocast'] = dict(status='unsupported')
    observed = {index: observation([100., 90.] * 5) for index in range(102) if index != 1}
    result = summarize(rows, observed, [10**9] * 8)
    require(result['q1']['n'] == 100 and result['q1']['verdict'] == 'pass', 'eligible denominator')
    require(result['q2']['wins'] == 101 and result['q2']['seconds_per_win'] == 8 / 101, 'Q2')
    require(result['q3']['formocast'][40]['wins'] == 39 and queues(rows)['formocast'][-1] == 0,
            'missing position or abstention')
    require(summarize(rows, {}, [0] * 8)['q2']['rate'] is None, 'no verified rows')
    status = dict(start_ns=2, end_ns=10, spans=[])
    require(lane_cost(status, dict(attempts=[dict(start_ns=3, end_ns=7)])) == 7, 'refusal cost')
    stopped = dict(status, state='prebench_refusal', reason='pool on hold')
    halt = dict(start_ns=8, end_ns=9, reason=stopped['reason'])
    require(lane_cost(stopped, dict(attempts=[], halt=halt)) == 2, 'initial hold cost')
    require(lane_cost(stopped, dict(attempts=[dict(start_ns=3, end_ns=7)], halt=halt)) == 7,
            'hold between probes')
    for start, end in [(0, 3), (3, 11), (5, 4), (True, 5), (3., 4)]:
        try:
            lane_cost(status, dict(attempts=[dict(start_ns=start, end_ns=end)]))
        except ValueError:
            continue
        raise ValueError('invalid event admitted')
    print('Synthetic Q1–Q3 and event boundaries passed; no campaign results.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--self-test', action='store_true')
    mode.add_argument('--frozen', action='store_true')
    mode.add_argument('--d37', type=Path)
    args = parser.parse_args()
    if args.self_test:
        self_test()
    elif args.frozen:
        panel = frozen_panel()
        print(len(panel), 'frozen removals:', dict(Counter(row['formocast']['status'] for row in panel)))
    else:
        rehearse(args.d37)
