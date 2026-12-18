"""Usage: tools/cover11/cpu.sh python3 -B -m ga2r12.exposed [--write]. No fresh panels."""

import argparse
from collections import Counter, defaultdict
from math import isclose, isfinite, log
from pathlib import Path
from statistics import median
import subprocess

from eval10 import panel, score
from eval12.forecast import P1, packets_for
from eval12.score import signs
from ga2r12 import arms, pricing as forward
from ga3_10.frontier import CYCLES_PER_US
from graph_origami.evidence import ROOT, parse, require, sha, unique, verified
from model12 import pricing
from perfwave9.noise import uid_drifts
from perfwave9.panel import compact, save


OUT = ROOT / 'graph/codex-ga2r12'
SOURCES = {
    'pool': ('141361af9fb6750c78ff1a70c92775f155dc157a', 'codex-sweep12p', [f'P{num:02d}' for num in range(1, 16)]),
    'slurm': ('cf1ed359e10cbfea45d53ecf859aa538b23a0f09', 'codex-sweep12s', ['S01', 'S02']),
    'SG': ('025c04005f2c2f65447cef3e850ebe3eee632cc4', 'eval12', ['SG']),
}
METHODS = ('P1', 'A', 'B', 'C')


def load(site, batch):
    pin, folder, allowed = SOURCES[site]
    require(batch in allowed, 'not a disclosed batch')
    prefix = f'{pin}:polymorphic-tensile/graph/{folder}/{batch.lower()}-'
    names = ['commitment.json', 'labels.jsonl', 'plan.json', 'kernels.json', 'packets.tsv', 'prices.json', 'score.json']
    if site != 'slurm':
        names.append('release.json')
    raw = {name: subprocess.check_output(['git', 'show', prefix + name], cwd=ROOT.parent) for name in names}
    hashes = {name: sha(data) for name, data in raw.items()}
    seal, frame, prices, scores = (parse(raw[name + '.json']) for name in ('commitment', 'plan', 'prices', 'score'))
    labels = unique((label['case'], label) for label in map(parse, raw['labels.jsonl'].splitlines()))
    require(seal['panel'] == frame['cohort'] == prices['panel'] == batch and prices['plan_sha256'] == hashes['plan.json']
            and frame['packets_sha256'] == hashes['packets.tsv'] and seal['labels_sha256'] == hashes['labels.jsonl']
            and seal['forecast_sha256'] == hashes['prices.json'] and prices['rows'].keys() == labels.keys()
            and list(labels) == [row['id'] for row in frame['rows']]
            and prices['builder']['sha256'] == sha(verified('graph/edits/codex-model12-p1.json', P1)), 'unsealed join')
    panel.attach_kernels(frame, raw['kernels.json'])
    if site != 'slurm':
        release = parse(raw['release.json'])
        require(seal['receipt_sha256'] == hashes['release.json'] and release['prices_sha256'] == hashes['prices.json']
                and release['plan_sha256'] == hashes['plan.json'] and release['packets_sha256'] == hashes['packets.tsv']
                and release['rows'].keys() == labels.keys() and all(release['rows'][case]['P1'] == item['predicted_delta']
                    for case, item in prices['rows'].items()), 'changed P1 release')
    drifts = uid_drifts(dict(case=case, dp_pct=label['observed'], repeat_pct=label['repeat']['observed'])
                        for case, label in labels.items() if label['repeat'] is not None)
    require(sorted(drifts) == sorted(frame['replicate']), 'changed repeat roster')
    for row in frame['rows']:
        case = row['id']
        label = labels[case]
        resolution = score.resolve(case, label['first'], label['repeat'], drifts)
        require(all(label[key] == row[key] for key in ('body', 'symbol', 'uid', 'problem', 'logic_file',
                                                        'ga', 'natural', 'parts')) and label['pair'] == 'ST'
                and label['observed'] == label['first']['observed'] and label['resolved'] is resolution['resolved']
                and isclose(resolution['between_pp'], label['between_pp'], abs_tol=1e-10), 'changed label or resolution')
        label['predicted_pct'] = {'P1': prices['rows'][case]['predicted_delta']}
    if site == 'SG':
        audit = [item for item in labels.values() if item['ga'] == 2 and item['natural'] > 1]
        reported = scores['strata']['removals']['by_ga']['GA2']
    else:
        audit = list(labels.values())
        reported = scores['overall' if site == 'pool' else 'all']
    require(signs(audit, 'P1') == reported['methods']['P1']['signs'], 'evaluator sign drift')
    return frame, raw['packets.tsv'], prices['rows'], labels, hashes


def cell_name(row, history):
    if row['wire'] == 'x4p':
        return 'X4p'
    allocated = row.get('allocation') == 'X1-F'
    require(row['wire'] == 'x1' and row['scale_ab'] == 'Scalar'
            and allocated == (history.get('allocation') == 'X1-F')
            and (allocated or not row['stratum'].startswith('X1-F/')), 'different allocation or stratum')
    return 'X1-F' if allocated else 'X1'


def replay(site, batch):
    frame, stream, prices, labels, hashes = load(site, batch)
    selected = [row for row in frame['rows'] if row['ga'] == 2 and row['natural'] > 1]
    results = {}
    for wire in sorted({row['wire'] for row in selected}):
        rows = [row for row in selected if row['wire'] == wire]
        child = dict(frame, rows=rows, extension=wire, abi={'x1': 'abi1', 'x4p': 'abi4p'}[wire])
        text = packets_for(stream, {row['id'] for row in rows}).decode('ascii')
        packets = pricing.bind(child, text)
        quotes = pricing.calculate(child, packets, power_cap_w=750, cus=304)
        for row, (case, fresh, bills, controls) in zip(rows, quotes, strict=True):
            label, price = labels[case], prices[case]
            require(row['id'] == case and case not in results and price == fresh
                    and label['launches'] == [2, 1] and label['workspace_bytes'] == [
                        packets[case][arm]['launches'][0]['space'] for arm in 'ST'], 'price or launch drift')
            estimate = arms.evaluate(row, frame['kernels'][row['uid']], packets[case], price, bills, controls['S'])
            projection, reason = forward.clock_projection(child, row, packets[case], fresh)
            require(reason == estimate['clock_abstain'] and (reason == 'not_two_fnuz' or (
                    projection['cycles'] == estimate['cycles']['B']
                    and projection['predicted_pct'] == estimate['predicted_pct']['B'])), 'clock projection drift')
            first = label['first']['median_us']
            require(len(first) == 2 and all(isfinite(value) and value > 0 for value in first), 'invalid first medians')
            cell = row['cell']
            results[case] = dict(site=site, batch=batch, case=case, body=row['body'], uid=row['uid'],
                                 packets_sha256=price['packets_sha256'], logic_file=row['logic_file'],
                                 allocation=cell_name(row, frame.get('history', {})), out=row['out'],
                                 operands=cell['dtype'] + '/' + cell['dtypeB'], mnk=[cell[key] for key in 'MNK'],
                                 median_us=first, observed=label['observed'], resolved=label['resolved'], **estimate)
    return [results[row['id']] for row in selected], hashes


def errors(row, method):
    before, after = row['cycles'][method]
    first, second = row['median_us']
    source = log(before / CYCLES_PER_US / first)
    target = log(after / CYCLES_PER_US / second)
    signed = score.log_ratio(row['predicted_pct'][method]) - score.log_ratio(row['observed'])
    return dict(S=source, T=target, T_minus_S=target - source, signed=signed, absolute=abs(signed))


def describe(rows):
    require(rows and len({row['site'] for row in rows}) == 1, 'empty or mixed machine stratum')
    result = dict(n=len(rows), resolved=sum(row['resolved'] for row in rows),
                  gains=sum(row['resolved'] and row['observed'] < 0 for row in rows),
                  post_applies=sum(not row['post_abstain'] for row in rows),
                  clock_applies=sum(not row['clock_abstain'] for row in rows),
                  median_observed_pct=median(row['observed'] for row in rows), methods={})
    for method in METHODS:
        records = [errors(row, method) for row in rows]
        summary = {key: median(item[key] for item in records) for key in records[0]}
        summary['minus_P1'] = summary['absolute'] - result['methods'].get('P1', summary)['absolute']
        summary['bias_pp'] = median(row['predicted_pct'][method] - row['observed'] for row in rows)
        stats = signs(rows, method)
        result['methods'][method] = dict(**summary, **{key: stats[key] for key in (
            'calls', 'wins', 'losses', 'unresolved', 'net', 'precision', 'recall')})
    return result


def strata(rows):
    buckets = defaultdict(lambda: defaultdict(list))
    for row in rows:
        support = ('A' if not row['post_abstain'] else '') + ('B' if not row['clock_abstain'] else '')
        outcome = 'unresolved' if not row['resolved'] else ('gain' if row['observed'] < 0 else 'loss')
        for key in ('allocation', 'logic_file', 'batch', 'out', 'operands'):
            buckets[key][row[key]].append(row)
        buckets['support'][support or 'neither'].append(row)
        buckets['outcome'][outcome].append(row)
        buckets['cell']['/'.join((row['allocation'], row['operands'], row['out']))].append(row)
        buckets['allocation_outcome'][row['allocation'] + '/' + outcome].append(row)
        if not row['clock_abstain']:
            buckets['matched']['B'].append(row)
        if not row['post_abstain']:
            buckets['matched']['A'].append(row)
    return dict(all=describe(rows), fallback=Counter(row['native_fallback'] for row in rows),
                post_abstain=Counter(row['post_abstain'] for row in rows if row['post_abstain']),
                frozen_vs_F0={method: sum(row[method] != row['predicted_pct']['P1'] for row in rows)
                              for method in ('frozen_F2', 'frozen_refill')},
                **{key: {name: describe(group) for name, group in groups.items()} for key, groups in buckets.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    require(Path('/dev/dxg').samefile('/dev/null'), 'run under the CPU mask')
    verified('tools/model12/pricing.py', P1)
    verified(pricing.CONFIG, P1)
    sources, reports, lines, bodies = {}, {}, [], set()
    for site, (pin, folder, batches) in SOURCES.items():
        rows, inputs = [], {}
        for batch in batches:
            group, hashes = replay(site, batch)
            inputs[batch] = dict(removals=len(group), sha256=hashes)
            rows.extend(group)
        require(len(rows) == {'pool': 815, 'slurm': 239, 'SG': 433}[site], 'removal roster changed')
        for row in rows:
            require(row['body'] not in bodies, 'duplicate body')
            bodies.add(row['body'])
            lines.append(compact(row))
        sources[site] = dict(pin=pin, folder=folder, inputs=inputs)
        reports[site] = strata(rows)
        print(site, len(rows), {key: (round(item['minus_P1'], 6), item['wins'], item['losses'], item['unresolved'])
                                for key, item in reports[site]['all']['methods'].items()})
    table = b''.join(lines)
    document = dict(schema='ga2r12/exposed/1', model=P1, evidence=sources, rows_sha256=sha(table),
                    interpretation='Exposed only. First medians: S,T=ln(predicted_us/observed_us), T_minus_S paired. '
                    'Canonical first.observed: signed=ln(predicted_ratio/observed_ratio); absolute=abs(signed). '
                    'All four medians over paired bodies, minus_P1=difference of median absolute errors. '
                    'A=R17 post transfer; B=Fp8; C=both; ineligible components leave the parent unchanged.',
                    sites=reports)
    OUT.mkdir(exist_ok=True)
    save(OUT / 'h0-rows.jsonl', table, args.write)
    save(OUT / 'h0.json', compact(document), args.write)


if __name__ == '__main__':
    main()
