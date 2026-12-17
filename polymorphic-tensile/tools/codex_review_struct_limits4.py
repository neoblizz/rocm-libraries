#!/usr/bin/env python3
"""Usage: codex_review_struct_limits4.py STRUCT_REV [--native] — CPU bounds and pattern replay; needs jsonpatch."""

import argparse
from unittest.mock import patch

from jsonpatch import apply_patch

from codex_review_cross4 import read
from codex_review_id4 import near, timeline
from codex_review_mag import digest
from codex_review_pub4 import ancestor, published
from codex_review_queue import require
from codex_review_struct_panel4 import MAG, MODEL, cell, registration
from codex_review_struct_prices4 import COLD, HOT, IDLE, arms, price
from codex_review_struct_report4 import HELD, SCORED, audit, native
from codex_review_struct_score4 import PANELS
from codex_review_struct_trials4 import FROZEN, post
from codex_review_structure4 import graphs


EXPORT = '74c9233a4a4'
LIMITS = 'graph/edits/codex-struct-limits.json'
UPDATES = 'graph/edits/codex-struct-recovery.json'
CAP, START, SPLIT = ('graph-core-' + suffix for suffix in ('col-band-cap', 'uso2-keep-start-count', 'uso1-split'))


def bound(sample, levels, citation):
    actual, forecast = sample.observed['delta_pct'], sample.prices['struct']
    floor = max(sample.observed['null_pct'])
    null_ref, null_edit = [value / 100 for value in sample.observed['null_pct']]
    working = 1 + actual / 100
    lo = working * (1 - null_edit) / (1 + null_ref)
    hi = working * (1 + null_edit) / (1 - null_ref)
    limit = price(levels, dict(reuse=0., idle=1., post=0.))['delta_pct']
    if sample.family == 'cap':
        require(limit == 0 and forecast < 0, 'not monotone')
        envelope = dict(upper_pct=limit)
        gap, stress = actual - limit, 100 * (lo - 1) - limit
    else:
        before, after = [level['units_us'] for level in levels]
        require(before[IDLE] >= after[IDLE] and before[HOT] == after[HOT] and before[COLD] == after[COLD], 'floor')
        maximum = None
        if actual + floor < 0:
            common = 100 * (after[IDLE] - before[IDLE]) / (actual + floor) - before[IDLE]
            maximum = common / before[HOT] - 1
        envelope = dict(lower_pct=limit, excess_over_hot=before[COLD] / before[HOT],
                        max_compatible_excess_over_hot_with_null=maximum)
        gap, stress = limit - actual, limit - 100 * (hi - 1)
    envelope.update(outside_by_pp=max(0., gap), beyond_null=gap > floor)
    model, zero = sample.contrast('struct').losses()
    motion = sample.motion
    record = dict(index=sample.pin, family=sample.family, prediction_pct=forecast, measured_delta=actual,
                  evidence=citation, larger_null_pct=floor, beyond_null=abs(actual) > floor,
                  correct_sign=forecast * actual > 0, beats_zero=model < zero,
                  abba_pct=motion['abba'], baab_pct=motion['baab'], order_reversal=motion['abba'] * motion['baab'] < 0,
                  first_three_pct=motion['first'], last_three_pct=motion['last'],
                  time_reversal=motion['first'] * motion['last'] < 0, envelope=envelope)
    return record, stress


def receipt(sample, levels, frozen, held, row, pin):
    grid = row['rows'] * row['cols'] // (pin['height'] * pin['width'])
    groups = [grid, grid * row['parts']]
    near(frozen['arms'], levels)
    require(frozen['edge_ids'] == held['edge_ids'], 'graph path')
    expected = {field: held[field] for field in ('index', 'uid', 'problem', 'family', 'trigger', 'edit', 'evidence',
                                                'measured_delta', 'sd_pp', 'null_pct')}
    expected.update(predicted_delta=sample.prices['struct'], graph_path=f'predictions.{sample.label}.edge_ids',
                    launch_groups=groups, words=[f"{level['word']:08x}" for level in levels])
    if sample.family == 'cap':
        require(pin['mapping'] == 1 and row['cols'] == 2 * pin['width'] != 512 and
                pin['uid'] != '366143595390346780' and grid == sample.groups * 2, 'not out of guard')
        expected.update(cohort_groups=sample.groups, E1_SU=2, band_handoff_eligible=False, workspace_bytes=0)
    else:
        scratch = 4 * row['rows'] * row['cols'] * row['parts']
        require(sample.groups == grid, 'not reference grid')
        expected.update(cohort_groups=None, workspace_bytes=scratch, logical_partial_bytes=2 * scratch,
                        post_helper=post(row['parts']))
    return expected


def menus(updates, registered, pins):
    mag = published('graph-mag-2', MAG)
    near(updates, dict(source_commit=mag.rev, action_aliases=[dict(patterns=[CAP, START], count_once=True,
                                                                  cases=[f'C{index}' for index in range(1, 7)])]))
    history = updates['historical_context_only']
    m4 = read(mag, history['source'])
    near(history, dict(index=10555, sha256=digest(mag, history['source']), scope=m4['evidence_scope'],
                       paired=m4['edits']['F/C']))
    handoffs = {CAP: ('col-band-cap', '6a55be3ebd7'), START: ('uso2-start-count', '423a131c1c6'), SPLIT: None}
    require(updates['pattern_updates'].keys() == handoffs.keys(), 'unexpected pattern')
    originals, amended = [], []
    for name, handoff in handoffs.items():
        path = 'graph/patterns/' + name + '.json'
        base, update = read(mag, path), updates['pattern_updates'][name]
        labels = [key for key, row in registered.items() if (row['family'] == 'cap') == (name != SPLIT)]
        note = None
        if handoff:
            suffix, pin = handoff
            note = f'pt/handoff-{suffix}:handoff/{suffix}.md'
            require(ancestor(pin, 'origin/pt/handoff-' + suffix) and pin in base['handoff_guard']['patch'], 'handoff')
        near(update, dict(source=path, sha256=digest(mag, path), trigger=base['trigger'],
                          compensation=base['compensation'], measured_recovery=labels, handoff_note=note))
        amended_pattern = apply_patch(base, update['patch'])
        require(base['id'] == name and base['expected_recovery']['sign'] != amended_pattern['expected_recovery']['sign']
                and base.get('limits') != amended_pattern.get('limits'), 'inert patch')
        expected = base | {'limits': amended_pattern['limits'], 'expected_recovery': base['expected_recovery'] |
                           {'sign': amended_pattern['expected_recovery']['sign']}}
        require(amended_pattern == expected, 'changes field beyond limits or sign')
        originals.append(base | {'_path': path})
        amended.append(amended_pattern | {'_path': path})
    with graphs(mag) as (model, _, graph, _, _):
        costs = {key: item['value'] for key, item in model.PRIOR_CONSTANTS.items()} | read(mag, MODEL)['p3_constants']
        count = 0
        for label, row in registered.items():
            base = cell(row, pins[row['index']])
            is_cap = row['family'] == 'cap'
            item = updates['edits'][label]
            require(model.e1_start_count(base) == item.get('E1_SU'), 'not an alias')
            results = []
            for catalog in (originals, amended):
                with patch.object(model, 'load_patterns', return_value=catalog):
                    results.append(model.pattern_lookup(base, item['trigger'], 'col' if is_cap else 'both', costs,
                                                        graph=graph))
            require(results[0] == results[1] and len(results[0]) == (2 if is_cap else 1), 'menu changed')
            count += len(results[0])
    print('unchanged lookup results', count, 'registered cases', len(registered), 'M4 context verified')


def checks(source, samples):
    timeline(source, ((EXPORT, (LIMITS, UPDATES)),), start=SCORED)
    bounds, updates, held, frozen = [read(source, path) for path in (LIMITS, UPDATES, HELD, FROZEN)]
    require(digest(source, HELD) == bounds['input_sha256'] == updates['heldout_sha256'], 'wrong results')
    near(updates, dict(forecast=held['forecast'], measurement=held['measurement'], result=bounds['scores'],
                       graph_paths=FROZEN, cost=dict(packing_bytes=0, new_code_objects=0, cap_extra_launches=0,
                                                    split_extra_launches=1)))
    pins, cases, _ = registration(source)
    registered = {sample.label: cases[sample.label] for sample in samples}
    require(registered.keys() == updates['edits'].keys() == bounds['edits'].keys(), 'case coverage')
    risks, verified = {}, {}
    for sample in samples:
        label = sample.label
        row, pin = registered[label], pins[sample.pin]
        levels = arms(row, pin)
        trial = held['edits'][label]
        verified[label], risks[label] = bound(sample, levels, trial['evidence'])
        near(bounds['edits'][label], verified[label], label)
        expected = receipt(sample, levels, frozen['predictions'][label], trial, row, pin)
        require(expected.keys() == updates['edits'][label].keys(), 'missing or unexpected recovery field')
        near(updates['edits'][label], expected, label)
    for name in PANELS:
        panel = {sample.label: verified[sample.label] for sample in samples if sample.member(name)}
        counts = {key: sum(record[key] for record in panel.values()) for key in
                  ('beyond_null', 'beats_zero', 'correct_sign', 'order_reversal', 'time_reversal')}
        outside = [label for label, record in panel.items() if record['envelope']['beyond_null']]
        near(bounds['panels'][name], counts | dict(count=len(panel), outside_with_null=outside))
    print('outside by larger arm null', bounds['panels']['pooled']['outside_with_null'])
    print('two-arm stress distance pp', {key: round(value, 5) for key, value in risks.items()})
    menus(updates, registered, pins)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--native', action='store_true')
    args = parser.parse_args()
    target = published('codex-struct', args.revision)
    checks(target, audit(target))
    if args.native:
        native(target, {'diagnostics': (LIMITS,), 'recovery': (UPDATES,)})
