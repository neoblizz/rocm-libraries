#!/usr/bin/env python3
"""Usage: codex_review_vizcases.py VIEWER_REV [--support] — compare graph-core API, controls and proposal evidence."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from codex_review_corefolds import cell_of, load
from codex_review_corev3 import prepare
from codex_review_graphrows import Snapshot
from codex_review_mag_catalog import action, matched
from codex_review_mag_id import close
from codex_review_queue import require
from codex_review_support import EVIDENCE


CANONICAL = 'graph/graph-v2.json'
CALIBRATION = 'graph/constants-v2.json'


def inputs(source, model):
    graph = json.loads(source.text(CANONICAL))
    calibration = json.loads(source.text(CALIBRATION))
    vector = model.load_constants(None) | {name: entry['value'] for name, entry in calibration['constants'].items()}
    return graph, vector, prepare(source, model)


def compose(model, graph, vector, row, anchored=True):
    base, _, refused = model.apply_edit(cell_of(row, False), model.parse_edit(row['base_edit']), graph)
    require(not refused, 'invalid recorded base')
    clock = float(row['base_us']) if anchored and row['base_us'] else None
    output = model.predict(base, model.parse_edit(row['edit']), k=vector, base_us=clock, graph=graph)
    require(not output['refusals'] and 'error' not in output and output['delta_pct'] is not None, 'unavailable API price')
    close(math.fsum(value for _, value in output['paths']), output['dlog'], row['mid'])
    close(100 * math.expm1(output['dlog']), output['delta_pct'], row['mid'])
    return base, output


def evidence_type(model, query, trigger, choice, pair):
    before, after = pair
    if not query['solution'] or not after['solution']:
        return 'unlabelled'
    if query['solution'] != after['solution'] or cell_of(query, False) != cell_of(after, False):
        return 'other cell'
    if action(model, query, trigger) != action(model, after, before['edit'] if before else ''):
        return 'other trigger'
    if tuple(choice['final_action']) != action(model, after, after['edit']):
        return 'other action'
    return 'same graph contrast'


def evidence(source, model, graph, vector, rows, folder):
    names = [f'graph-core-{name}' for name in EVIDENCE]
    for name in names + ['graph-core-kernel-substitution', 'graph-core-uso-preference-reset']:
        filename = name + '.json'
        (folder / filename).write_text(source.text('graph/patterns/' + filename))
    totals, links = Counter(), Counter()
    for name in names:
        pattern = json.loads((folder / (name + '.json')).read_text())
        history = [item for block in pattern['measured_recovery'] for item in block['pairs']]
        pairs = {item['compensation_mid']: matched(rows, item) for item in history}
        require(len(pairs) == len(history), name)
        queries = {(before or after)['mid']: (before, after) for before, after in pairs.values()}
        requirement = pattern['requirement'][0]
        counts = Counter()
        for mid, (before, after) in queries.items():
            query = before or after
            trigger = before['edit'] if before else ''
            offers = model.pattern_lookup(cell_of(query, False), trigger, 'both' if requirement == 'any' else requirement,
                                          vector, graph=graph, pdir=str(folder))
            choice, = [offer for offer in offers if offer['pattern'] == name]
            context = choice['measured_support']
            require(context == [key for key, (_, row) in pairs.items() if row['problem'] == query['problem']], mid)
            kinds = Counter(evidence_type(model, query, trigger, choice, pairs[key]) for key in context)
            links.update(kinds)
            exact = bool(kinds['same graph contrast'])
            counts['queries'] += 1
            counts['no exact'] += not exact
            counts['offered'] += choice['proposable']
            counts['offered no exact'] += choice['proposable'] and not exact
            if not exact and counts['no exact'] == 1:
                print('context only', name, mid, choice['compensation'], 'linked', dict(kinds))
        totals.update(counts)
        print(name, dict(counts))
    print('context queries', dict(totals), 'links', dict(links))


def audit(source, support=False):
    with load(source) as model:
        graph, vector, rows = inputs(source, model)
        counts, gaps = Counter(), []
        for mid, row in rows.items():
            base, result = compose(model, graph, vector, row)
            kind = row['forecast']['kind']
            evaluation = 100 * math.expm1(row['price'](vector, 'anchored'))
            direct = result['delta_pct']
            unpriced = any('unpriced' in label for label, _ in result['paths'])
            require(unpriced == (kind == 'kring'), 'unmarked path')
            if kind == 'ws':
                require(base['TPS'] == 'SK' and not base.get('WQS') and result['edited']['WQS'], 'S/Q edit')
                inc, = re.findall(r'(?:^|;)anchor_A_us=([^;]+)', row['tags'])
                queue = float(row['base_us'])
                close(direct, 100 * vector['ws_probe_us'] / queue, mid)
                difference = abs(direct - evaluation)
                require(difference > 1e-7, 'expected distinct anchors')
                gaps.append((difference, mid, queue, float(inc), direct, evaluation))
                _, structural = compose(model, graph, vector, row, False)
                close(structural['delta_pct'], 100 * math.expm1(row['price'](vector, 'structure')), mid, 1e-8)
            else:
                close(direct, evaluation, mid, 1e-7)
            counts[kind, row['usable']] += 1
        require(len(rows) == 1026 and len(gaps) == 27 and sum(count for (kind, _), count in counts.items()
                if kind == 'kring') == 20, 'unknown historical frame')
        print('recorded cases', len(rows), 'kind/usable', dict(counts))
        print('largest anchored control difference pp / mid / Q us / A us / Q-based % / A-composed %', max(gaps))
        if support:
            with TemporaryDirectory() as folder:
                evidence(source, model, graph, vector, rows, Path(folder))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('viewer')
    parser.add_argument('--support', action='store_true')
    args = parser.parse_args()
    audit(Snapshot(args.viewer), args.support)
