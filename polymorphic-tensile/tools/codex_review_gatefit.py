#!/usr/bin/env python3
"""Usage: codex_review_gatefit.py 92b1072857a. Audit frozen switches, not parameter search or fitting."""

import argparse
from collections import Counter, defaultdict
from math import expm1, isfinite
from statistics import median

from codex_review_corefolds import load
from codex_review_corev3 import ARMS, Snapshot, audit, brief, partitions, require, scores, split, strict_json, verify
from codex_review_folds import indexed
from codex_review_graphrows import exact, match
from codex_review_retrograph import index, read, references


def terms(row, constants, arm):
    table = row['price'].contributions(constants, arm)
    require(all(map(isfinite, table.values())), row['mid'])
    return {key + '@' + row['rho_band']: value for key, value in table.items()}


def switches(training, constants, arm):
    evidence = defaultdict(list)
    for row in training:
        require(row['trainable'] and 'null_failed' not in row['tags'], row['mid'])
        parts = terms(row, constants, arm)
        residual = sum(parts.values()) - row['y']
        for key, price in parts.items():
            if abs(price) > 1e-6:
                evidence[key].append((abs(residual), abs(residual - price), row['problem']))
    expected, support, counts = {}, {}, {}
    for key, values in evidence.items():
        intact, removed, problems = zip(*values, strict=True)
        on, off = median(intact), median(removed)
        priced = len(values) >= 5 and on < off
        expected[key] = dict(n_active=len(values), med_err_with=round(on, 5), med_err_without=round(off, 5),
                             priced=priced)
        counts[key] = len(set(problems))
        if training[0]['activity']:
            expected[key]['n_problems'] = counts[key]
        if priced:
            support[key] = counts[key]
    return expected, support, counts


def validate(label, column, constants, arm, training, test, detail, saved, gated):
    report, support, _ = switches(training, constants, arm)
    require(report == detail['gates'], (label, arm, 'gate accounting', [key for key, value in report.items()
                                                                     if detail['gates'].get(key) != value]))
    require(saved.pop('gated_priced_terms') == ' '.join(sorted(support)), (label, arm))
    eligible, estimates = [], []
    for row in test.values():
        parts = terms(row, constants, arm)
        retained = {key: value for key, value in parts.items() if key in support}
        estimate = sum(retained.values())
        ordinary = sum(parts.values())
        text = row['forecast'][f'{column}_gated_{arm}_pct']
        require(text == f"{100 * expm1(estimate):.{row['decimals']}f}", (row['mid'], column, arm, text))
        active = {key: support[key] for key, value in retained.items() if abs(value) > 1e-6}
        if row['activity']:
            flag = row['forecast'][f'{column}_gated_{arm}_active']
            require(flag == str(int(bool(active))), (row['mid'], column, arm, flag, active))
        published = float(text)
        if not row['usable']:
            continue
        estimates.append(estimate)
        eligible.append(row)
        if gated is not None:
            frame = gated[column, arm]
            require(row['mid'] not in frame, (row['mid'], label, arm))
            frame[row['mid']] = (row, estimate, ordinary, published, bool(retained), active,
                                 any(parts.values()), any(retained.values()))
    measured = scores(eligible, estimates)
    verify(detail['gated'], measured, (label, arm, 'gated'))
    for field, tolerance in [('spearman', .000500001), ('med_abs_log', .000050001), ('within_one_floor', .000500001)]:
        printed = saved.pop('gated_' + field)
        value = measured[field]
        require(printed == '' if value is None else abs(float(printed) - value) <= tolerance, (label, arm, field))


def losses(values):
    problems = defaultdict(list)
    for row, estimate, ordinary, *_ in values:
        problems[row['problem']].append(tuple(abs(price - row['y']) for price in (estimate, ordinary, 0.)))
    merged = [tuple(map(median, zip(*group, strict=True))) for group in problems.values()]
    by_problem = [round(median(column), 6) for column in zip(*merged, strict=True)]
    by_row = [round(median(column), 6) for column in zip(*(loss for group in problems.values() for loss in group),
                                                       strict=True)]
    return len(values), len(problems), by_row, by_problem


def summarize(gated):
    for (column, arm), frame in sorted(gated.items()):
        values = list(frame.values())
        require(len(values) == 893, (column, arm))
        counts = [sum(bool(item[position]) for item in values) for position in (4, 5, 1, 3)]
        total = brief(scores([item[0] for item in values], [item[1] for item in values]))
        print(column, arm, 'any/active/net/printed', counts, total)
        active = [item for item in values if item[3]]
        if column == 'loso_rho_band':
            require(counts == [0] * 4, 'held band cannot be trained')
        if active:
            print('nonzero printed', column, arm, *losses(active))
            print('retained active', column, arm, *losses([item for item in values if item[5]]))
            beyond = [item for item in active if abs(item[3]) > .001]
            if beyond and len(active) != len(beyond):
                print('beyond first display bin', column, arm, *losses(beyond))
        if column == 'loco':
            print('all', arm, *losses(values))
            print('clean', arm, *losses([item for item in values if 'null_failed' not in item[0]['tags']]))
            print('nonzero per family', arm, dict(Counter(item[0]['family'] for item in active)))
            print('priced, <5 training problems', arm, dict(Counter((key, count) for item in active
                                                                   for key, count in item[5].items() if count < 5)))
            print('nonzero excluding substitution', arm, *losses([item for item in active
                                                                  if item[0]['family'] != 'kernel_substitution']))
    for arm in ARMS:
        require(('loco', arm) in gated, 'no gated LOCO scores')


def peer_tables(snapshot, peer, prior, rows, frames):
    training = indexed(peer, 'gates-training', 'fold arm term regime')
    masks = indexed(peer, 'gates-selection', 'axis arm mask')
    require((len(training), len(masks)) == (685, 96), 'training or selection cardinality')
    ledger = read(peer, 'edits/codex-graph-gates')
    pinned = Snapshot('92b1072857a')
    require(ledger['peer_revision'] == pinned.rev, 'gate evidence pin')
    for path in ('graph/measurements.csv', 'graph/graph-v2.json'):
        require(snapshot.text(path) == pinned.text(path), ('gate snapshot drift', path))
    frozen = strict_json(snapshot, 'folds')
    if all(row['activity'] for row in rows.values()):
        for fold in frozen:
            for arm in ARMS:
                for details in fold['arms'][arm]['gates'].values():
                    details.pop('n_problems')
    require(frozen == strict_json(pinned, 'folds'), 'non-support change to frozen folds')
    graph = read(snapshot, 'graph-v2')
    edges = index(graph['edges'])
    nodes = read(snapshot, 'param-graph')['nodes'] | index(graph['nodes'])
    components = {entry['term'] for entry in training.values()}
    for operation in ledger['ops']:
        references(operation, nodes, edges)
        term = operation['term']
        components.remove(term)
        sources = {edges[key]['source'] for key in operation['edge_ids']}
        require(sources | {'TIME'} == set(operation['node_ids']) and
                all(edges[key]['target'] == 'TIME' for key in operation['edge_ids']), term)
        require(sources == ({term} if term != 'STREAMK' else
                            {'BW_SATURATION', 'KERNEL_FIXED_LATENCY', 'PARTIAL_TILE_FIXUP', 'PERSISTENT_TILE_OVERHEAD',
                             'QUEUE_ATOMIC', 'SK_SETUP_COST', 'TAIL_WAVE_FILL'}), term)
    require(not components, 'unmapped terms')
    original = strict_json(Snapshot('ba543d92523'), 'folds')
    for (label, _, held), fold, previous in zip(partitions(rows), strict_json(snapshot, 'folds'), original, strict=True):
        require(label == fold['fold'], label)
        train = [row for row in split(rows, label, held)[0] if row['trainable']]
        for arm in ARMS:
            details = fold['arms'][arm]
            report, _, counts = switches(train, prior | details['constants'], arm)
            require(details.pop('gates') == report, label)
            details.pop('gated')
            for field, target in report.items():
                term, regime = field.split('@')
                saved = training.pop('/'.join((label, arm, term, regime)))
                exact(saved, priced=target['priced'], problems=counts[field], n_active=target['n_active'])
                match(saved, med_err_with=target['med_err_with'], med_err_without=target['med_err_without'])
        require(fold == previous, (label, 'fit drift'))
    for (axis, arm), frame in frames.items():
        for mask in ('all', 'any_raw', 'any_live', 'active', 'printed', 'above_display', 'active_same', 'eligible'):
            selected = []
            for entry in frame.values():
                row, predicted, _, _, _, active, raw, live = entry
                display = float(f'{100 * expm1(predicted):.3f}')
                same = row['family'] != 'kernel_substitution'
                conditions = dict(all=True, any_raw=raw, any_live=live, active=bool(active), printed=bool(display),
                                  above_display=abs(display) > .001, active_same=same and bool(active),
                                  eligible=same and 'null_failed' not in row['tags'])
                if conditions[mask]:
                    selected.append(entry)
            saved = masks.pop('/'.join((axis, arm, mask)))
            included = [entry[0] for entry in selected]
            result = scores(included, [entry[1] for entry in selected]) if included else {}
            exact(saved, n=len(included), problems=len({row['problem'] for row in included}))
            match(saved, rho=result.get('spearman'), gated_log=result.get('med_abs_log'),
                  ungated_log=median(abs(entry[0]['y'] - entry[2]) for entry in selected) if included else None,
                  zero_log=median(abs(row['y']) for row in included) if included else None,
                  floors=result.get('n_floor'), within_floor=result.get('within_one_floor'))
    require(not training and not masks, 'extra gate rows')
    print('685 training supports and switches, 96 masks, all ordinary coefficients and errors unchanged')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    snapshot = Snapshot(parser.parse_args().revision)
    frames = defaultdict(dict)
    with load(snapshot) as model:
        audit(snapshot, model, frames)
    summarize(frames)
