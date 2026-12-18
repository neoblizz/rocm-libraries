#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.descriptive seal|reveal|check  # GF, D23 terminal stop only."""

import argparse
import subprocess

from eval10 import score as legacy
from eval11 import audit, final_repeat, g1, gf, local_release, local_run, timed
from graph_origami.evidence import parse, require, sha, verified
from perfwave9.panel import compact, save
from perfwave9.worker import PTQ


SEALED = 397
CRASH = 'gf11-bc2779cc47b5ff60'
ROOT = local_run.folder('measure')
STOP = gf.path('terminal.json')


def collect():
    files = ('start.json', 'continuation.json', 'resolution.json', 'ledger/ledger.jsonl', 'receipts.jsonl', 'nonzero.json')
    evidence = {key: parse((ROOT / (key + '.json')).read_bytes()) for key in ('start', 'continuation', 'resolution')}
    failure = parse((ROOT / 'nonzero.json').read_bytes())
    require(failure['case'] == CRASH and failure['phase'] == 'repeat' and failure['rc'] == -11 and
            sha((ROOT / 'raw' / ('repeat-' + CRASH)).read_bytes()) == failure['raw_sha256'] == sha(b'\nSTDERR\n'),
            'different final failure')
    sealed = final_repeat.prefix_bytes(ROOT / 'receipts.jsonl', SEALED)
    records = list(map(parse, sealed.splitlines()))
    chunks = local_run.lines(ROOT / 'ledger/ledger.jsonl')
    config = parse(verified(gf.path('jobs.json'), evidence['start']['commit']))
    planned = local_run.order(config, 'measure')
    require(planned[401] == ('repeat', CRASH) and len(chunks) == 34 and
            {path.name for path in (ROOT / 'raw').iterdir()} == {phase + '-' + case for phase, case in planned[:402]},
            'unexpected final sequence')
    for row in records:
        raw = (ROOT / 'raw' / (row['phase'] + '-' + row['case'])).read_bytes()
        checked = g1.receive(config['jobs'][row['case']], raw, True)
        require(sha(raw) == row['raw_sha256'] and all(row[key] == value for key, value in checked.items()), 'raw drift')
    receipts = (ROOT / 'receipts.jsonl').read_bytes()
    require(len(receipts.splitlines()) == 401, 'different abandoned chunk')
    stop = dict(schema='eval11/gf-terminal/1', disposition='D23: descriptive only, no scoring or retries',
                failure=failure, commit=evidence['resolution']['commit'], sealed=SEALED, locks=len(chunks),
                first=229, repeat=168, unsealed=4, missing=57, replaced=11, sealed_receipts_sha256=sha(sealed),
                unsealed_receipts_sha256=sha(receipts[len(sealed):]),
                artifacts={name: sha((ROOT / name).read_bytes()) for name in files})
    return dict(evidence, schema='eval11/gf-interrupted/1', terminal=stop, chunks=chunks, records=records)


def labels(evidence):
    start, stop = evidence['start'], evidence['terminal']
    pin = start['commit']
    release = local_release.check(pin)
    timed.order(release, start['publication'])
    require(start['freeze'] == sha(compact(release)) and start['prices'] == {
        name: peer['sha256'] for name, peer in release['peers'].items()}, 'GF forecast drift')
    frame, digest, _ = gf.plan(release['registration']['revision'])
    require(digest == release['plan_sha256'] and len(frame['rows']) == stop['first'] == 229, 'GF plan drift')
    config = parse(verified(gf.path('jobs.json'), pin))
    gate = parse(verified(gf.path('gate.json'), pin))
    pending = local_run.verify_sealed('measure', evidence, config, {row['case']: row['gates'] for row in gate['records']})
    require(len(pending) == 61 and pending[4] == ('repeat', CRASH) and stop['failure']['rc'] == -11
            and stop['failure']['command_sha256'] == sha(config['jobs'][CRASH]['command'].encode())
            and stop['commit'] == evidence['resolution']['commit'] and stop['sealed'] == SEALED
            and sha(b''.join(map(compact, evidence['records']))) == stop['sealed_receipts_sha256'], 'D23 boundary drift')
    pairs = {(row['case'], row['phase']): {key: legacy.measure(value) for key, value in row['pairs'].items()}
             for row in evidence['records']}
    rows = []
    for source in frame['rows']:
        case = source['id']
        first = pairs[case, 'first']
        repeat = pairs.get((case, 'repeat'), {})
        rows.append(dict(case=case, uid=source['uid'], body=source['body'], logic_file=source['logic_file'],
                         observed=first['ST']['observed'], first=first['ST'], clone=first['SU'], repeat=repeat.get('ST'),
                         clone_repeat=repeat.get('SU'), descriptive_only=True))
    require(sum(row['repeat'] is not None for row in rows) == stop['repeat'] == 168, 'wrong repeat denominator')
    return b''.join(map(compact, rows)), release


def publish(action):
    reveal = action == 'reveal'
    witness = audit.permission('GF') if reveal else None
    evidence = parse(gf.path('trace.json').read_bytes()) if action == 'check' else collect()
    raw, receipt = labels(evidence)
    trace = compact(evidence)
    require(max(len(raw), len(trace)) < 5_000_000 and not gf.path('score.json').exists(), 'invalid GF disclosure')
    commitment = dict(audit.commitment('GF', evidence, raw), descriptive_only=True, trace_sha256=sha(trace))
    save(STOP, compact(evidence['terminal']), action == 'seal')
    save(gf.path('commitment.json'), compact(commitment), action == 'seal')
    if action != 'check':
        save(ROOT / 'labels.jsonl', raw, not reveal)
    if action == 'seal':
        print('GF descriptive SHA-256', sha(raw))
        return
    if reveal:
        save(gf.path('reveal.json'), compact(witness), True)
    witness = parse(gf.path('reveal.json').read_bytes())
    require('GF' in witness['all_registered'] and verified(STOP, witness['commitment']['revision']) ==
            compact(evidence['terminal']), 'unpublished terminal stop')
    save(gf.path('trace.json'), trace, reveal)
    save(gf.path('labels.jsonl'), raw, reveal)
    measured = dict(file='graph/eval11/gf-labels.jsonl', sha256=sha(raw), units='100 * (T / S - 1)',
                    key='case, observed; first ST only', descriptive_only=True, first=229, sealed_repeats=168,
                    terminal='graph/eval11/gf-terminal.json', limitation='Interrupted repeat; no score or resolution')
    graph = local_release.EDIT
    if reveal:
        require(graph.read_bytes() == compact(local_release.edit(receipt)), 'changed GF graph')
        graph.write_bytes(compact(local_release.edit(receipt, measured)))
        entry = dict(session='codex-eval11', kind='eval11_gf_descriptive', panel='GF', sha256=sha(raw),
                     evidence=measured['file'], first=229, repeat=168, scored=False, **local_run.GPU)
        subprocess.run([PTQ, 'ledger-add', compact(entry).decode()], check=True)
    save(graph, compact(local_release.edit(receipt, measured)), False)
    print('D23: descriptive only', sha(raw))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('seal', 'reveal', 'check'))
    publish(parser.parse_args().action)
