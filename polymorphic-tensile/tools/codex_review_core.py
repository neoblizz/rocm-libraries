#!/usr/bin/env python3
"""Usage: codex_review_core.py REV R51 [--square R57/square] [--peer REV]. Replay graph-core source lines."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha1
import json
from math import isfinite
from pathlib import Path
import re
from statistics import mean, median

from codex_review_e1raw import pin_of, planned
from codex_review_external import BASE, evidence
from codex_review_graphrows import Snapshot, delta, exact, groups, positive, unique
from codex_review_library import unique as object_keys
from codex_review_queue import require
from codex_review_ring import CASES, contrast, panel, replay


def estimate(rows, field):
    values = [float(row[field]) for row in rows]
    require(all(map(isfinite, values)), field)
    return median(values)


def expected(change, noise, base, count='', minimum=None):
    return dict(meas_pct=change, noise_pct=noise, base_us=positive(base), n=str(count), meas_min_pct=minimum)


def cv_rows(entry, rows, issues):
    by_arm = groups(rows, 'arm')
    require(len(by_arm) == 2, 'not two arms')
    baseline, = set(by_arm) & {('base',), ('shipped',), ('stagger',)}
    modified, = set(by_arm) - {baseline}
    before, after = by_arm[baseline], by_arm[modified]
    for item in rows:
        require(0 <= float(item['cv']) <= .2 and positive(item['min_us']) <= positive(item['mean_us']), 'CV or units')
        require(all(item[key] == entry[key] for key in 'MNK'), (entry['mid'], 'shape'))
    for group in (before, after):
        require(len({row['repeat'] for row in group}) == len(group), (entry['mid'], 'repeat'))
        unique(row['solution_index_used'] for row in group)
        unique(row['solution_name'] for row in group)
    if before[0]['solution_index_used'] != entry['solution']:
        issues['baseline index'].append(entry['mid'])
    if 'pick' in entry['edit_id'] and len({row['solution_name'] for row in rows}) == 1:
        issues['pick with unchanged symbol'].append(entry['mid'])
    if {row['repeat'] for row in before} != {row['repeat'] for row in after}:
        issues['asymmetric repeat IDs'].append(entry['mid'])
    if (before[0]['transA'], before[0]['transB']) != (entry['transA'], entry['transB']):
        issues['wrong transpose'].append(entry['mid'])
    base = estimate(before, 'mean_us')
    change = delta(estimate(after, 'mean_us'), base)
    minimum = None if entry['edit_id'].startswith('v2_') else delta(estimate(after, 'min_us'), estimate(before, 'min_us'))
    return expected(change, .7, base, f'{len(before)}+{len(after)}', minimum)


def remap(entry, rows, issues):
    option = entry['edit_id'].split('_')[-1]
    contrasts, nulls, anchors = [], [], []
    if 'order' in rows[0]:
        frames = []
        for sample in rows:
            frame = defaultdict(list)
            for pos, arm in enumerate(sample['order'].split('/'), 1):
                frame[arm].append(positive(sample[f'slot{pos}_us']))
            require(len(frame['on']) == 2, 'remap null')
            nulls.append(abs(delta(*frame['on'])))
            frames.append(frame)
        if len({sample['launches'] for sample in rows}) > 1:
            issues['mixed remap windows'].append(entry['mid'])
    else:
        frames = []
        for block in groups(rows, 'repeat').values():
            frame = defaultdict(list)
            for sample in block:
                require(sample['stage'] == 'bench' and sample['gate'], 'unverified remap slot')
                frame[sample['arm']].append(median(positive(sample[f'us{idx}']) for idx in range(1, 8)))
            require(all(len(pair) == 2 for pair in frame.values()), 'remap mirrors')
            nulls.append(abs(delta(mean(frame['null']), mean(frame['on']))))
            frames.append(frame)
    for frame in frames:
        anchors.append(mean(frame['on']))
        if option in frame:
            contrasts.append(delta(mean(frame[option]), anchors[-1]))
    if len(contrasts) != len(anchors):
        issues['anchor includes absent arm'].append(entry['mid'])
    return expected(median(contrasts), median(nulls), median(anchors), len(contrasts))


def summary(entry, rows, issues):
    field = entry['edit_id'].split('_')[-1]
    require(len({row['rep'] for row in rows}) == len(rows), 'repeated summary')
    require(all(row['shape'] == entry['shape'] and row['tokens'] == entry['N'] for row in rows), 'shape/tokens')
    if 'strict' in rows[0]:
        strict = sum(int(row['strict']) for row in rows)
        if not strict:
            issues['zero strict'].append(entry['mid'])
        require(strict in (0, len(rows)), 'mixed strict')
        field_nulls = 'null_pct'
    else:
        field_nulls = 'noise_pct'
    nulls = [abs(float(row[field_nulls])) for row in rows if row[field_nulls]]
    return expected(estimate(rows, field + '_mean_pct'), median(nulls) if nulls else None,
                    estimate(rows, 'base_mean_us'), len(rows), estimate(rows, field + '_min_pct'))


def source_row(entry, rows, issues):
    edit, sample = entry['edit_id'], rows[0]
    if edit.startswith(('v1', 'v2_', 'fairpair_')):
        return cv_rows(entry, rows, issues)
    if edit.startswith('remap_'):
        return remap(entry, rows, issues)
    if edit.startswith(('env_', 'uso_col_', 'optb_')):
        return summary(entry, rows, issues)
    if edit.startswith(('e3_', 'e3b_')):
        require(len(rows) == 2, 'E3 arms')
        arms = {row['arm']: row for row in rows}
        adding = edit.startswith('e3_')
        reference = arms['su0' if adding else 'shift1']
        changed = arms[edit.split('_')[-1]]
        require(all(row['n'] == '7' for row in rows), 'E3 repeats')
        base = positive(reference['median_mean_us'])
        amount = delta(changed['median_mean_us'], base)
        if adding:
            exact(entry, base_edit='remove_node(StaggerU)')
            require(abs(float(changed['delta_pct_vs_su0']) - amount) < .01, 'E3 units')
            amount = float(changed['delta_pct_vs_su0'])
        return expected(amount, .7, base, changed['n'])
    if edit == 'uso_q4':
        return expected(estimate(rows, 'delta_pct'), estimate(rows, 'noise_pct'), estimate(rows, 'off_us'), len(rows))
    require(len(rows) == 1, entry['mid'])
    if edit == 'e2_su0':
        require(abs(delta(sample['su0_us'], sample['base_us']) - float(sample['delta_pct'])) < .1, 'E2 units')
        if sample['dtype'] in ('D', 'I8II') and entry['dtype'] == 'f16':
            issues['wrong E2 dtype'].append(entry['mid'])
        require(sample['transpose'] == entry['transA'] + entry['transB'], 'E2 transpose')
        return expected(float(sample['delta_pct']), 4.35, sample['base_us'], sample['n_base'] + '+' + sample['n_su0'])
    if edit in ('uso1', 'uso2_col'):
        exact(sample, N_out=entry['M'], K=entry['K'], tokens=entry['N'], pin=entry['solution'])
        return expected(float(sample['delta_on' if edit == 'uso1' else 'delta_pol']), float(sample['floor']),
                        sample['off_us'])
    if edit.startswith('sk_'):
        exact(sample, M=entry['M'], N=entry['N'], K=entry['K'], B=entry['batch'], arm=edit.removeprefix('sk_'))
        change = 100 * float(sample['meas_delta_mean'])
        require(abs(change - delta(sample['edit_mean_us'], sample['inc_mean_us'])) < .05, 'stream units')
        if sample['sk_grid'] != sample['edit_final']:
            issues['planned grid not final'].append(entry['mid'])
        return expected(change, 100 * float(sample['floor_used']), sample['inc_mean_us'], sample['n_edit'],
                        100 * float(sample['meas_delta_mincall']) if sample['meas_delta_mincall'] else None)
    require(edit.startswith('ws_'), 'unknown contrast ' + edit)
    change = float(sample['mean_pct'])
    require(abs(change - delta(sample['edit_us'], sample['base_us'])) < .05, 'WS units')
    return expected(change, float(sample['floor_pct']), sample['base_us'], '6 blocks x 12 calls', float(sample['min_pct']))


def rings(root):
    revision = 'c6ed3a616b3'
    notes = Snapshot(revision).text('notes/codex-col-parity.md').splitlines()
    items, cells = panel(root, revision, False)
    results = {}
    for name, cell in cells.items():
        item = items[CASES[name][0]]
        _, blocks = replay(root, name, item, cell, False)
        null = contrast(blocks, 'NA')
        clocks = {arm: median(slot[1] for block in blocks for slot in block if slot[0] == arm) for arm in 'AC'}
        print('ring', name, 'A/C slot medians us', *(round(value, 4) for value in clocks.values()),
              'null median abs / SD', round(null[1], 4), round(null[5], 4))
        for pair in ('CA', 'RC', 'RA'):
            values = contrast(blocks, pair)
            results[name, pair] = values[0], null[1], len(blocks), clocks['A'], null[5], values[5]
    def value(entry):
        tag, location, line = entry['source'].split(':')
        require(tag == 'origin/pt/codex-col-parity@' + revision and
                location == 'polymorphic-tensile/notes/codex-col-parity.md', 'unbound ring note')
        name, baseline = notes[int(line)-1].split('|')[1:3]
        require('cell=' + name in entry['tags'].split(';'), 'ring identity')
        pin, _, height, width, depth, _ = CASES[name]
        exact(entry, M=height, N=width, K=depth, solution=pin)
        pair = entry['edit_id'].removeprefix('ccp_')
        measured, floor, count, incumbent, null_sd, pair_sd = results[name, pair]
        require(abs(float(baseline) - incumbent) <= .005001, 'incumbent time')
        if 'base_ref' in entry:
            floor = pair_sd if pair == 'RA' else null_sd
            if pair == 'RC':
                baseline = float(baseline) * (1 + round(results[name, 'CA'][0], 3) / 100)
                require(entry['base_ref'].startswith('C = A'), 'derived C clock not labeled')
        return expected(measured, floor, baseline, f'{count} blocks')
    return value


def band_values(root):
    revision = 'c6ed3a616b3'
    source = 'graph/edits/codex-col-parity-band.json'
    rows = json.loads(Snapshot(revision).text(source), object_pairs_hook=object_keys)['measurements']
    items, cells = panel(root, revision, True)
    result = {}
    for index, row in enumerate(rows):
        name = row['cell']
        pin, _, height, width, depth, _ = CASES[name]
        _, blocks = replay(root, name, items[pin], cells[name], True)
        values = contrast(blocks, 'CA')
        require(abs(row['measured_delta_pct'] - values[0]) < 5.1e-9 and
                abs(row['paired_sd_pp'] - values[5]) < 5.1e-7, name)
        citation = f"origin/pt/codex-col-parity@{revision}:polymorphic-tensile/{source}#measurements[{index}] ({row['evidence']})"
        result[citation] = (dict(solution=pin, M=height, N=width, K=depth,
                                 edit=f"add_node(USO,mode=2);set(StaggerU={row['b']})"),
                            dict(meas_pct=values[0], noise_pct=values[5], base_us=None,
                                 n=f'{len(blocks)} blocks', meas_min_pct=None))
    require(len(result) == len(cells) == 9, 'band coverage')
    return result


def inprocess(entry, plans, events):
    tag, source, line = entry['source'].split(':')
    require(tag == 'origin/pt/uso-col-parity@' + events.rev[:11] and
            source == 'polymorphic-tensile/data/uso_col_parity_inproc_summary_gfx1201.csv', tag)
    row = events.csv(source.removeprefix('polymorphic-tensile/'))[int(line)]
    plan = plans[row['cell']]
    label = entry['edit_id'].split('_')[1].lower()
    exact(row, runs_e1=9, runs_col=9, solution=pin_of(plan), **{key: plan[key] for key in
          ('word_off', 'word_e1', 'word_col')})
    native = int(row['word_off'], 0)
    exact(entry, solution=row['solution'], M=plan['M'], N=plan['N'], K=plan['K'],
          SU=native >> 16 & 255, shift=native >> 24 & 31, mapping=native >> 29)
    expected_edit = 'add_node(USO,mode=1)' if label == 'on' else 'add_node(USO,mode=2)'
    if label == 'e1':
        same = row['word_e1'] == row['word_col']
        require(same == bool(entry['exclude']), entry['mid'])
        if not same:
            expected_edit += f";set(StaggerU={int(row['word_e1'], 0) >> 16 & 255})"
    exact(entry, edit=expected_edit)
    runs = [item for item in events.csv('data/uso_col_parity_inproc_runs_gfx1201.csv').values()
            if item['cell'] == row['cell']]
    require(len(runs) == 18 and {(item['lib'], item['rep']) for item in runs} ==
            {(arm, str(rep)) for arm in ('e1', 'col') for rep in range(1, 10)}, row['cell'])
    require(all(item['rounds'] == '15' for item in runs), row['cell'])
    samples = runs if label == 'on' else [item for item in runs if item['lib'] == label]
    change = float(row[label + '_vs_off_pct'])
    field = 'on_vs_off_pct' if label == 'on' else 'x_vs_off_pct'
    require(abs(estimate(samples, field) - change) <= .001001 and
            abs(estimate(runs, 'off_us') - float(row['off_us'])) <= .001001, entry['mid'])
    return expected(change, float(row['tol_pct']), row['off_us'], len(samples))


def pack_cost(snapshot, entry):
    path, number = entry['source'].split(':')
    require(path == 'notes/codex-remap-r2.md' and 654 <= int(number) <= 657, entry['source'])
    lines = snapshot.text(path).splitlines()
    values = lines[int(number) - 1].split('|')
    require(values[1] == ('q128', 'down128', 'gate128', 'gate512')[int(number) - 654], values[1])
    bounds = re.findall(r'\[([-+.0-9]+),([-+.0-9]+)\]', ' '.join(lines[659:661]).replace('−', '-'))
    require(len(bounds) == 4, 'cost nulls')
    return dict(meas_pct=float(values[6].split()[0]), noise_pct=max(map(abs, map(float, bounds[int(number) - 654]))),
                base_us=None, n='12 cost blocks', meas_min_pct=None)


def combined_cost(snapshot, entry, remaining):
    path, number = entry['source'].split(':')
    option = entry['edit_id'].removeprefix('remap_pitch_percall')
    remaining.remove((number, option))
    require(path == 'notes/codex-remap-r2.md', path)
    fields = snapshot.text(path).splitlines()[int(number) - 1].split('|')
    pin = {'q128': 10613, 'down128': 10613, 'gate128': 10475, 'gate512': 10658}[fields[1]]
    exact(entry, valid='unvalidated', solution=pin, N=512 if fields[1] == 'gate512' else 128)
    require(entry['exclude'] and ('prepacked=0' in entry['edit']) == (option == 'AB'), entry['mid'])
    with_b, with_both = map(float, fields[-2].replace('−', '-').split(' / '))
    return dict(meas_pct=with_b if option == 'B' else with_both, noise_pct=None,
                base_us=None, n='5 of 7 rotations', meas_min_pct=None)


def stream_source(snapshot, entry):
    primary, context = entry['source'].split('; ')
    record, = snapshot.lines(primary)
    metadata, = snapshot.lines(context)
    if entry['edit_id'].startswith('sk_'):
        exact(metadata, cell=record['cell'], solution=entry['solution'], file=record['file'],
              gsu_eff=entry['GSU_inc'], ws_bpe=entry['ws_bpe'], mt0=entry['MT0'], mt1=entry['MT1'], depthu=entry['DU'])
        require((record['sk_grid'] != record['edit_final']) == bool(entry['exclude']), entry['mid'])
    else:
        queue = metadata['arms']['Q']
        require(context.endswith('#' + record['cell']) and metadata['arms']['S']['grid'] == queue['grid'], context)
        operation = entry['base_edit'] or entry['edit']
        require(f"grid={queue['grid']},parts={queue['parts']}" in operation, entry['mid'])
    return [record]


def fingerprint(entry):
    keys = 'source case edit_id edit base_edit arch dtype M N K batch solution shape'.split()
    identifier = '|'.join(entry[name] for name in keys)
    require(entry['mid'] == 'm' + sha1(identifier.encode()).hexdigest()[:10], entry['mid'])


def held_frame(snapshot):
    plans = {}
    archive = Snapshot(BASE)
    for arch in ('gfx942', 'gfx950'):
        for stage in ('measured', 'frozen'):
            path = f'data/feature_enable_p3_{stage}_{arch}.csv'
            require(snapshot.text(path) == archive.text(path), path)
            if stage == 'frozen':
                for line, row in archive.csv(path).items():
                    plans[arch, row['cell']] = f'{path}:{line}', row
    frames = evidence(archive, plans)
    return plans, frames, set(frames) | {(arch, cell, 'SQ') for arch, cell, arm in frames if arm == 'sk4_ws'}


def held_p3(entry, source, issues, failures):
    plans, frames, unseen = source
    arch = entry['arch']
    arm = entry['edit_id'].removeprefix('p3_')
    cell = entry['shape'].removeprefix(arch + '-cell')
    unseen.remove((arch, cell, arm))
    plan_ref, plan = plans[arch, cell]
    increment = arm == 'SQ'
    origin = 'sk4_ws' if increment else arm
    row, queue = frames[arch, cell, origin], frames[arch, cell, 'sk4']
    refs = [item.removesuffix(' (S)').removesuffix(' (Q)') for item in entry['source'].split('; ')]
    require(row['src'] in refs and plan_ref in refs and 'held-out' in entry['exclude'], entry['mid'])
    exact(entry, arch=arch, solution=plan['solution'], M=plan['M'], N=plan['N'], K=plan['K'], batch=plan['B'],
          MT0=plan['mt0'], MT1=plan['mt1'], DU=plan['depthu'], GSU_inc=plan['gsu_eff'], ws_bpe=plan['ws_bpe'],
          valid='yes')
    tags = dict(item.split('=', 1) for item in entry['tags'].split(';') if '=' in item)
    exact(tags, final_grid=row['edit_final'])
    if 'guard_floor_pct' in tags:
        require(abs(float(tags['guard_floor_pct']) - 100 * float(row['guard_floor'])) < .000501, entry['mid'])
        if increment:
            require(queue['src'] in refs and float(tags['anchor_A_us']) == positive(row['inc_mean_us']), entry['mid'])
    target = plan['sk_grid' if origin == 'sk3' else origin + '_dyn_grid']
    if tags['planned_grid'] != target:
        failures['P3 grid tag'].append((entry['mid'], tags['planned_grid'], target))
    if target != row['edit_final']:
        issues['P3 intent only'].append(entry['mid'])
    if origin != 'sk3':
        parts, remainder = divmod(int(plan[origin + '_dyn_items']), int(plan['tiles']))
        require(not remainder and f"grid={row['edit_final']},parts={parts}" in (entry['base_edit'] or entry['edit']),
                entry['mid'])
    if increment:
        exact(row, edit_final=queue['edit_final'])
        require('queue' in entry['base_ref'], entry['mid'])
        base, rate, floor, minimum = queue['edit_mean_us'], 'ws_vs_q_mean', 'ws_vs_q_floor', 'ws_vs_q_mincall'
    else:
        base, rate, floor, minimum = row['inc_mean_us'], 'meas_delta_mean', 'floor_used', 'meas_delta_mincall'
    value = 100 * float(row[rate])
    require(abs(delta(row['edit_mean_us'], base) - value) < .05, entry['mid'])
    if not entry['meas_min_pct']:
        issues['P3 omitted available minima'].append(entry['mid'])
    return expected(value, 100 * float(row[floor]), base, row['n_edit'],
                    100 * float(row[minimum]) if entry['meas_min_pct'] else None)


def audit(snapshot, root, peer=None, square=None):
    records = snapshot.csv('graph/measurements.csv')
    revised = 'mid_a5dd3377f7b' in records[2]
    peer_path = 'graph/codex/core-revised.csv' if revised else 'graph/codex/core-replay.csv'
    prior = peer.csv(peer_path) if peer else None
    if prior:
        require(len(prior) == len(records), 'replay length')
    issues, failures = defaultdict(list), defaultdict(list)
    noise, observed, fields = Counter(), [], Counter()
    ring_value = rings(root)
    held = held_frame(snapshot) if any(row['edit_id'].startswith('p3_') for row in records.values()) else None
    combined = any(row['edit_id'].startswith('remap_pitch_percall') for row in records.values())
    remaining = {(str(line), option) for line in range(360, 364) for option in ('B', 'AB')} if combined else set()
    if revised:
        require(square, 'pass --square R57/square for new parity data')
        bands, plans, events = band_values(square), planned(), Snapshot('dd1c03e7ec3')
    for index, entry in records.items():
        name, edit = entry['mid'], entry['edit_id']
        if revised:
            fingerprint(entry)
        if edit.startswith('p3_'):
            result = held_p3(entry, held, issues, failures)
        elif edit == 'ccp_band_FA':
            binding, result = bands.pop(entry['source'])
            exact(entry, **binding)
        elif edit.startswith('ucp_'):
            result = inprocess(entry, plans, events)
        elif edit == 'remap_strip_percall':
            result = pack_cost(snapshot, entry)
        elif edit.startswith('remap_pitch_percall'):
            result = combined_cost(snapshot, entry, remaining)
        elif edit.startswith('ccp_'):
            result = ring_value(entry)
            if edit == 'ccp_RC' and not revised:
                issues['A time on C reference'].append(name)
        elif revised and edit.startswith(('sk_', 'ws_')):
            result = source_row(entry, stream_source(snapshot, entry), issues)
        else:
            result = source_row(entry, list(snapshot.lines(entry['source'])), issues)
        for key, value in result.items():
            if key == 'n':
                agrees = entry[key] == value
            elif value is None:
                agrees = not entry[key]
            else:
                agrees = entry[key] and abs(float(entry[key]) - value) <= .000501
            if agrees:
                fields[key] += 1
            else:
                failures[key].append((name, entry[key], value))
        if prior:
            reference = prior[index]
            exact(reference, mid=name, peer=snapshot.rev[:11], line=index, edit=edit)
            if revised:
                exact(reference, prior_mid=entry['mid_a5dd3377f7b'], peer_noise=entry['noise_pct'])
                require(float(reference['peer_pct']) == float(entry['meas_pct']), name)
            else:
                exact(reference, source=entry['source'])
            discrepancy = abs(float(reference['reconstructed_pct']) - result['meas_pct'])
            if discrepancy >= 5.01e-8:
                require(revised, name)
                issues['peer precision ' + edit].append((name, discrepancy))
                if discrepancy > (.00501 if edit == 'remap_strip_percall' else .00051):
                    failures['independent price reduction'].append((name, discrepancy))
        if edit.startswith(('e3', 'v1', 'v2', 'fairpair_')) or edit == 'e2_su0':
            noise['fixed ' + entry['noise_pct']] += 1
        else:
            noise['available' if entry['noise_pct'] else 'absent'] += 1
        observed.append(result['meas_pct'])
    require(len(observed) == len({row['mid'] for row in records.values()}), 'roster')
    if revised:
        require(not bands and not remaining and len(records) == (1018 if held else 926) + 8 * combined,
                'incomplete expanded ledger')
    if held:
        require(not held[2], 'missing P3 arm')
    print(snapshot.rev[:11], len(records), 'rows; peer checked:', bool(peer), 'fields:', dict(fields))
    print('noise attribution:', dict(noise))
    for label, names in issues.items():
        print('scope:', label, len(names), names[:5])
    for label, values in failures.items():
        print('ERROR', label, len(values), values[:3])
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rev')
    parser.add_argument('ring', type=Path)
    parser.add_argument('--peer')
    parser.add_argument('--square', type=Path)
    args = parser.parse_args()
    return audit(Snapshot(args.rev), args.ring, Snapshot(args.peer) if args.peer else None, args.square)


if __name__ == '__main__':
    raise SystemExit(main())
