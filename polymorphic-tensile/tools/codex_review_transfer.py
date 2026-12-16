#!/usr/bin/env python3
"""Usage: codex_review_transfer.py REV R51 R57/square. Replay the 179 external contrasts and 15 device checks."""

import argparse
from collections import Counter, defaultdict
from math import expm1, isfinite, log1p
from pathlib import Path
from statistics import mean, median

from codex_review_cap import EVENT, RUNS, process
from codex_review_e1raw import pin_of, planned
from codex_review_external import BASE, PEER, PEER_ARMS, external, summary
from codex_review_graphrows import Snapshot, delta, exact, positive
from codex_review_phase3 import keyed
from codex_review_queue import require
from codex_review_ring import CASES, contrast, panel, replay
from col_ring.panel import PINS


ROOT = 'graph/codex/external-'
SLOTS = dict(native='A', column='C', cap='C', ring='R', transpose='R')
E1 = {('column', 'native'): 'col_vs_off_pct', ('cap', 'native'): 'e1_vs_off_pct',
      ('cap', 'column'): 'e1_vs_col_pct'}
S0 = {'2', '5', '8', '9', '10'}


def lag(prices, state):
    rows, columns, depth, height, width, step, word, destination, mapping, shift = prices
    across, bands, loops = rows // height, columns // width, depth // step
    span = min(8, bands)
    starts = 32
    while starts << shift > loops:
        starts //= 2
        require(starts, 'single-loop clamp not in these workloads')
    if state == 'clamp':
        starts = 1
    if state in ('cap', 'transpose') and mapping:
        starts = min(starts, span)
    issues = []
    for serial in range(across * bands):
        band, offset = divmod(serial, across * span)
        vertical, horizontal = divmod(offset, span)
        if state == 'transpose':
            vertical, horizontal = vertical - vertical % span + horizontal, vertical % span
        horizontal += span * band
        driver = horizontal if state == 'native' and mapping else vertical
        issues.append((vertical, horizontal, (driver % starts) << shift))
    require(len({pair[:2] for pair in issues}) == across * bands, 'invalid order')
    if state != 'native':
        require(len({(row, start) for row, _, start in issues}) == across, 'not column uniform')
    def pair_probability(residues):
        return sum(count * (count - 1) for count in Counter(residues).values()) / len(residues) / (len(residues) - 1)
    extra, total, collision = 0, rows * columns * destination, []
    for axis, tile in enumerate((height, width)):
        classes = [((item[axis] * tile * depth + item[2] * step) * word // 256) % 16 for item in issues]
        local = []
        for position in range(0, len(issues), 64):
            local.append(pair_probability(classes[position:position + 64]))
            phases = defaultdict(set)
            for item in issues[position:position + 64]:
                phases[item[axis]].add(item[2])
            for offsets in phases.values():
                ordered = sorted(offsets)
                largest = max((ordered[index] - ordered[index - 1]) % loops for index in range(len(ordered)))
                extra += 0 if len(ordered) == 1 else (loops - largest) * tile * word * step
                total += tile * word * depth
        collision.append((mean(local), pair_probability(classes)))
    return log1p(extra / total), collision


def rates(rows, columns, depth, pin, instructions):
    if pin == 10614:
        height, width, step = 64, 256, 32
    else:
        height, width, step = PINS[pin].height, PINS[pin].width, PINS[pin].depth
    left, destination = (1, 4) if step == 128 else (2, 2)
    shape = rows, columns, depth, height, width, step, left, destination, int(pin != 10475), 2 if step == 32 else 1
    native, prior = lag(shape, 'native')
    result = dict(native=0.)
    for method in ('clamp', 'column', 'cap', 'transpose'):
        if method == 'transpose' and not instructions:
            continue
        cost, terms = lag(shape, method)
        penalty = 0
        for extent, current, base in zip((rows, columns), terms, prior, strict=True):
            penalty += extent * max(0, current[0] - base[0], current[1] - base[1])
        result[method] = cost - native + .5 * penalty / (rows + columns)
        if method == 'transpose':
            result[method] += log1p(4 * step / (instructions * depth))
    if instructions:
        prefetch = 1 if width == 256 else 2
        result['ring'] = result['column'] + log1p(-7 / instructions * (1 - prefetch * step / depth))
    return result


def structural(table):
    arms = defaultdict(list)
    for row in table:
        if row['panel'] != 'p3':
            arms[row['panel'], row['cell']].append(row)
    require(len(arms) == 29, 'structural coverage')
    events = planned()
    for (kind, name), frame in arms.items():
        if kind == 'e1':
            case = events[name]
            pin, rows, columns, depth = pin_of(case), case['M'], case['N'], case['K']
        else:
            pin, _, rows, columns, depth, _ = CASES[name]
        prices = rates(rows, columns, depth, pin, None if kind == 'e1' else PINS[pin].instructions)
        allowed = {'ring': ('clamp', 'column', 'ring'), 'square': ('clamp', 'column', 'cap', 'transpose'),
                   'e1': ('clamp', 'column', 'cap')}[kind]
        for row in frame:
            exact(row, pin=pin, proposal=min(allowed, key=prices.get))
            near(row, predicted_pct=100 * expm1(prices[row['option']] - prices[row['reference']]))
    unseen = rates(24576, 512, 8192, 10555, 94)
    require(min(('column', 'clamp', 'cap', 'transpose'), key=unseen.get) == 'cap', 'unseen forecast')
    equiv = [rates(height, 512, 8192, 10555, 94) for height in (8192, 28672)]
    require(equiv[0] == equiv[1] == unseen, 'same normalized complete cohorts')
    print('87 RDNA forecasts and choices match; identical costs at M8192/24576/28672',
          {name: round(100 * expm1(cost), 6) for name, cost in unseen.items()})


def near(actual, **values):
    for name, value in values.items():
        number = float(actual[name])
        require(isfinite(number) and abs(number - value) < 5.1e-9, (name, number, value))


def packet_rows(archive, table, ring, square):
    counter = Counter()
    for label, folder in [('ring', ring), ('square', square)]:
        images, cells = panel(folder, archive.rev, label == 'square')
        for name, cell in cells.items():
            pin = CASES[name][0]
            _, blocks = replay(folder, name, images[pin], cell, label == 'square')
            null = contrast(blocks, 'NA')[5]
            panel_rows = [row for row in table if row['panel'] == label and row['cell'] == name]
            require(len(panel_rows) == 3, (label, name))
            for row in panel_rows:
                pair = SLOTS[row['option']] + SLOTS[row['reference']]
                stats = contrast(blocks, pair)
                reference = median(slot[1] for block in blocks for slot in block if slot[0] == pair[1])
                exact(row, pin=pin, actual_grid=row['grid'], scope='noisy' if null > 1 else 'matched',
                      noise_kind='null SD')
                near(row, observed_pct=stats[0], noise_pct=null, reference_us=reference, arm_sd_pp=stats[5])
                path, line = row['evidence'].split(':')
                require(archive.text(path).splitlines()[int(line) - 1].strip() == f'"{name}": {{', row['evidence'])
                counter[label] += 1
    require(counter == {'ring': 30, 'square': 27}, 'packet roster')


def panels(table):
    records, _ = external(Snapshot('028303af342'))
    production = {(arch, cell, PEER_ARMS[arm]): row for row in records for arch, cell, arm in [row['key']]}
    events = planned()
    run_rows = EVENT.csv(RUNS)
    for row in table:
        if row['panel'] == 'p3':
            record = production.pop((row['arch'], row['cell'], row['option']))
            exact(row, scope='matched' if record['match'] else 'intent')
            near(row, observed_pct=record['actual'], predicted_pct=record['peer'], noise_pct=record['guard'])
            raw = list(Snapshot(BASE).lines(row['evidence']))
            require(len(raw) == 1 + (row['reference'] == 'queue'), 'P3 evidence count')
            for item in raw:
                exact(item, cell=row['cell'], solution=row['pin'], edit_final=row['actual_grid'])
            near(row, reference_us=positive(raw[0]['edit_mean_us' if len(raw) == 2 else 'inc_mean_us']))
        if row['panel'] == 'e1':
            cell = events[row['cell']]
            first = min(line for line, item in run_rows.items() if item['cell'] == row['cell'])
            reduced = process(cell, first)
            exact(row, pin=pin_of(cell), actual_grid=row['grid'],
                  scope='diagnostic' if cell['word_col'] != cell['word_e1'] else 'control')
            near(row, observed_pct=reduced[E1[row['option'], row['reference']]], noise_pct=reduced['tol_pct'])
    require(not production, 'incomplete P3')


def devices(archive, scored, table):
    rows = list(scored.csv(ROOT + 'device.csv').values())
    require(len(keyed(rows, 'cell', 'option')) == 15, 'device count')
    observations, forecasts = [], []
    timed = keyed(list(archive.csv('data/feature_enable_p3_measured_gfx950.csv').values()), 'cell', 'arm')
    for row in rows:
        calls = list(archive.lines(row['evidence']))
        host, = [entry for entry in table if entry['forecast_line'] == row['forecast_line']]
        exact(host, arch='gfx950', cell=row['cell'], option=row['option'], predicted_pct=row['predicted_pct'])
        arm, = [name for name, option in PEER_ARMS.items() if option == row['option']]
        require(row['cell'] in S0 and len(calls) == 8, 'device frame')
        sides = []
        for role in ('inc', arm):
            group = [item for item in calls if item['arm'] == role]
            require(len(keyed(group, 'round', 'pos')) == 4 and len({item['index'] for item in group}) == 1,
                    'call roster')
            for item in group:
                exact(item, cell=row['cell'], n_hot=500)
                if role == arm:
                    exact(item, uid=timed[row['cell'], arm]['edit_uid'], wgs=host['actual_grid'])
            sides.append(mean(positive(item['dev_mean_us']) for item in group))
        before, after = sides
        price = float(row['predicted_pct'])
        near(row, observed_us=after - before, predicted_us=price * before / 100, reference_us=before,
             observed_pct=delta(after, before))
        forecasts.append(price)
        observations.append(delta(after, before))
    device = summary(observations, forecasts, [1.] * 15)
    print('device', device['n'], 'rho', round(device['spearman'], 6), 'median abs log', round(device['med_abs_log'], 6),
          'within 1pp', device['pp_hits'])


def reliability(rows):
    groups = defaultdict(list)
    for row in rows:
        key = row['arch'], row['cell'], row['pin']
        value, price, noise = [float(row[field]) for field in ('observed_pct', 'predicted_pct', 'noise_pct')]
        error = abs(log1p(value / 100) - log1p(price / 100))
        zero = abs(log1p(value / 100))
        for category in ('all', row['arch'], row['scope'], 'zero price' if price == 0 else 'nonzero price'):
            groups[category].append((key, error, zero, abs(value - price) <= noise, abs(value) <= noise))
    require(len(groups['all']) == 105 and len(groups['noisy']) == 22, 'primary composition')
    for label, observations in sorted(groups.items()):
        cells = defaultdict(list)
        hit = Counter()
        for key, model, zero, inside, baseline in observations:
            cells[key].append((model, zero))
            hit[inside, baseline] += 1
        pairs = [(median(item[0] for item in cell), median(item[1] for item in cell)) for cell in cells.values()]
        print('transfer', label, len(observations), len(pairs), 'cell medians',
              round(median(pair[0] for pair in pairs), 6), round(median(pair[1] for pair in pairs), 6),
              'both/model/zero/neither', hit[True, True], hit[True, False], hit[False, True], hit[False, False])


def cards(scored, table, breakdown=False):
    results = defaultdict(list)
    records = keyed(list(scored.csv(ROOT + 'scores.csv').values()), 'panel')
    extended = not scored.rev.startswith('b5ee25c5b37')
    for row in table:
        primary = row['scope'] in ('matched', 'noisy') and row['reference'] in ('native', 'incumbent')
        price, measured, noise = [float(row[key]) for key in ('predicted_pct', 'observed_pct', 'noise_pct')]
        error = abs(price - measured)
        require(abs(error - float(row['error_pp'])) <= 1.51e-8, 'absolute error')
        exact(row, primary=primary, within_floor=error <= noise, within_1pp=error <= 1.)
        if primary:
            results['external primary'].append(row)
            if extended and row['panel'] == 'p3':
                results['p3:all_matched/incumbent'].append(row)
        group = row['panel'] + ':' + row['option'] + '/' + row['reference']
        if row['scope'] not in ('control', 'intent'):
            results[group].append(row)
        if row['panel'] in ('ring', 'square') and row['scope'] == 'matched':
            results[group + ':null_sd_le_1'].append(row)
        if row['option'] == 'steal_increment':
            results[group + ':all_grids'].append(row)
        if primary and row['arch'] == 'gfx950' and row['cell'] in S0:
            results['p3:gfx950:S0'].append(row)
    require(len(records) == len(results) == 22 + extended, 'scorecard count')
    for name, slots in results.items():
        values, prices, floors = [[float(slot[key]) for slot in slots]
                                  for key in ('observed_pct', 'predicted_pct', 'noise_pct')]
        stats = summary(values, prices, floors)
        reference = summary(values, [0.] * len(slots), floors)
        card = records.pop((name,))
        exact(card, n=len(slots), noisy=sum(slot['scope'] == 'noisy' for slot in slots),
              same_sign=sum(price * value > 0 for price, value in zip(prices, values, strict=True)),
                  zero_prices=prices.count(0))
        near(card, rho=stats['spearman'], med_abs_log=stats['med_abs_log'], within_noise=stats['within_one_floor'],
             within_1pp=stats['pp_hits'] / len(slots), zero_log=reference['med_abs_log'],
             zero_within_noise=reference['within_one_floor'])
        if name in ('external primary', 'square:cap/native', 'e1:cap/column', 'ring:ring/column'):
            print(name, len(slots), 'rho', card['rho'], 'abs log model/zero', card['med_abs_log'], card['zero_log'],
                  'floor hits', stats['hits'], reference['hits'], 'proposals', dict(Counter(slot['proposal'] for slot in slots)))
    if breakdown:
        reliability(results['external primary'])
    return len(results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('ring', type=Path)
    parser.add_argument('square', type=Path)
    parser.add_argument('--reliability', action='store_true', help='primary hit overlap and within-cell medians')
    args = parser.parse_args()
    scored, archive = Snapshot(args.revision), Snapshot(BASE)
    lock = Snapshot(PEER)
    path = ROOT + 'plan.csv'
    require(lock.text(path) == scored.text(path), 'changed forecast table')
    plan = dict(lock.csv(path))
    results = list(scored.csv(ROOT + 'results.csv').values())
    require(len(keyed(results, 'forecast_line')) == 179, 'match frame')
    for row in results:
        exact(row, **plan.pop(int(row['forecast_line'])))
    require(len(plan) == 4 and all(row['arch'] == 'gfx942' and row['cell'] == '20' for row in plan.values()),
            'untimed plan coverage')
    packet_rows(archive, results, args.ring, args.square)
    structural(results)
    panels(results)
    devices(archive, scored, results)
    count = cards(scored, results, args.reliability)
    print('matched 183 forecasts, 179 results,', count, 'scorecards and 15 device contrasts')


if __name__ == '__main__':
    main()
