#!/usr/bin/env python3
"""Usage: python3 -B tools/demand/bitwise.py PANEL_SHA [--write]; untimed records only."""

from collections import Counter
import sys

from acquire import checked
from guard import check, digest, encode, read, write
from probe import OUT, ROOT


def table(rows, evidence):
    check([row['id'] for row in rows] == list(evidence) and len({row['uid'] for row in rows}) == len(rows),
          'gate coverage or UID drift')
    results = []
    for row in rows:
        sample = evidence[row['id']]
        entry = {key: row[key] for key in ('id', 'uid', 'index', 'problem', 'starts', 'stratum')}
        entry['refusal'] = sample['refusal']
        for axis in ('rows', 'cols'):
            if sample['refusal']:
                entry[axis] = dict(uso1='unverified', off_differences=None, on_differences=None)
                continue
            check(not sample['blocks'] and not sample['host'], 'timing in bitwise evidence')
            off, on = (sample['outputs'][f'{axis}:{arm}']['differences'] for arm in (0, 1))
            check(type(off) is int and type(on) is int and off >= 0 and on == 0, 'not a validated USO1 gate')
            entry[axis] = dict(uso1='pass', off_differences=off, on_differences=on)
        results.append(entry)
    return results


def summary(rows):
    counts = Counter(planned=len(rows), unverified=0, uso1_pass_both=0, off_rows=0, off_cols=0, off_either=0)
    for row in rows:
        if row['refusal']:
            counts['unverified'] += 1
            continue
        counts['uso1_pass_both'] += 1
        rows_differ = row['rows']['off_differences'] > 0
        cols_differ = row['cols']['off_differences'] > 0
        counts['off_rows'] += rows_differ
        counts['off_cols'] += cols_differ
        counts['off_either'] += rows_differ or cols_differ
    return dict(counts)


def documents(revision):
    evidence = checked('gate', revision)
    panel = read(OUT / 'panel.json')
    rows = table(panel['rows'], evidence)
    counts = {'all': summary(rows)}
    for name in ('high', 'low', 'inactive'):
        counts[name] = summary([row for row in rows if row['stratum'] == name])
    identity = dict(panel=revision, gate_sha256=digest(OUT / 'gate.json'), panel_sha256=digest(OUT / 'panel.json'))
    report = dict(schema='demand/bitwise/1', **identity, counts=counts, rows=rows,
                  units='C/D elements unequal to first row or column, separate repeated-input patterns')
    axes = {name: summary([row for row in rows if row['starts'] > 1 and
                          panel['kernels'][row['uid']]['recipe']['size']['staggerUMapping'] == mapping])
            for mapping, name in enumerate(('M', 'N'))}
    edit = dict(schema='codex-demand/bitwise/1', edit_ops=['add_node(USO,mode=1)'],
                nodes=['USO', 'StaggerU', 'StaggerUMapping', 'K_START_SPREAD', 'ROW_EQUIVALENCE', 'COLUMN_EQUIVALENCE'],
                edges=['USO1 -> StaggerU=0 -> one K start', 'one K start -> row and column equality (tested only)',
                       'active OFF StaggerUMapping=0 (M) -> K start varies across rows -> row non-equivalence risk',
                       'active OFF StaggerUMapping=1 (N) -> K start varies across columns -> column non-equivalence risk',
                       'USO1 removes both axis dependencies'], active_by_mapping_axis=axes,
                regime='gfx942, scoped TN FP16, GSU1, zero bias; only the tested patterns at each listed shape',
                predicted_delta=dict(path='USO1 -> one K start -> zero unequal elements on either axis',
                                     incremental_demand_cycles=0), measured_delta=None, bitwise=counts,
                evidence=dict(**identity, table='graph/origami/demand/bitwise.json',
                              gate='graph/origami/demand/gate.json', parser='tools/demand/protocol.py:parse_frame'))
    return {OUT / 'bitwise.json': report, ROOT / 'graph/edits/codex-demand-gate.json': edit}


if __name__ == '__main__':
    check(sys.argv[2:] in ([], ['--write']), __doc__)
    for path, value in documents(sys.argv[1]).items():
        if sys.argv[2:]:
            write(path, value)
        check(path.read_bytes() == encode(value), 'bitwise result drift')
        print(path.name, digest(path), value.get('counts', ''))
