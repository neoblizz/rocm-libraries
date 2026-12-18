#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m eval12.score SG [--write]. After the D3 reveal only."""

import argparse
from collections import Counter, defaultdict
from statistics import median
import subprocess

import numpy as np

from eval10 import score
from eval11.score import intervals
from eval12 import audit, pool, release
from eval12.history import path
from eval12.long import selected_frame
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from perfwave9.worker import PTQ


def signs(rows, method):
    calls = [row for row in rows if row['predicted_pct'][method] < 0]
    result = score.gains(calls)
    faster = sum(row['observed'] < 0 and row['resolved'] for row in rows)
    slower = sum(row['observed'] > 0 and row['resolved'] for row in rows)
    net = result['wins'] - result['losses']
    hits = sum(row['resolved'] and row['predicted_pct'][method] * row['observed'] > 0 for row in rows)
    return dict(**result, precision_resolved=score.fraction(result['wins'], result['wins'] + result['losses']),
                recall=score.fraction(result['wins'], faster), resolved_gains=faster, strict_hits=hits,
                binary_hits=slower + net, always_slower_hits=slower, net=net, difference=net / len(rows))


def contributions(rows, method):
    return np.array([0 if not row['resolved'] or row['predicted_pct'][method] >= 0 else
                     (1 if row['observed'] < 0 else -1) for row in rows], dtype=int)


def sign_test(rows, method, seed, *, prior_gates=False, against=None):
    result = signs(rows, method)
    net = contributions(rows, method)
    require(net.sum() == result['net'], 'different sign denominators')
    if against:
        net -= contributions(rows, against)
    generator = np.random.default_rng(seed)
    draws = np.concatenate([net[generator.integers(len(rows), size=(250, len(rows)))].mean(axis=1) for _ in range(40)])
    lower, upper = np.quantile(draws, [.025, .975]).tolist()
    gates = dict(lower_positive=lower > 0)
    if prior_gates:
        precision, recall = result['precision'], result['recall']
        gates.update(precision=precision is not None and precision > .51, recall=recall is not None and recall > .16)
        result['exact_history'] = dict(precision=73 / 144, recall=73 / 448,
                                       beats_precision=precision is not None and precision > 73 / 144,
                                       beats_recall=recall is not None and recall > 73 / 448)
    return dict(n=len(rows), contrast=f'{method} minus {against or "always-slower"}', calls=result,
                difference=float(net.mean()), interval95=[lower, upper], gates=gates, passed=all(gates.values()))


def describe(rows, seed=None):
    methods = sorted(set.intersection(*(set(row['predicted_pct']) for row in rows)))
    resolved = sum(row['resolved'] for row in rows)
    result = dict(n=len(rows), resolved=resolved, resolved_fraction=resolved / len(rows),
                  median_observed_pct=median(row['observed'] for row in rows), methods={})
    for method in methods:
        values = score.audit_method(rows, method, eligible=False)
        result['methods'][method] = dict(signs=signs(rows, method), **{key: values[key] for key in
            ('median_predicted_pct', 'median_abs_log_error', 'spearman', 'sign_accuracy')})
    if seed is not None and len(rows) > 1:
        contrasts = [(candidate, base) for base in methods for candidate in methods if candidate != base
                     and (base in ('F0', 'zero') or candidate == 'clip' or base in ('P1', 'Fp8', 'F2+GA3', 'helper-only'))]
        result['magnitude'] = score.paired(rows, methods, seed, contrasts)
        result['rank'] = intervals(rows, methods, seed)
    return result


def magnitude(data, candidate, reference):
    name = f'{candidate} minus {reference}'
    comparison = data['magnitude'][name]
    lower, upper = comparison['interval95']
    return dict(n=data['n'], contrast=name, **comparison, passed=upper < 0,
                verdict='improved' if upper < 0 else ('worse' if lower > 0 else 'inconclusive'))


def signed_residuals(rows, seed):
    methods = list(rows[0]['predicted_pct'])
    values = np.asarray([[score.log_ratio(row['observed']) - score.log_ratio(row['predicted_pct'][method])
                          for method in methods] for row in rows])
    generator = np.random.default_rng(seed)
    draws = np.concatenate([np.median(values[generator.integers(len(rows), size=(250, len(rows)))], axis=1)
                            for _ in range(40)])
    return {method: dict(median=float(np.median(values[:, index])),
                         interval95=np.quantile(draws[:, index], [.025, .975]).tolist())
            for index, method in enumerate(methods)}


def load(group):
    artifacts = {name: path(group, name).read_bytes() for name in
                 ('commitment.json', 'reveal.json', 'trace.json', 'labels.jsonl', 'release.json', 'plan.json')}
    evidence = parse(artifacts['trace.json'])
    receipt = audit.validate(group, evidence)
    raw = audit.labels(group, evidence)
    seal = artifacts['commitment.json']
    require(raw == artifacts['labels.jsonl'] and compact(audit.commitment(group, evidence, raw)) == seal ==
            verified(path(group, 'commitment.json'), 'HEAD'), 'uncommitted or inconsistent labels')
    reveal = parse(artifacts['reveal.json'])
    require(verified(path(group, 'commitment.json'), reveal['commitment']['revision']) == seal and
            reveal['all_registered'][group]['sha256'] == sha(compact(receipt)), 'missing seal witness')
    for name, proof in reveal['all_registered'].items():
        revision = proof['release']['revision']
        git('merge-base', '--is-ancestor', revision, pool.branch(name))
        require(sha(verified(path(name, 'release.json'), revision)) == proof['sha256'], 'changed prior price')
    source = {name.split('.')[0] + '_sha256': sha(data) for name, data in artifacts.items()}
    labels = list(map(parse, raw.splitlines()))
    for label in labels:
        label['predicted_pct'] = receipt['rows'][label['case']]
    meta = dict(windows=evidence['windows'], before=evidence['start']['before'], after=evidence['end']['after'],
                device=evidence['device'], missed_pool_samples=evidence['end']['missed_pool_samples'])
    return selected_frame(parse(artifacts['plan.json'])), labels, source, receipt, meta


def long_secondary(group, seed, labels):
    def subset(panel, observations):
        release_data = parse(path(panel, 'release.json').read_bytes())
        raw = path(panel, 'prices.json').read_bytes()
        require(sha(raw) == release_data['prices_sha256'], 'D19 price drift')
        prices = parse(raw)['rows']
        selected = []
        for label in observations:
            case = label['case']
            prediction = release_data['rows'][case]
            if 'F2+GA3' not in prediction:
                continue
            cycles = release_data['D19_s_f0_cycles'][case]
            require(cycles == prices[case]['cycles']['S']['F0'] and prices[case]['long_ga3'] is (cycles >= 262144),
                    'D19 long predicate drift')
            if cycles >= 262144:
                selected.append(dict(label, predicted_pct=prediction))
        return selected

    def contrast(rows):
        if len(rows) < 10:
            return dict(n=len(rows), status='insufficient')
        methods = ['F2+GA3', 'Fp8']
        return dict(n=len(rows), status='descriptive', **score.paired(rows, methods, seed, [tuple(methods)]))

    if int(group[1:]) < 3:
        return dict(status='not computed: F2+GA3 not in frozen release')
    current = subset(group, labels)
    return dict(batch=contrast(current), decisive='once at 15:00 PST, seed 12199, minimum 32')


def sign_panel(labels, seed):
    require(all(set(row['predicted_pct']) == {'P1', 'P1+S', 'F0', 'zero'} and isinstance(row['resolved'], bool)
                for row in labels), 'incomplete SG2 label or forecast')
    primary = sign_test(labels, 'P1+S', seed, prior_gates=True)
    paired = sign_test(labels, 'P1+S', seed, against='P1')
    paired['net_hits'] = primary['calls']['net'] - signs(labels, 'P1')['net']
    require(paired['net_hits'] / len(labels) == paired['difference'], 'not paired net')
    comparison = ('P1+S', 'P1')
    result = score.paired(labels, comparison, seed, [comparison])
    secondary = magnitude(dict(magnitude=result, n=len(labels)), *comparison)
    strata = {}
    for key in ('natural', 'logic_file'):
        groups = defaultdict(list)
        for row in labels:
            groups[str(row[key])].append(row)
        strata[key] = {name: describe(rows) for name, rows in groups.items()}
    return dict(schema='sweep12p/sg2-score/1', panel='SG2', seed=seed, draws=10000, order='plan',
                bodies=len(labels), primary=primary, paired=paired, secondary=secondary, overall=describe(labels),
                by_class=strata['natural'], by_file=strata['logic_file'],
                repeats=sum(row['repeat'] is not None for row in labels))


def evaluate(frame, labels):
    group, seed = frame['cohort'], frame['primary']['seed']
    panels = defaultdict(list)
    for row, label in zip(frame['rows'], labels, strict=True):
        require(row['id'] == label['case'] and all(row[key] == label[key] for key in
                ('uid', 'body', 'symbol', 'problem', 'logic_file')), 'changed body or plan order')
        stratum = row['kind'] if group == 'K2' else row['stratum']
        if group == 'SG':
            stratum = 'removals' if row['natural'] > 1 else 'additions'
        panels[stratum].append(label)
    if group == 'SG2':
        from sweep12p.sign import SEED, reserve
        require(seed == SEED and frame['rows'] == reserve() and len(labels) == 1000, 'SG2 order or seed')
        return sign_panel(labels, seed)
    if pool.sweep(group):
        require(seed == 12100 + int(group[1:]) and len({row['body'] for row in labels}) == len(labels),
                'seed or body mismatch')
        files = defaultdict(list)
        for label in labels:
            files[label['logic_file']].append(label)
        if group in ('P16', 'P19', 'P20') and frame['contract'].get('singleton'):
            label, = labels
            require(label['resolved'] is None and label['repeat'] is not None, 'singleton cannot resolve sign')
            observed = score.log_ratio(label['observed'])
            errors = {name: dict(median_abs_log_error=abs(score.log_ratio(value) - observed),
                                 median_predicted_pct=value, signs=None, spearman=None, sign_accuracy=None)
                      for name, value in label['predicted_pct'].items()}
            overall = dict(n=1, resolved=None, resolved_fraction=None, rank=None, methods=errors,
                           median_observed_pct=label['observed'], inference='descriptive only; no independent floor')

            def point(method):
                difference = errors[method]['median_abs_log_error'] - errors['zero']['median_abs_log_error']
                return dict(n=1, difference=difference, contrast=method + ' minus zero', verdict='descriptive only',
                            interval95=None, passed=None)

            return dict(schema='sweep12p/score/1', panel=group, seed=seed, draws=0, order='plan', bodies=1,
                        methods=frame['contract'], overall=overall, primary=point('P1'), secondary=point('F0'),
                        D19=dict(status='ineligible'), by_class={frame['rows'][0]['stratum']: overall},
                        by_file={label['logic_file']: overall}, repeats=1)
        overall = describe(labels, seed)
        return dict(schema='sweep12p/score/1', panel=group, seed=seed, draws=10000, order='plan',
                    methods=frame['contract'], overall=overall, primary=magnitude(overall, 'P1', 'zero'),
                    secondary=magnitude(overall, 'F0', 'zero'), bodies=len(labels),
                    D19=long_secondary(group, seed, labels),
                    by_class={key: describe(rows) for key, rows in panels.items()},
                    by_file={key: describe(rows) for key, rows in files.items()},
                    repeats=sum(row['repeat'] is not None for row in labels))
    summary = {}
    for name, rows in panels.items():
        breakdown = defaultdict(list)
        for label in rows:
            breakdown[f"GA{label['ga']}"].append(label)
            breakdown[label['logic_file']].append(label)
        summary[name] = dict(**describe(rows, seed), by_ga={key: describe(bucket, seed) for key, bucket in
                             breakdown.items() if key.startswith('GA')},
                             by_file={key: describe(bucket) for key, bucket in breakdown.items() if not key.startswith('GA')})
    if group == 'SG':
        require(len(panels['removals']) == 1000 and len(panels['additions']) == 400, 'wrong SG strata')
        primary = sign_test(panels['removals'], 'P1', seed, prior_gates=True)
        secondary = magnitude(summary['additions'], 'clip', 'P1')
        require(summary['additions']['methods']['clip']['signs']['net'] == 0, 'clip predicted a gain')
    elif group == 'ST':
        require(len(panels['packed']) == 52 and len(panels['mixed']) == 1, 'wrong ST-F strata')
        primary = magnitude(summary['packed'], 'F2+GA3', 'F0')
        secondary = dict(mixed='descriptive only, no decision')
    elif group == 'K2':
        require(set(panels) == {'parallel'} and len(labels) == 32 and all(label['gsu'] == [0, 0] and
                label['launches'] == [2, 1] and label['workspace_bytes'][0] > label['workspace_bytes'][1] == 0
                for label in labels), 'wrong K2 launches')
        primary = magnitude(summary['parallel'], 'both', 'helper-only')
        secondary = dict(signed_log_observed_minus_predicted=signed_residuals(labels, seed))
    elif group == 'LK':
        require(len(panels['long']) == len(panels['short']) > 0, 'unbalanced LK')
        primary = magnitude(summary['long'], 'F2+GA3', 'Fp8')
        secondary = magnitude(summary['short'], 'F2+GA3', 'Fp8')
    elif group == 'FB':
        from eval12.fabric import ARM, PARENT

        require(set(panels) == {'native'} and len(labels) == 1024, 'incomplete FB panel')
        primary = magnitude(summary['native'], ARM, PARENT)
        secondary = {key: magnitude(summary['native'], ARM, key) for key in ('F0', 'zero')}
    else:
        raise ValueError('no registered contrast')
    return dict(schema='eval12/score/1', panel=group, seed=seed, draws=10000, order='plan', methods=frame['contract'],
                primary=primary, secondary=secondary, strata=summary, bodies=len(labels),
                files=Counter(row['logic_file'] for row in labels), repeats=sum(row['repeat'] is not None for row in labels))


def publish(group, write):
    frame, labels, source, receipt, meta = load(group)
    report = dict(evaluate(frame, labels), source=source, **meta)
    raw = compact(report)
    require(len(raw) < 5_000_000, 'oversized result')
    destination = path(group, 'score.json')
    measured = dict(file=str(path(group, 'labels.jsonl').relative_to(ROOT)), sha256=source['labels_sha256'],
                    key='case, observed; first-pass median of paired block ratios', units='100 * (T / S - 1)',
                    report_sha256=sha(raw), primary=report['primary'], bodies=len(labels))
    graph = release.edit_file(group)
    updated = compact(release.graph(receipt, measured))
    save(destination, raw, write)
    if write:
        require(graph.read_bytes() == compact(release.graph(receipt)), 'graph record changed after freeze')
        graph.write_bytes(updated)
        ledger = dict(kind='sweep12p_score' if pool.sweep(group) else 'eval12_score', panel=group,
                      arch='gfx942', session=pool.owner(group),
                      elapsed_s=meta['windows']['suite_s'], idle_pct=meta['windows']['idle_pct'], bodies=len(labels),
                      evidence=str(destination.relative_to(ROOT)), sha256=sha(raw), **source,
                      summary=f'{group}: {len(labels)} distinct first passes, {report["repeats"]} same-GPU repeats')
        subprocess.run([PTQ, 'ledger-add', compact(ledger)], check=True)
    require(graph.read_bytes() == updated, 'measured graph drift')
    print(group, sha(raw), 'primary', report['primary'], 'secondary', report['secondary'])
    print(meta['windows']['ptq'], 'missed', meta['missed_pool_samples'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    publish(args.group, args.write)
