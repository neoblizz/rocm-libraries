#!/usr/bin/env python3
"""Usage: PYTHONPATH=I_TOOLS:tools python3 -B -m busyrate9.p20_replay [--sources] [--directory I1] [--write]."""

import argparse
from collections import Counter
import math
from pathlib import Path
from statistics import median

from busyrate9 import meter, p20_bills as bills
from busyrate9.predict import compact
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified
from graph_origami.score import spearman
from splitx.score import paired


INPUTS = '917600935d9716660abb1c2bd1be1d5abf083c82'
PUBLICATION = 'd1497e1ee7df04771ad143e4097e01c7b26eb522'
OUTCOMES = meter.OUT / 'p20-observed.jsonl'
RECEIPT = meter.OUT / 'p20-receipt.json'
REPORT = ROOT / 'graph/edits/codex-busyrate9-inline-p20.json'
COUNTS = ('2', '4', '8')


def measure(samples, reverse=False):
    events, hosts = samples
    require(len(events) == len(hosts) == 32 and all(0 < value < 1.e6 for value in events + hosts), 'bad slots')
    blocks = [[[], []] for _ in range(8)]
    for index, elapsed in enumerate(events):
        block, slot = divmod(index, 4)
        side = (slot in (1, 2)) ^ bool(block % 2) ^ reverse
        blocks[block][side].append(elapsed)
    result = paired(blocks, [host / event for host, event in zip(hosts, events, strict=True)])
    del result['ratios']
    return result


def audit(directory, inputs):
    from busyrate9 import evaluate
    from perfwave9 import trace

    require(Path(trace.__file__).read_bytes() == bills.blob('tools/perfwave9/trace.py'), 'wrong decoder')
    prior = inputs['sources']
    files = {name: bills.blob(f'graph/perfwave9/inline-{name}.json') for name in ('freeze', 'run', 'gate')}
    freeze, run, gate = map(parse, files.values())
    require(sha(files['freeze']) == prior['inline-freeze'] and sha(files['run']) == prior['inline-run']
            and sha(files['gate']) == freeze['gate_sha256'] and
            all(sha(bills.blob(path)) == digest for path, digest in freeze['staged'].items()), 'unbound run')
    raw = bills.blob('graph/perfwave9/inline-I.json', PUBLICATION)
    public = bills.blob('graph/perfwave9/inline-I-pairs.jsonl', PUBLICATION)
    evidence = parse(raw)
    start, end, windows = evidence['start'], evidence['end'], evidence['windows']
    devices = start['gpus']
    require(evidence['device'] == meter.DEVICE and devices == list(range(8)) and start['mode'] == 'I'
            and start['lane'] == 'inline' and start['commit'] == bills.PROTOCOL
            and start['committed'] == git('show', '-s', '--format=%cI', bills.PROTOCOL)
            and start['initial'] == end['final'] == end['codes'] == [0] * 8
            and start['freeze'] == prior['inline-freeze'] and start['prices'] == prior['inline-prices']
            and evidence['jobs_sha256'] == prior['inline-run'] and start['jobs'] == len(run['jobs']) == 883
            and evidence['rows'].keys() == run['jobs'].keys() == gate['rows'].keys() == set(freeze['admit']['I']),
            'mismatched pool or inputs')
    trace.metadata([start['before'], end['after']])
    ledger = evidence['ledger']
    require(ledger[0]['kind'] == ledger[-1]['kind'] == 'pool-sample' and
            all(row['tranche'] == 'perfwave9-inline-I' for row in ledger), 'not bracketed')
    for gpu in devices:
        opened, closed = [row for row in ledger if row.get('gpu') == str(gpu)]
        trace.metadata([opened['meta'], closed['meta']])
        require(opened['kind'] == 'timed-start' and closed['kind'] == 'timed-exit' and closed['returncode'] == 0
                and all(opened[key] == closed[key] == value for key, value in dict(commit=bills.PROTOCOL,
                    prediction='polymorphic-tensile/graph/perfwave9/inline-freeze.json', sha256=start['freeze']).items()),
                'wrong ptq lock or freeze')
    first = min(trace.stamp(batch['started']) for batch in evidence['batches'].values())
    corrected = first + windows['offset_s']
    require(corrected - windows['uncertainty_s'] > trace.stamp(start['committed']), 'P20 precedes peer freeze')
    if directory:
        require(parse((directory / 'start.json').read_bytes()) == start and
                parse((directory / 'end.json').read_bytes()) == end and
                trace.ledger(directory, start, Path('inline-freeze.json')) == ledger, 'different pool receipt')
        counts = Counter(int(name[3:name.index('-')]) for name in evidence['batches'])
        require(parse(encode(trace.windows(directory, start, end, counts))) == windows, 'telemetry drift')
        evaluate.check_batches(directory, evidence, run['jobs'])
    compared = unique(((row['case'], row['pair']), row) for row in map(parse, public.splitlines()))
    require(len(compared) == freeze['physical_pairs']['I'] == 3411, 'unexpected contrasts')
    receipt = dict(protocol=bills.PROTOCOL, publication=PUBLICATION, raw=sha(raw), public=sha(public),
                   device=evidence['device'], batches=len(evidence['batches']), physical=len(compared),
                   first_pool=first, corrected_first=corrected, uncertainty_s=windows['uncertainty_s'],
                   missed_pool_samples=end['missed_pool_samples'], samples=windows['samples'],
                   offset_s=windows['offset_s'], scope='post hoc; raw timings and aggregate review predate mapping')
    return evidence['rows'], gate['rows'], run['jobs'], compared, receipt


def decode(directory, inputs, references):
    from perfwave9 import trace

    timed, gates, jobs, published, receipt = audit(directory, inputs)
    results = []
    reversed_pairs = 0
    for case, bill in references.items():
        sample = timed[case]
        identity, arms, pairs = trace.decode(jobs[case]['command'])
        require(identity == case and set(pairs) == sample['pairs'].keys() and arms.keys() == bill['cycles'].keys()
                and not gates[case]['pairs'], 'unplanned aliases or arms')
        for passage in (gates[case], sample):
            require(not passage['failed'] and passage['gates'].keys() == arms.keys() and all(
                len(outcomes) == 4 and all(status == 8 for status, _ in outcomes)
                for outcomes in passage['gates'].values()), 'correctness refusal')
        selected = unique((item['pair'], count) for count, item in bill['comparisons'].items())
        by_count = {}
        for pair in pairs:
            peer = published.pop((case, pair))
            data = sample['pairs'][pair]
            require(peer['uid'] == bill['uid'] and peer['gpu'] == sample['gpu'] and peer['ga'] == 3
                    and peer['natural'] == bill['natural'] and peer['tranche'] == bill['origin']
                    and all(peer[key] == value for key, value in measure(data).items()), 'physical replay drift')
            if pair not in selected:
                continue
            count = selected[pair]
            reverse = pair == 'S1'
            oriented = measure(data, reverse)
            expected = peer['reverse'] if reverse else peer
            reversed_pairs += int(reverse)
            anchor, split = pair[::-1] if reverse else pair
            baseline = bill['cycles'][anchor][0]
            delta = 100. * (bill['cycles'][split][0] - baseline) / baseline
            require(('from_one.' + count) in peer['labels'] and peer['g'][::-1 if reverse else 1] == [1, int(count)]
                    and expected['prices'][2] == delta and all(expected[key] == value for key, value in oriented.items()),
                    'anchor reversal drift')
            by_count[count] = {key: oriented[key] for key in ('observed', 'median_us', 'floor', 'host_at_least_event')}
        require(by_count.keys() == bill['comparisons'].keys(), 'missing direct anchor')
        results.append(dict(case=case, gpu=sample['gpu'], curves=by_count))
    require(not published and reversed_pairs == 208, 'missing physical observations or reversals')
    raw = b''.join(map(compact, results))
    return raw, dict(receipt, anchor_reversals=reversed_pairs, selected_sha256=sha(raw))


def levels(bill, measured):
    result = {}
    require(measured.keys() == bill['comparisons'].keys(), 'missing levels')
    for count, pair in bill['comparisons'].items():
        row = measured[count]
        unsplit = row['median_us'][0]
        ratio = 1 + row['observed'] / 100.
        require(0 < unsplit < math.inf and 0 < ratio < math.inf and 0 <= row['floor'] < math.inf, 'invalid anchor')
        level = dict(raw=unsplit * (ratio - 1.), gemm_floor=unsplit * row['floor'] / 100.,
                     instrument_floor=pair['floor'], H=pair['handoff'], J=pair['full'], observed=row['observed'])
        for index, name in enumerate(bills.METHODS):
            price = bill['cycles'][pair['split']][index] / bill['cycles'][pair['anchor']][index]
            level[name] = unsplit * (ratio - price)
            level[name + '_pct'] = 100. * (price - 1.)
        result[count] = level
    return result


def difference(before, after):
    return {key: after[key] + value if key.endswith('_floor') else after[key] - value for key, value in before.items()}


def contrast(rows, instrument, method):
    physical = [row[instrument] for row in rows]
    residual = [row[method] for row in rows]
    resolved = [row for row in rows if abs(row[instrument]) > row['instrument_floor']
                and abs(row[method]) > row['gemm_floor']]
    return dict(spearman=spearman(physical, residual),
                same_sign=sum(row[instrument] * row[method] > 0 for row in rows),
                both_positive=sum(min(row[instrument], row[method]) > 0 for row in rows),
                positive_within_factor_two=sum(0 < row[method] / 2 <= row[instrument] <= row[method] * 2 for row in rows),
                resolved_both=len(resolved), resolved_same_sign=sum(row[instrument] * row[method] > 0 for row in resolved),
                resolved_both_positive=sum(min(row[instrument], row[method]) > 0 for row in resolved))


def summary(rows):
    names = ('H', 'J', 'raw', *bills.METHODS, 'instrument_floor', 'gemm_floor')
    return dict(n=len(rows), median_us={name: median(row[name] for row in rows) for name in names},
                positive={name: sum(row[name] > 0 for row in rows) for name in names[:-2]},
                comparisons={instrument: {method: contrast(rows, instrument, method)
                                          for method in ('raw', *bills.METHODS)} for instrument in ('H', 'J')})


def diagnostics(references, observations):
    require(observations.keys() == references.keys() and len(references) == 883, 'incomplete sample')
    curves = [(bill['natural'], levels(bill, observations[case]['curves'])) for case, bill in references.items()]
    report = {}
    for group in ('all', 'natural_one', 'natural_split'):
        cohort = [levels_by_count for natural, levels_by_count in curves
                  if group == 'all' or (natural == 1) == (group == 'natural_one')]
        common = [curve for curve in cohort if set(curve) == set(COUNTS)]
        result = {count: summary([curve[count] for curve in cohort if count in curve]) for count in COUNTS}
        for before, after in (('4', '8'), ('2', '4'), ('2', '8')):
            result[before + 'to' + after] = summary([difference(curve[before], curve[after]) for curve in cohort
                                                    if before in curve and after in curve])
        result['common_pct'] = {count: {name: median(curve[count][name] for curve in common)
                                       for name in ('observed', 'F0_pct', 'F1_pct', 'F2_pct')} for count in COUNTS}
        report[group] = result
    return report


def replay(write=False, sources=False, directory=None):
    inputs = parse(verified(bills.HASHES, INPUTS))
    raw = verified(bills.BILLS, INPUTS)
    require(sha(raw) == inputs['bills_sha256'], 'input drift')
    references = unique((row['case'], row) for row in map(parse, raw.splitlines()))
    if write or sources or directory:
        selected, receipt = decode(directory, inputs, references)
        publish(OUTCOMES, selected, write)
        publish(RECEIPT, encode(receipt), write)
    archived = OUTCOMES.read_bytes()
    receipt = parse(RECEIPT.read_bytes())
    require(receipt['selected_sha256'] == sha(archived), 'changed direct curves')
    observations = unique((row['case'], row) for row in map(parse, archived.splitlines()))
    result = diagnostics(references, observations)
    contract = verified(bills.MAP, bills.MAPPING)
    require(sha(contract) == inputs['mapping_sha256'], 'mapping drift')
    report = parse(contract)
    report.update(measured_delta=result, mapping=bills.MAPPING, inputs=INPUTS, publication=PUBLICATION,
                  status='post hoc only; timings and aggregate review available before mapping. No fit or promotion.',
                  receipt=receipt, primary='all.4to8.comparisons.H.F2',
                  H='handoff excess E-W minus proxy sync', J='full excess F-W minus F1 service',
                  raw='paired T1 times observed ratio minus one; not reduction time')
    report['evidence'].extend(['tools/busyrate9/p20_replay.py:decode,levels,diagnostics',
                               'graph/busyrate9/p20-observed.jsonl', 'notes/codex-busyrate9.md:R30c-R30d'])
    publish(REPORT, encode(report), write)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--sources', action='store_true')
    parser.add_argument('--directory', type=Path)
    args = parser.parse_args()
    result = replay(args.write, args.sources, args.directory)
    for group, values in result.items():
        main = values['4to8']
        print(group, main['n'], main['median_us'], main['comparisons']['H']['F2'])
