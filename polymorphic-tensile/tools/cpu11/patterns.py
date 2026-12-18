#!/usr/bin/env python3
"""Usage: python3 -B tools/cpu11/patterns.py --check|--write. Archived CPU replay, never a selector."""

import argparse
from collections import Counter
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(1, str(Path(__file__).resolve().parents[1] / 'demand'))

from cpu11.gfx1260 import EDIT as TARGET, RESULT as MOCK
from cpu11.panels import ARCHIVE, BASE, OUT
from gfx1201_9.panel import json_lines, recovery
from gfx1201_9.predict import OPS, design, regime, transition
from gfx1201_10 import confirm_score, score
from gfx1201_10.worker import FROZEN, RULE, forecast
from graph_core import apply_edit, correctness, e1_start_count, effective_su, parse_edit
from graph_origami.evidence import GRAPH, ROOT, encode, parse, publish, require, sha, unique, verified


DETAIL = OUT / 'uso.json'
EDIT = TARGET.with_name('codex-cpu11-uso.json')
REFUSED = TARGET.with_name('codex-cpu11-uso1260.json')
PRICED = ('stock', 'traffic', 'serial_l2')
AXES = dict(col=['cols'], row=['rows'], cap8=['cols'], panel=['rows', 'cols'], strip=['rows', 'cols'])
PACKED = ('strip', 'panel')
REPLACEMENTS = ('col', 'row', 'cap8')


def guard(arm, axes, *, arch, packed, literal_off):
    """Contract compatibility only. Not eligibility for dispatch or extrapolation."""
    return (arch == 'gfx1201' and arm in AXES and axes == AXES[arm] and
            (packed is True if arm in PACKED else literal_off is False))


def bind(case, price, graph):
    arms, proposal, pairs = design(case)
    require(case['uid'] == price['uid'] and case['id'] == price['id'] and case['cohort'] == recovery(case)
            and price['arms'] == arms and price['proposal'] == proposal and price['traversal'] == 0x08010008,
            'proposal, traversal or identity mismatch')
    ends = price['ends']
    require(set(ends) == set(arms) and price['contrasts'] == {pair: transition(ends, pair, PRICED) for pair in pairs},
            'not frozen same-incumbent contrasts')
    require(all(contrast['delta_cycles'][method] == 0 for contrast in price['contrasts'].values()
                for method in ('stock', 'traffic')), 'nonflat default forecast')
    original = dict(regime(case), GA=2, PGR=case['pgr'], WGM=8, mapping=case['sum'], shift=case['shift'], SU=case['su'])
    for arm in arms:
        cell, trace, refused = apply_edit(original, parse_edit(OPS[arm]), graph)
        end = ends[arm]
        word = 1 | cell['SU'] << 16 | cell['shift'] << 24 | cell['mapping'] << 29
        count = effective_su(cell['SU'], cell['shift'], cell['K'], cell['DU'], cell['GSU'], cell['PGR'])
        verdict = correctness(cell)
        axes = [axis for axis in ('rows', 'cols') if verdict[axis[:-1].upper() + '_UNIFORM']]
        require(not refused and verdict['ACCUMULATION'] == 'single' and end['axes'] == axes and end['word'] == word
                and end['effective'] == count and end['grid'] == case['grid'] and
                end['closure'] == [edge for edge, _ in trace if not edge.startswith('op:')], 'packet/closure mismatch')
    require(ends['strict']['word'] == 1 and ends['remove']['word'] >> 16 & 255 == 0 and
            [ends[name]['word'] for name in ('on', 'strict')] == case['words'], 'wrong strict or removal arm')
    if proposal:
        require(guard(proposal, AXES[proposal], arch=original['arch'], packed=original['prepacked'],
                      literal_off=proposal in PACKED) and set(AXES[proposal]) <= set(ends[proposal]['axes']),
                'unprotected requirement')
    if case['sum'] == 1 and case['K'] % original['DU'] == 0:
        return e1_start_count(original)
    return None


def regrade(row, comparison, *, both=False, second=False):
    """Use first labels for S8. Only the two-pass sensitivity can read the second magnitudes."""
    require(not second or both, 'no replacement of primary measurements')
    require(all(row[key] == comparison[key] for key in ('id', 'uid', 'cohort')) and
            row['deltas'].keys() == comparison['deltas'].keys(), 'different repeat population')
    labels = {}
    for pair, label in row['deltas'].items():
        check = comparison['deltas'][pair]
        require((label['log_ratio'], label['floor'], label['resolved']) ==
                (check['first'], check['first_floor'], check['released_s93']), 'primary drift')
        side = 'second' if second else 'first'
        labels[pair] = dict(label, log_ratio=check[side], floor=check[side + '_floor'],
                            resolved=check['both' if both else 'full_s93'])
    return dict(row, deltas=labels, null_median=comparison['second_null_median'] if second else row['null_median'])


def contrast(rows, prices, pair):
    values = [row['deltas'][pair]['log_ratio'] for row in rows]
    estimates = [prices[row['id']]['contrasts'][pair] for row in rows]
    return dict(n=len(rows), observed_median_log=median(values),
                predicted_median_log={method: median(entry['log_ratio'][method] for entry in estimates)
                                      for method in PRICED},
                predicted_median_cycles={method: median(entry['delta_cycles'][method] for entry in estimates)
                                         for method in PRICED})


def report(rows, prices, confirmation, arm, trigger):
    pairs = [trigger + '/on', arm + '/' + trigger, arm + '/on']
    direct = score.recover(rows, arm, trigger)
    repeat = score.recover([regrade(row, confirmation[row['id']]) for row in rows], arm, trigger)
    passes = []
    for second in (False, True):
        graded = [regrade(row, confirmation[row['id']], both=True, second=second) for row in rows]
        cases = score.recover(graded, arm, trigger)['cases']
        passes.append({case['id'] for case in cases if case['strict_check']})
    losses = {case['id'] for case in direct['cases']}
    triggered = [row for row in rows if row['id'] in losses]
    return dict(assigned={pair: contrast(rows, prices, pair) for pair in pairs},
                losses={pair: contrast(triggered, prices, pair) for pair in pairs} if losses else None,
                released=direct, full=repeat, clean_in_both=sorted(passes[0] & passes[1]))


def replay():
    frozen = parse(verified(RULE, FROZEN))
    graph = parse(verified(GRAPH, BASE))
    items = forecast()
    rows, original = score.results()
    comparisons, repeat = confirm_score.results()
    for path, data in [(score.MEASUREMENTS, json_lines(rows)), (score.SCORES, encode(original)),
                       (confirm_score.ROWS, json_lines(comparisons)), (confirm_score.SUMMARY, encode(repeat))]:
        require(verified(path, BASE) == data, 'score replay mismatch: ' + path.name)
    confirmation = unique((row['id'], row) for row in comparisons)
    require(list(items) == list(confirmation) == [row['id'] for row in rows] and
            all(len({case[name] for case, _, _ in items.values()}) == 264 for name in ('code', 'body')),
            'incomplete or overlapping panel')
    prices = {key: entry[1] for key, entry in items.items()}
    caps = {}
    for row in rows:
        key = row['id']
        case, price, _ = items[key]
        require(row['proposal'] == price['proposal'] and row['uid'] == case['uid'], 'wrong proposal')
        cap = bind(case, price, graph)
        if cap:
            caps[key] = cap
    active = [row for row in rows if row['cohort'] != 'control']
    require(Counter(row['proposal'] for row in active) ==
            {rule['proposal']: rule['n'] for rule in frozen['recovery_patterns']}, 'allocation changed')
    require(not original['primary']['passed'] and not any(
        stats['methods'][method]['gain']['s94_ids'] for source in (original, repeat)
        for stats in source['active'].values() for method in PRICED), 'revisit performance qualification')
    groups = {arm: [row for row in active if row['proposal'] == arm] for arm in (*REPLACEMENTS, 'strip')}
    results = {arm: report(group, prices, confirmation, arm, 'strict') for arm, group in groups.items()}
    results['panel_ablation'] = report(groups['strip'], prices, confirmation, 'panel', 'strict')
    results['cap8_vs_col'] = report(groups['cap8'], prices, confirmation, 'cap8', 'col')
    require(all(result['released'] == original['recovery'][name] for name, result in results.items()),
            'recovery population mismatch')
    require(score.recover([regrade(row, confirmation[row['id']]) for row in active]) == repeat['recovery'],
            'confirmation mismatch')
    controls = [row for row in rows if row['cohort'] == 'control']
    require(all(not row['proposal'] for row in controls), 'control received a recovery proposal')
    cost = {}
    for arm in PACKED:
        packed = [item for item in original['prepared_cost'] if item['arm'] == arm]
        require({item['id'] for item in packed} == {row['id'] for row in groups['strip']}, 'wrong packed cases')
        gaps = [item['gap_bytes'] for item in packed]
        cost[arm] = dict(extra_a_bytes_min_median_max=[min(gaps), median(gaps), max(gaps)],
                         extra_instructions=sorted({item['added_instructions'] for item in packed}),
                         linked_bytes_ex_padding=sorted({item['linked_extent_delta'] for item in packed}),
                         packing_in_event=False, packing_cycles=None, extra_launches_in_event=0)
    contrasts = {pair: contrast(active, prices, pair) for pair in ('strict/on', 'remove/on', 'remove/strict')}
    changed = sum(prices[row['id']]['ends']['remove']['word'] != 1 for row in active)
    details = dict(forecast_commit=FROZEN, contract_commit=repeat['contract_commit'], input_commit=BASE,
                   controls=contrast(controls, prices, 'strict/on'), contrasts=contrasts,
                   active_remove_word_not_strict=changed, conditional_host_su=caps,
                   cap8_matches=[row['id'] for row in groups['cap8'] if caps.get(row['id']) == 8],
                   recovery=results, prepared=cost, primary=original['primary'], gates=original['primary_gates'],
                   release=original['release'], receipts=[original['receipts'], repeat['receipts']['sha256']],
                   scores=[sha(encode(source)) for source in (original, repeat)],
                   sha256=frozen['evidence'], measurements=original['measurements'], comparisons=repeat['comparisons'])
    return details, frozen


def rule(arm, result, costs):
    replacement = arm in REPLACEMENTS
    conditions = dict(col='dense, shipped WG1 driver; re-aim to WG0, retain requested SU and shift',
                      row='dense, shipped WG0 driver; re-aim to WG1, retain requested SU and shift',
                      cap8='WG1 driver, eight N tiles, min(SU_eff, M tiles) > 8; no cap-2 transfer',
                      strip='prepacked A; see packed_guard; PanelPitchA alone is the paired ablation',
                      panel='prepacked A; see packed_guard; ablation only')

    def outcome(status):
        return {key: value for key, value in result[status].items() if key != 'cases'}

    direct = arm + '/strict'
    return dict(proposal=arm, trigger=OPS['strict'], compensation=OPS[arm], replaces_trigger=replacement,
                requirement=AXES[arm], keeps_stagger_off=not replacement, regime=conditions[arm],
                costs=costs[arm] if not replacement else dict(extra_instructions=0, extra_bytes=0, extra_launches=0),
                contrasts={key: result['assigned'][key] for key in (direct, arm + '/on')},
                released=outcome('released'), full=outcome('full'), clean_in_both=result['clean_in_both'],
                evidence_status='archived measured; not a price', enable=False)


def edits(details, frozen):
    recovery = details['recovery']
    rules = [rule(arm, recovery[arm if arm != 'panel' else 'panel_ablation'], details['prepared'])
             for arm in AXES]
    conditional = details['conditional_host_su']
    passed = [case['id'] for case in recovery['col']['full']['cases'] if case['strict_check']]
    column = dict(requires='single, nonpersistent, one summation index, K divisible by DepthU, no A2A, GSU=1, '
                           'shipped WG1, no overrides',
                  operation='if ceil_pow2(starts_shipped) < starts_column and starts_shipped >= 2: '
                            'set SU to ceil_pow2(starts_shipped) before forcing WG0',
                  evidence='conditional_host_su by id; not observed host packing',
                  changed_full_passes={key: conditional[key] for key in passed if key in conditional},
                  changed_clean_both=[key for key in recovery['col']['clean_in_both'] if key in conditional],
                  require_same_serialized_word=True, unmatched_host_delta=None)
    common = dict(session='codex-cpu11', nodes=frozen['nodes'], edges=frozen['edges'],
                  edit_ops=[OPS[tag] for tag in ('strict', 'remove', *AXES)], enable=False, new_weight=None)
    measured = dict(**common, regime=frozen['regime'], recovery_patterns=rules, column_word_guard=column,
                    packed_guard=dict(layout_A='T', M_and_N_full_tiles=True, K_multiple_of=[2048, 'DepthU'],
                                      PGR=2, GRVW=8, direct_A=False, gap_bytes=256,
                                      stride='(2 * DepthU << shift) == 256; (2 * DepthU * MT0) % 4096 == 0',
                                      prepacked=True, end_to_end_delta=None),
                    guards=['Strict clamps SU, mapping and shift; literal removal sets only SU=0.',
                            'Single-axis alternatives replace strict on the original, never compose after removal.',
                            'Forced column word only. Refuse inferred host launches when keep-start-count may cap SU.',
                            'No WGM-only recovery, layout without packing, split, stale or substituted kernel.'],
                    predicted_delta=dict(path='Same body: K_START_SPREAD or TILE_PHASE_SPREAD/ROW_CHUNK_SPAN -> '
                                              'reuse, L2 and lower service -> Origami(after) - Origami(before)',
                                         stock_cycles=0, traffic_cycles=0, serial_l2='frozen diagnostic only',
                                         fields='recovery_patterns[].contrasts: medians across assigned bodies'),
                    measured_delta=dict(units='ln(after/before) latency, negative faster. Full confirms first only.',
                                        contrasts=details['contrasts'], primary=details['primary'],
                                        cap8_vs_col={key: recovery['cap8_vs_col'][key] for key in ('assigned', 'full')},
                                        s94_ids=[]),
                    evidence=dict(path=str(DETAIL.relative_to(ROOT)), sha256=sha(encode(details)),
                                  forecast=FROZEN, source='tools/cpu11/patterns.py:replay,report',
                                  rows=str(ARCHIVE.relative_to(ROOT)) + '/{predictions,measurements,confirm/comparisons}.jsonl'))
    target = parse(TARGET.read_bytes())
    prior = TARGET.with_name('codex-gfx1201-10-gfx1260.json')
    require(target['predicted_delta'] is target['measured_delta'] is None and not target['enable'] and
            target['evidence']['sha256'] == sha(MOCK.read_bytes()), 'unverified target price or mock')
    refused = dict(**common, regime=dict(arch='gfx1260', scope='CPU compiler target, no launch'),
                   predicted_delta=None, measured_delta=None, reason=target['reason'],
                   refuse=parse(verified(prior, BASE))['refuse'] + ['gfx1201 evidence transfer', 'unpriced packing'],
                   recovery_patterns=[dict(trigger=entry['trigger'], compensation=entry['compensation'],
                                           requirement=entry['requirement'], replaces_trigger=entry['replaces_trigger'],
                                           evidence_status='refused', enable=False) for entry in rules],
                   evidence={str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in (TARGET, prior, MOCK)})
    return measured, refused


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--check', action='store_true')
    args = parser.parse_args()
    details, frozen = replay()
    measured, refused = edits(details, frozen)
    for path, result in [(DETAIL, details), (EDIT, measured), (REFUSED, refused)]:
        publish(path, encode(result), args.write)


if __name__ == '__main__':
    main()
