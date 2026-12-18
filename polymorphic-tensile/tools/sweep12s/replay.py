#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m sweep12s.replay S01 gate|forecast|seal|reveal [--write]."""

import argparse
from datetime import datetime
from pathlib import Path
from statistics import mean
import subprocess

from eval10 import gate, report
from eval10.release import origin_push
from eval11.audit import labels
from eval12 import forecast
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from sweep12s.register import DATA, OWN, path
from sweep12s.transport import PTQ


def read(group, suffix):
    return parse(verified(path(group, suffix + '.json'), OWN))


def load(folder, binding):
    records = list(map(parse, (folder / 'load.jsonl').read_bytes().splitlines()))
    require(records and all(record['busy'].keys() == binding['devices'].keys() for record in records), 'load sample')
    values = [value for record in records for value in record['busy'].values()]
    require(all(0 <= value <= 100 for value in values), 'load range')
    clocks = list(map(parse, (folder / 'st/clocks.jsonl').read_bytes().splitlines()))
    require(clocks and all(sample.keys() == binding['devices'].keys() for sample in clocks), 'clock coverage')
    return dict(first=records[0]['time'], last=records[-1]['time'], device_samples=len(values),
                mean_busy_pct=mean(values), idle_pct=100 * values.count(0) / len(values), clocks=clocks)


def audit(group, timed):
    kind = 'timed' if timed else 'gate'
    tag = f's12-{group.lower()}-{kind}'
    directory = DATA / 'jobs' / tag
    folder = directory / 'out'
    job = (directory / 'id').read_text().strip()
    require((folder / 'result').read_text().strip() == '0' and
            f'{job}_0|pt-{tag}|COMPLETED|0:0|' in (directory / 'accounting').read_text(), 'incomplete allocation')
    receipt = parse((folder / 'receipt.json').read_bytes())
    freeze = read(group, kind + '-freeze')
    prior = parse((folder / 'prior.json').read_bytes())
    binding = freeze['binding']
    require(receipt['id'] == (folder / 'started').read_text().strip() == job and receipt['returncode'] == 0 and
            receipt['idle'] and receipt['pci_only'] and receipt['binding'] == binding and
            receipt['node_sha256'] == binding['node_sha256'] and receipt['worker'] == freeze['worker_sha256'] and
            prior['sha256'] == sha(compact(freeze)) and (folder / 'freeze.json').read_bytes() == compact(freeze),
            'allocation mismatch')
    verified(path(group, kind + '-freeze.json'), prior['commit'])
    push = origin_push(OWN, prior['commit'])
    elapsed = (datetime.fromisoformat(receipt['start']) - datetime.fromisoformat(push['pushed'])).total_seconds()
    require(elapsed >= (60 if timed else 0), 'invalid chronology')
    events = list(map(parse, (folder / 'orchestration/ledger/ledger.jsonl').read_bytes().splitlines()))
    require([item['kind'] for item in events] == [kind + '-start', kind + '-exit'] and not events[-1]['returncode']
            and all(item['tag'] == tag and item['job'] == job and item['binding'] == binding and
                    item['sha256'] == prior['sha256'] and item['commit'] == prior['commit'] for item in events),
            'ledger mismatch')
    for index, card in binding['devices'].items():
        identity = parse((folder / ('hip' + index)).read_bytes())
        witness = parse((folder / f'pci{index}.json').read_bytes())
        require(sha(identity['bus'].encode()) == card['bus_sha256'] and identity['runtime'] == card['runtime'] and
                identity['driver'] == card['driver'] and card['pci'] == dict(witness, global_pool_kib=201310208),
                'PCI replay mismatch')
    config = read(group, 'jobs')
    require(sha(compact(config)) == freeze['files'][f'stage/{group}/jobs.json'] and
            config['plan_sha256'] == freeze['plan_sha256'] == sha(compact(read(group, 'plan'))), 'plan drift')
    gpus = list(map(int, freeze['ordinals']))
    evidence, _ = gate.transcripts(folder / 'st', config['jobs'], config['replicate'] if timed else (),
                                   timed=timed, gpus=gpus)
    first = binding['devices'][str(gpus[0])]
    require(evidence['device'] == f"DEVICE gfx942 304 {first['runtime']} {first['driver']} {binding['max_mhz'] * 1000}",
            'device transcript')
    evidence.update(binding=binding, job=job, receipt_sha256=sha((folder / 'receipt.json').read_bytes()),
                    meta=receipt['cards'], start=receipt['start'], end=receipt['end'], push=push['pushed'],
                    revision=prior['commit'], after_push_s=elapsed, utilization=load(folder, binding))
    if not timed:
        require(all(not item['pairs'] and all(len(values) == 4 and all(code == 8 for code, bits in values)
                    for values in item['gates'].values()) for item in evidence['rows'].values()), 'gate refusal')
        return evidence
    blind = read(group, 'gate')
    require(blind['binding'] == binding and sha(compact(blind)) == freeze['gate_sha256'] and
            sha(compact(read(group, 'prices'))) == freeze['prices_sha256'], 'changed gate or forecast')
    evidence['gate_fingerprint_changes'] = []
    report.check_gates(evidence, blind)
    batches = evidence['batches'].values()
    last = max(item['finished'] for item in batches if not item['replicate'])
    require(last <= min(item['started'] for item in batches if item['replicate']) and
            all(receipt['start'] <= item['started'] < item['finished'] <= receipt['end'] for item in batches),
            'invalid timing barrier')
    return evidence


def predict(group):
    frame, config, admission = [read(group, suffix) for suffix in ('plan', 'jobs', 'gate')]
    require(admission['rows'].keys() == config['jobs'].keys() and not admission['replicates'] and
            admission['binding'] == read(group, 'gate-freeze')['binding'], 'missing live admission')
    builder = forecast.provenance(origin_push(forecast.MODEL, forecast.P1))
    payload = [verified(path(group, suffix), OWN) for suffix in ('plan.json', 'kernels.json', 'packets.tsv')]
    with forecast.archive(forecast.P1, forecast.ARCHIVE) as (root, env):
        require(all(sha((root / name).read_bytes()) == digest for name, digest in
                    builder['evidence']['builder_sha256'].items()), 'wrong P1 export')
        if group == 'S05':
            from sweep12s import x3eq
            rows, calls = x3eq.forecast(frame, payload, config['builds'])
        else:
            rows, calls = forecast.run_p1(root, env, payload, False)
    require(rows.keys() == config['jobs'].keys(), 'partial forecast')
    for row in frame['rows']:
        forecast.check_price(row, rows[row['id']], config['jobs'][row['id']], False)
    return dict(schema='sweep12s/prices/1', panel=group, builder=builder, revision=forecast.P1,
                calls=calls, plan_sha256=sha(payload[0]), gate_sha256=sha(compact(admission)), rows=rows)


def run(group, step, write):
    require(Path('/dev/dxg').samefile('/dev/null'), 'mask dxg')
    if step in ('gate', 'forecast'):
        result = audit(group, False) if step == 'gate' else predict(group)
        suffix = 'gate.json' if step == 'gate' else 'prices.json'
        raw = compact(result)
        require(len(raw) < 5_000_000, 'oversized evidence')
        save(path(group, suffix), raw, write)
        print(group, step, len(result['rows']), sha(raw))
        if write and step == 'forecast':
            subprocess.run([PTQ, 'freeze', path(group, suffix)], check=True)
        return
    evidence = audit(group, True)
    raw = labels(read(group, 'plan'), evidence, read(group, 'jobs')['jobs'])
    seal = dict(panel=group, labels_sha256=sha(raw), timing_revision=evidence['revision'],
                receipt_sha256=evidence['receipt_sha256'], forecast_sha256=sha(compact(read(group, 'prices'))))
    if step == 'seal':
        save(path(group, 'commitment.json'), compact(seal), write)
    else:
        require(read(group, 'commitment') == seal, 'no published commitment')
        save(path(group, 'labels.jsonl'), raw, write)
        trace = {key: value for key, value in evidence.items() if key not in ('rows', 'replicates')}
        save(path(group, 'trace.json'), compact(trace), write)
    print(group, step, seal['labels_sha256'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group')
    parser.add_argument('step', choices=['gate', 'forecast', 'seal', 'reveal'])
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    run(args.group, args.step, args.write)
