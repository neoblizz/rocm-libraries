#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.score E|F|G EVALUATOR_COMMIT. Public Git objects only."""

from collections import defaultdict
import math
import re
from statistics import median

from ga3_10 import confirm, forecast, roster, support
from ga3_10.factorial import resolve
from graph_origami.evidence import git, parse, require, sha, unique, verified
from perfwave9 import trace
from perfwave9.score import log_ratio, measure


EVALUATOR = 'origin/pt/codex-eval10'
REGISTRY = 'orchestration/ledger/frozen.json'
G_FREEZE = '31ce5fd73170eb2ec21ff6cf49c31b7e9010411b'
G_SUPPORT = {'primary': 113, 'forced4': 128, 'forced8': 128}


def confirmation():
    raw = verified(confirm.HELD, G_FREEZE)
    held = parse(raw)
    plan = roster.blob(confirm.PLAN, confirm.REGISTRATION)
    components = verified(confirm.BILLS, G_FREEZE)
    admission = verified(confirm.PROOF, G_FREEZE)
    contract = parse(verified(confirm.EDIT, G_FREEZE))
    proof = contract['evidence']
    original = parse(verified(forecast.PATHS['E'], support.FREEZE))
    require(sha(raw) == proof['forecast'] and sha(components) == held['components_sha256'] == proof['components']
            and sha(admission) == held['disjoint_sha256'] == proof['proof']
            and sha(plan) == held['plan_sha256'] == proof['plan'] == confirm.PLAN_SHA
            and held['packets_sha256'] == proof['packets'] == confirm.PACKETS_SHA
            and held['plan'] == confirm.REGISTRATION and held['inherited'] == proof['inherited'] == support.FREEZE
            and held['wrapper'] == proof['wrapper'] and all(held[key] == original[key] for key in
                ('adapter', 'refill', 'native', 'sources', 'profiles', 'constants_sha256', 'graph_sha256', 'rate')),
            'different G calibration or registration')
    require(held['methods'] == contract['methods'] == confirm.METHODS and held['cells'] == confirm.CELLS
            and held['primary'] == contract['primary'] == confirm.primary() and held['primary_n'] == 500
            and held['primary_stratum'] == 'primary' and held['strict_stock_bodies'] == 756
            and [held['key_secondary'], held['composition_secondary']] == contract['secondaries'] == confirm.secondaries(),
            'different G estimand')
    frame = parse(plan)
    rows = frame['rows']
    bills = unique((item['case'], item['arms']) for item in map(parse, components.splitlines()))
    require(len({row['body'] for row in rows}) == len({row['uid'] for row in rows}) == len(rows) == 756
            and set(bills) == held['rows'].keys() == {row['id'] for row in rows}
            and confirm.replicas(rows) == parse(admission)['replicate'], 'different G bodies or replicas')
    return frame, held, bills


def composition(price, arms, delta, active):
    for arm in ('S', 'T'):
        cycles = dict(zip(confirm.METHODS[:-1], price['cycles'][arm], strict=True))
        change = arms[arm]['refill']['cycles']
        require(cycles['Fp'] == arms[arm]['f2']['original'] and cycles['F2'] == arms[arm]['f2']['total']
                and cycles['F2+GA3'] == cycles['F2'] + change and cycles['Fp+M'] == cycles['Fp'] + change,
                'not the same additive charge on both G bills')
    require((delta['Fp+M'] != delta['Fp']) == active and delta['Fp+M'] >= delta['Fp'], 'different G mover set')


def replicas(group, rows):
    cells = defaultdict(list)
    for row in rows:
        token = sha(f"pw10-{group}-replicate:{row['uid']}".encode('ascii'))
        cells[support.category(row)].append((token, row['id']))
    return sorted(case for cell in cells.values() for _, case in sorted(cell)[:math.ceil(len(cell) / 10)])


def costs(row, command, bills):
    fields = command.split()
    if row['ga'] == 2:
        require(int(fields.pop(4)) == row['cell']['batch'], 'changed strided batch')
    case, arms, pairs = trace.decode(' '.join(fields))
    require(case == row['id'] and pairs == ['ST'] and set(arms) == {'S', 'T'}, 'different contrast')
    for arm, (_, _, launches, mask) in arms.items():
        require(mask == 3 and launches[0].split()[3] == row['symbol']
                and [entry.split()[4] for entry in launches] == bills[arm]['packet_sha256']
                and int(launches[0].split()[5]) == bills[arm]['refill']['groups'], 'unbound packet')
    return dict(workspace_bytes=[int(arms[arm][1]) for arm in 'ST'], launches=[len(arms[arm][2]) for arm in 'ST'])


def ordered(group, receipt, evidence, freeze):
    start, end = evidence['start'], evidence['end']
    peer, evaluator = receipt['peer'], start['publication']
    stamps = [trace.stamp(publication[key]) for publication in (peer, evaluator)
              for key in ('committed', 'pushed', 'verified_at')]
    require(peer['revision'] == peer['observed_tip'] == freeze and evaluator['revision'] == start['commit']
            and peer['branch'] == 'origin/pt/codex-ga3-10' and evaluator['branch'] == EVALUATOR
            and stamps == sorted(stamps) and stamps[2] < stamps[4], 'publication chronology')
    for publication in (peer, evaluator):
        require(git('log', '-1', '--format=%cI', publication['revision']) == publication['committed'], 'commit clock')
    before, pool, after = evidence['windows']['clock_bracket_s']
    batches = evidence['batches'].values()
    first = min(trace.stamp(batch['started']) for batch in batches)
    last = max(trace.stamp(batch['finished']) for batch in batches if not batch['replicate'])
    repeat = min(trace.stamp(batch['started']) for batch in batches if batch['replicate'])
    require(stamps[-1] <= before <= after and pool <= first and stamps[4] < first + before - pool
            and first < last <= repeat and evidence['windows']['after_barrier_s'] >= 0, 'invalid measurement boundary')
    trace.metadata([start['before'], end['after']])
    require(start['gpus'] == list(range(8)) and start['initial'] == end['codes'] == [0] * 8
            and start['mode'] == group and receipt['decision'] == 'released', 'incomplete pool run')
    for gpu in start['gpus']:
        begin, finish = [item for item in evidence['ledger'] if item.get('gpu') == str(gpu)]
        trace.metadata([begin['meta'], finish['meta']])
        require(begin['kind'] == 'timed-start' and finish['kind'] == 'timed-exit' and finish['returncode'] == 0
                and begin['started'] == finish['started'] and begin['sha256'] == finish['sha256'] == start['freeze']
                and begin['commit'] == finish['commit'] == start['commit'], 'unverified locked worker')


def evidence_for(group, revision, held):
    require(re.fullmatch('[a-f0-9]{11,40}', revision), 'give a published evaluator revision')
    pin = git('rev-parse', '--verify', revision + '^{commit}')
    git('merge-base', '--is-ancestor', pin, EVALUATOR)
    prefix = 'graph/eval10/' + group.lower() + '-'
    data = {name: roster.blob(prefix + name, pin) for name in ('trace.json', 'labels.jsonl', 'score.json', 'release.json')}
    hashes = {name: sha(raw) for name, raw in data.items()}
    evidence, receipt = parse(data['trace.json']), parse(data['release.json'])
    start = evidence['start']
    release = start['commit']
    git('merge-base', '--is-ancestor', release, pin)
    registry = parse(roster.blob(REGISTRY, release))
    require(data['release.json'] == roster.blob(prefix + 'release.json', release) and hashes['release.json'] ==
            registry['polymorphic-tensile/' + prefix + 'release.json']['sha256'] == start['freeze'], 'not frozen')
    files = {name: roster.blob(prefix + name, release) for name in held['peer_sha256']}
    require(held['peer_sha256'] == {key: sha(raw) for key, raw in files.items()}
            and sha(files['jobs.json']) == start['jobs_sha256'], 'changed blind inputs')
    jobs, blind = parse(files['jobs.json']), parse(files['gate.json'])
    freeze, paths = (G_FREEZE, {'G': confirm.HELD}) if group == 'G' else (support.FREEZE, forecast.PATHS)
    joint = {key: sha(verified(path, freeze)) for key, path in paths.items()}
    require(receipt['peer']['joint'] == joint and receipt['panel'] == group and joint[group] == start['prices']
            and all(receipt[key] == held[key] for key in ('plan_sha256', 'packets_sha256', 'methods', 'primary',
                    'key_secondary', 'graph_paths', 'components_sha256')) and receipt['registration'] == held['plan']
            and sorted(held['stock_refusals']) == receipt['stock_refusals']
            and receipt['native_fallback'] == sorted(key for key, row in held['rows'].items() if row['native_fallback'])
            and receipt['rows'] == {key: row['delta_pct']['gsu_strict']['edit'] for key, row in held['rows'].items()},
            'release does not project the frozen forecast')
    if group == 'G':
        require(receipt['admission_sha256'] == held['disjoint_sha256'] and receipt['changed'] == G_SUPPORT
                and all(receipt[key] == held[key] for key in
                        ('primary_n', 'primary_stratum', 'composition_secondary', 'inherited', 'cells')),
                'different G release populations')
    ordered(group, receipt, evidence, freeze)
    require(evidence['schema'] == 'eval10/evidence/1' and not evidence['gate_fingerprint_changes']
            and evidence['device'] == blind['device'] and evidence['device'].startswith('DEVICE gfx942 304 ')
            and evidence['rows'].keys() == jobs['jobs'].keys() == held['rows'].keys() == blind['rows'].keys()
            and sorted(evidence['replicates']) == receipt['replicate'] == jobs['replicate'], 'observation coverage')
    if group == 'F':
        prior = receipt['e_scored']
        git('merge-base', '--is-ancestor', prior['revision'], release)
        require(sha(roster.blob('graph/eval10/e-score.json', prior['revision'])) == prior['score_sha256']
                and trace.stamp(prior['pushed']) <= trace.stamp(start['committed']), 'F before E verdict')
    report = parse(data['score.json'])
    require(all(report['source'][name + '_sha256'] == hashes[name + suffix] for name, suffix in
                [('trace', '.json'), ('labels', '.jsonl'), ('release', '.json')])
            and report['source']['forecast_sha256'] == joint[group], 'unreleased or changed labels')
    publication = start['publication']
    windows = evidence['windows']
    source = dict(freeze=freeze, forecast=joint[group], evaluator=pin, release=release, files=hashes,
                  device=evidence['device'], metadata=prefix + 'trace.json:start.before,end.after,ledger',
                  receipt_push=publication['pushed'], first_batch=windows['first_batch_bracket'],
                  seconds=windows['suite_s'], idle_pct=windows['idle_pct'], monitor=windows['ptq'])
    return evidence, jobs, blind, list(map(parse, data['labels.jsonl'].splitlines())), report, source


def read_pair(case, evidence, blind, replica=False):
    row = evidence['replicates' if replica else 'rows'][case]
    batch = evidence['batches'][row['batch']]
    require(batch['replicate'] is replica and row['batch'].startswith(f"gpu{row['gpu']}-")
            and all(re.fullmatch('[0-9a-f]{64}', batch[key]) for key in ('stdout', 'sha256'))
            and row['gpu'] == evidence['rows'][case]['gpu'] and set(row['pairs']) == {'ST'}
            and not row['failed'] and row['gates'] == blind['rows'][case]['gates'], 'gate, GPU or batch drift')
    return measure(row['pairs']['ST'])


def noise(first, repeat):
    drift = {case: abs(log_ratio(item['observed']) - log_ratio(first[case]['observed'])) for case, item in repeat.items()}
    require(len(drift) >= 2, 'need independent replicas')
    result = {}
    for case, item in first.items():
        other = math.expm1(median(value for key, value in drift.items() if key != case))
        result[case] = dict(between_pp=100 * other, floor_pp=max(item['floor'], (100 + item['observed']) * other),
                            resolved=resolve(item, repeat.get(case), other), drift_log=drift.get(case))
    return result


def observations(group, revision):
    frame, held, bills = confirmation() if group == 'G' else support.frozen(group)
    evidence, jobs, blind, published, report, source = evidence_for(group, revision, held)
    selected = confirm.replicas(frame['rows']) if group == 'G' else replicas(group, frame['rows'])
    require(selected == jobs['replicate'], 'wrong hash replicas')
    primary = {case: read_pair(case, evidence, blind) for case in evidence['rows']}
    repeats = {case: read_pair(case, evidence, blind, True) for case in evidence['replicates']}
    floors = noise(primary, repeats)
    rows = []
    for row, label in zip(frame['rows'], published, strict=True):
        case = row['id']
        price, arms = held['rows'][case], bills[case]
        term = support.activation(row, frame['kernels'][row['uid']]['recipe'], price, arms)
        delta = dict(zip(held['methods'], price['delta_pct']['gsu_strict']['edit'], strict=True))
        if group == 'G':
            composition(price, arms, delta, term['extra'] > 0)
        cell = confirm.category(row) if group == 'G' else support.category(row)
        first, second = primary[case], repeats.get(case)
        record = dict(case=case, uid=row['uid'], body=row['body'], natural=row['natural'], parts=row['parts'], pair='ST',
                      cell=cell, gpu=evidence['rows'][case]['gpu'], observed=first['observed'],
                      **floors[case], **costs(row, jobs['jobs'][case]['command'], arms))
        require(all(label[key] == value for key, value in record.items()) and label['first'] == first
                and label['repeat'] == second and label['predicted_pct'] == delta, 'label replay drift: ' + case)
        record.update(delta_pct=delta, extra=term['extra'], occupancy=term['occupancy'], stock=not price.get('conditional'),
                      fallback=price['native_fallback'], sd_pp=first['sd_pp'], median_us=first['median_us'],
                      mirror_pp=first['floor'], repeat_pct=second['observed'] if second else None)
        rows.append(record)
    return rows, report, source
