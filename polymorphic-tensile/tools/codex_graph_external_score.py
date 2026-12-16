#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_external_score.py [--check] (Git + CPU).

Join immutable price rows to merged evidence. Do not regenerate forecasts,
read timing-based proposals, update coefficients, or pool dependent ratios.
"""

import argparse
import json
import math
import subprocess
from collections import defaultdict
from functools import cache
from statistics import mean, median, stdev

from codex_graph_audit import records, text
from codex_graph_cap import INTERVALS, REVISION, RUNS, SUMMARY, replay
from codex_graph_evidence import OUT, ROOT, check, cite, groups, percent, publish, table
from codex_graph_external import BASE, FORECAST, FREEZE
from codex_graph_model import spearman
from codex_graph_p3 import ARMS
from col_ring.panel import CELLS, SCOPED, digest, schedule


PLAN = 'graph/codex/external-plan.csv'
SLOTS = {'native': 'A', 'column': 'C', 'cap': 'C', 'ring': 'R', 'transpose': 'R'}
S0 = ('2', '5', '8', '9', '10')


def validate_snapshot(path, local):
    committed = subprocess.check_output(['git', 'show', f'{BASE}:polymorphic-tensile/{path}'], cwd=ROOT)
    check(committed == local, f'not the merged {BASE} evidence: {path}')


@cache
def slots(panel, name):
    case = CELLS[name]
    square = panel == 'square'
    suffix = '_controls' if case.index in (10475, 10555) else ''
    path = f'data/codex_col_{panel}_gfx1201{suffix}.json'
    raw = text(BASE, path)
    document = json.loads(raw)
    images = document['manifest'][str(case.index)]['images']
    first = raw.splitlines().index(f'  "{name}": {{') + 1
    chunks = document['cells'][name]['chunks']
    check(len(chunks) == case.locks, 'unexpected lock count')
    blocks = defaultdict(lambda: defaultdict(list))
    for lock, chunk in enumerate(chunks):
        starts = [line for line in chunk if line.startswith('START ')]
        check(len(starts) == 1 and starts[0].split()[2:7] ==
              [name, case.pin.dtype, str(case.rows), str(case.columns), str(case.depth)], 'slot geometry')
        samples = [line.split() for line in chunk if line.startswith('SLOT ')]
        for fields, (block, position, arm) in zip(samples, schedule(lock), strict=True):
            packet = bytearray(case.packet(arm))
            if square and arm in 'CR':
                packet[6] = min(8, case.columns // case.pin.width)
            prefix = ['SLOT', block, position, arm, 2 if arm in 'CR' else 0, SCOPED[case.index],
                      case.pin.uid, case.pin.symbol, images[arm == 'R'], digest(packet),
                      int.from_bytes(packet[4:8], 'little'), case.groups, case.threads,
                      case.launches * (2 if square else 1)]
            check(fields[:-7] == list(map(str, prefix)), f'{name} slot identity or schedule')
            times = list(map(float, fields[-7:]))
            check(all(0 < value < math.inf for value in times), 'invalid event')
            blocks[block][arm].append(median(times))
    check(len(blocks) == 8 * case.locks and all(len(values) == 2 for block in blocks.values()
                                             for values in block.values()), 'missing mirror')
    return list(blocks.values()), f'{path}:{first}'


def contrast(blocks, option, reference):
    return [percent(mean(arms[option]), mean(arms[reference])) for arms in blocks]


def slot_effect(plan):
    blocks, source = slots(plan['panel'], plan['cell'])
    option, reference = SLOTS[plan['option']], SLOTS[plan['reference']]
    values = contrast(blocks, option, reference)
    floor = stdev(contrast(blocks, 'N', 'A'))
    base = median(value for arms in blocks for value in arms[reference])
    return dict(observed_pct=median(values), noise_pct=floor, noise_kind='null SD',
                arm_sd_pp=stdev(values), reference_us=base, actual_grid=CELLS[plan['cell']].groups,
                scope='noisy' if floor > 1 else 'matched', evidence=source)


def validate_arms(arms):
    check(arms.keys() == ARMS.keys() and len({row['edit_uid'] for row in arms.values()}) == 3, 'P3 identities')
    for arm, row in arms.items():
        check(row['inc_valid'] == row['edit_valid'] == 'pass' and row['identity_binding'] == 'compiled'
              and row['edit_uid'] and not row['slot_problems'] and not row['binding_problems'], 'unvalidated P3 run')
        check(all(row[key] == '1' for key in ('edit_launched_ok', 'edit_probe_ok', 'edit_summary_ok', 'edit_sk_ran',
                                            'edit_n_summaries')), 'incomplete launch proof')
        check(row['blocks'] == '6' and row['n_inc'] == row['n_edit'] == '12', 'P3 mirror coverage')
        check(row['edit_effective'] == ('StaticGrid' if arm == 'sk3' else 'DynamicWorkQueue')
              and row['edit_isDynamic'] == ('no' if arm == 'sk3' else 'yes'), 'assignment')
        check(all(0 < float(row[key]) < math.inf for key in ('inc_mean_us', 'edit_mean_us', 'guard_floor')),
              'nonpositive P3 clock or floor')
    check(arms['sk4']['edit_final'] == arms['sk4_ws']['edit_final'] and
          0 < float(arms['sk4_ws']['ws_vs_q_floor']) < math.inf, 'S/Q contrast')


def p3_events(arch):
    path = f'data/feature_enable_p3_measured_{arch}.csv'
    for source in (path, f'data/feature_enable_p3_frozen_{arch}.csv'):
        validate_snapshot(source, (ROOT / source).read_bytes())
    frames = groups([dict(row, _path=path, _line=line) for line, row in records(BASE, path).items()], 'cell')
    for (cell,), frame in frames.items():
        if not frame[0]['arm']:
            check((arch, cell) == ('gfx942', '20') and len(frame) == 1 and not frame[0]['meas_delta_mean'],
                  'unexpected missing timing')
            continue
        arms = {row['arm']: row for row in frame}
        check(len(frame) == len(arms), 'duplicated P3 arm')
        validate_arms(arms)
        for arm, row in arms.items():
            for option in ([ARMS[arm], 'steal_increment'] if arm == 'sk4_ws' else [ARMS[arm]]):
                increment = option == 'steal_increment'
                base = float(arms['sk4']['edit_mean_us'] if increment else row['inc_mean_us'])
                delta = 100 * float(row['ws_vs_q_mean' if increment else 'meas_delta_mean'])
                floor = 100 * float(row['ws_vs_q_floor' if increment else 'guard_floor'])
                check(abs(percent(float(row['edit_mean_us']), base) - delta) < 0.05, 'bad P3 ratio')
                source = cite(arms['sk4'], row) if increment else cite(row)
                yield (arch, cell, option), (row, dict(observed_pct=delta, noise_pct=floor,
                        noise_kind='source guard', arm_sd_pp=None, reference_us=base,
                        actual_grid=int(row['edit_final']), scope='matched', evidence=source))


def score_rows():
    check(FORECAST.read_text() == text(FREEZE, PLAN), 'external plan differs from freeze')
    events = dict(pair for arch in ('gfx942', 'gfx950') for pair in p3_events(arch))
    caps = {item['id'].removeprefix('cx.cap.'): item for item in replay()}
    for line, plan in records(FREEZE, PLAN).items():
        panel, arch, cell, option, ref = [plan[key] for key in ('panel', 'arch', 'cell', 'option', 'reference')]
        if panel == 'p3':
            if (arch, cell) == ('gfx942', '20'):
                continue
            source, effect = events.pop((arch, cell, option))
            path, index = plan['source'].split(':')
            probe = records(BASE, path)[int(index)]
            check(all(source[key] == probe[key] for key in ('M', 'N', 'B', 'K', 'cell', 'solution',
                                                            'tiles', 'iters', 'gsu_eff', 'file', 'sk_grid'))
                  and plan['pin'] == source['solution'], 'P3 plan identity')
            if int(plan['grid']) != effect['actual_grid']:
                effect['scope'] = 'intent'
        elif panel == 'e1':
            sample = caps[cell]
            check(sample['pin'] == plan['pin'], 'E1 pin')
            field = {('column', 'native'): 'col_vs_off_pct', ('cap', 'native'): 'e1_vs_off_pct',
                     ('cap', 'column'): 'e1_vs_col_pct'}[option, ref]
            measured = sample['measured_pct']
            source = ';'.join(item for item in sample['evidence'] if item.startswith((RUNS, SUMMARY, INTERVALS)))
            effect = dict(observed_pct=measured[field], noise_pct=measured['tol_pct'], noise_kind='E1 tolerance',
                          arm_sd_pp=None, reference_us=None, actual_grid=int(plan['grid']),
                          scope='diagnostic' if sample['fires'] else 'control', evidence=f'{REVISION[:11]}:{source}')
        else:
            check(panel in ('square', 'ring') and int(plan['pin']) == CELLS[cell].index, 'wrong panel or pin')
            effect = slot_effect(plan)
        error = abs(float(plan['predicted_pct']) - effect['observed_pct'])
        primary = ref in ('native', 'incumbent') and effect['scope'] in ('matched', 'noisy')
        yield dict(forecast_line=line, **plan, **effect, primary=primary, error_pp=error,
                   within_floor=error <= effect['noise_pct'], within_1pp=error <= 1)
    check(not events, 'unscored P3 arm')


def stats(label, rows):
    actual = [row['observed_pct'] for row in rows]
    prices = [float(row['predicted_pct']) for row in rows]
    errors = [abs(math.log1p(obs / 100) - math.log1p(pred / 100)) for obs, pred in zip(actual, prices)]
    return dict(panel=label, n=len(rows), noisy=sum(row['scope'] == 'noisy' for row in rows),
                rho=spearman(prices, actual), med_abs_log=median(errors),
                within_noise=mean(row['within_floor'] for row in rows), within_1pp=mean(row['within_1pp'] for row in rows),
                zero_log=median(abs(math.log1p(value / 100)) for value in actual),
                zero_within_noise=mean(abs(row['observed_pct']) <= row['noise_pct'] for row in rows),
                same_sign=sum(pred * obs > 0 for pred, obs in zip(prices, actual)),
                zero_prices=prices.count(0))


def scorecard(rows):
    primary = [row for row in rows if row['primary']]
    yield stats('external primary', primary)
    for panel in ('ring', 'square', 'p3', 'e1'):
        matched = [row for row in rows if row['panel'] == panel and row['scope'] not in ('intent', 'control')]
        for (option, ref), sample in groups(matched, 'option', 'reference').items():
            yield stats(f'{panel}:{option}/{ref}', sample)
            if any(row['scope'] == 'noisy' for row in sample):
                yield stats(f'{panel}:{option}/{ref}:null_sd_le_1', [row for row in sample if row['scope'] == 'matched'])
    yield stats('p3:steal_increment/queue:all_grids', [row for row in rows if row['option'] == 'steal_increment'])
    yield stats('p3:gfx950:S0', [row for row in primary if row['arch'] == 'gfx950' and row['cell'] in S0])
    yield stats('p3:all_matched/incumbent', [row for row in primary if row['panel'] == 'p3'])


def device(rows):
    """Separate profiler acquisition; do not use a host guard for these clocks."""
    path = 'data/feature_enable_p3_devtime_gfx950.csv'
    calls = groups([dict(row, _path=path, _line=line) for line, row in records(BASE, path).items()], 'cell', 'arm')
    names = {option: arm for arm, option in ARMS.items()}
    for row in rows:
        cell = row['cell']
        if not row['primary'] or row['arch'] != 'gfx950' or cell not in S0:
            continue
        incumbent = calls[cell, 'inc']
        edited = calls[cell, names[row['option']]]
        for arm in (incumbent, edited):
            check(len(arm) == len({(call['round'], call['pos']) for call in arm}) == 4, 'profiler calls')
            check(len({(call['uid'], call['index'], call['wgs']) for call in arm}) == 1, 'kernel mismatch')
            check(all(call['n_hot'] == '500' and 0 < float(call['dev_mean_us']) < math.inf for call in arm),
                  'profiler frame')
        check(int(edited[0]['wgs']) == row['actual_grid'], 'profiler worker count')
        base, edit = [mean(float(call['dev_mean_us']) for call in arm) for arm in (incumbent, edited)]
        yield dict(forecast_line=row['forecast_line'], cell=cell, option=row['option'], reference_us=base,
                   observed_us=edit - base, predicted_us=base * float(row['predicted_pct']) / 100,
                   observed_pct=percent(edit, base), predicted_pct=row['predicted_pct'], evidence=cite(*incumbent, *edited))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    rows = list(score_rows())
    check(len(rows) == 179 and sum(row['primary'] for row in rows) == 105, 'external coverage')
    prior = {(row['arch'], row['cell'], row['edit']): row for row in records(FREEZE, 'graph/codex/p3-replay.csv').values()}
    for row in rows:
        if row['panel'] == 'p3':
            old = prior.pop((row['arch'], row['cell'], row['option']))
            check(old['predicted_pct'] == row['predicted_pct'] and abs(float(old['delta_pct']) - row['observed_pct']) < 1e-6
                  and abs(float(old['noise_pct']) - row['noise_pct']) < 1e-6, 'changed P3 forecast or outcome')
    check(not prior, 'lost P3 observations')
    cards = list(scorecard(rows))
    profile = list(device(rows))
    check(len(profile) == 15, 'S0 profiler coverage')
    publish(OUT / 'external-results.csv', table(rows), args.check)
    publish(OUT / 'external-scores.csv', table(cards), args.check)
    publish(OUT / 'external-device.csv', table(profile), args.check)
    print('locked', FREEZE[:11], len(rows), 'comparisons;', cards[0])


if __name__ == '__main__':
    main()
