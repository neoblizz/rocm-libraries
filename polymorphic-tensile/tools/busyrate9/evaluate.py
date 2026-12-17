#!/usr/bin/env python3
"""Usage: PYTHONPATH=PEER_TOOLS:tools python3 -B -m busyrate9.evaluate [--directory B1] [--write]. No repricing."""

import argparse
from collections import defaultdict
from datetime import datetime
import math
from pathlib import Path
from statistics import median
import subprocess

from busyrate9 import peer
from busyrate9.meter import DEVICE, OUT
from busyrate9.predict import compact
from busyrate9.score import EDITS, metrics
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified
from perfwave9 import trace
from splitx.score import paired


RELEASE = 'c50bc78913cd1950269287c6f5404bfd8077642f'
RECEIPT = '40f857223da9b7f3d23238eb1a3e7f0d5b819e9d'
RESULTS = '00776d4e9d53556146108ace5a0fe0a5e45dad0e'
HELD = 'e65a8f1db9f254681e654c6b2395a00db9c7aa8539fc9acfdc9e7ff1c60206f7'
PAIRS = OUT / 'pairs.jsonl'
RECORD = EDITS / 'codex-busyrate9-measured.json'


def blob(revision, path):
    return subprocess.check_output(['git', 'show', f'{revision}:polymorphic-tensile/{path}'], cwd=ROOT)


def instant(text):
    value = datetime.fromisoformat(text)
    require(value.tzinfo is not None, 'unqualified timestamp')
    return value.timestamp()


def audit(held, hashes):
    git('merge-base', '--is-ancestor', RECEIPT, RESULTS)
    for module in ('worker', 'trace'):
        path = Path(trace.__file__).with_name(module + '.py')
        require(path.read_bytes() == blob(RESULTS, 'tools/perfwave9/' + path.name), 'different peer decoder')
    registry = 'orchestration/ledger/frozen.json'
    held_name = 'polymorphic-tensile/graph/busyrate9/held.json'
    freeze_name = 'graph/perfwave9/freeze.json'
    release_name = 'graph/perfwave9/release-b.json'
    release = parse(blob(RECEIPT, release_name))
    freeze_bytes = blob(RECEIPT, freeze_name)
    freeze = parse(freeze_bytes)
    require(parse(blob(RELEASE, registry))[held_name]['sha256'] == HELD == release['forecast_sha256']
            and release['revision'] == RELEASE and release['path'] == held_name and release['decision'] == 'released'
            and release['registration'] == peer.PEER and release['peer_committed'] == git('show', '-s', '--format=%cI', RELEASE)
            and release['tranches_sha256'] == hashes['tranches'] == freeze['tranches_sha256']
            and held['peer_sha256'] == hashes and held['tranche'] == 'B', 'unbound B release')
    git('merge-base', '--is-ancestor', RELEASE, release['observed_tip'])
    require(sha(freeze_bytes) == parse(blob(RECEIPT, registry))['polymorphic-tensile/' + freeze_name]['sha256']
            and all(sha(blob(RECEIPT, name)) == digest for name, digest in freeze['staged'].items()), 'staged drift')
    raw = blob(RESULTS, 'graph/perfwave9/dp-B.json')
    evidence = parse(raw)
    start, stop, windows = evidence['start'], evidence['end'], evidence['windows']
    require(evidence['device'] == DEVICE and start['mode'] == 'B' and start['lane'] == 'dp'
            and start['freeze'] == sha(freeze_bytes) and start['commit'] == RECEIPT
            and start['committed'] == git('show', '-s', '--format=%cI', RECEIPT)
            and start['prices'] == hashes['prices'] == freeze['price_sha256']
            and evidence['jobs_sha256'] == hashes['jobs'] and freeze['plan_sha256'] == hashes['plan']
            and set(freeze['admit']['B']) == evidence['rows'].keys() == held['rows'].keys()
            and start['jobs'] == len(evidence['rows']) == 193 and start['gpus'] == list(range(7))
            and start['initial'] == stop['final'] == stop['codes'] == [0] * 7, 'B coverage or metadata')
    trace.metadata([start['before'], stop['after']])
    begin, sample, end = windows['clock_bracket_s']
    earliest = instant(windows['dispatch']) - windows['uncertainty_s']
    require(begin <= end and sample <= instant(start['started'])
            and math.isclose((begin + end) / 2 - sample, windows['offset_s'])
            and math.isclose((end - begin) / 2, windows['uncertainty_s'])
            and instant(release['peer_committed']) <= instant(release['first_observed'])
            <= instant(start['committed']) < begin <= earliest, 'post-label forecast')
    require(len(evidence['ledger']) == 14, 'worker count')
    for device in start['gpus']:
        opened, closed = [item for item in evidence['ledger'] if item['gpu'] == str(device)]
        trace.metadata([opened['meta'], closed['meta']])
        require(opened['kind'] == 'timed-start' and closed['kind'] == 'timed-exit' and closed['returncode'] == 0
                and all(opened[key] == closed[key] == value for key, value in dict(
                    commit=RECEIPT, prediction='polymorphic-tensile/' + freeze_name, sha256=sha(freeze_bytes)).items()),
                'worker receipt')
    for batch in evidence['batches'].values():
        first, last = instant(batch['started']), instant(batch['finished'])
        require(instant(start['started']) <= first < last <= instant(stop['ended'])
                and first + begin - sample > instant(start['committed']), 'unregistered batch time')
    require(freeze['physical_pairs']['B'] == 1269, 'unexpected comparison count')
    return evidence, dict(revision=RESULTS, receipt=RECEIPT, forecast=RELEASE, raw_sha256=sha(raw),
                          release=release, device=evidence['device'], windows=windows, ptq=sha(freeze_bytes))


def check_batches(directory, evidence, jobs):
    require({path.stem for path in directory.glob('gpu*-*.out')} == evidence['batches'].keys(), 'extra or missing batch')
    transcript = {}
    for name, archive in evidence['batches'].items():
        manifest = (directory / (name + '.json')).read_bytes()
        output = (directory / (name + '.out')).read_bytes()
        batch = parse(manifest)
        require(sha(manifest) == archive['sha256'] and sha(output) == archive['stdout'] == batch['stdout_sha256']
                and batch['cases'] == batch['attempted'] == batch['completed'] and batch['returncode'] == 0
                and (directory / (name + '.err')).read_bytes() == b'' and batch['stderr_sha256'] == sha(b''),
                'batch hash or status')
        lines = iter(output.decode('ascii').splitlines())
        trace.expect(lines, DEVICE)
        for case in batch['cases']:
            require(case not in transcript, 'duplicate pass')
            transcript[case] = dict(batch=name, gpu=batch['gpu'], **trace.validate(lines, jobs[case], True))
        require(not list(lines), 'extra lines')
    require(transcript == evidence['rows'], 'slot or bitwise transcript mismatch')


def measure(samples):
    events, hosts = samples
    require(len(events) == len(hosts) == 32 and all(math.isfinite(value) and 0 < value < 1.e6
                                                    for value in events + hosts), 'broken event series')
    blocks = [[[], []] for _ in range(8)]
    for index, event in enumerate(events):
        block, slot = divmod(index, 4)
        arm = (slot in (1, 2)) ^ bool(block % 2)
        blocks[block][arm].append(event)
    result = paired(blocks, [host / elapsed for host, elapsed in zip(hosts, events, strict=True)])
    del result['ratios']
    return result


def check_gates(measured, expected):
    require(not measured['failed'] and measured['gates'].keys() == expected.keys(), 'failed gate')
    for arm, values in measured['gates'].items():
        require(len(values) == 4, 'missing gate pattern')
        mask = expected[arm]['mask']
        for index, (status, bits) in enumerate(values):
            protected = index in (0, 3) or mask & (1 << (index - 1))
            require(0 <= bits < 2**32 and (status == 8 or status == 10 and not protected), 'bitwise mismatch')


def observations(directory):
    raw = verified(OUT / 'held.json', RELEASE)
    require(sha(raw) == HELD, 'unfrozen price')
    held = parse(raw)
    frame, prices, schedule, hashes = peer.roster()
    jobs = schedule['jobs']
    packets = verified(peer.PACKETS, RELEASE)
    require(sha(packets) == held['packets_sha256'] and held['ext'] == prices['native']
            and held['methods'] == ['stock', 'ext', 'rate', 'zero'] and schedule['blocks'] == 8
            and schedule['warm'] == 4 and schedule['hot'] == 48, 'wrong held predictor or timing protocol')
    images = peer.bind(frame, prices, schedule, packets)
    evidence, record = audit(held, hashes)
    if directory:
        check_batches(directory, evidence, jobs)
    admitted = parse(blob(RECEIPT, 'graph/perfwave9/dp-gate.json'))
    require(sha(blob(RECEIPT, 'graph/perfwave9/dp-gate.json')) == parse(blob(RECEIPT,
            'graph/perfwave9/freeze.json'))['gate_sha256'], 'pretest gate mismatch')
    comparison = blob(RESULTS, 'graph/perfwave9/dp-B-pairs.jsonl')
    benchmark = unique(((item['case'], item['pair']), item) for item in map(parse, comparison.splitlines()))
    rows, grouped = [], defaultdict(list)
    for row in frame['rows']:
        case = row['id']
        price = held['rows'][case]
        sample = evidence['rows'][case]
        require(all(price[key] == row[key] for key in ('body', 'uid', 'natural', 'parts', 'ga', 'tiles', 'novel_macro'))
                and price['packets_sha256'] == sha(compact(images[case])) and price['comparisons'] == jobs[case]['pairs']
                and sample['batch'] in evidence['batches'] and sample['batch'].startswith(f"gpu{sample['gpu']}-"),
                'case, launch or physical pair drift')
        check_gates(admitted['rows'][case], images[case])
        check_gates(sample, images[case])
        physical = {}
        for edit, changes in price['comparisons'].items():
            for contrast, pair in changes.items():
                label = edit + '.' + contrast
                quote = price['delta_pct'][edit][contrast]
                if pair is None:
                    require(not any(quote), 'priced identical launch')
                    continue
                prediction = dict(zip(held['methods'], quote, strict=True))
                if pair not in physical:
                    result = measure(sample['pairs'][pair])
                    check = benchmark.pop((case, pair))
                    require(all(result[key] == check[key] for key in result) and check['tranche'] == 'B'
                            and check['uid'] == row['uid'] and sample['gpu'] == check['gpu']
                            and check['prices'] == [quote[index] for index in (0, 1, 3)]
                            and check['ext_cycles'] == [price['cycles'][arm][1] for arm in pair], 'peer ratio drift')
                    physical[pair] = dict(case=case, uid=row['uid'], body=row['body'], gpu=sample['gpu'], pair=pair,
                                          labels=[], ga=row['ga'], natural=row['natural'], parts=row['parts'],
                                          novel_macro=row['novel_macro'], tiles=row['tiles'], prices=prediction,
                                          workspace_bytes=check['workspace_bytes'], **result)
                entry = physical[pair]
                require(entry['prices'] == prediction and entry['workspace_bytes'] == [
                    images[case][arm]['launches'][0]['space'] for arm in pair], 'alias or workspace mismatch')
                entry['labels'].append(label)
                grouped[label].append(entry)
        require(physical.keys() == sample['pairs'].keys(), 'unfrozen observation')
        rows.extend(physical.values())
    require(not benchmark and len(rows) == 1269, 'coverage')
    record.update(pairs_sha256=sha(comparison), physical=len(rows), logical=sum(map(len, grouped.values())))
    return held, rows, grouped, record


def describe(rows, inference=None):
    summary = metrics(rows, inference)
    summary.update(host_limited=sum(row['host_at_least_event'] > 0 for row in rows),
                   observed_median_pct=median(row['observed'] for row in rows))
    for method, values in summary['methods'].items():
        residuals = [(math.log1p(row['prices'][method] / 100) - math.log1p(row['observed'] / 100)) for row in rows]
        values.update(median_signed_log=median(residuals), predicted_median_pct=median(row['prices'][method] for row in rows))
        votes = summary['mirror']['methods'][method]
        votes['conditional_sign'] = votes['sign_hits'] / votes['sign_calls'] if votes['sign_calls'] else None
    return summary


def evaluate(directory=None):
    held, rows, grouped, evidence = observations(directory)
    contract = held['primary']
    key = contract['edit'] + '.' + contract['contrast']
    primary = grouped[key]
    require(key == 'gsu_strict.edit' and len(primary) == 193 and contract['inference'] == dict(draws=10000, seed=9304),
            'changed primary')
    scores = {name: describe(entries, contract['inference'] if name == key else None) for name, entries in grouped.items()}
    strata = {'new_macro': [row for row in primary if row['novel_macro']]}
    for row in primary:
        direction = 'add' if row['natural'] == 1 else 'remove'
        strata.setdefault(f"GA{row['ga']}_{direction}", []).append(row)
    data = b''.join(map(compact, rows))
    base = parse(verified(EDITS / 'codex-busyrate9-forecast.json', RELEASE))
    result = dict(base, schema='busyrate9/measured/1', status='held out; no selection or automatic recovery',
                  predicted_delta='pairs.jsonl:prices.rate', measured_delta='pairs.jsonl:observed',
                  source='graph/busyrate9/pairs.jsonl', pairs_sha256=sha(data), receipt=evidence, metrics=scores,
                  primary_strata={name: describe(entries) for name, entries in strata.items()},
                  passes_beyond_ext=scores[key]['rate_minus']['ext']['ci95'][1] < 0)
    return data, result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--directory', type=Path, help='also verify each raw stdout and re-decode gates, calls and slots')
    args = parser.parse_args()
    pairs, report = evaluate(args.directory)
    publish(PAIRS, pairs, args.write)
    publish(RECORD, encode(report), args.write)
    primary = report['metrics']['gsu_strict.edit']
    print(primary['methods'])
    print('difference of medians:', primary['rate_minus'], 'passes:', report['passes_beyond_ext'])
