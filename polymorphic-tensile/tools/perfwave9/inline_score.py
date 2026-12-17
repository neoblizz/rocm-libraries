#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.inline_score [--write]  # exposed cost curves, no fitting"""

import argparse
from collections import Counter, defaultdict
from statistics import median

from graph_origami.evidence import encode, parse, require, sha, verified
from perfwave9 import inline, worker
from perfwave9.forecast import delta
from perfwave9.freeze import contract
from perfwave9.inventory import OUT
from perfwave9.panel import compact, save
from perfwave9.score import evaluation, log_ratio, measure, table
from perfwave9.stage import HISTORICAL
from perfwave9.trace import decode, trace_path


METHODS = ('stock', 'ext', 'F0', 'zero')
VIEWS = ('from_one', 'from_natural')
FREEZE = worker.filenames('inline')[2]
TRACE = trace_path('inline', 'I')
PAIRS = OUT / 'inline-I-pairs.jsonl'
SUMMARY = OUT / 'inline-I-score.json'
STRATA = OUT / 'inline-I-strata.tsv'


def oriented(samples, cycles, pair, reverse=False):
    left, right = pair[::-1] if reverse else pair
    estimate = delta(cycles[left], cycles[right])
    result = measure(samples, reverse=reverse)
    observed = log_ratio(result['observed'])
    return dict(result, prices=estimate, r=observed - log_ratio(estimate[1]), r_F0=observed - log_ratio(estimate[2]))


def observations(row, design, command, quote, timing):
    case, arms, pairs = decode(command)
    require(row['id'] == case and set(pairs) == timing['pairs'].keys() and arms.keys() == timing['gates'].keys()
            and not timing['failed'] and all(len(results) == 4 and all(status == 8 for status, _ in results)
                                             for results in timing['gates'].values()), 'incomplete diagnostic')
    by_pair = defaultdict(dict)
    for view in VIEWS:
        for target, pair in design[view].items():
            if pair in pairs:
                by_pair[pair][view] = int(target)
    require(by_pair.keys() == set(pairs), 'unassigned pair')
    common = {item.get('from_one') for item in by_pair.values()} >= {2, 4, 8}
    for pair in pairs:
        samples = timing['pairs'][pair]
        result = oriented(samples, quote['cycles'], pair)
        require(result['prices'] == quote['delta_pct'][pair], 'changed endpoint price')
        if pair == 'S1':
            result['reverse'] = oriented(samples, quote['cycles'], pair, reverse=True)
        yield dict(case=case, uid=row['uid'], pair=pair, labels=[f'{view}.{parts}' for view, parts in by_pair[pair].items()],
                   tranche=row['origin'], natural=row['natural'], ga=row['ga'], tiles=row['tiles'], gpu=timing['gpu'],
                   common=common, g=[design['arms'][arm] for arm in pair], workspace_bytes=[int(arms[arm][1]) for arm in pair],
                   **result)


def curves(rows):
    groups = defaultdict(list)
    for item in rows:
        band = 'one' if item['natural'] == 1 else 'split'
        for label in item['labels']:
            view, target = label.split('.')
            sample = item['reverse'] if view == 'from_one' and item['pair'] == 'S1' else item
            cuts = [('natural', str(item['natural'])), ('support', 'available'), ('origin', item['tranche']),
                    ('tiles', 'full' if item['tiles'] >= 304 else 'under')]
            if item['common'] and target in ('2', '4', '8'):
                cuts.append(('support', 'common248'))
            for cut, value in cuts:
                groups[view, band, int(target), cut, value].append((item['case'], sample))
    for (view, band, target, cut, value), group in sorted(groups.items()):
        require(len(dict(group)) == len(group), 'duplicate case in split cell')
        entries = [entry for _, entry in group]
        metrics = evaluation([dict(edit=entry) for entry in entries], 'edit', methods=METHODS)
        metrics['median_r_F0'] = median(entry['r_F0'] for entry in entries)
        metrics['median_delta_us'] = median(entry['median_us'][1] - entry['median_us'][0] for entry in entries)
        yield dict(view=view, natural=band, target=target, cut=cut, stratum=value, **metrics)


def flat(cell):
    result = {key: value for key, value in cell.items() if key not in METHODS}
    for method in METHODS:
        for key in ('predicted_pct', 'error', 'sign', 'spearman', 'within'):
            result[f'{method}_{key}'] = cell[method][key]
    return result


def report(write=False):
    pin = HISTORICAL['inline']
    freeze = contract('inline', historical=True)
    require(encode(freeze) == verified(FREEZE, pin) and not freeze['exclusions'], 'different admission')
    evidence = parse(TRACE.read_bytes())
    start = evidence['start']
    prices = parse(verified(inline.PRICES, pin))
    jobs = parse(verified(inline.RUN, pin))
    plan = parse(verified(inline.PLAN, pin))
    require(start['lane'] == 'inline' and start['mode'] == 'I' and start['commit'].startswith(pin)
            and start['freeze'] == worker.digest(FREEZE) and evidence['jobs_sha256'] == worker.digest(inline.RUN)
            and start['prices'] == worker.digest(inline.PRICES) == jobs['price_sha256']
            and tuple(prices['ordered_methods']) == METHODS and prices['plan_sha256'] == worker.INLINE_BOUND
            and set(freeze['admit']['I']) == evidence['rows'].keys() == plan['cases'].keys(), 'unregistered timing')
    physical = []
    for row in inline.population()['rows']:
        case = row['id']
        physical.extend(observations(row, plan['cases'][case], jobs['jobs'][case]['command'], prices['rows'][case],
                                     evidence['rows'][case]))
    counts = Counter(label.split('.')[0] for item in physical for label in item['labels'])
    refused = Counter(arm for arms in freeze['workspace_refusals'].values() for arm in arms)
    require(len(physical) == freeze['physical_pairs']['I'] and all(counts[key] == plan['counts'][key] - sum(refused.values())
            for key in VIEWS), 'missing comparison')
    cells = list(curves(physical))
    pairs, strata = b''.join(map(compact, physical)), table([flat(cell) for cell in cells])
    summary = dict(schema='perfwave9/inline-cost/1', scope=plan['population'], forecast=worker.digest(inline.PRICES),
                   freeze=start['freeze'], trace=worker.digest(TRACE), ordered_methods=METHODS, submitted=len(plan['cases']),
                   requested=plan['counts'], workspace_refused=refused, physical_pairs=len(physical), measured_views=counts,
                   orientation=plan['orientation'], residual='ln(measured ratio) minus ln(model ratio); r=ext, r_F0=F0',
                   common248='Same bodies with 2, 4 and 8 vs one. Natural aliases counted only through reversed S1.',
                   artifacts={PAIRS.name: sha(pairs), STRATA.name: sha(strata)},
                   curves=[cell for cell in cells if cell['cut'] == 'support'])
    for path, raw in ((PAIRS, pairs), (STRATA, strata), (SUMMARY, encode(summary))):
        save(path, raw, write)
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = report(args.write)
    print(worker.digest(SUMMARY), result['physical_pairs'], result['measured_views'])
    print('view natural g support n resolved observed% ext% F0% r_F0')
    for item in result['curves']:
        print(*(item[key] for key in ('view', 'natural', 'target', 'stratum', 'n', 'resolved')),
              *(round(value, 4) for value in (item['observed_pct'], item['ext']['predicted_pct'],
                                             item['F0']['predicted_pct'], item['median_r_F0'])))
