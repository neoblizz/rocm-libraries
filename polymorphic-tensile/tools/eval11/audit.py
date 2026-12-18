#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.audit seal|reveal PANEL RUN_DIR  # separate pushed commits"""

import argparse
from pathlib import Path
import runpy

from eval10 import audit, gate, report, score
from eval11 import registry, release, timed
from eval11.blind import OWN, path
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9 import trace
from perfwave9.panel import compact, save
from perfwave9.worker import PTQ


def validate(group, evidence):
    start, end = evidence['start'], evidence['end']
    trace.metadata([start['before'], end['after']])
    publication, pin = start['publication'], start['commit']
    require(start['mode'] == group and start['lane'] == group.lower() and start['gpus'] == gate.GPUS
            and start['initial'] == end['codes'] == [0] * 8 and pin == publication['revision']
            and start['committed'] == publication['committed'] == git('log', '-1', '--no-walk', '--format=%cI', pin),
            'incomplete pool run')
    record = release.check(group, pin)
    timed.order(record, publication)
    jobs = verified(path(group, 'jobs.json'), pin)
    config = parse(jobs)
    require(sha(verified(path(group, 'release.json'), pin)) == start['freeze']
            and sha(jobs) == start['jobs_sha256'] and start['jobs'] == len(config['jobs'])
            and {name: peer['sha256'] for name, peer in record['peers'].items()} == start['prices'], 'not the frozen jobs')
    blind = parse(verified(path(group, 'gate.json'), pin))
    require(evidence['device'] == blind['device'], 'different device or runtime')
    report.check_gates(evidence, blind)
    bracket = audit.chronology(publication, evidence['windows'], evidence['batches'])
    require(bracket == evidence['windows']['first_batch_bracket'], 'clock bracket drift')
    return record


def collect(group, folder):
    start, end = [gate.read(folder / (name + '.json')) for name in ('start', 'end')]
    config = gate.read(path(group, 'jobs.json'))
    entries = trace.ledger(folder, start, path(group, 'release.json'), 'eval11-' + group)
    proof, counts = gate.transcripts(folder, config['jobs'], config['replicate'], timed=True)
    windows = trace.windows(folder, start, end, counts)
    windows['after_barrier_s'] = audit.barriers(folder, proof['batches'], entries)
    windows['first_batch_bracket'] = audit.chronology(start['publication'], windows, proof['batches'])
    windows['ptq'] = runpy.run_path(str(PTQ))['tranche_summary'](entries)
    require('GPU idle' in windows['ptq'] and 'n/a' not in windows['ptq'], 'missing pool bracket')
    evidence = dict(schema='eval11/evidence/1', start=start, end=end, ledger=entries, windows=windows,
                    gate_fingerprint_changes=[], **proof)
    validate(group, evidence)
    return evidence


def labels(frame, evidence, jobs):
    stream = frame['cohort'] == 'L15'
    if stream:
        frame = dict(frame, rows=[dict(row, ga=4, natural=row['parts'], parts=1, novel_macro=None)
                                  for row in frame['rows']])
    aliases = {row['id']: 'ST' for row in frame['rows']}
    rows = score.measurements(frame, evidence, frame['replicate'], aliases)
    for row, label in zip(frame['rows'], rows):
        case, arms, pairs = trace.decode(jobs[row['id']]['command'])
        require(case == label['case'] == row['id'] and pairs == ['ST'], 'wrong arm pair')
        label.update(symbol=row['symbol'], problem=row['problem'], ga=row['ga'], logic_file=row['logic_file'],
                     launches=[len(arms[arm][2]) for arm in 'ST'], workspace_bytes=[int(arms[arm][1]) for arm in 'ST'])
        if stream:
            del label['novel_macro']
            label.update(cell='GA4/' + row['kind'], direction='GA4/workspace-removal', kind=row['kind'], gsu=[0, 0])
    return b''.join(map(compact, rows))


def commitment(group, evidence, raw):
    start = evidence['start']
    return dict(schema='eval11/commitment/1', panel=group, labels_sha256=sha(raw),
                file=path(group, 'labels.jsonl').relative_to(ROOT).as_posix(),
                timing_revision=start['commit'], receipt_sha256=start['freeze'], forecast_sha256=start['prices'])


def published_plans():
    names = git('ls-tree', '-r', '--name-only', 'HEAD', '--', 'polymorphic-tensile/graph/eval11').splitlines()
    return {ROOT.parent / name for name in names if name.endswith('-plan.json')}


def witness_all():
    plans = sorted(published_plans())
    require(plans and set(plans) == set(registry.OUT.glob('*-plan.json')), 'P7: uncommitted or missing plan set')
    result = {}
    for file in plans:
        frame = parse(verified(file, 'HEAD'))
        group = frame['cohort']
        require(file == path(group, 'plan.json') and group not in result, 'duplicate or misnamed plan')
        if group in registry.REFUSED:
            result[group] = registry.withdrawal(group, sha(file.read_bytes()))
            continue
        if group == 'W':
            from eval11 import shadow_forecast

            result[group] = shadow_forecast.witness()
            continue
        record_path = path(group, 'release.json')
        require(record_path.exists(), f'P7: open peer on {group}')
        record = parse(verified(record_path, 'HEAD'))
        require(record['peers'].keys() == frame['forecasts'].keys(), f'P7: incomplete {group}')
        observed = {}
        for owner, peer in record['peers'].items():
            fresh = release.observe(owner, group, peer['revision'])
            require(fresh['sha256'] == peer['sha256'] and fresh['pushed'] == peer['pushed'], 'amended peer')
            observed[owner] = fresh
        documents = {owner: release.frozen(owner, group, peer) for owner, peer in observed.items()}
        if group == 'L15':
            from eval11 import stream_release

            document = documents[stream_release.OWNER]
            require(stream_release.original(document) == record['registration']['projection'], 'changed K4 bill')
            prices = stream_release.project(frame, document, record['registration'])
        else:
            prices = release.project(frame, sha(file.read_bytes()), sha(verified(path(group, 'packets.tsv'),
                                     'HEAD')), documents, record['registration']['bound_arms_sha256'])
        require(record['rows'] == prices, 'changed prices before disclosure')
        result[group] = observed
    return result


def permission(group):
    target = path(group, 'commitment.json')
    require(target.is_file(), 'P7: missing commitment')
    key = target.relative_to(ROOT.parent).as_posix()
    pins = git('log', '--diff-filter=A', '--format=%H', '--', key).splitlines()
    require(len(pins) == 1 and verified(target, pins[0]) == verified(target, 'HEAD'), 'P7: uncommitted hash')
    publication = release.push(OWN, pins[0])
    peers = witness_all()
    require(group in peers, 'P7: missing panel')
    return dict(schema='eval11/reveal/1', commitment=publication, all_registered=peers)


def disclose(group, folder, reveal):
    witness = permission(group) if reveal else None
    evidence = collect(group, folder)
    pin = evidence['start']['commit']
    frame, _ = registry.plan(group, pin)
    jobs = parse(verified(path(group, 'jobs.json'), pin))['jobs']
    raw = labels(frame, evidence, jobs)
    record = commitment(group, evidence, raw)
    label_path, trace_path = path(group, 'labels.jsonl'), path(group, 'trace.json')
    require(not label_path.exists() and not trace_path.exists(), 'already released')
    require(max(len(raw), len(compact(evidence))) < 5_000_000, 'oversized evidence')
    save(path(group, 'commitment.json'), compact(record), not reveal)
    if reveal:
        require((folder / 'labels.jsonl').read_bytes() == raw, 'private labels changed after commitment')
        save(path(group, 'reveal.json'), compact(witness), True)
        save(trace_path, compact(evidence), True)
        save(label_path, raw, True)
    else:
        save(folder / 'labels.jsonl', raw, True)
    print(group, 'labels SHA-256', record['labels_sha256'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['seal', 'reveal'])
    parser.add_argument('group')
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    disclose(args.group, args.folder, args.action == 'reveal')
