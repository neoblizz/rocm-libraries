#!/usr/bin/env python3
"""Usage: codex_review_mag_catalog.py 4c85216db80 — compare catalogue representatives to exact archived actions."""

import argparse
from collections import Counter
from contextlib import chdir
import json
import math
from statistics import median
from tempfile import TemporaryDirectory

from codex_review_archive2 import keyed
from codex_review_corefolds import cell_of, load
from codex_review_coremenus import patterns
from codex_review_corev3 import prepare, strict_json
from codex_review_disjoint import HISTORY
from codex_review_graphrows import ROOT, Snapshot
from codex_review_library import unique
from codex_review_mag_id import FIT, close, support
from codex_review_mag_score import freeze
from codex_review_queue import require
from codex_review_support import EVIDENCE, group


def action(graph, row, edit):
    resolved, _, errors = graph.apply_edit(cell_of(row, False), graph.parse_edit(edit))
    require(not errors and not row['base_edit'], (row['mid'], errors))
    return tuple(graph.final_action(resolved))


def sign(value):
    return 0 if abs(value) < 1e-9 else 1 if value > 0 else -1


def matched(rows, item):
    after = rows[item['compensation_mid']]
    before = rows[item['trigger_mid']] if item['trigger_mid'] else None
    if before:
        require(group(before) == group(after) and before['usable'], after['mid'])
    else:
        require(after['edit_id'] == 'sk_sk3', after['mid'])
    require(after['usable'] and '|'.join(after['problem']) == item['problem'], after['mid'])
    derived = 100 * math.expm1(after['y'] - (before['y'] if before else 0.))
    if after['edit_id'] == 'ucp_E1':
        derived, = [float(tag.partition('=')[2]) for tag in after['tags'].split(';') if tag.startswith('e1_vs_col=')]
    require(abs(item['recovery_vs_trigger_pct'] - derived) < .00050001, after['mid'])
    return before, after


def proposals(graph, path, pattern, cell, settings):
    requirement = pattern['requirement'][0]
    kind = 'both' if requirement == 'any' else requirement
    for label, constants in settings.items():
        choices = graph.pattern_lookup(cell, pattern['trigger']['edit'], kind, constants, pdir=path)
        selected, = [entry for entry in choices if entry['pattern'] == pattern['id']]
        require(not selected['measured_support'], 'proposal replay should have no access to observations')
        yield label, selected


def pins(graph, path, pattern, records, settings):
    guard = pattern['handoff_guard']['predicates']
    expected = {(height, width, depth) for height, depth in guard['MK_in'] for width in guard['N_in']}
    for record in records:
        dims = tuple(record[key] for key in 'MNK')
        expected.remove(dims)
        cell = dict(arch='gfx1201', dtype='f16', M=dims[0], N=dims[1], K=dims[2], batch=1, transA='T', transB='N',
                    MT0=128, MT1=256, DU=32, WGM=8, SU=32, shift=2, mapping=1, GSU=1)
        require(record['mag_rank_only'] and record['pred_recovery_pp_mag'] is None and
                graph.rho_band(graph.regime(cell)['rho']) == record['rho_band'] == 'transition', dims)
        for label, selection in proposals(graph, path, pattern, cell, settings):
            require(record['handoff_guard_shape_match'] == selection['handoff_guard_shape_match'] == 'unknown' and
                    record['handoff_guard_unknown'] == selection['handoff_guard_unknown'] and
                    record['handoff_guard_fails'] == selection['handoff_guard_fails'] == [], dims)
            require(record['compensation_' + label] == selection['compensation'] and
                    record['proposable_' + label] == selection['proposable'], dims)
            if label == 'phase1':
                close(record['pred_recovery_pp_phase1'], selection['pred_recovery_pp'], dims)
    require(not expected, expected)


def losses(contrasts):
    return median(abs(math.log1p(measured / 100) - math.log1p(price / 100)) for measured, price in contrasts)


def check(graph, path, rows, settings, pattern, output):
    name = pattern['id'].removeprefix('graph-core-')
    blocks = pattern.get('measured_recovery', [])
    history = [example for block in blocks if isinstance(block, dict) for example in block['pairs']]
    saved = keyed(output['pairs'], 'compensation_mid')
    stats = output['summary']
    require(stats['pairs'] == len(saved), name)
    actual, forecast, matched_status = [], [], Counter()
    priced, signs, proposals_seen = [], Counter(), Counter()
    for item in history:
        before, after = matched(rows, item)
        key = after['mid']
        measured = item['recovery_vs_trigger_pct']
        cell = cell_of(before or after, False)
        if before is None:
            require(name == 'streamk-enable' and pattern['trigger']['edit'] == '' and (key,) not in saved, key)
            value = 100 * math.expm1(after['price'](settings['phase1'], 'structure'))
            close(value, 100 * math.expm1(after['price'](settings['mag'], 'structure')), key)
            actual.append((measured, value))
            if after['rho_band'] == 'memory':
                priced.append((measured, value))
            continue
        published = saved.pop((key,))
        require(published['trigger_mid'] == before['mid'] and published['problem'] == item['problem'] and
                published['measured_vs_trigger_pct'] == measured and published['rho_band'] == before['rho_band'] and
                published['recovery_basis'] == item['recovery_basis'], key)
        if name == 'kernel-substitution':
            require(not pattern['admissible'] and not published['mag_priced'] and not published['proposable_mag'] and
                    not published['proposable_phase1'] and published['phase1_pred_vs_trigger_pct'] is None, key)
            continue
        trigger_matches = action(graph, before, pattern['trigger']['edit']) == action(graph, before, before['edit'])
        final = action(graph, after, after['edit'])
        for label, selection in proposals(graph, path, pattern, cell, settings):
            require(selection['proposable'] == published['proposable_' + label] and
                    selection['handoff_guard_shape_match'] == published['handoff_guard_shape_match'] and
                    selection['handoff_guard_fails'] == published['handoff_guard_fails'], key)
            proposal = -selection['pred_recovery_ratio_pct']
            priceable = label == 'phase1' or before['rho_band'] == 'memory'
            close(published[label + '_pred_vs_trigger_pct'], proposal if priceable else None, key)
            same = trigger_matches and tuple(selection['final_action']) == final
            matched_status[label, same] += 1
            exact = 100 * math.expm1(after['price'](settings[label], 'structure') - before['price'](settings[label], 'structure'))
            if same:
                close(proposal, exact, key)
            elif label == 'mag':
                proposals_seen[selection['compensation']] += 1
                print('mismatch', key, after['edit_id'], 'representative/exact/observed vs trigger',
                      *(round(value, 6) for value in (proposal, exact, measured)))
            if label == 'phase1':
                actual.append((measured, exact))
                forecast.append((measured, proposal))
            else:
                require(published['mag_priced'] == priceable and sign(proposal) == published['mag_rank_only_sign'], key)
                if priceable:
                    priced.append((measured, exact))
                if abs(measured) > 1 and sign(proposal):
                    signs[priceable, proposal * measured > 0] += 1
    require(not saved, name)
    if output['guard_pins']:
        pins(graph, path, pattern, output['guard_pins'], settings)
    if forecast:
        close(losses(forecast), stats['phase1_med_abs_log'], name)
        require(sum(signs.values()) == stats['mag_sign_n'] and signs[True, True] + signs[False, True] ==
                stats['mag_sign_agree'], name)
    print(name, 'archive/reported', len(history), stats['pairs'], 'matched', dict(matched_status),
          'mismatch choices', dict(proposals_seen), 'sign (priced, agrees)', dict(signs))
    if actual:
        print('exact p1/zero', losses(actual), losses([(measured, 0.) for measured, _ in actual]),
              'ID priced', len(priced), losses(priced) if priced else None)
    return matched_status


def audit(snapshot):
    base = Snapshot(HISTORY)
    support(snapshot)
    catalog = strict_json(snapshot, 'graph-mag-patterns')
    params = json.loads(snapshot.text(FIT), object_pairs_hook=unique)['windows']['primary']
    require(catalog['camping_triple'] == params['constants'] and catalog['identified_rho_bands'] == ['memory'], 'triple')
    model, _, _ = freeze(snapshot)
    counts = Counter()
    with load(model) as graph, TemporaryDirectory() as path:
        with chdir(ROOT):
            patterns(base, path)
        rows = prepare(base, graph)
        phase = json.loads(base.text('graph/constants-v2.json'), object_pairs_hook=unique)['constants']
        prior = graph.load_constants(None) | {key: entry['value'] for key, entry in phase.items()}
        settings = dict(phase1=prior, mag=prior | params['constants'])
        expected = {*EVIDENCE, 'kernel-substitution', 'uso-preference-reset'}
        for name, record in catalog['patterns'].items():
            expected.remove(name.removeprefix('graph-core-'))
            source = 'graph/patterns/' + name + '.json'
            require(snapshot.text(source) == base.text(source), source)
            pattern = json.loads(snapshot.text(source), object_pairs_hook=unique)
            counts.update(check(graph, path, rows, settings, pattern, record))
        require(not expected, 'missing patterns')
    require(counts == {(label, state): number for label in settings for state, number in ((True, 86), (False, 16))},
            'historical comparison coverage')
    print('action equality', dict(counts))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    audit(Snapshot(parser.parse_args().revision))
