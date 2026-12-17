#!/usr/bin/env python3
"""Usage: codex_review_cap_score4.py MAG_REV [--raw] — verify M4 reduction, transfer margins and claims."""

import argparse
from collections import Counter
from math import expm1, log
from statistics import median

from codex_review_cap4 import EDITS, FROZEN, LOCK, PIN
from codex_review_cap_trials4 import CELLS, GATES, RAW, RECORD, SCORE, audit
from codex_review_cross4 import read
from codex_review_graphrows import exact
from codex_review_id4 import near
from codex_review_library import encoded
from codex_review_mag import digest
from codex_review_phase3 import keyed
from codex_review_pub4 import published
from codex_review_queue import require
from codex_review_score4 import Contrast, bootstrap, show


CONTRASTS = (*EDITS, 'F/C')
FORCED = {'cap14336x512x4096': (-1.480, -2.045, -1.062), 'cap8192x512x8192': (-1.297, -1.676, -1.123),
          'cap28672x512x8192': (.034, -.695, .435)}


def panel(name, times, field):
    repeats = []
    for index in range(1, 5):
        rows = [times[name, str(index), str(slot)] for slot in range(8)]
        logs = [log(float(row[field])) for row in rows]
        base, column, cap = [(logs[pos] + logs[5 - pos]) / 2 for pos in range(3)]
        effects = [column - base, cap - base, cap - column, logs[7] - logs[6], logs[5] - logs[0]]
        signs = {key: 100 * expm1(value) for key, value in zip((*CONTRASTS, 'N', 'O'), effects, strict=True)}
        repeats.append(signs | dict(base_us=1 + expm1(base), clean=all(row['status'] != 'noisy' for row in rows)))
    sequences = {key: [row[key] for row in repeats] for key in repeats[0]}
    floor = max(.5, *(median(map(abs, sequences[key])) for key in ('N', 'O')))
    measured = {key: round(median(seq), 4) for key, seq in sequences.items() if key not in ('base_us', 'clean')}
    if field == 'mean_us':
        print(name, 'clean repeats', sum(sequences['clean']), 'F/C signs', dict(Counter(value > 0 for value in sequences['F/C'])),
              'worst |N| |O|', *(round(max(map(abs, sequences[key])), 4) for key in ('N', 'O')))
    print(name, field, 'C/A F/A F/C, floor', *(measured[key] for key in CONTRASTS), round(floor, 4))
    return sequences, measured, round(floor, 4)


def verify_row(name, row, prices, forecast, gates, times, report, edit, direct):
    minimum = report['post_hoc_sensitivity_min_us'][name]
    target = report['per_cell'][name]
    for field, saved in [('min_us', minimum), ('mean_us', target)]:
        series, measured, floor = panel(name, times, field)
        observed = {key: measured[key] for key in CONTRASTS}
        near(saved, dict(floor_pct=floor, measured_pct=observed))
        for label in CONTRASTS:
            estimate, delta = prices[label], measured[label]
            resolved = abs(delta) > floor
            right = (estimate * delta > 0) if resolved and estimate != 0 else None
            if field == 'min_us':
                near(saved, dict(resolved={label: resolved}, p3_sign_right={label: right}))
                continue
            contrast = Contrast(name + label, name, estimate, delta)
            if label in EDITS:
                direct.append(contrast)
            price, zero = contrast.losses()
            terms = dict(resolved=resolved, p3_sign_right=right, abs_log_p3=round(price, 6), abs_log_zero=round(zero, 6))
            near(target['contrasts'][label], dict(**terms, measured=delta, p3=estimate))
            inverted = edit['edits'][label]['cells'][name]
            near(inverted, dict(**terms, measured_pct=delta, predicted_p3_pct=estimate, floor_pct=floor))
            if label in EDITS:
                paths = forecast['mechanism_paths'][name][label]
                near(inverted, {key: paths[key] for key in ('mechanism_edge_ids', 'priced_terms')})
    exact(row, a_us=f"{median(series['base_us']):.3f}", floor_pct=f'{floor:.4f}')
    for key, val in measured.items():
        prefix = key.replace('/', '')
        exact(row, **{prefix + '_pct': f'{val:.4f}', prefix + '_reps': ';'.join(f'{amt:.4f}' for amt in series[key])})
    value, low, high = FORCED[name]
    widened = [low - floor, high + floor]
    transfer = widened[0] <= measured['F/A'] <= widened[1]
    parity = measured['F/A'] <= floor
    near(target, dict(scored=True, p3_pct=prices, C4_parity=parity,
                      C3_forced_packet=dict(forced_median=value, forced_interval=[low, high], widened=widened,
                                            reproduces=transfer)))
    for arm in ('OFF', 'COL', 'E1'):
        gate = gates[name, arm]
        near(target['C5_gate'][arm], dict(passes=gate['passes'] == '1', hashes=gate['hashes'],
                                          distinct_max=int(gate['distinct_max'])))
    direction = 'right' if measured['F/C'] > floor else 'wrong' if measured['F/C'] < -floor else 'unresolved'
    return direction, transfer, parity, gates[name, 'E1']['passes'] == '1', abs(measured['F/A']) <= floor


def verify(target, raw):
    roster, forecast, record, times, gates = audit(target, raw)
    report, edit = read(target, SCORE), read(target, RECORD)
    cells = keyed(target.csv(CELLS).values(), 'cell')
    require(set(roster) == set(report['per_cell']) == {name for name, in cells} and
            set(edit['edits']) == set(CONTRASTS), 'score coverage')
    near(report, dict(frozen=dict(path=FROZEN, sha256=LOCK), gate=dict(path=GATES, sha256=digest(target, GATES)),
                      cells=dict(path=CELLS, sha256=digest(target, CELLS))))
    near(edit, dict(frozen=report['frozen'], score=dict(path=SCORE)))
    prior = target.text('handoff/col-band-cap.md').replace('−', '-')
    results, direct = {}, []
    for name in roster:
        value, low, high = FORCED[name]
        require(f'{value:+.3f} [{low:+.3f},{high:+.3f}]' in prior, 'transfer interval')
        row = cells[name,]
        exact(row, solution=PIN, uid=encoded(record['solutionUid']), reps_complete=4, reps_dropped='', scored=1,
              problem=forecast['predictions'][name]['problem'])
        prices = {key: forecast['predictions'][name][key]['p3_anchored_pct'] for key in CONTRASTS}
        results[name] = verify_row(name, row, prices, forecast, gates, times, report, edit, direct)
    peer, zero = map(median, zip(*(entry.losses() for entry in direct)))
    require(len(direct) == 6, 'not the registered C2 frame')
    directions = {name: cells[0] for name, cells in results.items()}
    claims = dict(C1_cap_direction=dict(per_cell=directions, holds=sum(val == 'right' for val in directions.values()) >= 2),
                  C2_magnitude=dict(median_abs_log_p3=round(peer, 6), median_abs_log_zero=round(zero, 6),
                                    n_contrasts=len(direct), holds=peer < zero))
    for index, label in enumerate(['C3_path_transfer', 'C4_parity', 'C5_bitwise'], 1):
        values = {name: flags[index] for name, flags in results.items()}
        claims[label] = dict(per_cell=values, holds=all(values.values()))
    near(report['claims'], claims)
    near(edit['verdict'], {key: val['holds'] for key, val in claims.items()})
    print('C1-C5', [val['holds'] for val in claims.values()], 'two-sided F/A within floor',
          [flags[-1] for flags in results.values()])
    show('registered direct contrasts', bootstrap(direct))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph')
    parser.add_argument('--raw', action='store_const', const=RAW)
    options = parser.parse_args()
    verify(published('graph-mag-2', options.graph), options.raw)
