#!/usr/bin/env python3
"""Usage: origin-masked PYTHONPATH=tools python3 -B -m eval11.shadow_release [--issue]. W timing release only."""

import argparse
from datetime import datetime
import subprocess

from eval10.timed import REGISTRY, blob
from eval11 import release, shadow_forecast, shadow_plan, shadow_raw, shadow_score
from eval11.registry import path
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from perfwave9.worker import PTQ


FILE = path('W', 'release.json')
EDIT = release.edit_file('W')
SOURCES = ('shadow', 'shadow_plan', 'shadow_forecast', 'shadow_raw', 'shadow_release', 'shadow_score', 'score')
B31 = 'fb9c84bc1b0bbfa2490d70a01e430bfa89ca448c'


def crosscheck(gate):
    git('merge-base', '--is-ancestor', B31, shadow_plan.BURST)
    raw = blob(B31, 'polymorphic-tensile/graph/burst11/wh-gates.json')
    runner = parse(raw)
    records = {}
    for row in gate['records']['gate']:
        key = row['id']
        evidence = runner['processes'][key]
        require(evidence['tag'] == row['tag'] and evidence['process'] == row['receipt_sha256'] and
                evidence['raw'] == row['raw_transcript'] and evidence['reader'] == row['transcript'] and
                evidence['header'] == sha(row['header'].encode()), 'different B31 process or wire')
        records[key] = {field: value for field, value in row.items() if field not in
                        ('start', 'end', 'tag', 'receipt_sha256', 'raw_transcript')}
    batches = [dict(chunk, cases=[key for key in records if runner['processes'][key]['tag'] == chunk['tag']])
               for chunk in gate['chunks']]
    require(records.keys() == runner['processes'].keys() and runner['registration'] == shadow_forecast.REGISTRATION
            and runner['jobs'] == batches and sha(encode(records)) == runner['records_sha256'], 'B31 replay drift')
    return sha(raw)


def admission(frame, gate):
    rows = gate['records']['gate']
    require(gate['kind'] == 'gate' and gate['binding_sha256'] == frame['venue']['binding_sha256']
            and gate['publication']['revision'] == shadow_raw.B29 and len(gate['chunks']) == 4
            and len(rows) == shadow_plan.PRIMARY['n'] and [row['id'] for row in rows] == frame['replicate']
            and all(row['phase'] == 'gate' and len(row['gates']) == 4 and len(row['packets']) == 5
                    and not row['event_us'] and not row['enqueue_us'] for row in rows), 'incomplete E88 admission')
    return sha(compact({row['id']: sha(row['header'].encode()) for row in rows}))


def contract(pin):
    witness = shadow_forecast.check()
    peer = witness['peers'][shadow_forecast.OWNER]
    frame, digest, _ = shadow_forecast.inputs()
    gate_raw = verified(shadow_raw.GATE, pin)
    gate = parse(gate_raw)
    headers = admission(frame, gate)
    require(gate['plan_sha256'] == witness['plan_sha256'] == digest and peer['revision'] == shadow_score.W3C,
            'not the witnessed W3c registration')
    sources = {name: sha(verified(f'tools/eval11/{name}.py', pin)) for name in SOURCES}
    return dict(schema='eval11/w-release/1', panel='W', decision='released', registration=witness['registration'],
                peers=witness['peers'], forecast_sha256=sha(verified(shadow_forecast.FILE, pin)),
                gate_sha256=sha(gate_raw), gate_revision=shadow_raw.B29, gate_command_sha256=gate['command_sha256'],
                runner_gates_sha256=crosscheck(gate), runner_gate_revision=B31,
                headers_sha256=headers, plan_sha256=digest, jobs_sha256=frame['jobs_sha256'], venue=frame['venue'],
                methods=witness['methods'], primary=frame['primary'], secondary=frame['secondary'], sources=sources,
                repeat=frame['replicate'], phases=list(shadow_plan.EVENTS), slots_per_process=144, attempts=1,
                owner='codex-burst11', prerequisite='pushed ptslurm freeze after this receipt; B28 4 + 4 jobs, HIP 0')


def edit(receipt, measured=None):
    forecast = parse(blob(shadow_score.W3C, shadow_forecast.EDIT))
    record = {key: forecast[key] for key in ('edit_ops', 'nodes', 'edges', 'regime', 'protocol')}
    evidence = {f'graph/eval11/w-{name}.json': receipt[name + '_sha256'] for name in ('plan', 'jobs', 'gate', 'forecast')}
    evidence['graph/eval11/w-release.json'] = sha(compact(receipt))
    predicted = dict(forecast['predicted_delta'], source=shadow_score.W3C, log_ratios='graph/eval11/w-forecast.json:rows')
    return dict(record, session='codex-eval11', predicted_delta=predicted, measured_delta=measured, evidence=evidence)


def issue():
    require(not FILE.exists() and not path('W', 'commitment.json').exists(), 'W already released')
    shadow_forecast.witness()
    shadow_raw.gate()
    with shadow_score.observer() as method:
        require(method.forecast.PROTOCOL['dispatch'] is False, 'W validation only')
    record = contract('HEAD')
    require(datetime.now().astimezone() < datetime.fromisoformat(shadow_plan.COMPLETION), 'W timing expired')
    save(FILE, compact(record), True)
    save(EDIT, compact(edit(record)), True)
    subprocess.run([PTQ, 'freeze', FILE], check=True)
    return record


def check():
    name = FILE.relative_to(ROOT.parent).as_posix()
    pins = git('log', '--diff-filter=A', '--format=%H', '--', name).splitlines()
    require(len(pins) == 1, 'missing or ambiguous W authority')
    pin = pins[0]
    git('merge-base', '--is-ancestor', pin, release.OWN)
    raw = verified(FILE, pin)
    record = contract(pin)
    require(sha(raw) == parse(blob(pin, REGISTRY))[name]['sha256'] and raw == compact(record)
            and blob(pin, EDIT.relative_to(ROOT.parent)) == compact(edit(record)), 'amended W authority')
    return pin, record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--issue', action='store_true')
    result = issue() if parser.parse_args().issue else check()[1]
    print('W', result['decision'], len(result['repeat']), sha(compact(result)))
