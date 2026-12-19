#!/usr/bin/env python3
"""Usage: masked python3 -B -m eval12.drift issue|seal DIR|reveal DIR|replay. Exposed L3 instrument only."""

import argparse
from collections import Counter
from pathlib import Path
import runpy
import subprocess

import numpy as np

from eval10 import audit, gate, report
from eval10.timed import REGISTRY, blob
from eval11 import audit as prior, blind
from eval11.release import chronology
from eval12 import forecast, pool, release, timed
from eval12.history import BASE, path
from graph_origami.evidence import ROOT, git, parse, require, sha, unique, verified
from perfwave9 import trace, worker
from perfwave9.panel import compact, save
from perfwave9.score import log_ratio, measure
from perfwave9.trace import stamp


ORIGINAL = 'e45d7ea9a16c27c586c0ca6f53cd4a3eefb8bf4c'
FROZEN = path('DR', 'release.json')
EDIT = release.edit_file('DR')
COMMITMENT = path('DR', 'commitment.json')
TRACE = path('DR', 'trace.json')
RESULT = path('DR', 'drift.json')
SEED = 12007
DRAWS = 10000


def previous(suffix):
    return blind.path('L3', suffix)


def assignment(jobs):
    batches = {}
    for gpu, shard in worker.partition(jobs, gate.GPUS).items():
        index = 0
        for _, cases in sorted(shard.items()):
            for start in range(0, len(cases), 24):
                batches[f'gpu{gpu}-{index:04}'] = cases[start:start + 24]
                index += 1
    return batches


def reference():
    config, signature = blind.checked('L3')
    frame = parse(verified(previous('plan.json'), BASE))
    old = parse(verified(previous('trace.json'), BASE))
    gate_record = parse(verified(previous('gate.json'), BASE))
    raw = verified(previous('labels.jsonl'), BASE)
    release_raw = verified(previous('release.json'), ORIGINAL)
    released = parse(release_raw)
    start = old['start']
    labels = unique((item['case'], item) for item in map(parse, raw.splitlines()))
    registry_key = str(previous('release.json').relative_to(ROOT.parent))
    require(start['commit'] == ORIGINAL and start['jobs_sha256'] == signature and
            sha(release_raw) == start['freeze'] == parse(blob(ORIGINAL, REGISTRY))[registry_key]['sha256'] and
            released['decision'] == 'released' and released['rows'].keys() == config['jobs'].keys() and
            config['plan_sha256'] == released['plan_sha256'] and
            released['packets_sha256'] == config['build']['packets_sha256'], 'different L3 release')
    require(frame['abi'] == 'abi1' and blind.binary('L3') == gate.WORK.parent / pool.BINARIES['x1'] and
            (config['blocks'], config['warm'], config['hot']) == (8, 4, 48) and
            old['device'] == gate_record['device'] and old['end']['codes'] == [0] * 8, 'different L3 protocol')
    require(raw == prior.labels(frame, old, config['jobs']) and len(labels) == 2000 and
            len({row['body'] for row in frame['rows']}) == len(labels) and
            Counter((row['ga'], row['natural'] == 1) for row in frame['rows']) ==
            {(ga, addition): 500 for ga in (2, 3) for addition in (True, False)}, 'different L3 labels')
    report.check_gates(old, gate_record)
    trace.metadata([start['before'], old['end']['after']])
    return config, labels, old, gate_record


def contract():
    config, labels, old, _ = reference()
    jobs, prices = timed.bindings('DR')
    batches = assignment(config['jobs'])
    rows = unique((case, name) for name, cases in batches.items() for case in cases)
    require(rows == {case: item['batch'] for case, item in old['rows'].items()} and
            set(batches) == {name for name, item in old['batches'].items() if not item['replicate']} and
            all(batch.startswith(f'gpu{labels[case]["gpu"]}-') for case, batch in rows.items()), 'L3 placement drift')
    source = [jobs, prices, previous('packets.tsv'), previous('plan.json'), worker.POOL, worker.PTQ,
              ROOT / 'tools/eval12/transfer.sh', *(Path(module.__file__).resolve() for module in
              (gate, worker, pool, timed))]
    for item in [jobs, prices, previous('packets.tsv'), previous('plan.json'), worker.POOL, worker.PTQ,
                 Path(worker.__file__).resolve(), Path(gate.__file__).resolve()]:
        verified(item, ORIGINAL)
    archive = {suffix: sha(verified(previous(suffix), BASE)) for suffix in
               ('trace.json', 'labels.jsonl', 'gate.json', 'commitment.json', 'score.json')}
    require(parse(verified(previous('commitment.json'), BASE))['labels_sha256'] == archive['labels.jsonl'],
            'prior commitment drift')
    return dict(schema='eval12/instrument/1', panel='DR', decision='released', exposed=True, original=ORIGINAL,
                inputs={str(file.relative_to(ROOT)): sha(file.read_bytes()) for file in source},
                audit_sha256=sha(Path(__file__).read_bytes()), archive=archive, plan_sha256=config['plan_sha256'],
                jobs_sha256=sha(jobs.read_bytes()), prices_sha256=sha(prices.read_bytes()), witnesses={},
                rows=rows, replicate=[], ordered_batches_sha256=sha(compact(batches)),
                ordered_ids_sha256=sha(compact(list(labels))), predicted_log_change=0,
                analysis=dict(seed=SEED, draws=DRAWS, order='L3 plan, reset RNG per population',
                              populations=['all', 'additions', 'removals'],
                              statistic='Median and median absolute value of new minus old first-pass ln(T/S); '
                                        'paired body percentile 95%, conditional on these two windows only.'))


def graph(record, measured=None):
    return dict(schema='eval12/edit/1', architecture='gfx942', panel='graph/eval11/l3-plan.json',
                regime=dict(cus=304, power_cap_w=750, scope='Exposed instrument only, no new held-out support'),
                structural_changes=[], ops=['Replay the identical incumbent GlobalSplitU edit in a later window'],
                nodes=['GlobalSplitU', 'GRID_FILL', 'REDUCTION_TRAFFIC', 'TIME', 'MeasurementWindow'],
                edges=['perf:GlobalSplitU->GRID_FILL', 'perf:GlobalSplitU->REDUCTION_TRAFFIC',
                       'perf:GRID_FILL->TIME', 'perf:REDUCTION_TRAFFIC->TIME', 'observe:MeasurementWindow->TIME'],
                predicted_delta=dict(file='graph/eval12/dr-release.json', sha256=sha(compact(record)),
                                     original='graph/eval11/l3-release.json:rows', dates_change_only=True,
                                     path='Same S/T packets and frozen bills -> same T/S -> zero log change',
                                     units='ln(T/S) new minus old', change=record['predicted_log_change']),
                measured_delta=measured, evidence=['notes/codex-eval12.md:E21', 'graph/eval11/l3-trace.json',
                                                   'graph/eval12/dr-release.json'],
                recovery=dict(decision='No performance adoption, score change or fitting from this exposed replay.'))


def check(pin):
    raw = verified(FROZEN, pin)
    record = contract()
    require(raw == compact(record) and parse(blob(pin, REGISTRY))[str(FROZEN.relative_to(ROOT.parent))]['sha256']
            == sha(raw) and blob(pin, EDIT.relative_to(ROOT.parent)) == compact(graph(record)), 'DR receipt drift')
    return record


def barriers(folder, batches, entries):
    released = stamp(gate.read(folder / 'release.json')['started'])
    require(not list(folder.glob('primary*.json')), 'repeat barrier on first-only run')
    for gpu in gate.GPUS:
        begin, end = [event for event in entries if event.get('gpu') == str(gpu)]
        ready, stop = [gate.read(folder / f'{name}{gpu}.json') for name in ('ready', 'exit')]
        previous_stamp = stamp(stop['started'])
        require(stamp(begin['time']) <= stamp(ready['ready']) <= released <= previous_stamp
                <= stamp(stop['finished']) <= stamp(end['time']) and begin['started'] == end['started'],
                'missing common locked interval')
        for index in range(stop['batches']):
            batch = batches[f'gpu{gpu}-{index:04}']
            start, finish = stamp(batch['started']), stamp(batch['finished'])
            require(not batch['replicate'] and previous_stamp <= start < finish <= stamp(stop['finished']),
                    'repeat or unlocked batch')
            previous_stamp = finish


def collect(folder):
    start, end = [gate.read(folder / (name + '.json')) for name in ('start', 'end')]
    jobs = gate.read(previous('jobs.json'))['jobs']
    entries = trace.ledger(folder, start, FROZEN, 'eval12-DR')
    proof, counts = gate.transcripts(folder, jobs, [], timed=True)
    barriers(folder, proof['batches'], entries)
    windows = trace.windows(folder, start, end, counts)
    windows['first_batch_bracket'] = audit.chronology(start['publication'], windows, proof['batches'])
    windows['ptq'] = runpy.run_path(str(worker.PTQ))['tranche_summary'](entries)
    require('GPU idle' in windows['ptq'] and 'n/a' not in windows['ptq'], 'no pool samples')
    return dict(schema='eval12/dr-evidence/1', start=start, end=end, ledger=entries, windows=windows,
                gate_fingerprint_changes=[], **proof)


def validate(evidence):
    start, end, windows = evidence['start'], evidence['end'], evidence['windows']
    pin, seal, publication = start['commit'], start['seal'], start['publication']
    record = check(pin)
    trace.metadata([start['before'], end['after']])
    git('merge-base', '--is-ancestor', seal['revision'], pin)
    require(start['mode'] == 'DR' and start['lane'] == 'dr' and start['gpus'] == gate.GPUS and
            start['initial'] == end['codes'] == [0] * 8 and start['jobs'] == len(record['rows']) and
            start['committed'] == publication['committed'] == git('log', '-1', '--format=%cI', pin) and
            publication['revision'] == pin and publication['branch'] == seal['branch'] == pool.OWN and
            start['freeze'] == sha(verified(FROZEN, seal['revision'])) and start['prices'] == record['prices_sha256'] and
            start['jobs_sha256'] == record['jobs_sha256'], 'wrong DR dispatch')
    require(windows['first_batch_bracket'] == audit.chronology(publication, windows, evidence['batches']) and
            windows['clock_bracket_s'][0] >= chronology(seal)[1].timestamp() + 60 and
            stamp(start['started']) > chronology(seal)[1].timestamp(), 'D13 clock margin')
    return record


def changes(labels, old, blind_gate, fresh):
    require(fresh['device'] == old['device'] == blind_gate['device'] and not fresh['replicates'] and
            fresh['rows'].keys() == old['rows'].keys() == labels.keys() and
            fresh['batches'].keys() == {name for name, item in old['batches'].items() if not item['replicate']},
            'instrument support changed')
    report.check_gates(fresh, blind_gate)
    rows = []
    for case, label in labels.items():
        before, after = old['rows'][case], fresh['rows'][case]
        require(all(before[key] == after[key] for key in ('gpu', 'batch', 'gates')) and
                after['pairs'].keys() == {'ST'} and measure(before['pairs']['ST']) == label['first'],
                'different GPU, batch, fingerprint or contrast')
        value = measure(after['pairs']['ST'])['observed']
        rows.append(dict(case=case, direction='additions' if label['natural'] == 1 else 'removals',
                         change=log_ratio(value) - log_ratio(label['first']['observed'])))
    return rows


def summarize(rows):
    signed = np.asarray([row['change'] for row in rows], dtype=float)
    require(rows and np.isfinite(signed).all(), 'invalid change')
    rng = np.random.default_rng(SEED)
    draws = []
    for _ in range(DRAWS // 100):
        sample = signed[rng.integers(len(rows), size=(100, len(rows)))]
        draws.append(np.column_stack([np.median(sample, axis=1), np.median(np.abs(sample), axis=1)]))
    intervals = np.percentile(np.concatenate(draws), [2.5, 97.5], axis=0).T
    return dict(n=len(rows), cases_sha256=sha(compact([row['case'] for row in rows])),
                signed=dict(median=float(np.median(signed)), interval95=intervals[0].tolist()),
                absolute=dict(median=float(np.median(np.abs(signed))), interval95=intervals[1].tolist()))


def disclose(folder, reveal):
    require(not TRACE.exists(), 'DR already released')
    witness = forecast.publication(COMMITMENT) if reveal else None
    evidence = collect(folder)
    raw = compact(evidence)
    record = validate(evidence)
    _, labels, old, blind_gate = reference()
    changes(labels, old, blind_gate, evidence)
    require(len(raw) < 5_000_000, 'oversized evidence')
    commitment = dict(schema='eval12/dr-commitment/1', exposed=True, timing_revision=evidence['start']['commit'],
                      receipt_sha256=sha(compact(record)), trace_sha256=sha(raw))
    save(COMMITMENT, compact(commitment), not reveal)
    if reveal:
        require((folder / 'trace.json').read_bytes() == raw, 'private trace changed')
        save(path('DR', 'reveal.json'), compact(witness), True)
        save(TRACE, raw, True)
    else:
        save(folder / 'trace.json', raw, True)
    print('DR trace SHA-256', sha(raw))


def publish(write):
    raw = TRACE.read_bytes()
    evidence = parse(raw)
    record = validate(evidence)
    witness = parse(path('DR', 'reveal.json').read_bytes())
    commitment = parse(verified(COMMITMENT, witness['revision']))
    require(witness['branch'] == pool.OWN and commitment['trace_sha256'] == sha(raw) and
            commitment['receipt_sha256'] == sha(compact(record)) and
            commitment['timing_revision'] == evidence['start']['commit'], 'unsealed DR disclosure')
    _, labels, old, blind_gate = reference()
    rows = changes(labels, old, blind_gate, evidence)
    metrics = {name: summarize([row for row in rows if name == 'all' or row['direction'] == name])
               for name in record['analysis']['populations']}
    require(metrics['all']['cases_sha256'] == record['ordered_ids_sha256'], 'not plan order')
    outcome = dict(schema='eval12/drift/1', analysis=record['analysis'], metrics=metrics,
                   units='new minus old ln(T/S)', exposed=True, added_coverage=0, source=commitment,
                   windows=evidence['windows'], missed_pool_samples=evidence['end']['missed_pool_samples'])
    save(RESULT, compact(outcome), write)
    measured = dict(file=str(RESULT.relative_to(ROOT)), sha256=sha(compact(outcome)), metrics=metrics,
                    trace=str(TRACE.relative_to(ROOT)), trace_sha256=sha(raw), held_out=False)
    updated = compact(graph(record, measured))
    if write:
        require(EDIT.read_bytes() == compact(graph(record)), 'DR graph changed after freeze')
        EDIT.write_bytes(updated)
        event = dict(kind='eval12_drift', panel='DR', arch='gfx942', session='codex-eval12', added_coverage=0,
                     elapsed_s=outcome['windows']['suite_s'], idle_pct=outcome['windows']['idle_pct'],
                     evidence=measured['file'], sha256=measured['sha256'], trace_sha256=sha(raw),
                     summary='Exposed L3 instrument; same 2000 first passes. No new scores or coverage.')
        subprocess.run([worker.PTQ, 'ledger-add', compact(event)], check=True)
    require(EDIT.read_bytes() == updated, 'DR observed graph drift')
    print('DR', sha(compact(outcome)), metrics)
    print(outcome['windows']['ptq'], 'missed', outcome['missed_pool_samples'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['issue', 'seal', 'reveal', 'replay'])
    parser.add_argument('folder', type=Path, nargs='?')
    args = parser.parse_args()
    require(bool(args.folder) == (args.action in ('seal', 'reveal')), 'folder only for acquisition')
    if args.action == 'issue':
        worker.output(worker.PTQ, 'check-frozen', previous('release.json'))
        receipt = contract()
        save(FROZEN, compact(receipt), True)
        save(EDIT, compact(graph(receipt)), True)
        print('DR receipt', sha(compact(receipt)), len(receipt['rows']))
    elif args.action == 'replay':
        publish(False)
    else:
        disclose(args.folder, args.action == 'reveal')
        if args.action == 'reveal':
            publish(True)
