#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_gates.py [--check [--precise]] after fetching pt/graph-core.

Rebuild peer edge cuts on purged training rows, not from the evaluator.
Distinguish a retained effect, an apparent zero and an unsupported edge.
"""

import argparse
import json
from collections import Counter, defaultdict
from statistics import median
from tempfile import TemporaryDirectory

from codex_graph_audit import records
from codex_graph_bindings import bind
from codex_graph_compare import GATED, PRECISE, SCORECARD, load_peer
from codex_graph_evidence import OUT, ROOT, check, publish, table
from codex_graph_final import UNTRAINED, common, load, observed, read_json, replay_folds, score, split, verify
from codex_graph_patterns import catalogue, replay_menus
from codex_graph_scorecard import common_menus, guard_witnesses, matched, scoreboard


ACTIVITY = 'd1899bc56068c8c83cedbc812ae536e47e7cb5ba'


def contributions(item, constants, arm):
    if item.family == 'streamk+ws':
        return {'STREAMK': item.price(constants, arm)}
    anchor = item.anchor if arm == 'anchored' else None
    before = item.core.log_cost(item.base, constants, anchor, item.before)[0]
    after = item.core.log_cost(item.edit, constants, anchor, item.after)[0]
    return {name: after.get(name, 0) - before.get(name, 0) for name in sorted(before.keys() | after.keys())}


def ablate(train, terms, published, label, arm):
    support = defaultdict(list)
    for item in train:
        changes = terms[item.key]
        residual = sum(changes.values()) - item.actual
        for name, value in changes.items():
            if abs(value) > 1e-6:
                support[name, item.row['rho_band']].append((item.problem, abs(residual), abs(residual - value)))
    enabled, results = set(), []
    check(len(published) == len(support), 'gate coverage ' + label)
    for key, errors in sorted(support.items()):
        problems, with_term, without_term = zip(*errors)
        keep = len(errors) >= 5 and median(with_term) < median(without_term)
        if keep:
            enabled.add(key)
        decision = dict(n_active=len(errors), med_err_with=round(median(with_term), 5),
                        med_err_without=round(median(without_term), 5), priced=keep)
        check(published['@'.join(key)] == decision, 'gate mismatch ' + label + ':' + str(key))
        results.append(dict(fold=label, arm=arm, term=key[0], regime=key[1], problems=len(set(problems)), **decision))
    return enabled, results


def reconstruct(samples, prior, revision=GATED, decimals=3):
    for item in samples.values():
        roof_ratio = item.regime['rho']
        band = 'memory' if roof_ratio >= 2 else 'transition' if roof_ratio >= .6 else 'compute'
        check(item.row['rho_band'] == band, 'roofline regime ' + item.key)
    panels, evidence, policies = defaultdict(dict), [], {}
    previous = read_json('eval/folds', SCORECARD)
    for fold, ungated in zip(read_json('eval/folds', revision), previous, strict=True):
        label = fold['fold']
        column, pool, held = split(list(samples.values()), fold)
        train = [item for item in pool if item.ok and item.family not in UNTRAINED and
                 'null_failed' not in item.row['tags']]
        check(len(train) == fold['n_train_usable'], 'training support ' + label)
        for arm, result in fold['arms'].items():
            constants = {**prior, **result['constants']}
            terms = {item.key: contributions(item, constants, arm) for item in train + held}
            enabled, counts = ablate(train, terms, result.pop('gates'), label, arm)
            if column == 'loco' and arm == 'structure':
                policies[label] = constants, enabled, {item.problem for item in train}
            evidence.extend(counts)
            panel = panels[column, arm]
            for item in held:
                raw = terms[item.key]
                live = [value for name, value in raw.items() if (name, item.row['rho_band']) in enabled]
                price = sum(live)
                printed = item.published[f'{column}_gated_{arm}_pct']
                check(item.key not in panel and f'{observed(price):.{decimals}f}' == printed, 'gated price ' + item.key)
                old_display = float(f'{observed(price):.3f}')
                same = item.family != 'kernel_substitution'
                active = any(abs(value) > 1e-6 for value in live)
                panel[item.key] = dict(price=price, baseline=item.price(constants, arm),
                                       any_raw=any(raw.values()), any_live=any(live),
                                       active=active, printed=old_display != 0, above_display=abs(old_display) > .001,
                                       active_same=active and same, eligible=same and 'null_failed' not in item.row['tags'])
            test = [item for item in held if item.ok]
            verify(result.pop('gated'), score(test, [panel[item.key]['price'] for item in test]), label + ' ' + arm)
        check(fold == ungated, 'ordinary fold changed ' + label)
    check(len(panels) == 12 and all(len(entries) == len(samples) for entries in panels.values()), 'fold coverage')

    def gated_price(label, item):
        constants, enabled, problems = policies[label]
        check(item.problem not in problems, 'paired menu in gate training')
        changes = contributions(item, constants, 'structure')
        return observed(sum(value for name, value in changes.items() if (name, item.row['rho_band']) in enabled))

    return panels, evidence, gated_price


def selection(samples, panels):
    for (axis, arm), panel in sorted(panels.items()):
        rows = [item for item in samples.values() if item.ok]
        for name in ('all', 'any_raw', 'any_live', 'active', 'printed', 'above_display', 'active_same', 'eligible'):
            selected = [item for item in rows if name == 'all' or panel[item.key][name]]
            prices = [panel[item.key]['price'] for item in selected]
            original = [panel[item.key]['baseline'] for item in selected]
            result = score(selected, prices) if selected else {}
            yield dict(axis=axis, arm=arm, mask=name, n=len(selected), problems=len({item.problem for item in selected}),
                       rho=result.get('spearman'), gated_log=result.get('med_abs_log'),
                       ungated_log=score(selected, original)['med_abs_log'] if selected else None,
                       zero_log=median(abs(item.actual) for item in selected) if selected else None,
                       floors=result.get('n_floor'), within_floor=result.get('within_one_floor'))


def record(evidence):
    graph = read_json('graph-v2', GATED)
    edges = {edge['source']: edge['id'] for edge in graph['edges'] if edge['target'] == 'TIME'}
    stream = ['BW_SATURATION', 'KERNEL_FIXED_LATENCY', 'PARTIAL_TILE_FIXUP', 'PERSISTENT_TILE_OVERHEAD',
              'QUEUE_ATOMIC', 'SK_SETUP_COST', 'TAIL_WAVE_FILL']
    operations = []
    for term in sorted({row['term'] for row in evidence}):
        sources = stream if term == 'STREAMK' else [term]
        operations.append(dict(op='rewire_edge', term=term, node_ids=sources + ['TIME'],
                               edge_ids=[edges[name] for name in sources],
                               sign='conditional', magnitude='retain log delta when supported, else zero',
                               scope='joint output after composition' if term == 'STREAMK' else 'single term'))
    return dict(schema_version='codex.peer-gate/1', id='cx.gates', session='codex-graph', peer_revision=GATED,
                graph='graph/graph-v2.json', ops=operations, regime='fold, arm, term, rho_band',
                gate='graph/codex/gates-training.csv:priced; missing key means cut',
                graph_path='tools/graph_core_eval.py:term_deltas,learn_gates,predict_gated at peer_revision',
                predicted_delta='graph/eval/predictions.csv:{axis}_gated_{arm}_pct at peer_revision',
                measured_delta='graph/measurements.csv:meas_pct by mid at peer_revision',
                evidence='graph/measurements.csv:source by mid at peer_revision',
                unit='latency percent vs recorded base, negative faster',
                decisions='graph/codex/gates-menus.csv:decision_line -> graph/codex/decisions.csv',
                scope='audit of a retrospective peer diagnostic, not new observations or a dispatch rule')


def verify_activity(panels, evidence):
    path = 'graph/eval/predictions.csv'
    current = records(ACTIVITY, path)
    for line, before in records(PRECISE, path).items():
        after = current.pop(line)
        for (axis, arm), results in panels.items():
            flag = after.pop(f'{axis}_gated_{arm}_active')
            check(flag == str(int(results[before['mid']]['active'])), 'retained term flag ' + before['mid'])
        check(after == before, 'non-flag prediction drift')
    check(not current, 'new prediction rows')
    support = {(row['fold'], row['arm'], row['term'] + '@' + row['regime']): row['problems'] for row in evidence}
    updated = read_json('eval/folds', ACTIVITY)
    for fold in updated:
        for arm, values in fold['arms'].items():
            for name, gate in values['gates'].items():
                check(gate.pop('n_problems') == support.pop((fold['fold'], arm, name)), 'gate problem count')
    check(not support and updated == read_json('eval/folds', PRECISE), 'non-count fold drift')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--precise', action='store_true', help='also check six-decimal quotes, guards and activity flags')
    args = parser.parse_args()
    if args.precise and not args.check:
        parser.error('--precise is read-only; pass --check')
    revision, decimals = (PRECISE, 6) if args.precise else (GATED, 3)
    with TemporaryDirectory() as directory:
        core, ingest = load_peer(directory, revision)
        samples = load(core, ingest, revision, excluded=133)
        prior = core.load_constants(None)
        _, original = replay_folds(samples, prior, revision, exclude_null=True, decimals=decimals)
        panels, evidence, gated_price = reconstruct(samples, prior, revision, decimals)
        if args.precise:
            verify_activity(panels, evidence)
            bound, corrections = bind(revision, records(revision, 'graph/measurements.csv'))
            check(len(bound) == 893 and not corrections, 'action bindings')
            catalogue(directory, samples, revision)
            replay_menus(core, samples, revision)
            guard_witnesses(core, samples, updated=True)
        outcomes, _, _ = common(samples, original, retired=('m23298ba0c4',))
        menus = list(common_menus(samples, outcomes, prior, gated_price=gated_price))
    forecasts = {'gated_' + arm: {mid: entry['price'] for mid, entry in panel.items()}
                 for (axis, arm), panel in panels.items() if axis == 'loco'}
    cards = list(scoreboard(samples, {**forecasts, 'zero': dict.fromkeys(samples, 0)}))
    shared = list(matched(outcomes, {'gated': forecasts['gated_structure']}))
    publish(OUT / 'scorecard-common.csv', table([row for row in shared if row['model'] != 'gated']), True)
    publish(OUT / 'scorecard-menus.csv', table([row for row in menus if row['model'] != 'gated']), True)
    publish(OUT / 'gates-menus.csv', table([row for row in menus if row['model'] == 'gated']), args.check)
    publish(OUT / 'gates-common.csv', table([row for row in shared if row['model'] == 'gated']), args.check)
    publish(OUT / 'gates-training.csv', table(evidence), args.check)
    publish(OUT / 'gates-selection.csv', table(list(selection(samples, panels))), args.check)
    publish(OUT / 'gates-core.csv', table(cards), args.check)
    publish(ROOT / 'graph/edits/codex-graph-gates.json', json.dumps(record(evidence), indent=2) + '\n', args.check)
    small = Counter(row['term'] for row in evidence if row['priced'] and row['problems'] < 5)
    print(len(evidence), 'gate cells;', sum(row['priced'] for row in evidence), 'on; <5 problems:', dict(small))


if __name__ == '__main__':
    main()
