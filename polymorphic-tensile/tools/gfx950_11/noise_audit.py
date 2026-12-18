#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx950_11.noise audit [--write --ledger]"""

from datetime import datetime
import re
from statistics import stdev
import subprocess

from gfx950_11 import census, gate, noise, noise_compute as compute, price, receipt, release
from graph_origami.evidence import ROOT, encode, parse, require, sha
from perfwave9 import score, trace
from perfwave9.panel import compact, save


def read(folder, name):
    return parse((folder / name).read_bytes())


def proof(folder, plan):
    job = (folder / 'id').read_text().strip()
    require(job.isdigit() and (folder / 'started').read_text().strip() == job
            and (folder / 'result').read_text().strip() == '0', 'not one completed job')
    prior = read(folder, 'prior.json')
    pin = prior['commit']
    raw = noise.PLAN.read_bytes()
    path = noise.PLAN.relative_to(ROOT.parent).as_posix()
    require(re.fullmatch('[0-9a-f]{40}', pin) and prior['prediction'] == path and prior['sha256'] == sha(raw)
            and (folder / 'freeze.json').read_bytes() == raw, 'local registration mismatch')
    require(subprocess.check_output(['git', 'show', pin + ':' + path], cwd=ROOT) == raw, 'missing committed plan')
    registry = parse(subprocess.check_output(['git', 'show', pin + ':polymorphic-tensile/orchestration/ledger/frozen.json'],
                                             cwd=ROOT))
    require(registry[path]['sha256'] == sha(raw) and registry[str(price.OUTPUT.relative_to(ROOT.parent))]['sha256'] ==
            plan['prediction_sha256'] == gate.PRICES, 'freeze mismatch')
    for name, digest in plan['files'].items():
        subdir, relative = name.split('/', 2)[1:]
        target = (folder if subdir == compute.TAG else census.DATA / 'jobs' / subdir / 'out') / relative
        require(sha(target.read_bytes()) == digest, 'unbound staged file')
    hardware = read(folder, 'hardware.json')
    gate.match(read(census.DATA / 'inventory/out', 'receipt.json'), hardware)
    public = parse(receipt.OUTPUT.read_bytes())
    require(receipt.identity(hardware) == public['binding'] and compute.binding(public) == plan['binding'], 'device')
    witness = read(folder, 'witness.json')
    require(compute.witnessed(witness) and compute.heap((folder / 'info').read_text()) == compute.HEAP_KIB, 'VRAM')
    binaries = read(folder, 'binaries.json')
    require(binaries == {'build-03': parse(release.BUILD.read_bytes())['objects']['probe'],
                         'ga4-01': sha((folder / 'sk-probe').read_bytes())}, 'unbound probes')
    ledger = (folder / 'orchestration/ledger/ledger.jsonl').read_bytes()
    start, end = map(parse, ledger.splitlines())
    for event, kind in ((start, 'timed-start'), (end, 'timed-exit')):
        require(event['kind'] == kind and event['job'] == job and event['gpu'] == '0' and event['tag'] == compute.TAG
                and event['transport'] == 'slurm' and event['binding'] == plan['binding'] and event['meta'] == hardware['cards']
                and prior.items() <= event.items(), 'not the registered PTQ run')
    require(start['started'] == end['started'] and end['returncode'] == 0
            and 0 < (datetime.fromisoformat(end['time']) - datetime.fromisoformat(start['time'])).total_seconds() < 600,
            'PTQ interval')
    return dict(commit=pin, prices=gate.PRICES, plan=sha(raw), ledger_sha256=sha(ledger), binding=public['binding'],
                pci=witness, probes=binaries, started=start['time'], ended=end['time'], idle=hardware['idle'])


def verify_card(card, binding):
    require(all(card[key] == binding[key] for key in ('power_cap_w', 'memory_mode', 'compute_mode')) and
            all(card[key] > 0 for key in ('sclk_mhz', 'mclk_mhz')), 'timing metadata')
    return {key: card[key] for key in ('sclk_mhz', 'mclk_mhz', 'power_cap_w', 'memory_mode', 'compute_mode')}


def verify_windows(proof, names):
    last = datetime.fromisoformat(proof['started'])
    require([entry['name'] for entry in proof['windows']] == names, 'different pass order')
    for entry in proof['windows']:
        start, end = (datetime.fromisoformat(entry[key]) for key in ('started', 'ended'))
        require((start - last).total_seconds() >= 2 and start < end, 'missing idle gap')
        last = end
    require((datetime.fromisoformat(proof['ended']) - last).total_seconds() >= 2, 'missing final gap')


def collect(folder, plan):
    verified = proof(folder, plan)
    verified['windows'] = []
    records, refused, names = {}, {}, []
    for step, case, pair in compute.passes(plan['order']):
        if case in refused:
            continue
        stem = f'{step}-{case}-{pair}'
        names.append(stem)
        meta = read(folder, stem + '.json')
        verified['windows'].append(dict(name=stem, started=meta['started'], ended=meta['ended']))
        out, err = ((folder / (stem + '.' + suffix)).read_bytes() for suffix in ('out', 'err'))
        require(meta['streams'] == dict(out=sha(out), err=sha(err)), 'corrupt stream')
        card = verify_card(meta['card'], verified['binding'])
        if meta['refusal']:
            require(meta['refusal'] in {stem + ':' + reason for reason in ('gate', 'process', 'trace')}, 'unknown refusal')
            refused[case] = dict(reason=meta['refusal'], returncode=meta['returncode'], streams=meta['streams'])
            records.pop(case, None)
            continue
        require(meta['returncode'] == 0 and not err, 'failed process')
        records.setdefault(case, {})[step + '-' + pair] = dict(card=card, stdout=out.decode(), sha256=sha(out))
    end = read(folder, 'complete.json')
    require(end['refused'] == {key: value['reason'] for key, value in refused.items()} and
            {path.stem for path in folder.glob('*.out')} == set(names), 'attempt accounting')
    verified['after'] = verify_card(end['final'], verified['binding'])
    result = dict(schema='gfx950-11/calibration-traces/1', proof=verified, records=records, refused=refused)
    replay(plan, result)
    return result


def summarize(aa, st):
    return dict(aa=aa, st=st, floor_pp=max(abs(aa['observed']), aa['floor'], st['floor']))


def replay(plan, capture):
    require(capture['proof']['plan'] == sha(noise.PLAN.read_bytes()) and capture['proof']['prices'] == gate.PRICES
            and capture['proof']['binding'] == plan['binding']['devices']['0'] and compute.witnessed(capture['proof']['pci']),
            'different experiment')
    records, refused = capture['records'], capture['refused']
    require(not records.keys() & refused.keys() and records.keys() | refused.keys() == set(noise.ORDER) and
            plan['cases'] == noise.cases(), 'different controls')
    names, stopped = [], set()
    for step, case, pair in compute.passes(plan['order']):
        if case not in stopped:
            names.append(f'{step}-{case}-{pair}')
            if case in refused and refused[case]['reason'].split(':')[0] == names[-1]:
                stopped.add(case)
    require(stopped == refused.keys(), 'refusal outside schedule')
    verify_windows(capture['proof'], names)
    observations = {}
    for case, bundle in records.items():
        require(set(bundle) == {'gate-st', 'first-aa', 'first-st', 'repeat-aa', 'repeat-st'}, 'incomplete body')
        measured = {}
        for key, evidence in bundle.items():
            step, pair = key.split('-')
            timed = step != 'gate'
            verify_card(evidence['card'], capture['proof']['binding'])
            require(sha(evidence['stdout'].encode()) == evidence['sha256'], 'bad stdout')
            command = plan['cases'][case]['commands'][pair if timed else step]
            decoded = compute.validate(trace, evidence['stdout'], command, timed)
            require(not decoded['failed'] and len(decoded['pairs']) == int(timed), 'gate or pair')
            if timed:
                samples, = decoded['pairs'].values()
                measured.setdefault(step, {})[pair] = score.measure(samples)
        first, repeat = (summarize(**measured[step]) for step in ('first', 'repeat'))
        delta, again = (run['st']['observed'] for run in (first, repeat))
        sd = stdev((delta, again))
        observations[case] = dict(first=first, repeat=repeat, sd_pp=sd,
                                  aa_sd_pp=stdev([first['aa']['observed'], repeat['aa']['observed']]),
                                  above_both_floors=abs(delta) > first['floor_pp'] and abs(again) > repeat['floor_pp'],
                                  same_sign=delta * again > 0, human_review=max(abs(delta), abs(again)) >= sd)
    return observations


def compare(plan, capture):
    runs = replay(plan, capture)
    require(sha(price.OUTPUT.read_bytes()) == plan['prediction_sha256'] == gate.PRICES, 'different P2 prices')
    forecasts = parse(price.OUTPUT.read_bytes())['rows']
    rows, edits = {}, {}
    for case, config in plan['cases'].items():
        predicted = forecasts[case]['F0']['id75a0']['delta_pct']
        identities = {field: config[field] for field in ('uid', 'body', 'symbol', 'problem', 'code_object')}
        measured = None
        if case in runs:
            run = runs[case]
            measured = [run[step]['st']['observed'] for step in ('first', 'repeat')]
            rows[case] = dict(identities, **run, predicted_pct=predicted, error_pp=predicted - measured[0],
                              zero_error_pp=-measured[0], pattern_check_result='passed')
        edits[case] = dict(identities, predicted_delta_pct=predicted, measured_delta_pct=measured,
                           refusal=capture['refused'].get(case))
    summary = dict(schema='gfx950-11/calibration/1', proof=capture['proof'], rows=rows, refused=capture['refused'],
                   baseline_commit=plan['baseline_commit'], candidate_commit=plan['candidate_commit'],
                   repeat_count=plan['repeat_count'], benchmark_set=plan['order'], prediction_commit=plan['prediction_commit'],
                   units='Observed 100*(T/S-1); all floors, signed errors and sample SD in percentage points.',
                   scope='Exposed controls only; descriptive, no extrapolation, no refit, no enablement.')
    initial = parse(price.EDIT.read_bytes())
    edit = {key: initial[key] for key in ('session', 'nodes', 'edges', 'edit_ops', 'regime', 'structural_changes',
                                          'prediction_path', 'prices_sha256', 'deployment')}
    edit.update(schema='gfx950-11/calibration-edit/1', cases=edits, predicted_delta='cases.*.predicted_delta_pct',
                measured_delta='cases.*.measured_delta_pct [first,repeat]; null on refusal',
                evidence=['graph/gfx950-11/noise-plan.json:cases', 'graph/gfx950-11/noise-traces.json:records',
                          'graph/gfx950-11/noise.json:rows', 'notes/codex-gfx950-11.md:P5'])
    return summary, edit


def audit(write, ledger):
    plan = parse(noise.PLAN.read_bytes())
    capture = collect(noise.FOLDER / 'out', plan)
    summary, edit = compare(plan, capture)
    save(noise.STREAMS, compact(capture), write)
    save(noise.REPORT, encode(summary), write)
    save(noise.EDIT, encode(edit), write)
    print(sha(noise.REPORT.read_bytes()), len(summary['rows']), 'complete;', len(summary['refused']), 'refused')
    for case, row in summary['rows'].items():
        print(case, 'F0 / first / repeat / floor1 / floor2 / SD', *(round(number, 4) for number in (
            row['predicted_pct'], row['first']['st']['observed'], row['repeat']['st']['observed'],
            row['first']['floor_pp'], row['repeat']['floor_pp'], row['sd_pp'])))
    if ledger:
        census.ledger('noise', noise.REPORT, dict(exposed=True, complete=sorted(summary['rows']),
                                                   refused=sorted(summary['refused']), plan=capture['proof']['plan']))
