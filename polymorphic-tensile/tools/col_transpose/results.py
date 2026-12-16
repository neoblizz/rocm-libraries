#!/usr/bin/env python3
"""Usage: python3 -B results.py. Recompute both graph records from the sealed evidence, without a GPU."""

import csv
from io import StringIO

from score import EDIT, GATES, PUBLISHED, SUMMARY, published, render
from checks import CASES, LOCKS, PROJECT, ensure, load

PATTERN = PROJECT / 'graph/patterns/col-transpose-issue-lag.json'


def measurements():
    panel = published()
    text = render(panel)
    ensure(text.encode() == SUMMARY.read_bytes(), 'incorrect portable summary')
    records = list(enumerate(csv.DictReader(StringIO(text)), 2))
    gates = list(enumerate(csv.DictReader(StringIO(GATES.read_text())), 2))
    cells = {}
    for name, case in CASES.items():
        contrasts = {row['pair']: (line, row) for line, row in records if row['cell'] == name}
        rows = [line for line, row in gates if row['cell'] == name]
        _, null = contrasts['N/A']
        cell = dict(A_us=float(null['A_us']), null_sd_pp=float(null['sd_pp']),
                    A_unequal=int(null['A_unequal']), P_unequal=int(null['P_unequal']),
                    column_and_path=f'data/{GATES.name}:{min(rows)}-{max(rows)}',
                    P_is_E=not case.hot, paired={})
        for key, (line, row) in contrasts.items():
            if key != row['timed_pair'] or key.endswith('/N'):
                continue
            cell['paired'][key] = dict(median_pct=float(row['median_pct']),
                                       interval_pct=[float(row['low_pct']), float(row['high_pct'])],
                                       sign=row['sign'], band=row['band'], source=f'data/{SUMMARY.name}:{line}')
        cells[name] = cell
    experiment = dict(date='2026-12-16', arch='gfx1201', baseline=panel['build']['baseline'],
                      candidate=panel['build']['candidate'], forecast='2722efdab34',
                      evidence_commit='b6ef2b61077',
                      build='data/codex_col_transpose_build.json:2-9',
                      evidence='data/codex_col_transpose_gfx1201.json', sha256=PUBLISHED,
                      method='device packet replay; median of lock geometric ratios; N/A sample SD; sign ranks 10,23',
                      n_locks_per_cell=LOCKS, band='inside iff full interval within +/- null SD. Outside means '
                      'not contained; noisy if SD > 1 pp or abs(null median) > SD. Sign reported independently.',
                      aliases='If P_is_E, use E/A for P/A. P/E is identity, not a paired trial.', cells=cells)
    hot = cells['kv8192']
    pairs = hot['paired']
    recovery = dict(cell='kv8192', n_locks=LOCKS, recovery_basis='direct paired ratios, negative is faster',
                    parity=pairs['P/A']['band'] == 'inside',
                    null_sd_pp=hot['null_sd_pp'], trigger_vs_on=pairs['E/A'], private_vs_on=pairs['T/A'],
                    paired_vs_trigger=pairs['P/E'], paired_vs_private=pairs['P/T'], compensation_vs_on=pairs['P/A'],
                    gate=hot['column_and_path'])
    return experiment, recovery


if __name__ == '__main__':
    experiment, recovery = measurements()
    ensure(load(EDIT.read_bytes())['measured'] == experiment, 'graph edit evidence drift')
    ensure(load(PATTERN.read_bytes())['measured_recovery'] == recovery, 'recovery evidence drift')
    print('Reproduced five measurement records and the directly paired kv8192 recovery.')
