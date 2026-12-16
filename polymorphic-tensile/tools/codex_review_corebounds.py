#!/usr/bin/env python3
"""Usage: codex_review_corebounds.py 33466f469a0 11692bb7c61 — fixed RDNA path bounds, no fitting."""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import json
from math import expm1, inf, isfinite, log, log1p

from codex_review_common import cohort, locked
from codex_review_corefolds import cell_of, load
from codex_review_corev3 import FLOOR, identifiers, keyed, strict_json, unique
from codex_review_folds import indexed, role
from codex_review_graphrows import Snapshot, audit
from codex_review_queue import require


def features(state):
    def imbalance(field):
        channels = state['C']
        spread = min(channels, max(1, state[field]))
        return (channels / spread - 1) / (channels - 1) if channels > 1 else 0.

    weight = state['w_A']
    terms = [weight * imbalance(key) + (1 - weight) * imbalance(key + '_B') for key in ('D_g', 'D_l')]
    terms.append(state['reuse_excess'])
    require(all(isfinite(entry) and entry >= 0 for entry in terms), terms)
    return terms


def envelope(before, after):
    low, high = 0., 0.
    for old, new in zip(before, after, strict=True):
        if old == new:
            continue
        if old == 0:
            high = inf
        elif new == 0:
            low = -inf
        else:
            limit = log(new / old)
            low += min(0., limit)
            high += max(0., limit)
    return low, high


def alias(state, cell):
    return (state['S_stagger'] >= 2 and state['rho'] < .5 and
            cell['K'] * state['regime']['bpe'] in (16384, 32768))


def assess(model, row, name):
    cell = cell_of(row, False)
    require(not row['base_edit'] and cell['arch'] == 'gfx1201', name)
    result = model.predict(cell, model.parse_edit(row['edit']), model.load_constants(None))
    edited = result['edited']
    require(not result['refusals'] and all(item.get('prepacked', True) for item in (cell, edited)), name)
    left, right = (model.mechanism_state(item) for item in (cell, edited))
    require(all(left[key] == right[key] for key in ('C', 'rho', 'g', 'iters_per_wg', 'w_A')), name)
    if alias(left, cell) != alias(right, edited):
        return None
    before, after = features(left), features(right)
    lower, upper = envelope(before, after)
    require(lower - 1e-10 <= log1p(result['delta_pct'] / 100) <= upper + 1e-10, name)
    return 100 * expm1(lower), 100 * expm1(upper), before, after


def check(core, peer):
    observed = audit(peer)
    rows = indexed(peer, 'measurements', 'study cell edit')
    records = locked(peer, cohort(core, peer, rows, observed), rows, observed)
    summary = defaultdict(Counter)
    missed = defaultdict(list)
    overrides = Counter()
    with load(core) as model:
        require(model.CONCURRENCY == 'window', 'not the resident-window model')
        for name, entry in records.items():
            family = rows[name]['case']
            if family == 'stream':
                continue
            band = assess(model, entry, name)
            if band is None:
                summary[family]['changed alias: no bound'] += 1
                continue
            lower, upper, before, after = band
            actual = observed[name]
            error = max(lower - actual, actual - upper, 0.)
            tolerance = float(rows[name]['noise_pct'])
            fixed = lower == upper
            category = 'zero' if fixed else 'cannot win' if lower == 0 else 'cannot lose' if upper == 0 else 'mixed'
            summary[family].update(n=1, impossible_1pp=error > 1 + 1e-7, outside_source=error > tolerance + 1e-7,
                                   fixed_miss_1pp=fixed and error > 1 + 1e-7)
            summary[family][category] += 1
            if error > 1 + 1e-7:
                overrides[role(rows[name])] += 1
                missed[family].append((entry['mid'], name, round(actual, 4), round(lower, 4), round(upper, 4),
                                       tuple(round(term, 6) for term in before + after)))
    for family, counts in sorted(summary.items()):
        print(family, dict(counts))
        print('first two incompatible:', missed[family][:2])
    print('incompatible by role', dict(overrides))


def pressure(cell, state):
    def operand(length, count):
        channels = state['C']
        spread = max(1, min(channels, count))
        return Fraction(length * (channels - spread), spread * (channels - 1))

    width, height = cell['N'], cell['M']
    require(state['C'] > 1 and state['w_A'] == height / (height + width), cell)
    values = [(operand(height, state[field]) + operand(width, state[field + '_B'])) / (height + width)
              for field in ('D_g', 'D_l')] + [state['reuse_excess']]
    require(all(abs(approx - exact) < 1e-12 for approx, exact in zip(features(state), values, strict=True)), cell)
    return values


def guards(cell, state):
    require(state['rho'] > 0, cell)
    pack = not cell.get('prepacked', True) and cell.get('layoutA') in ('PanelPitchA', 'StripA')
    return (cell['arch'], cell['M'], cell['N'], cell['K'], cell['batch'], state['rho'], state['C'],
            state['iters_per_wg'], state['g'], state['regime']['t_est_us'], alias(state, cell),
            state['regime']['a_bytes'] if pack else 0)


def bounded_percentages(before, after, state, limits):
    roof = Fraction(state['rho']) / Fraction(str(limits['rho0'][0]))
    phase = Fraction(limits['I0'][1])
    scale = phase / (phase + state['iters_per_wg'])
    maximum = (scale * Fraction(limits['kappa_camp'][1]), Fraction(limits['kappa_local'][1]),
               Fraction(limits['kappa_reuse'][1]))
    lo4 = hi4 = Fraction(1)
    for start, finish, cap in zip(before, after, maximum, strict=True):
        prior = 1 + (roof * (1 + cap * Fraction(start))) ** 4
        target = 1 + (roof * (1 + cap * Fraction(finish))) ** 4
        quotient = target / prior
        lo4 *= min(1, quotient)
        hi4 *= max(1, quotient)
    return 100 * (float(lo4) ** .25 - 1), 100 * (float(hi4) ** .25 - 1)


def catalogue(core, peer, bounded=False):
    proof = json.loads(peer.text('graph/edits/codex-graph-zeros.json'), object_pairs_hook=unique)
    require(proof['peer_revision'] == core.rev, 'wrong target revision')
    active = keyed(proof['cells'], 'mid')
    report = strict_json(core, 'structural_zeros')
    reported = keyed(report['rows'], 'mid')
    graph = json.loads(core.text('graph/graph-v2.json'), object_pairs_hook=unique)
    links = keyed(graph['edges'], 'id')
    counts, grades, misses, challenged = Counter(), Counter(), Counter(), defaultdict(list)
    if bounded:
        envelope_record = proof['pressure_envelope']
        limits = envelope_record['bounds']
        coefficients = json.loads(core.text('graph/constants-v2.json'), object_pairs_hook=unique)['constants']
        require(limits == {name: coefficients[name]['bounds'] for name in
                ('rho0', 'I0', 'kappa_camp', 'kappa_local', 'kappa_reuse')}, 'bounds')
        require(all(limits[name][0] == 0 for name in limits if name.startswith('kappa_')), 'origin')
        conflicts = keyed(envelope_record['conflicts'], 'mid')
        prices = identifiers(core, 'eval/predictions')
        roles = Counter()
    rows = [row for row in identifiers(core, 'measurements').values() if row['arch'] == 'gfx1201'
            and row['valid'] == 'yes' and not row['exclude']]
    require(len(rows) == proof['checked'] == 832, 'RDNA population')
    with load(core) as model:
        require(model.SMAX_P == 4, 'smooth exponent')
        for row in rows:
            mid = row['mid']
            base, _, refused = model.apply_edit(cell_of(row, False), model.parse_edit(row['base_edit']))
            edited, _, errors = model.apply_edit(base, model.parse_edit(row['edit']))
            require(not refused and not errors, mid)
            left, right = [model.mechanism_state(cell) for cell in (base, edited)]
            value = float(row['meas_pct'])
            floor = max(1., float(row['noise_pct'] or 0))
            if guards(base, left) != guards(edited, right):
                require((mid,) not in reported, mid)
                misses['not bounded'] += 1
                continue
            before, after = pressure(base, left), pressure(edited, right)
            lower, upper = envelope(before, after)
            low, high = 100 * expm1(lower), 100 * expm1(upper)
            if bounded:
                tight = bounded_percentages(before, after, left, limits)
                require(low - 1e-10 <= tight[0] <= tight[1] <= high + 1e-10, mid)
                low, high = tight
                for field, estimate in prices[mid].items():
                    if field.startswith(('loco_', 'loso_', 'in_sample_')) and field.endswith('_pct') and estimate:
                        require(low - .000500001 <= float(estimate) <= high + .000500001, (mid, field))
                        grades['verified prices'] += 1
            misses['bounded'] += 1
            fixed = low == high
            excess = max(low - value, value - high)
            if excess > floor:
                bucket = 'zero' if fixed else 'incompatible'
                misses[bucket] += 1
                if not fixed:
                    misses['sign'] += low == 0 and value < 0 or high == 0 and value > 0
                    misses['recorded'] += bool(row['noise_pct']) and row['noise_kind'].startswith(FLOOR)
                    challenged[row['case']].append((mid, round(value, 4), round(low, 4), round(high, 4), floor))
                    if bounded:
                        conflict = conflicts.pop((mid,))
                        reason = 'sign' if low == 0 and value < 0 or high == 0 and value > 0 else 'magnitude'
                        roles[reason, row['edit_id']] += 1
                        require(abs(conflict['limits_pct'][0] - low) <= 5.1e-9 and
                                abs(conflict['limits_pct'][1] - high) <= 5.1e-9 and
                                abs(conflict['gap_pp'] - excess) <= 5.1e-9, mid)
                        require(conflict['reason'] == reason and conflict['threshold_pp'] == floor
                                and conflict['measured_pct'] == value and conflict['evidence'] == row['source']
                                and conflict['base_edit'] == row['base_edit'] and conflict['ops'] == row['edit'].split(';')
                                and conflict['predicted_pct'] == float(prices[mid]['loco_structure_pct']), mid)
            require(fixed == ((mid,) in reported), mid)
            if not fixed:
                continue
            witness = reported.pop((mid,))
            start, finish = [list(model.final_action(item)) for item in (base, edited)]
            require(witness['base_action'] == start and witness['edit_action'] == finish, mid)
            start[3] = finish[3] = None
            different = [index for index, (old, new) in enumerate(zip(start, finish, strict=True)) if old != new]
            kind = ('identity' if not different else 'unpriced_feature' if different == [11] else
                    'active_actionable' if abs(value) > floor else 'active')
            require(kind == witness['class'] and witness['meas_pct'] == value, mid)
            counts[kind] += 1
            if abs(value) > floor:
                misses[kind] += 1
            if kind != 'active_actionable':
                continue
            item = active.pop((mid,))
            require(item['measured_pct'] == value and item['predicted_pct'] == 0 and item['threshold_pp'] == floor
                    and item['problem'] == row['problem_key'] and item['pin'] == row['solution']
                    and item['ops'] == row['edit'].split(';') and item['evidence'] == row['source'], mid)
            require({links[key,][field] for key in item['edge_ids'] for field in ('source', 'target')}
                    == set(item['node_ids']), mid)
            has_floor = bool(row['noise_pct']) and row['noise_kind'].startswith(FLOOR)
            require(item['measured_floor'] == has_floor, mid)
            grades['recorded floor'] += has_floor
            grades['unchanged singleton'] += left['S_stagger'] == right['S_stagger'] == 1
            grades['missing label'] += not row['solution']
    require(not reported and not active and counts == proof['proved'], counts)
    if bounded:
        require(not conflicts and envelope_record['bounded'] == misses['bounded'] and
                envelope_record['nonzero'] == misses['bounded'] - sum(counts.values()), 'envelope roster')
        print('bounded conflicts', dict(roles))
    print('proved', dict(counts), 'actionable', dict(grades))
    print('envelopes', dict(misses))
    for family, entries in sorted(challenged.items()):
        print('incompatible', family, len(entries), entries)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('core')
    parser.add_argument('peer')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--catalogue', action='store_true', help='audit structural-zero records against the peer proof')
    mode.add_argument('--bounded', action='store_true', help='also verify finite coefficient bounds')
    args = parser.parse_args()
    if args.catalogue or args.bounded:
        catalogue(Snapshot(args.core), Snapshot(args.peer), args.bounded)
    else:
        check(Snapshot(args.core), Snapshot(args.peer))
