#!/usr/bin/env python3
"""Usage: PYTHONPATH=C_PEER_TOOLS:tools python3 -B -m busyrate9.score_c EVIDENCE_REV [--directory RUN] [--write]."""

import argparse
from collections import defaultdict
from dataclasses import dataclass
import math
from pathlib import Path
from statistics import median

import numpy as np

from busyrate9.predict import compact
from busyrate9.score import EDITS, OUT
from graph_origami.evidence import encode, git, parse, publish, require, sha, unique, verified
from graph_origami.score import bounds, spearman
from split8.score import errors, resolution


PIN = '1d39f7aea2a0d462d34158d8f9cf92fe0600b1e1'
HELD = '6e16c1e39bfeb8742451adec3931af03690110fee1d0e28a0f96ee97d254e88a'
LAUNCH = 'f031cc212122fc4a803af238bc653879e6156064612ef4fdcaa3bf6f491db75d'
PAIRS = OUT / 'c-pairs.jsonl'
REPEATS = OUT / 'c-replicas.jsonl'
EDIT = EDITS / 'codex-busyrate9-c-measured.json'
METHODS = ('stock', 'ext', 'F0', 'F1', 'F2', 'zero')
CONTRASTS = (('F2', 'F0'), ('F1', 'F0'), ('F2', 'F1'), ('F2', 'ext'), ('F2', 'stock'), ('F2', 'zero'), ('F0', 'ext'))


@dataclass(frozen=True)
class Contract:
    mode: str
    pin: str
    digest: str
    launch: str
    bodies: int
    contrasts: int
    identities: int
    physical: int
    repeat_bodies: int
    repeat_pairs: int

    @property
    def lane(self):
        return self.mode.lower()

    @property
    def guard(self):
        return {'C': 'c-launch.json', 'D': 'd-freeze.json'}[self.mode]


PANEL = Contract('C', PIN, HELD, LAUNCH, bodies=512, contrasts=4766, identities=456, physical=3230,
                 repeat_bodies=52, repeat_pairs=359)


def audit(revision, held, hashes, contract, cohort):
    from busyrate9.evaluate import DEVICE, blob, instant
    from perfwave9 import trace

    mode, lane = contract.mode, contract.lane
    record = blob(revision, f'graph/perfwave9/{lane}-{mode}.json')
    evidence = parse(record)
    start, stop, windows = evidence['start'], evidence['end'], evidence['windows']
    receipt = start['commit']
    git('merge-base', '--is-ancestor', receipt, revision)
    git('merge-base', '--is-ancestor', held['peer'], receipt)
    release_bytes = blob(receipt, f'graph/perfwave9/release-{lane}.json')
    release = parse(release_bytes)
    git('merge-base', '--is-ancestor', contract.pin, release['observed_tip'])
    registry = 'orchestration/ledger/frozen.json'
    name = f'polymorphic-tensile/graph/busyrate9/held-{lane}.json'
    require(held['peer_sha256'] == hashes and held['tranche'] == mode and tuple(held['methods']) == METHODS
            and release['revision'] == contract.pin and release['decision'] == 'released' and release['path'] == name
            and parse(blob(contract.pin, registry))[name]['sha256'] == release['forecast_sha256'] == contract.digest
            and release['registration'] == cohort.PLAN and release['plan_sha256'] == cohort.DIGEST
            and release['peer_committed'] == git('show', '-s', '--format=%cI', contract.pin)
            and release['nested_contrasts'] == sum(len(values) for row in held['rows'].values()
                                                   for values in row['comparisons'].values()) == contract.contrasts
            and start['release_sha256'] == sha(release_bytes), 'release mismatch')
    frozen_path = 'graph/perfwave9/' + contract.guard
    raw = blob(receipt, frozen_path)
    freeze = parse(raw)
    if mode == 'C':
        original = parse(blob(cohort.SNAPSHOT, 'graph/perfwave9/c-freeze.json'))
        worker = 'tools/perfwave9/worker.py'
        original['staged'][worker] = freeze['staged'][worker]
        require(original == freeze, 'non-worker change to C')
    require(sha(raw) == contract.launch
            and contract.launch == parse(blob(receipt, registry))['polymorphic-tensile/' + frozen_path]['sha256']
            and all(sha(blob(receipt, path)) == digest for path, digest in freeze['staged'].items())
            and start['commitment_sha256'] == freeze['commitment_sha256'] == hashes['commitment']
            and freeze['plan_sha256'] == cohort.DIGEST and not freeze['exclusions']
            and freeze['physical_pairs'] == {mode: contract.physical} and freeze['replica_pairs'] == contract.repeat_pairs,
            'peer prediction or worker drift')
    devices = start['gpus']
    require(start['mode'] == mode and start['lane'] == lane and start['freeze'] == sha(raw)
            and start['committed'] == git('show', '-s', '--format=%cI', receipt) and evidence['device'] == DEVICE
            and start['prices'] == hashes['prices'] == freeze['price_sha256'] and evidence['jobs_sha256'] == hashes['jobs']
            and set(freeze['admit'][mode]) == evidence['rows'].keys() == held['rows'].keys()
            and start['jobs'] == len(evidence['rows']) == contract.bodies and devices == list(range(8))
            and set(freeze['replicate']) == evidence['replicates'].keys()
            and len(freeze['replicate']) == contract.repeat_bodies
            and start['initial'] == stop['final'] == stop['codes'] == [0] * 8, 'worker coverage')
    trace.metadata([start['before'], stop['after']])
    begin, sample, end = windows['clock_bracket_s']
    earliest = instant(windows['dispatch']) - windows['uncertainty_s']
    require(begin <= end and sample <= instant(start['started']) and
            math.isclose((begin + end) / 2 - sample, windows['offset_s'])
            and math.isclose((end - begin) / 2, windows['uncertainty_s'])
            and instant(release['peer_committed']) <= instant(release['first_observed'])
            <= instant(release['verified_at']) <= instant(start['committed']) < begin <= earliest, 'post-label prediction')
    ledger = evidence['ledger']
    workers = [entry for entry in ledger if entry['kind'] != 'pool-sample']
    require(len(workers) == 16 and ledger[0]['kind'] == ledger[-1]['kind'] == 'pool-sample'
            and all(entry['tranche'] == f'perfwave9-{lane}-{mode}' for entry in ledger), 'wrong ledger or bracket')
    for gpu in devices:
        opened, closed = [row for row in workers if row['gpu'] == str(gpu)]
        trace.metadata([opened['meta'], closed['meta']])
        require(opened['kind'] == 'timed-start' and closed['kind'] == 'timed-exit' and closed['returncode'] == 0
                and all(opened[key] == closed[key] == value for key, value in dict(commit=receipt,
                        prediction='polymorphic-tensile/' + frozen_path, sha256=sha(raw)).items()), 'wrong ptq guard')
    batches = evidence['batches'].values()
    for batch in batches:
        low, high = instant(batch['started']), instant(batch['finished'])
        require(instant(start['started']) <= low < high <= instant(stop['ended'])
                and low + begin - sample > instant(start['committed']), 'batch predates commitment')
    require(max(instant(batch['finished']) for batch in batches if not batch['replicate']) <=
            min(instant(batch['started']) for batch in batches if batch['replicate']), 'overlapping repeats')
    if mode == 'D':
        first = min(instant(batch['started']) for batch in batches)
        require(first + end - sample < instant('2026-12-17T16:30:00-08:00'), 'D cutoff')
    gate = blob(receipt, f'graph/perfwave9/{lane}-gate.json')
    require(sha(gate) == freeze['gate_sha256'], 'different untimed gate')
    return evidence, parse(gate)['rows'], dict(forecast=contract.pin, receipt=receipt, evidence=revision, raw_sha256=sha(record),
                release=release, windows=windows, ptq_sha256=sha(raw), device=evidence['device'])


def batches(directory, evidence, jobs, contract):
    from busyrate9.evaluate import DEVICE
    from perfwave9 import trace

    require({path.stem for path in directory.glob('gpu*-*.out')} == evidence['batches'].keys(), 'batch list drift')
    require(parse((directory / 'start.json').read_bytes()) == evidence['start']
            and parse((directory / 'end.json').read_bytes()) == evidence['end']
            and trace.ledger(directory, evidence['start'], Path(contract.guard)) == evidence['ledger'],
            'pool transcript drift')
    counts = {gpu: sum(name.startswith(f'gpu{gpu}-') for name in evidence['batches'])
              for gpu in evidence['start']['gpus']}
    windows = trace.windows(directory, evidence['start'], evidence['end'], counts)
    require(parse(encode(windows)) == evidence['windows'], 'telemetry drift')
    decoded = {False: {}, True: {}}
    for name, archive in evidence['batches'].items():
        body = (directory / (name + '.json')).read_bytes()
        batch = parse(body)
        stdout = (directory / (name + '.out')).read_bytes()
        require(sha(body) == archive['sha256'] and sha(stdout) == batch['stdout_sha256'] == archive['stdout']
                and batch['returncode'] == 0 and batch['cases'] == batch['attempted'] == batch['completed']
                and not (directory / (name + '.err')).read_bytes() and batch['stderr_sha256'] == sha(b'')
                and batch.get('replicate', False) == archive['replicate'], 'incorrect batch receipt')
        lines = iter(stdout.decode('ascii').splitlines())
        trace.expect(lines, DEVICE)
        target = decoded[archive['replicate']]
        for case in batch['cases']:
            require(case not in target, 'duplicate pass')
            target[case] = dict(gpu=batch['gpu'], batch=name, **trace.validate(lines, jobs[case], True))
        require(next(lines, None) is None, 'extra stdout')
    require(decoded[False] == evidence['rows'] and decoded[True] == evidence['replicates'], 'slot replay mismatch')


def observations(revision, directory, contract=PANEL):
    from busyrate9.evaluate import blob, check_gates, measure
    from perfwave9 import trace, worker

    if contract.mode == 'C':
        from busyrate9 import cohort, forecast_c as forecast
        frame, prices, jobs, hashes = cohort.roster()
        decoder = cohort.SNAPSHOT
    else:
        from busyrate9 import cohort_d as cohort, forecast_d as forecast
        frame, prices, jobs, hashes = cohort.registered()
        decoder = cohort.PEER
    for module in (trace, worker):
        path = Path(module.__file__)
        require(path.read_bytes() == blob(decoder, 'tools/perfwave9/' + path.name), 'peer decoder')
    raw = verified(forecast.HELD, contract.pin)
    held = parse(raw)
    require(sha(raw) == contract.digest and held['peer'] == decoder and held['ext'] == prices['native']
            and held['primary'] == forecast.PRIMARY and sha(verified(forecast.DETAILS, contract.pin)) == held['components_sha256']
            and sha(verified(cohort.PROOF, contract.pin)) == held['disjoint_sha256']
            and all(sha(blob(contract.pin, name)) == value for name, value in held['sources'].items()), 'unbound forecast')
    images = cohort.bind(frame, prices, jobs, verified(cohort.PACKETS, contract.pin))
    evidence, gates, receipt = audit(revision, held, hashes, contract, cohort)
    worker.validate_peer(contract.mode, receipt['release'], raw, frame)
    if directory:
        batches(directory, evidence, jobs['jobs'], contract)
    compare = blob(revision, f'graph/perfwave9/{contract.lane}-{contract.mode}-pairs.jsonl')
    peer = unique(((item['case'], item['pair']), item) for item in map(parse, compare.splitlines()))
    records, repeats, grouped = [], [], defaultdict(list)
    for row in frame['rows']:
        case = row['id']
        price = held['rows'][case]
        sample = evidence['rows'][case]
        replica = evidence['replicates'].get(case)
        require(all(price[key] == row[key] for key in ('body', 'uid', 'natural', 'parts', 'ga', 'novel_macro', 'tiles'))
                and price['packets_sha256'] == sha(compact(images[case]))
                and price['comparisons'] == jobs['jobs'][case]['pairs'], 'case drift')
        strict = price['comparisons']['gsu_strict']['edit']
        require(strict in ('AG', 'ST') and all(images[case][quoted]['launches'] == images[case][actual]['launches']
                for quoted, actual in zip('ST', strict, strict=True)), 'not the strict packet pair')
        check_gates(gates[case], images[case])
        for passage in [sample] + ([replica] if replica else []):
            check_gates(passage, images[case])
            require(passage['gpu'] == sample['gpu'] and passage['pairs'].keys() == sample['pairs'].keys()
                    and passage['batch'].startswith(f"gpu{sample['gpu']}-")
                    and evidence['batches'][passage['batch']]['replicate'] == (passage is replica), 'repeat mismatch')
        physical = {}
        for edit, links in price['comparisons'].items():
            for contrast, pair in links.items():
                quote = price['delta_pct'][edit][contrast]
                if pair is None:
                    require(not any(quote), 'priced identity')
                    continue
                prediction = dict(zip(METHODS, quote, strict=True))
                if pair not in physical:
                    result = measure(sample['pairs'][pair])
                    expected = peer.pop((case, pair))
                    require(all(result[key] == expected[key] for key in result) and expected['uid'] == row['uid']
                            and expected['tranche'] == contract.mode and expected['gpu'] == sample['gpu']
                            and expected['prices'] == [quote[index] for index in (0, 1, 5)]
                            and expected['ext_cycles'] == [price['cycles'][arm][1] for arm in pair]
                            and expected['workspace_bytes'] == [images[case][arm]['launches'][0]['space'] for arm in pair],
                            'peer replay or workspace mismatch')
                    physical[pair] = dict(case=case, uid=row['uid'], body=row['body'], gpu=sample['gpu'], pair=pair,
                                          labels=[], ga=row['ga'], natural=row['natural'], parts=row['parts'],
                                          novel=row['novel_macro'], macro=row['macro'], dtype=price['dtype'],
                                          prices=prediction, workspace_bytes=expected['workspace_bytes'], **result)
                entry = physical[pair]
                require(entry['prices'] == prediction, 'different prices on identical launches')
                label = edit + '.' + contrast
                entry['labels'].append(label)
                grouped[label].append(entry)
        require(physical.keys() == sample['pairs'].keys(), 'incomplete physical set')
        records.extend(physical.values())
        if replica:
            repeats.extend(dict(case=case, pair=pair, gpu=replica['gpu'], **measure(replica['pairs'][pair]))
                           for pair in physical)
    require(not peer and len(records) == contract.physical and len(repeats) == contract.repeat_pairs
            and sum(map(len, grouped.values())) == contract.contrasts - contract.identities,
            'unmatched contrasts')
    receipt.update(peer_pairs_sha256=sha(compare), physical=len(records), repeats=len(repeats),
                   logical=sum(map(len, grouped.values())), packet_identities=contract.identities,
                   strict_ag_aliases=sum(item['pair'] == 'AG' for item in grouped['gsu_strict.edit']))
    return held, records, repeats, grouped, receipt, jobs['jobs']


def metrics(rows, inference=None, contrasts=CONTRASTS):
    require(rows and len({item['body'] for item in rows}) == len(rows), 'require one observation per kernel')
    require(all(row['prices'].keys() == set(METHODS) for row in rows), 'different predictor set')
    observed = np.array([row['observed'] for row in rows], dtype=float)
    floor = np.array([row['floor'] for row in rows], dtype=float)
    sd = np.array([row['sd_pp'] for row in rows], dtype=float)
    prices = {key: np.array([row['prices'][key] for row in rows], dtype=float) for key in METHODS}
    require(all(np.all(np.isfinite(values) & (values > -100)) for values in [observed, *prices.values()])
            and np.all(np.isfinite(floor) & (floor >= 0) & np.isfinite(sd) & (sd >= 0))
            and not prices['zero'].any(), 'invalid comparison')
    losses = {key: errors(value, observed) for key, value in prices.items()}
    sign = np.array([1. if row['natural'] == 1 else -1. for row in rows])
    methods = {}
    for name, predicted in prices.items():
        error = np.log1p(predicted / 100) - np.log1p(observed / 100)
        methods[name] = dict(median_abs_log=float(np.median(losses[name])), median_signed_log=float(np.median(error)),
                             median_predicted_pct=float(np.median(predicted)),
                             signed_pp=float(np.median(predicted - observed)), spearman=spearman(predicted, observed),
                             sign_hits=int((predicted * observed > 0).sum()), ties=int((predicted == 0).sum()))
        if all(item['pair'] in ('ST', 'AG') for item in rows):
            methods[name].update(split_signed_log=float(np.median(sign * error)),
                                 optimistic=int((sign * error < 0).sum()),
                                 optimistic_by_floor=int((sign * (predicted - observed) < -floor).sum()))
    result = dict(n=len(rows), methods=methods, median_floor=float(np.median(floor)),
                  median_observed_pct=float(np.median(observed)),
                  mirror=resolution(observed, floor, prices), conservative=resolution(observed, np.maximum(floor, sd), prices),
                  host_limited=sum(row['host_at_least_event'] > 0 for row in rows))
    if inference:
        draws = np.random.default_rng(inference['seed']).integers(len(rows), size=(inference['draws'], len(rows)))
        sampled = {key: np.median(loss[draws], axis=1) for key, loss in losses.items()}
        result['paired'] = {first + '-' + second: dict(gap=methods[first]['median_abs_log'] - methods[second]['median_abs_log'],
                ci95=bounds(sampled[first] - sampled[second]), improves=int((losses[first] < losses[second]).sum()),
                worsens=int((losses[first] > losses[second]).sum())) for first, second in contrasts}
    return result


def recovery(records, jobs):
    index = unique(((row['case'], row['pair']), row) for row in records)
    counts = {}
    for case, job in jobs.items():
        for edit, action in job['action'].items():
            result = counts.setdefault(edit, dict(proposals=0, hits=0, parity=0, losses=0, rescues=0, verified_gain=0))
            if action != 'propose':
                continue
            links = job['pairs'][edit]
            plain, fixed, gain = (index[case, links[name]] for name in ('edit', 'repaired', 'incremental'))
            passes = fixed['observed'] <= fixed['floor']
            lost = plain['observed'] > plain['floor']
            result['proposals'] += 1
            result['hits'] += passes
            result['parity'] += abs(fixed['observed']) <= fixed['floor']
            result['losses'] += lost
            result['rescues'] += lost and passes
            result['verified_gain'] += lost and passes and gain['observed'] < -gain['floor']
    return counts


def support(held, components):
    require(sha(components) == held['components_sha256'], 'wrong component prices')
    bills = unique((entry['case'], entry['arms']) for entry in map(parse, components.splitlines()))
    require(bills.keys() == held['rows'].keys(), 'incomplete component prices')
    results = {}
    for ga in (2, 3):
        population = {case: row for case, row in held['rows'].items() if row['ga'] == ga}
        if not population:
            continue
        pairs = [row['delta_pct']['gsu_strict']['edit'] for row in population.values()]
        effects = {METHODS[index]: sum(abs(pair[index] - pair[index - 1]) > 1.e-9 for pair in pairs)
                   for index in (2, 3, 4)}
        stats = results[f'GA{ga}'] = dict(total=len(population), changed_vs_prior=effects)
        for split in (False, True):
            arms = [bills[case]['S' if (row['natural'] > 1) == split else 'T'] for case, row in population.items()]
            applicable = [arm for arm in arms if arm['pressure'] is not None]
            stats['split' if split else 'unsplit'] = dict(eligible=len(applicable),
                clamped=sum(arm['pressure'] > 4 for arm in applicable),
                pressure=median(arm['pressure'] for arm in applicable),
                fill_ghz=median(arm['f1']['clock'] for arm in applicable),
                mixed_ghz=median(arm['f2']['clock'] for arm in applicable))
            if split:
                stats['store_floor_active'] = sum(arm['f1']['store_floor'] > 0 for arm in arms)
                stats['service_us'] = {field: median(arm['f1'][field] for arm in arms) / (1000 * held['reference_ghz'])
                                       for field in ('old', 'new', 'store_floor')}
    return results


def family(pair):
    if pair in ('ST', 'AG'):
        return 'gsu'
    if pair in ('AS', 'AC'):
        return 'su_uso'
    require(pair in ('AH', 'GH', 'AR', 'SR', 'AD', 'CD', 'SU', 'TU'), 'unknown pair family')
    return 'wgm'


def sensitivity(records, repeats):
    index = unique(((row['case'], row['pair']), row) for row in records)
    for_replay = unique(((row['case'], row['pair']), row) for row in repeats)
    changes = defaultdict(lambda: defaultdict(list))
    for key, replica in for_replay.items():
        row = index[key]
        require(row['gpu'] == replica['gpu'], 'wrong replica GPU')
        gap = abs(math.log1p(row['observed'] / 100) - math.log1p(replica['observed'] / 100))
        changes[family(row['pair'])][row['case']].append(gap)
    drifts = {}
    results = {}
    for name, groups in changes.items():
        drifts[name] = {case: median(values) for case, values in groups.items()}
        units = list(drifts[name].values())
        require(len(units) >= 2, 'need independent replicas for uncertainty')
        results[name] = dict(uids=len(units), repeated_pairs=sum(map(len, groups.values())),
                             median_abs_log=median(units), p90_abs_log=float(np.quantile(units, .9)))
    checks = {}
    for key, row in index.items():
        name = family(row['pair'])
        scale = math.expm1(median(gap for case, gap in drifts[name].items() if case != row['case']))
        observed = row['observed']
        above = abs(observed) > max(row['floor'], (100 + observed) * scale)
        small = abs(observed) < 3
        confirm = False
        if key in for_replay:
            second = for_replay[key]
            value = second['observed']
            confirm = value * observed > 0 and abs(value) > max(second['floor'], (100 + value) * scale)
        retain = above and (not small or confirm)
        for label in [name, *(value for value in row['labels'] if value.endswith('.edit'))]:
            summary = checks.setdefault(label, dict(pairs=0, mirror=0, drift=0, small=0, small_repeated=0,
                                                   small_confirmed=0, retained=0, hits={key: 0 for key in METHODS}))
            summary['pairs'] += 1
            summary['mirror'] += abs(observed) > row['floor']
            summary['drift'] += above
            summary['small'] += small
            summary['small_repeated'] += small and key in for_replay
            summary['small_confirmed'] += small and above and confirm
            summary['retained'] += retain
            for method, predicted in row['prices'].items():
                summary['hits'][method] += retain and predicted * observed > 0
    return dict(drift=results, checks=checks)


def score(revision, directory, write):
    from busyrate9 import forecast_c

    held, records, repeats, grouped, receipt, jobs = observations(revision, directory)
    primary = held['primary']
    key = primary['edit'] + '.' + primary['contrast']
    rows = grouped[key]
    require(key == 'gsu_strict.edit' and len(rows) == 512 and receipt['strict_ag_aliases'] == 152,
            'wrong primary')
    results = {label: metrics(sample, primary['inference'] if label == key else None) for label, sample in grouped.items()}
    strata = {'novel': metrics([row for row in rows if row['novel']])}
    for ga in (2, 3):
        group = [row for row in rows if row['ga'] == ga]
        strata[f'GA{ga}'] = metrics(group)
        for add in (False, True):
            strata[f'GA{ga}' + ('_add' if add else '_remove')] = metrics([row for row in group
                                                                         if (row['natural'] == 1) == add])
    pair_bytes, repeat_bytes = (b''.join(map(compact, items)) for items in (records, repeats))
    forecast = parse(verified(forecast_c.EDIT, PIN))
    contrast = results[key]['paired']['F2-F0']
    passed = contrast['ci95'][1] < 0
    output = dict(forecast, schema='busyrate9/c-measured/1', status='held-out validation, not an enable rule',
                  passed=passed, submitted=512, refusals=0, source='graph/busyrate9/c-pairs.jsonl',
                  measured_delta='c-pairs.jsonl:observed, second versus first packet, latency percent',
                  metrics=results, primary_strata=strata, recovery=recovery(records, jobs),
                  frozen_support=support(held, verified(forecast_c.DETAILS, PIN)),
                  sensitivity=sensitivity(records, repeats), evidence=dict(**forecast['evidence'],
                  measurement=receipt, pairs_sha256=sha(pair_bytes), replica_sha256=sha(repeat_bytes)))
    publish(PAIRS, pair_bytes, write)
    publish(REPEATS, repeat_bytes, write)
    publish(EDIT, encode(output), write)
    print('primary', key, 'pass', passed, 'paired', results[key]['paired'])
    for label, stats in [(key, results[key]), *strata.items()]:
        print(label, stats['n'], *(round(stats['methods'][name]['median_abs_log'], 5) for name in METHODS))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--directory', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    score(git('rev-parse', '--verify', args.revision + '^{commit}'), args.directory, args.write)
