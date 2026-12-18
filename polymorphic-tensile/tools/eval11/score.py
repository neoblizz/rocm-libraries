#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.score PANEL [--write]  # after verified P7 reveal only"""

import argparse
from collections import Counter, defaultdict
from statistics import median
import subprocess

import numpy as np

from eval10 import score
from eval11 import audit, registry, release
from eval11.blind import path
from graph_origami.evidence import parse, require, sha
from perfwave9.panel import compact, save
from perfwave9.worker import PTQ


def intervals(rows, methods, seed):
    values = np.array([[score.log_ratio(row['observed']), *(score.log_ratio(row['predicted_pct'][name])
                        for name in methods)] for row in rows])
    return log_intervals(values, methods, seed)


def log_intervals(values, methods, seed):
    """Same paired body draws as eval10.score.paired; rerank ties in each draw, omit undefined draws."""
    points = score.correlations(values)
    finite = np.flatnonzero(np.isfinite(points))
    unique = []
    column = {}
    for index in finite:
        for slot, previous in enumerate(unique):
            if np.array_equal(values[:, index + 1], values[:, previous + 1]):
                column[index] = slot
                break
        else:
            column[index] = len(unique)
            unique.append(index)
    draws = []
    if unique:
        reduced = values[:, [0, *(index + 1 for index in unique)]]
        rng = np.random.default_rng(seed)
        for _ in range(40):
            indices = rng.integers(len(values), size=(250, len(values)))
            draws.append(score.correlations(reduced[indices]))
        draws = np.concatenate(draws)
    result = {}
    for index, name in enumerate(methods):
        valid = np.empty(0)
        if index in column:
            samples = draws[:, column[index]]
            valid = samples[np.isfinite(samples)]
        result[name] = dict(rho=float(points[index]) if np.isfinite(points[index]) else None, defined_draws=len(valid),
                            interval95=np.quantile(valid, [.025, .975]).tolist() if len(valid) else None)
    return result


def describe(rows, seed, *, rank=False, exact=False, compare_fp8=False):
    if not rows:
        return dict(n=0, reason='untested: no supply')
    methods = [name for name in release.METHODS if all(name in row['predicted_pct'] for row in rows)]
    modes = {row['ga'] for row in rows}
    references = ['zero']
    if len(modes) == 1 and modes != {4}:
        references.extend(['Fp', 'F0'] if modes == {3} else ['F2+GA3', 'F0', 'Fp'])
    if 'Fp-reuse' in methods and 'Fp8' in methods:
        references.append('Fp-reuse')
        if compare_fp8:
            references.append('Fp8')
    contrasts = [(name, ref) for name in methods for ref in references if ref in methods and name != ref]
    result = score.describe(rows, methods, eligible=exact)
    result.update(resolved_fraction=result['resolved'] / len(rows),
                  comparisons=score.paired(rows, methods, seed, contrasts),
                  median_between_pp=median(row['between_pp'] for row in rows))
    if rank:
        result['rank'] = intervals(rows, methods, seed)
    return result


def strata(group, row, label):
    mode = 'GA' + str(row['ga'])
    if group == 'GF':
        for field in ('dtype', 'layout', 'size_class'):
            yield f'{mode}/{field}/' + row[field]
    elif group == 'A':
        yield row['stratum']
        time_bin, work_bin = row['stratum'].split('/')[-2:]
        yield mode + '/proxy/' + time_bin
        yield mode + '/workspace/' + work_bin
        yield mode + '/extra_cohort/' + str(row['extra_cohort'])
        if row['ga'] == 2 and not label['post_fallback']:
            yield 'GA2/in_profile'
    else:
        yield mode + '/dtype/' + row['band'].rsplit('/', 1)[0]
        yield mode + '/ScaleCD/' + str(row['scale_cd'])
        for field in ('layout', 'macro_class', 'size_class'):
            yield f'{mode}/{field}/' + row[field]


def stream_bias(rows, seed):
    """Signed observed minus F0; paired medians, not a difference of marginal medians."""
    observed, predicted = np.array([[row['observed'], row['predicted_pct']['F0']] for row in rows]).T
    differences = np.column_stack([np.log1p(observed / 100) - np.log1p(predicted / 100), observed - predicted])
    rng = np.random.default_rng(seed)
    draws = np.concatenate([np.median(differences[rng.integers(len(rows), size=(250, len(rows)))], axis=1)
                            for _ in range(40)])
    return {unit: dict(median=float(np.median(values)), interval95=np.quantile(samples, [.025, .975]).tolist(),
                       negative=int((values < 0).sum()), positive=int((values > 0).sum()), ties=int((values == 0).sum()))
            for unit, values, samples in zip(('log', 'pp'), differences.T, draws.T)}


def stream_scores(frame, labels, seed):
    require(frame['primary'] == dict(seed=11015, draws=10000, GA4=['F0', 'zero'])
            and frame['secondary'] == ['tree', 'parallel'] and len(labels) == 256, 'different GA4 design')
    for row, label in zip(frame['rows'], labels, strict=True):
        require((row['id'], row['uid'], row['body'], row['kind'], row['parts']) ==
                (label['case'], label['uid'], label['body'], label['kind'], label['natural'])
                and label['ga'] == 4 and label['parts'] == 1 and label['gsu'] == [0, 0]
                and label['predicted_pct'].keys() == {'F0', 'zero'}, 'different GA4 label or intervention')

    def summarize(rows, exact):
        return dict(describe(rows, seed, rank=True, exact=exact), observed_minus_F0=stream_bias(rows, seed))

    population = summarize(labels, False)
    cells = {'GA4/' + kind: summarize([row for row in labels if row['kind'] == kind], True)
             for kind in frame['secondary']}
    primary = score.contrast_test(labels, *frame['primary']['GA4'], seed, population['comparisons'])
    return dict(schema='eval11/scores/1', panel='L15', seed=seed, draws=10000, primary={'GA4': primary},
                population=population, cells=cells, bodies=len(labels), files=Counter(row['logic_file'] for row in labels),
                repeats=len(frame['replicate']), caveat=frame['caveat'],
                inference='Paired first-pass medians of absolute log-ratio error. Bias is signed observed minus F0.',
                rank_policy='Tie midranks per draw; omit undefined draws only for rho.',
                guard='S9.4 only within reduction kind; all predicted gains count, including unresolved.')


def evaluate(frame, labels):
    seed = frame['primary']['seed']
    require(frame['primary']['draws'] == 10000 and len(labels) == len({row['body'] for row in labels})
            == len(frame['rows']), 'wrong bootstrap unit')
    groups, cells, restricted = defaultdict(list), defaultdict(list), defaultdict(list)
    files = Counter()
    group = frame['cohort']
    if group == 'L15':
        return stream_scores(frame, labels, seed)
    for row, label in zip(frame['rows'], labels):
        require((row['id'], row['uid'], row['body']) == (label['case'], label['uid'], label['body']), 'label order')
        groups['GA' + str(row['ga'])].append(label)
        cells[row['noise_cell']].append(label)
        files[row['logic_file']] += 1
        for key in strata(group, row, label):
            restricted[key].append(label)
    if group == 'A':
        for key in ('GA2/batch', 'GA2/large', 'GA2/in_profile'):
            restricted.setdefault(key, [])
    summaries = {key: describe(rows, seed, rank=True, compare_fp8=group == 'L12') for key, rows in groups.items()}
    primary = {}
    for key, contrast in frame['primary'].items():
        if key in ('GA2', 'GA3'):
            primary[key] = score.contrast_test(groups[key], *contrast, seed,
                                                comparisons=summaries.get(key, {}).get('comparisons'))
    if group == 'L14':
        descriptive = len(groups['GA3']) < 20
        require(frame.get('descriptive_only') is descriptive, 'D27a: wrong primary denominator')
        if descriptive:
            primary['GA3'].pop('upper_below_zero')
            primary['GA3']['descriptive_only'] = True
    if group == 'L7':
        require(set(cells) == {'GA2/g1'} and set(primary) == {'GA2'}, 'D18: unexpected direction or mode')
        for key in ('GA2/g>1', 'GA3/g1', 'GA3/g>1'):
            cells[key] = []
    if group in release.FOLLOWUP:
        for mode in ('GA2', 'GA3'):
            if mode not in summaries:
                summaries[mode] = describe([], seed)
            for band in ('g1', 'g>1'):
                cells.setdefault(f'{mode}/{band}', [])
    return dict(schema='eval11/scores/1', panel=group, seed=seed, draws=10000, primary=primary,
                population=describe(labels, seed, rank=True, compare_fp8=group == 'L12'), summaries=summaries,
                cells={key: describe(rows, seed, exact=True, rank=True,
                                     compare_fp8=group in release.CALIBRATED and key == 'GA2/g1')
                       for key, rows in cells.items()},
                restricted={key: describe(rows, seed) for key, rows in restricted.items()},
                bodies=len(labels), files=files, repeats=len(frame['replicate']),
                rank_policy='Tie midranks per draw. Omit undefined draws only for rho; report defined_draws.',
                inference='First pass; percentile paired differences of medians of absolute natural log-ratio errors.',
                guard='S9.4 only within cells; every negative prediction is in the gain precision denominator.')


def check_witnesses(records):
    for panel, witnesses in records.items():
        if panel in registry.REFUSED:
            expected = registry.withdrawal(panel, registry.plan(panel)[1])
            require(witnesses == expected, 'different terminal disclosure witness')
        else:
            require(witnesses, 'missing disclosure witness')
            for witness in witnesses.values():
                release.chronology(witness)


def load(group):
    disclosure = parse(path(group, 'reveal.json').read_bytes())
    commitment = parse(path(group, 'commitment.json').read_bytes())
    committed = disclosure['commitment']
    require(group in disclosure['all_registered'] and committed['branch'] == release.OWN and
            release.blob(committed['revision'], path(group, 'commitment.json').relative_to(release.ROOT.parent))
            == compact(commitment), 'missing prior hash publication')
    check_witnesses(disclosure['all_registered'])
    raw = path(group, 'trace.json').read_bytes()
    evidence = parse(raw)
    receipt = audit.validate(group, evidence)
    frame, digest = registry.plan(group, evidence['start']['commit'])
    jobs = parse(path(group, 'jobs.json').read_bytes())
    observed = audit.labels(frame, evidence, jobs['jobs'])
    require(observed == path(group, 'labels.jsonl').read_bytes() and commitment == audit.commitment(group, evidence, observed)
            and receipt['plan_sha256'] == digest, 'P7 commitment or trace mismatch')
    labels = [parse(line) for line in observed.splitlines()]
    for row in labels:
        row.update(predicted_pct=receipt['rows'][row['case']])
        if group != 'L15':
            row['post_fallback'] = jobs['post_fallback_reasons'].get(row['case'])
    source = dict(labels_sha256=sha(observed), trace_sha256=sha(raw), release_sha256=evidence['start']['freeze'],
                  forecasts=evidence['start']['prices'], receipt_commit=evidence['start']['commit'],
                  commitment_commit=committed['revision'], gate_fingerprint_changes=evidence['gate_fingerprint_changes'])
    return frame, labels, source, receipt, evidence['windows']


def publish(group, write):
    frame, labels, source, receipt, windows = load(group)
    report = dict(evaluate(frame, labels), source=source, windows=windows)
    if group == 'L15':
        report['backend'] = receipt['registration']['projection']['coverage']
    raw = compact(report)
    require(len(raw) < 5_000_000, 'oversized report')
    destination = path(group, 'score.json')
    save(destination, raw, write)
    measured = dict(file=f'graph/eval11/{group.lower()}-labels.jsonl', sha256=source['labels_sha256'],
                    key='case, observed; first-pass median of paired block ratios', units='100 * (T / S - 1)',
                    report_sha256=sha(raw), primary=report['primary'], bodies=len(labels))
    graph = release.edit_file(group)
    updated = compact(release.edit(receipt, measured))
    if write:
        require(graph.read_bytes() == compact(release.edit(receipt)), 'graph record changed after freeze')
        graph.write_bytes(updated)
        ledger = dict(kind='eval11_score', panel=group, arch='gfx942', session='codex-eval11',
                      elapsed_s=windows['suite_s'], idle_pct=windows['idle_pct'], bodies=len(labels),
                      evidence=str(destination.relative_to(release.ROOT)), sha256=sha(raw), **source,
                      summary=f'{group}: {len(labels)} independent bodies, {report["repeats"]} same-GPU repeats')
        subprocess.run([PTQ, 'ledger-add', compact(ledger).decode()], check=True)
    require(graph.read_bytes() == updated, 'graph drift')
    print(group, 'report', sha(raw), len(labels), 'bodies', len(report['files']), 'files')
    print('primary', report['primary'])
    print('seconds', windows['suite_s'], 'busy=0 %', windows['idle_pct'], windows['ptq'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    publish(args.group, args.write)
