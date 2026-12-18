#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m add11.ea_score EA_PIN [RUN... [--write]] (no runs: replay export)."""

import argparse
from collections import Counter
from math import log1p
from statistics import median

import numpy as np
from scipy.stats import rankdata

from add11 import attribution, capture, ea_plan, ea_run, reader, replay
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified
from perfwave9.panel import compact


REPORT = ROOT / 'graph/edits/codex-add11-ea.json'
CASES = capture.OUT / 'ea-observed.jsonl'
COUNTS = attribution.FIELDS[:-1]
EA_READ, EA_WRITE = [COUNTS.index(name) for name in capture.EA]
PAIR = ('ea_read', 'ea_write', 'ea_main_read', 'tcp_read', 'tcp_write')
KEYS = ('ea_total', *PAIR)
DIFF = 'F0 minus Fp-reuse'
SEED = 11043


def paired(visit):
    def arm_counts(arm):
        main = visit[arm]
        post = visit.get(arm + 'p', [0] * len(main))
        full = [left + right for left, right in zip(main, post, strict=True)]
        return full[EA_READ], full[EA_WRITE], main[EA_READ], full[attribution.READ], full[attribution.WRITE]

    return [after - before for before, after in zip(arm_counts('S'), arm_counts('T'), strict=True)]


def observe(directory, gpu, case, job, prediction):
    receipt, lines, rows = reader.read_case(directory, gpu, case, job, ea_run.METRICS)
    grids = reader.witness(lines, job)
    require(grids == {arm: [(entry['groups'], entry['width']) for entry in end['launches']]
                      for arm, end in prediction['arms'].items()}, 'not the forecast dispatch')
    visits, refused = reader.visits(lines, rows, case, grids)
    endpoints = {arm: list(map(median, zip(*(visit[arm][:-1] for visit in visits), strict=True)))
                 for arm in visits[0]}
    require(len(visits) == 6 and all(len(row) == len(COUNTS) for row in endpoints.values()), 'incomplete counters')
    return dict(case=case, gpu=gpu, receipt=receipt, invalid=refused, paired=list(map(paired, visits)),
                counts=endpoints)


def chunk(name, jobs, forecast, pin):
    directory = capture.DATA / name / 'result'
    mode = parse((directory / 'start.json').read_bytes())['mode']
    cases = ea_run.batches(forecast)[mode]
    meta, devices = reader.audit(directory, ea_run.FROZEN, jobs, mode, cases, 'add11-' + mode, pin)
    log = (directory.parent / 'worker.log').read_bytes()
    commit = meta['start']['commit']
    lanes = meta['start']['gpus']
    if mode in ea_run.MODES[:4]:
        require(lanes == [0, 1, 2, 3] and meta['elapsed_s'] <= 550, 'different original lanes or overrun')
    else:
        require(lanes == sorted(set(lanes)) and len(lanes) >= 2 and set(lanes) <= set(range(8)) and
                meta['elapsed_s'] <= ea_run.LIMIT and parse(verified(ea_run.ALLOCATION, commit)) ==
                ea_run.allocation(parse(ea_run.FROZEN.read_bytes())), 'missing S13 receipt or overrun')
    if mode == 'ea00':
        require(commit == 'a17353b827968cb3bfd7b7bb1ff8b90f2355b50d' and
                log.rstrip().endswith(b"KeyError: 'plan_sha256'"), 'not the A28 pilot')
        meta['controller'] = 'post-ledger print error; all four worker exits independently checked'
    else:
        require(verified(ea_run.AMENDMENT, commit) == verified(ea_run.AMENDMENT, ea_run.STAGING),
                'missing controller receipt')
        expected = f"finished {mode} {sha(ea_run.JOBS.read_bytes())[:12]} {len(cases)} {[0] * len(lanes)}"
        require(expected.encode() in log.splitlines(), 'missing controller summary')
        meta['controller'] = 'ok'
    meta['worker_log_sha256'] = sha(log)
    controls = {gpu: attribution.control(directory, gpu, ea_run.METRICS) for gpu in meta['start']['gpus']}
    rows = {case: observe(directory, devices[case], case, jobs[case], forecast[case]) for case in cases}
    print(mode, len(rows), 'seconds', round(meta['elapsed_s'], 2), 'invalid',
          sum(bool(row['invalid']) for row in rows.values()), 'scales',
          Counter(tuple(map(round, control['scale'])) for control in controls.values()), flush=True)
    return mode, dict(run=name, metadata=meta, controls=controls), rows


def data(row, prediction, label):
    visits = row['paired']
    require(len(visits) == 6 and all(len(counts) == len(PAIR) for counts in visits) and not row['invalid'] and
            row['case'] == label['case'] and label['observed'] > -100, 'incomplete observation')
    requests = [median(read + write for read, write, *_ in visits), *map(median, zip(*visits, strict=True))]
    residuals = [log1p(label['observed'] / 100) - log1p(prediction['prior_pct'][method] / 100)
                 for method in ea_plan.METHODS]
    return [*[count * 1e6 / prediction['padded_flops'] for count in requests], *residuals]


def correlations(values):
    ranks = rankdata(values, axis=-2)
    ranks -= ranks.mean(axis=-2, keepdims=True)
    norms = np.sqrt((ranks ** 2).sum(axis=-2, keepdims=True))
    unit = np.divide(ranks, norms, out=np.full_like(ranks, np.nan), where=norms > 0)
    return np.swapaxes(unit[..., :-2], -1, -2) @ unit[..., -2:]


def bootstrap(values):
    require(values.ndim == 2 and values.shape[1] == 3, 'one intensity and two residuals required')
    random = np.random.default_rng(SEED)
    samples = []
    for _ in range(40):
        indices = random.integers(len(values), size=(250, len(values)))
        samples.append(correlations(values[indices])[:, 0, :])
    draws = np.concatenate(samples)
    out = {}
    for key, row in zip((*ea_plan.METHODS, DIFF), (draws[:, 0], draws[:, 1], draws[:, 0] - draws[:, 1]), strict=True):
        valid = row[np.isfinite(row)]
        out[key] = dict(draws=len(valid), interval95=np.quantile(valid, [.025, .975]).tolist() if len(valid) else None)
    return out


def population(cases, measurements, predictions, labels):
    ordered = sorted(case for case in cases if not measurements[case]['invalid'])
    matrix = np.asarray([data(measurements[key], predictions[key], labels[key]) for key in ordered], dtype=float)
    require(len(ordered) >= 2 and np.isfinite(matrix).all(), 'insufficient finite observations')
    scores = {}
    for name, pair in zip(KEYS, correlations(matrix), strict=True):
        scores[name] = {field: float(number) if np.isfinite(number) else None
                        for field, number in zip((*ea_plan.METHODS, DIFF), (*pair, pair[0] - pair[1]), strict=True)}
    return dict(n=len(cases), valid=len(ordered), cases_sha256=sha(compact(ordered)), rho=scores,
                bootstrap=bootstrap(matrix[:, [0, -2, -1]]),
                medians=dict(zip((*KEYS, *ea_plan.METHODS), np.median(matrix, axis=0).tolist(), strict=True)))


def summarize(record, rows):
    raw = replay.blob(ea_plan.REVEAL, 'L3', 'labels.jsonl')
    require(record['evidence']['reveal'] == ea_plan.REVEAL and sha(raw) == record['evidence']['hashes']['labels.jsonl'],
            'different exposed timing')
    labels = unique((row['case'], row) for row in map(parse, raw.splitlines()))
    predictions = record['predicted_delta']
    require(labels.keys() == predictions.keys() == rows.keys(), 'incomplete census')
    results = {}
    for group, size in record['counts'].items():
        cases = [case for case, item in predictions.items() if item['cell'] == group]
        require(len(cases) == size == 500, 'different cell counts')
        results[group] = population(cases, rows, predictions, labels)
    return results


def replay_export(pin):
    result = parse(REPORT.read_bytes())
    plan = verified(ea_run.FROZEN, pin)
    records = CASES.read_bytes()
    evidence = result['evidence']
    require(result['predicted_delta'] == dict(commit=pin, sha256=sha(plan)) and
            evidence['seed'] == SEED and evidence['sha256'] == sha(records) and evidence['columns'] == COUNTS and
            evidence['paired'] == list(PAIR) and evidence['runs'].keys() == set(ea_run.MODES), 'changed EA export')
    rows = unique((item['case'], item) for item in map(parse, records.splitlines()))
    actual = summarize(parse(plan), rows)
    require(result['measured_delta'] == actual, 'different EA score')
    print('EA replay', len(rows), 'valid', sum(item['valid'] for item in actual.values()), 'exact')


def run(pin, names, write):
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-add11')
    raw = verified(ea_run.FROZEN, pin)
    record = parse(raw)
    source = verified(ea_run.JOBS, pin)
    require(sha(source) == record['jobs_sha256'] and record['staged'] == ea_run.sources(), 'changed plan or reader')
    jobs = parse(source)['jobs']
    chunks, rows = {}, {}
    for name in names:
        mode, receipt, observations = chunk(name, jobs, record['predicted_delta'], pin)
        require(mode not in chunks and rows.keys().isdisjoint(observations), 'duplicate chunk')
        chunks[mode] = receipt
        rows.update(observations)
    if not write and len(chunks) < len(ea_run.MODES):
        return
    require(chunks.keys() == set(ea_run.MODES), 'incomplete acquisition')
    results = summarize(record, rows)
    export = b''.join(compact(rows[key]) for key in sorted(rows))
    evidence = dict(rows=str(CASES.relative_to(ROOT)), sha256=sha(export), runs=chunks, columns=COUNTS,
                    paired=PAIR, seed=SEED, contract=record['contract'], scoring='tools/add11/ea_score.py:summarize')
    report = {key: record[key] for key in ('regime', 'ops', 'nodes', 'edges', 'path', 'structural_changes')}
    report.update(schema='add11/ea/1', deployment=False, predicted_delta=dict(commit=pin, sha256=sha(raw)),
                  measured_delta=results, evidence=evidence,
                  units='T minus S requests per million padded FLOPs; residuals in log time. EA total includes post.',
                  caveat='Exposed attribution only; no fit. Not physical bytes. Refuse on any sampled wave mismatch.')
    publish(CASES, export, write)
    publish(REPORT, encode(report), write)
    for name, result in results.items():
        print(name, result['valid'], result['rho']['ea_total'], result['bootstrap'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pin')
    parser.add_argument('runs', nargs='*')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    revision = git('rev-parse', args.pin + '^{commit}')
    if args.runs:
        run(revision, args.runs, args.write)
    else:
        require(not args.write, 'acquisition directories required')
        replay_export(revision)
