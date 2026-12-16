#!/usr/bin/env python3
"""Usage: codex_review_catalog2.py MAG_REV — replay schema /2 pairs, proposals, guards and scores, CPU only."""

import argparse
from collections import Counter
from contextlib import chdir
import json
import math
from tempfile import TemporaryDirectory

from codex_review_archive2 import keyed
from codex_review_corefolds import cell_of, load
from codex_review_coremenus import patterns
from codex_review_corev3 import prepare, strict_json
from codex_review_graphrows import ROOT, Snapshot
from codex_review_library import unique
from codex_review_mag_catalog import action, losses, matched, pins, proposals, sign
from codex_review_mag_id import FIT, binding, close, support
from codex_review_mag_score import LEDGER, freeze
from codex_review_queue import require
from codex_review_support import EVIDENCE, partial


def replay(graph, path, rows, settings, pattern, item):
    before, after = matched(rows, item)
    members = [member for member in (before, after) if member]
    cell = cell_of(before or after, False)
    require(all(cell == cell_of(member, False) and not member['base_edit'] for member in members), after['mid'])
    require(before or pattern['trigger']['edit'] == '', 'absent trigger')
    floor = max(float(member['noise_pct'] or 0) for member in members)
    require(abs(floor - item['floor_pct']) < .0006, after['mid'])
    flags = dict(failed_null=any('null_failed' in member['tags'] for member in members),
                 partial_strict=any(partial(member) for member in members), no_label=not after['solution'])
    observed = item['recovery_vs_trigger_pct']
    trigger = before['edit'] if before else ''
    row = dict(trigger_mid=item['trigger_mid'], compensation_mid=after['mid'], trigger_edit=trigger,
               compensation_edit=after['edit'], problem=item['problem'], rho_band=members[0]['rho_band'],
               measured_vs_trigger_pct=observed, floor_pct=item['floor_pct'], resolved=abs(observed) > item['floor_pct'],
               recovery_basis=item.get('recovery_basis'), evidence_flags=flags, qualified=not any(flags.values()))
    if pattern['id'] == 'graph-core-kernel-substitution':
        require(pattern['unpriced'] and not pattern['admissible'], pattern['id'])
        return dict(row, exact=None, proposal=None, unpriced_reason='pattern inadmissible/unpriced (kernel substitution)')
    final = action(graph, after, after['edit'])
    log_ratios, offers = {}, {}
    for label, choice in proposals(graph, path, dict(pattern, trigger={'edit': trigger}), cell, settings):
        vector = settings[label]
        log_ratios[label] = after['price'](vector, 'structure') - (before['price'](vector, 'structure') if before else 0.)
        same = tuple(choice['final_action'] or []) == final
        estimate = -choice['pred_recovery_ratio_pct']
        if same:
            close(estimate, 100 * math.expm1(log_ratios[label]), (label, after['mid']))
        offers[label] = dict(compensation=choice['compensation'], same_action_as_measured=same,
                             pred_vs_trigger_pct=estimate, proposable=bool(choice['proposable']))
        for key in ('handoff_guard_shape_match', 'handoff_guard_fails', 'handoff_guard_unknown'):
            require(offers.setdefault(key, choice[key]) == choice[key], 'guard depends on price')
    unchanged = abs(log_ratios['phase1'] - log_ratios['id']) < 1e-9
    exact = {label + '_vs_trigger_pct': 100 * math.expm1(value) for label, value in log_ratios.items()}
    exact.update(triple_independent=unchanged, id_priced=unchanged or row['rho_band'] == 'memory',
                 id_sign=sign(log_ratios['id']))
    return dict(row, exact=exact, proposal=offers)


def error(rows, label):
    if not rows:
        return None
    def price(row):
        if label == 'zero':
            return 0.
        if label == 'representative':
            return row['proposal']['phase1']['pred_vs_trigger_pct']
        return row['exact'][label + '_vs_trigger_pct']
    return losses([(row['measured_vs_trigger_pct'], price(row)) for row in rows])


def aggregate(rows, pattern):
    qualified = [row for row in rows if row['qualified']]
    issues = Counter(key for row in rows for key, flagged in row['evidence_flags'].items() if flagged)
    totals = dict(pairs=len(rows), has_handoff_guard=pattern.get('handoff_guard') is not None,
                  evidence_flags=issues, qualified_pairs=len(qualified))
    if not rows:
        return totals
    scored = [row for row in rows if row['exact']]
    totals.update(zero_med_abs_log=error(rows, 'zero'), unpriced_pairs=len(rows) - len(scored))
    if not scored:
        return totals
    require(len(rows) == len(scored), 'unexpected mixed eligibility')
    priced = [row for row in rows if row['exact']['id_priced']]
    exact = dict(n=len(rows), zero=error(rows, 'zero'), phase1=error(rows, 'phase1'),
                 qualified_n=len(qualified), qualified_zero=error(qualified, 'zero'),
                 qualified_phase1=error(qualified, 'phase1'), id_priced_n=len(priced), id_priced=error(priced, 'id'),
                 zero_on_id_priced=error(priced, 'zero'), phase1_on_id_priced=error(priced, 'phase1'),
                 id_priced_triple_independent=sum(row['exact']['triple_independent'] for row in priced),
                 id_rank_only_n=len(rows) - len(priced))
    for label, eligibility in [('priced', True), ('rank_only', False)]:
        signs = [row['exact']['id_sign'] * row['measured_vs_trigger_pct'] > 0 for row in rows
                 if row['resolved'] and row['exact']['id_priced'] is eligibility and row['exact']['id_sign']]
        exact[f'sign_{label}_n'], exact[f'sign_{label}_agree'] = len(signs), sum(signs)
    offers = [row['proposal'] for row in rows]
    proposal = dict(n=len(rows), representatives=Counter(offer['id']['compensation'] for offer in offers),
                    representative_phase1_med_abs_log=error(rows, 'representative'),
                    guard_shape_match=Counter(str(offer['handoff_guard_shape_match']) for offer in offers))
    for label in ('id', 'phase1'):
        proposal['same_action_' + label] = sum(offer[label]['same_action_as_measured'] for offer in offers)
        proposal['proposable_' + label] = sum(offer[label]['proposable'] for offer in offers)
    return dict(totals, exact=exact, proposal=proposal)


def audit(snapshot):
    support(snapshot)
    model, metadata, base = freeze(snapshot)
    report = strict_json(snapshot, 'graph-mag-patterns')
    require(report['schema'] == 'polymorphic-tensile/graph-mag-patterns/2' and report['arm'] == 'structure' and
            report['window'] == 'primary' and report['camping_triple'] == metadata['triple'] and
            report['consts'] == binding(snapshot, FIT) and report['measurements'] == binding(snapshot, LEDGER) and
            report['identified_rho_bands'] == ['memory'] and report['bitwise_evidence'].startswith('none:'), 'header')
    expected = {*EVIDENCE, 'kernel-substitution', 'uso-preference-reset'}
    counts = Counter()
    with load(model) as graph, TemporaryDirectory() as path:
        with chdir(ROOT):
            patterns(base, path)
        rows = prepare(base, graph)
        phase = json.loads(base.text('graph/constants-v2.json'), object_pairs_hook=unique)['constants']
        prior = graph.load_constants(None) | {key: entry['value'] for key, entry in phase.items()}
        settings = dict(phase1=prior, id=prior | metadata['triple'])
        for name, saved in report['patterns'].items():
            expected.remove(name.removeprefix('graph-core-'))
            source = 'graph/patterns/' + name + '.json'
            require(snapshot.text(source) == base.text(source), source)
            pattern = json.loads(base.text(source), object_pairs_hook=unique)
            require((pattern.get('handoff') or {}).get('status') == saved['handoff_status'], name)
            history = [item for block in pattern.get('measured_recovery', []) if isinstance(block, dict)
                       for item in block['pairs']]
            records = keyed(saved['pairs'], 'compensation_mid')
            replayed = []
            for item in history:
                mid = item['compensation_mid']
                result = replay(graph, path, rows, settings, pattern, item)
                close(records.pop((mid,)), result, mid)
                replayed.append(result)
            require(not records, name)
            totals = aggregate(replayed, pattern)
            close(saved['summary'], totals, name)
            if name == 'graph-core-col-band-cap':
                guard = [dict(record, mag_rank_only=record['id_rank_only'], pred_recovery_pp_mag=record['pred_recovery_pp_id'])
                         for record in saved['guard_pins']]
                pins(graph, path, pattern, guard, settings)
            else:
                require(not saved['guard_pins'], name)
            counts['pairs'] += len(history)
            counts['unpriced'] += totals.get('unpriced_pairs', 0)
            counts['qualified'] += sum(row['qualified'] and row['exact'] is not None for row in replayed)
            counts.update(totals['evidence_flags'] if totals.get('exact') else {})
            if 'exact' in totals:
                scores = totals['exact']
                counts['same'] += totals['proposal']['same_action_id']
                counts['same_phase1'] += totals['proposal']['same_action_phase1']
                print(name, 'pairs, priced, signs, rank signs, qualified, same', len(history), scores['id_priced_n'],
                      f"{scores['sign_priced_agree']}/{scores['sign_priced_n']}",
                      f"{scores['sign_rank_only_agree']}/{scores['sign_rank_only_n']}", scores['qualified_n'],
                      totals['proposal']['same_action_id'])
    require(not expected and counts['pairs'] == 159 and counts['unpriced'] == 20, 'coverage')
    print('totals', dict(counts))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    audit(Snapshot(parser.parse_args().mag))
