#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m add11.g1_replay EVAL_REVEAL [--write] (only after P7)."""

import argparse
from datetime import datetime

from add11 import admission, g1_receipts as receipts, g1_score, replay
from eval10 import timed
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique
from perfwave9 import trace
from perfwave9.panel import compact
from perfwave9.score import measure


RESULT = ROOT / 'graph/edits/codex-add11-gf-result.json'
PAUSE = '61048af5a47b53ffd56df5e10b895d19f2c10d52'
RECOVERY = '120009d86b3a4fac2b078e13f712f47645b47d2b'


def released(pin):
    original, seal, witness = replay.permission(pin, 'GF')
    proof, receipt, gates, jobs, document, record = receipts.released()
    require(seal['panel'] == 'GF' and seal['file'] == 'graph/eval11/gf-labels.jsonl' and
            proof['receipt_sha256'] == seal['receipt_sha256'] == sha(replay.blob(pin, 'GF', 'release.json')) and
            seal['forecast_sha256'] == {'codex-add11': record['predicted_delta']['sha256']} and
            witness['revision'] == receipts.FREEZE and witness['pushed'] == proof['publication'] and
            witness['sha256'] == record['predicted_delta']['sha256'], 'P7: GF commitment or publication drift')
    timing = seal['timing_revision']
    git('merge-base', '--is-ancestor', receipts.RELEASE, timing)
    git('merge-base', '--is-ancestor', timing, PAUSE)
    git('merge-base', '--is-ancestor', PAUSE, original)
    for suffix, digest in {**document['hashes'], 'gate.json': proof['sha256'],
                           'release.json': proof['receipt_sha256']}.items():
        require(sha(replay.blob(timing, 'GF', suffix)) == digest == sha(replay.blob(pin, 'GF', suffix)),
                'GF launch or receipt drift')
    proof.update(commitment=original, timing=timing, reveal=pin, labels_sha256=seal['labels_sha256'])
    return proof, receipt, gates, jobs, document, record


def resumed(evidence, pause):
    start, records = evidence['start'], evidence['records']
    sealed = pause['sealed']
    counts = pause['stdout_counts']
    require(pause['schema'] == 'eval11/gf-pause/1' and pause['mode'] == 'measure' and pause['phase'] == 'first' and
            pause['error'] == 'No space left on device' and counts['BIND'] == 3 and
            all(counts[key] == 0 for key in ('PACK', 'GATE', 'PAIR', 'SLOT', 'CALLS', 'END')) and
            all(start[key] == pause[key] for key in ('commit', 'freeze', 'jobs_sha256')), 'not the E42 stop')
    require(receipts.prefix(evidence, pause) == pause['chunks'] and len(records) == sealed + pause['pending'],
            'GF continuation count drift')
    resumed_call = records[sealed]
    require(all(resumed_call[key] == pause[key] for key in ('case', 'phase', 'command_sha256')) and
            resumed_call['raw_sha256'] != pause['failed_raw_sha256'], 'not the interrupted GF command')
    return dict(pause, pin=PAUSE, gap_s=(resumed_call['start_ns'] - records[sealed - 1]['end_ns']) / 1.e9)


def authorization(revision=RECOVERY):
    git('merge-base', '--is-ancestor', PAUSE, RECOVERY)
    git('merge-base', '--is-ancestor', RECOVERY, revision)
    git('merge-base', '--is-ancestor', revision, admission.PEER)
    raw = replay.blob(RECOVERY, 'GF', 'recovery.json')
    permit = parse(raw)
    pause = parse(replay.blob(PAUSE, 'GF', 'pause.json'))
    gate = replay.blob(receipts.ADMISSION, 'GF', 'gate.json')
    release = replay.blob(receipts.RELEASE, 'GF', 'release.json')
    initial = parse(gate)['start']
    require(replay.blob(revision, 'GF', 'recovery.json') == raw and permit['schema'] == 'eval11/gf-recovery/1' and
            permit['interruption'] == PAUSE and permit['pause_sha256'] == sha(compact(pause)) and
            permit['original'] == pause['commit'] and permit['original_driver'] == initial['driver'] and
            permit['probe'] == initial['probe'] and permit['gate'] == sha(gate) and
            permit['freeze'] == sha(release) and
            permit['prices'] == {owner: peer['sha256'] for owner, peer in parse(release)['peers'].items()} and
            permit['jobs'] == pause['jobs_sha256'] and permit['command'] == pause['command_sha256'] and
            permit['failed_raw'] == pause['failed_raw_sha256'] and
            all(permit[field] == pause[field] for field in ('sealed', 'pending', 'case', 'freeze')), 'wrong E44 permit')
    for field, file in [('driver', 'local_run'), ('guard', 'recovery')]:
        require(sha(timed.blob(revision, f'polymorphic-tensile/tools/eval11/{file}.py')) == permit[field],
                'GF recovery source drift')
    return permit


def controller(evidence, pause, permit):
    start, continuation = evidence['start'], evidence['continuation']
    publication = continuation['publication']
    pin = publication['revision']
    prefix = evidence['chunks'][:pause['chunks']]
    require(sha(compact(start)) == permit['start_sha256'] and start['prices'] == permit['prices'] and
            sha(b''.join(map(compact, prefix))) == permit['canonical_ledger'] and
            publication['branch'] == admission.PEER and
            continuation == dict(start, commit=pin, publication=publication, driver=permit['driver']),
            'changed GF controller inputs')
    before, after = evidence['records'][pause['sealed'] - 1:pause['sealed'] + 1]
    committed, pushed, verified = [datetime.fromisoformat(publication[key]).timestamp() * 1.e9
                                   for key in ('committed', 'pushed', 'verified_at')]
    require(before['end_ns'] < committed <= pushed <= verified < after['start_ns'], 'GF recovery chronology')
    return dict(permit=RECOVERY, sha256=sha(compact(permit)), driver=permit['driver'], guard=permit['guard'],
                publication=publication)


def verify_labels(plan, jobs, runs, rows, labels):
    fields = ('uid', 'body', 'code', 'index', 'symbol', 'problem', 'ga', 'logic_file', 'natural', 'parts',
              'dtype', 'layout', 'size_class')
    keys = ('observed', 'case', 'resolved', 'confirmed', 'small', 'floor_pp', 'repeat_floor_pp',
            'between_log', 'between_pp', 'drift_log', 'direction')
    for entry, row, label in zip(plan['rows'], rows, labels, strict=True):
        case = row['case']
        require(entry['id'] == case and all(entry[field] == label[field] for field in fields) and
                all(row[key] == label[key] for key in keys), 'GF identity, measurement or resolution drift')
        name, arms, _ = trace.decode(jobs['jobs'][case]['command'])
        require(name == case and label['cell'] == entry['noise_cell'] and label['pair'] == 'ST' and label['gpu'] == 0 and
                label['launches'] == [len(arms[arm][2]) for arm in 'ST'] and
                label['workspace_bytes'] == [int(arms[arm][1]) for arm in 'ST'], 'wrong GF measured launch')
        for phase, keys_by_pair in [('first', ('first', 'clone')), ('repeat', ('repeat', 'clone_repeat'))]:
            pairs = runs[phase][case]['pairs']
            require(all(measure(pairs[pair]) == label[key] for pair, key in zip(('ST', 'SU'), keys_by_pair, strict=True)),
                    'GF block summary drift')


def cross_check(results, report):
    require(report['primary'] == {'GA2': results['GA2']['contrast']}, 'GF primary differs')
    for name, result in results.items():
        if name == 'GA2':
            published = report['summaries'][name]
        elif name.startswith('direction:'):
            published = report['cells'][name.split(':', 1)[1]]
        else:
            published = report['restricted']['GA2/' + name.replace(':', '/', 1)]
        require(all(result[key] == published[key] for key in ('n', 'methods', 'median_observed_pct', 'median_floor_pp',
                                                              'resolved', 'always_slower')), 'GF summary drift ' + name)
        comparison = published['comparisons']['F0 minus zero']
        require(all(comparison[key] == result['contrast'][key] for key in ('difference', 'interval95')),
                'GF margin drift ' + name)


def run(pin, write):
    proof, receipt, gates, jobs, document, record = released(pin)
    raw = replay.blob(pin, 'GF', 'labels.jsonl')
    samples = replay.blob(pin, 'GF', 'trace.json')
    published = replay.blob(pin, 'GF', 'score.json')
    report, evidence = parse(published), parse(samples)
    source, start = report['source'], evidence['start']
    require(report['panel'] == 'GF' and source['commitment_commit'] == proof['commitment'] and
            source['trace_sha256'] == sha(samples) and source['receipt_commit'] == start['commit'] == proof['timing'] and
            source['labels_sha256'] == proof['labels_sha256'] == sha(raw) and source['release_sha256'] ==
            start['freeze'] == proof['receipt_sha256'] and source['forecasts'] == start['prices'] ==
            {'codex-add11': record['predicted_delta']['sha256']}, 'different GF evidence')
    gate_start = parse(replay.blob(receipts.ADMISSION, 'GF', 'gate.json'))['start']
    pause = replay.blob(PAUSE, 'GF', 'pause.json')
    require(pause == replay.blob(pin, 'GF', 'pause.json') and
            all(start[key] == gate_start[key] for key in ('device', 'probe', 'driver', 'ptq', 'lock')),
            'GF instrument or pause drift')
    resume_pin = evidence['continuation']['commit']
    git('merge-base', '--is-ancestor', resume_pin, proof['commitment'])
    permit = authorization(resume_pin)
    locks = receipts.chunks(evidence, jobs, proof['receipt_sha256'], resume_at=permit['sealed'])
    stop = parse(pause)
    proof['continuation'] = resumed(evidence, stop)
    proof['continuation'].update(controller(evidence, stop, permit))
    events = evidence['records']
    first_call = events[0]['start_ns'] / 1.e9
    require(datetime.fromisoformat(proof['publication']).timestamp() <
            datetime.fromisoformat(start['publication']['pushed']).timestamp() < first_call and
            report['windows']['suite_s'] == (events[-1]['end_ns'] - events[0]['start_ns']) / 1.e9 and
            report['windows']['idle_pct'] is None and locks['total_s'] == report['windows']['lock_s'],
            'GF run chronology or lock drift')
    runs = {phase: unique((entry['case'], entry) for entry in events if entry['phase'] == phase)
            for phase in ('first', 'repeat')}
    plan = parse(replay.blob(pin, 'GF', 'plan.json'))
    rows = g1_score.observations(plan, document, receipt['rows'], gates, runs['first'], runs['repeat'])
    verify_labels(plan, jobs, runs, rows, map(parse, raw.splitlines()))
    results = g1_score.populations(rows)
    cross_check(results, report)
    record.update(schema='add11/gf-result/1', measured_delta=dict(file='graph/eval11/gf-labels.jsonl',
                  count=len(rows), field='observed', units='100*(T/S-1), median paired ratio, first ST pass',
                  populations=results, sha256=sha(raw), order_sha256=sha(compact(plan['replicate']))))
    record['evidence'].update(prices=receipts.FREEZE, receipts=proof, locks=locks, timing=report['windows'],
                              trace_sha256=sha(samples), score_sha256=sha(published),
                              replay='tools/add11/g1_replay.py:run; tools/add11/g1_score.py:observations,populations')
    publish(RESULT, encode(record), write)
    print('GF matched', len(results), 'populations', results['GA2']['contrast'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reveal')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    run(git('rev-parse', args.reveal + '^{commit}'), args.write)
