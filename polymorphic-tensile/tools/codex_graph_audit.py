#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_audit.py [--peer SHA] [--check | --write]

Reconstruct peer estimands from cited physical rows, not the peer's reducer.
Fetch origin pt/graph-core and pt/codex-col-parity first. No peer code runs.
"""

import argparse
import csv
import io
import json
import re
import subprocess
from collections import Counter, defaultdict
from functools import cache
from statistics import mean, median

from codex_graph_evidence import OUT, ROOT, check, collect, groups, interval, percent, publish, table
from codex_graph_model import widths


FIRST = 'a5dd3377f7b'


@cache
def text(revision, path):
    check(re.fullmatch(r'[0-9a-f]{7,40}', revision), 'expected a commit hash')
    return subprocess.check_output(['git', 'show', f'{revision}:polymorphic-tensile/{path}'], cwd=ROOT, text=True)


@cache
def records(revision, path):
    reader = csv.DictReader(io.StringIO(text(revision, path)))
    return {reader.line_num: row for row in reader}


def physical_lines(ranges):
    for token in ranges.split(','):
        first, _, last = token.partition('-')
        yield from range(int(first), int(last or first) + 1)


def col_ring(row, flags):
    """For copied note summaries, go back another level to recorded slots."""
    head, path, line = row['source'].rsplit(':', 2)
    revision = head.split('@')[-1]
    cell = text(revision, path.removeprefix('polymorphic-tensile/')).splitlines()[int(line) - 1].split('|')[1]
    check('cell=' + cell in row['tags'].split(';'), 'ring cell mismatch')
    suffix = '_controls' if cell in ('q512', 'gate128', 'gate512', 'biggate512', 'bigq512') else ''
    data = json.loads(text(revision, f'data/codex_col_ring_gfx1201{suffix}.json'))['cells'][cell]
    edits, nulls, anchors = [], [], []
    option, baseline = row['edit_id'].split('_')[-1]
    for chunk in data['chunks']:
        blocks = defaultdict(lambda: defaultdict(list))
        for line in chunk:
            if line.startswith('START '):
                check(line.split()[4:7] == [row[key] for key in ('M', 'N', 'K')], 'ring geometry')
            if line.startswith('SLOT '):
                fields = line.split()
                blocks[fields[1]][fields[3]].append(median(map(float, fields[-7:])))
        for frame in blocks.values():
            check(set(frame) == set('ACNR') and all(len(series) == 2 for series in frame.values()), 'ring mirrors')
            anchors.extend(frame[baseline])
            edits.append(percent(mean(frame[option]), mean(frame[baseline])))
            nulls.append(abs(percent(mean(frame['N']), mean(frame['A']))))
    check(len(edits) == (40 if cell == 'gate128' else 24), 'ring block count')
    if row['base_us'] and abs(median(anchors) - float(row['base_us'])) > 0.00501:
        flags.add('base-time-mismatch')
    return median(edits), median(nulls)


def remap(samples, arm, flags):
    contrasts, nulls = [], []
    if 'order' in samples[0]:
        if len({row['launches'] for row in samples}) > 1:
            flags.add('mixed-windows')
        for row in samples:
            slots = defaultdict(list)
            for position, name in enumerate(row['order'].split('/'), 1):
                slots[name].append(float(row[f'slot{position}_us']))
            if arm in slots:
                contrasts.append(percent(mean(slots[arm]), mean(slots['on'])))
            nulls.append(percent(*slots['on']))
    else:
        for frame in groups(samples, 'repeat').values():
            slots = defaultdict(list)
            for row in frame:
                check(row['stage'] == 'bench', 'cost/bench mix')
                slots[row['arm']].append(median(float(row[f'us{index}']) for index in range(1, 8)))
            check(all(len(series) == 2 for series in slots.values()), 'missing remap mirror')
            contrasts.append(percent(mean(slots[arm]), mean(slots['on'])))
            nulls.append(percent(mean(slots['null']), mean(slots['on'])))
        if max(map(abs, interval(nulls))) > 1:
            flags.add('null-fail')
    return median(contrasts), median(map(abs, nulls))


def estimate(row, samples, flags):
    edit = row['edit_id']
    first = samples[0]
    if 'delta_on' in first:
        return float(first['delta_pol' if edit == 'uso2_col' else 'delta_on']), float(first['floor'])
    if edit.startswith(('env_', 'uso_col_', 'optb_')):
        arm = edit.split('_')[-1]
        field = 'noise_pct' if 'noise_pct' in first else 'null_pct'
        if 'strict' in first and not any(item['strict'] == '1' for item in samples):
            flags.add('zero-strict')
        nulls = [abs(float(item[field])) for item in samples if item[field]]
        return median(float(item[arm + '_mean_pct']) for item in samples), median(nulls) if nulls else None
    if edit.startswith('remap_'):
        return remap(samples, edit.split('_')[-1], flags)
    if edit.startswith(('sk_', 'ws_')):
        stream = edit.startswith('sk_')
        delta = 100 * float(first['meas_delta_mean']) if stream else float(first['mean_pct'])
        check(abs(delta - percent(float(first['edit_mean_us' if stream else 'edit_us']),
                                  float(first['inc_mean_us' if stream else 'base_us']))) < 0.05, 'time/ratio mismatch')
        return delta, 100 * float(first['floor_used']) if stream else float(first['floor_pct'])
    if edit == 'uso_q4':
        return tuple(median(float(item[key]) for item in samples) for key in ('delta_pct', 'noise_pct'))
    if edit == 'e2_su0':
        if first['dtype'] in ('D', 'I8II') and row['dtype'] == 'f16':
            flags.add('e2-width')
        return float(first['delta_pct']), None
    if edit.startswith(('e3_', 'e3b_')):
        arms = {item['arm']: item for item in samples}
        option = arms[edit.split('_')[-1]]
        if edit.startswith('e3_'):
            check('su0' in arms and row['base_edit'] == 'remove_node(StaggerU)', 'E3 denominator')
            flags.add('add-not-remove')
            return float(option['delta_pct_vs_su0']), None
        return percent(float(option['median_mean_us']), float(arms['shift1']['median_mean_us'])), None
    check(edit.startswith(('v1_', 'v1b_', 'v2_', 'fairpair_')), 'unknown observation: ' + edit)
    arms = groups(samples, 'arm')
    check(len(arms) == 2 and all(float(item['cv']) <= 0.20 for item in samples), 'bad comparison frame')
    anchor, = set(arms) & {('base',), ('stagger',), ('shipped',)}
    option, = set(arms) - {anchor}
    if 'pick' in edit and len({item['solution_index_used'] for item in samples}) == 1:
        flags.add('repeat-clamp')
    return percent(*(median(float(item['mean_us']) for item in arms[arm]) for arm in (option, anchor))), None


def audit(revision):
    direct = {item.source: item for item in collect() if item.study.startswith('p2-') or item.study == 'ws'}
    for line, row in records(revision, 'graph/measurements.csv').items():
        flags = set()
        source = row['source']
        if source.startswith('origin/pt/codex-col-parity@'):
            estimate_pct, noise = col_ring(row, flags)
        else:
            path, ranges = source.rsplit(':', 1)
            inputs = records(revision, path)
            samples = [inputs[index] for index in physical_lines(ranges)]
            estimate_pct, noise = estimate(row, samples, flags)
        if noise is None and row['noise_pct'] and row['edit_id'].startswith(('v1', 'v2', 'e2', 'e3', 'fairpair')):
            flags.add('fixed-floor')
        if source in direct:
            observation = direct[source]
            regime = observation.regime
            check((row['arch'], *[int(row[key]) for key in ('M', 'N', 'K', 'batch')]) == regime.problem,
                  'wrong problem: ' + source)
            check(regime.tile == tuple(int(row[key]) for key in ('MT0', 'MT1', 'DU')), 'wrong incumbent tile')
            if widths(row['dtype'].replace('fp8', 'f8'))[:2] != widths(regime.dtype)[:2]:
                flags.add('input-width')
            if regime.ws_bytes != 4:
                flags.add('non-four-byte-workspace')
            if observation.scope in ('intent', 'invalid'):
                flags.add(observation.scope)
        error = abs(estimate_pct - float(row['meas_pct']))
        if noise is not None and (not row['noise_pct'] or abs(noise - float(row['noise_pct'])) > 0.00051):
            flags.add('noise-mismatch')
        if error > 0.00051:
            flags.add('delta-mismatch')
        yield dict(peer=revision[:11], line=line, mid=row['mid'], edit=row['edit_id'],
                   reconstructed_pct=estimate_pct, peer_pct=float(row['meas_pct']), error_pp=error,
                   flags=';'.join(sorted(flags)), source=source)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--peer', default=FIRST, help='commit, not a moving branch name')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--write', action='store_true')
    args = parser.parse_args()
    report = list(audit(args.peer))
    check(len(report) == len({item['mid'] for item in report}), 'duplicate measurement ID')
    if args.write or args.check:
        publish(OUT / 'core-replay.csv', table(report), args.check)
    print(len(report), 'rows; max discrepancy (pp)', max(item['error_pp'] for item in report))
    print(Counter(flag for item in report for flag in item['flags'].split(';') if flag))


if __name__ == '__main__':
    main()
