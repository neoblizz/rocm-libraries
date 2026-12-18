#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval10.library [--panel L|L2] [--index] [--write]

Screen all compatible tables, then draw disjoint exact incumbents.
"""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re

from detaxis.registry import expand
from eval10 import census, confirmation, panel, strata
from graph_origami.backend import cache_hint
from graph_origami.evidence import ROOT, encode, parse, require, sha, verified
from perfwave9 import inline, inventory
from perfwave9.panel import IDENTITY, compact, save, supported
from perfwave9.panel_c import LIMITS
from perfwave9.panel_d import token
from steer8.wave2_sample import size_class


DATA = Path.home() / 'pt-data/codex-eval10'
EXTRA = {'EqBias': DATA / 'eqbias/Tensile/library/gfx942'}
RELEASES = {**inventory.RELEASES, **EXTRA}
CENSUS = 'eae17b5b0b29272c542c3b98432d4c41208170c4fe94975b41b595d2287bbd55'
SEED, LIMIT = 9421019, 1000
REGISTRATION = panel.OUT / 'l-plan.json'
SCREEN = panel.OUT / 'l-screen.json'
L2_LIMIT = 2000


def source(job):
    if job[0] in EXTRA:
        return inventory.load(job, cache_root=DATA / 'l-index')
    return inventory.load(job)


def history():
    previous, kernels, blocked, proof, releases = confirmation.history()
    prior = panel.plan('G')
    require(proof == prior['history'] and releases == prior['releases'], 'history before G changed')
    for row in prior['rows']:
        for field in (*IDENTITY, 'macro'):
            blocked[field].add(token(row, field))
    previous.extend(prior['rows'])
    proof['sha256'][str(confirmation.REGISTRATION.relative_to(ROOT))] = panel.G_PLAN
    for label in ('including_g', 'including_equality'):
        if label == 'including_equality':
            for job in inventory.tables(EXTRA):
                release, folder, prefix = job
                if release not in releases:
                    images = {path.name: sha(path.read_bytes()) for path in sorted(folder.iterdir())}
                    releases[release] = dict(images=images, tables={})
                header, items, _ = source(job)
                releases[release]['tables'][prefix] = header
                for index, item in items.items():
                    require((release, index) not in kernels, 'reused release index')
                    kernels[release, index] = item
        expand(list(kernels.values()), blocked)
        proof[label] = {key: len(values) for key, values in blocked.items()}
        proof[label + '_sha256'] = sha(encode({key: sorted(values) for key, values in blocked.items()}))
    require(all(token(row, field) in blocked[field] for row in previous for field in IDENTITY), 'prior exposure gap')
    return kernels, blocked, proof, releases


def after_l(kernels, blocked, proof, releases):
    prior = panel.plan('L')
    require(proof == prior['history'] and releases == prior['releases'], 'history before L changed')
    for row in prior['rows']:
        for field in (*IDENTITY, 'macro'):
            blocked[field].add(token(row, field))
    expand(list(kernels.values()), blocked)
    proof['sha256'][str(REGISTRATION.relative_to(ROOT))] = panel.L_PLAN
    proof['including_l'] = {key: len(values) for key, values in blocked.items()}
    proof['including_l_sha256'] = sha(encode({key: sorted(values) for key, values in blocked.items()}))
    return prior


def modes(path):
    entries = census.section(path.read_bytes(), b'Solutions').split(b'\n- ')[1:]
    fields = re.compile(rb'^(?:  )?(SolutionIndex|MbskPrefetchMethod): (\S+)', re.M)
    result = {}
    for entry in entries:
        values = dict(fields.findall(entry))
        index = int(values[b'SolutionIndex'])
        require(index not in result, 'ambiguous source index')
        result[index] = int(values.get(b'MbskPrefetchMethod', -1))
    return result


def schedule(item, blocked, mbsk):
    reason = supported(item, blocked)
    if reason:
        return reason
    size = item['recipe']['size']
    if item['threads'] not in (128, 256) or size['matrixInstruction'] != [16, 16, 8 if item['dtype'] == 'f32' else 16, 1]:
        return 'matrix_or_workgroup'
    if any(cache_hint(size, operand) for operand in ('A', 'B')):
        return 'outside_zero_hint_contract'
    if size['globalAccumulation'] == 3 and mbsk != 0:
        return 'other_mbsk_schedule'
    return None


def candidate(shape, kernel, blocked):
    rows, cols, batch, depth = shape
    if batch * 4 * ((rows + cols) * depth + rows * cols) > LIMITS['allocation']:
        return 'allocation_bound', None
    reason, row = strata.candidate(shape, kernel, blocked)
    if row is None:
        return reason, None
    split = max(row['natural'], row['parts'])
    if row['ga'] == 3 and batch != 1:
        return 'inline_batch', None
    if row['ga'] == 3 and row['tiles'] * kernel['sync_per_wg'] > 409600 * 16:
        return 'synchronizer_capacity', None
    if split not in ((2,) if row['ga'] == 2 else (2, 4, 8)):
        return 'outside_frozen_split_counts', None
    refused = inline.refusal(row, split)
    if refused:
        return refused, None
    row['id'] = 'pw10-' + sha(compact([SEED, row['uid'], row['problem']]))[:16]
    return 'eligible', row


def screen(job, blocked, header, population):
    release, folder, prefix = job
    actual, items, choices = source(job)
    file = f"gfx942/{inventory.matching(release)}/{header['file']}"
    require(header == actual and population['sha256'] == header['source'] and population['keys'] == len(choices),
            'source/release mismatch')
    mbsk = modes(census.BASE / file)
    serialized = inventory.read(folder / (prefix + '.dat.zlib'))
    limits = {item['index']: [pred['value'] for pred in item['problemPredicate']['value']
                              if pred['type'] == 'GlobalSplitUCheckMinK'] for item in serialized['solutions']}
    reasons, macros = {}, {}
    for index, item in items.items():
        reasons[index] = schedule(item, blocked, mbsk[item['logic_index']])
        if not reasons[index]:
            require(limits[index] == [[32, item['recipe']['size']['globalSplitU']]], 'serialized split predicate')
        height, width = map(int, item['macro'].split('|')[2:4])
        macros[index] = census.macro_class(height, width)
    counts, examples, options = defaultdict(Counter), defaultdict(dict), defaultdict(dict)
    for shape, index in choices:
        rows, cols, _, depth = shape
        cell = macros[index] + '/' + size_class(rows, cols, depth)
        reason = reasons[index]
        row = None
        if not reason:
            reason, row = candidate(shape, items[index], blocked)
        counts[cell][reason] += 1
        if reason not in examples[cell]:
            examples[cell][reason] = dict(key=shape, index=index, uid=items[index]['recipe']['uid'])
        if row is not None:
            row.update(logic_file=file, macro_class=macros[index], stratum=cell)
            band = (row['uid'], row['natural'] > 1, row['problem'] if release in EXTRA else None)
            if band not in options[cell] or row['id'] < options[cell][band]['id']:
                options[cell][band] = row
    require(population['strata'] == {cell: sum(count.values()) for cell, count in counts.items()},
            'serialized strata differ from source')
    details = dict(release=release, table=prefix, dtype=population['dtype'], layout=population['layout'],
                   keys=header['keys'], solutions=len(items), by_stratum=counts, first_example=examples)
    return details, {(file, cell): list(values.values()) for cell, values in options.items()}


def choose(options, limit=LIMIT):
    """Scarce files first, then a round-robin over file × stratum cells."""
    cells = defaultdict(list)
    for key, rows in options.items():
        cells[key[0]].append(key)
    picks, seen, directions = [], set(), Counter()

    def priority(row):
        return directions[row['ga'], row['natural'] > 1], row['id']

    def take(key):
        remaining = [row for row in options[key] if all((field, row[field]) not in seen for field in IDENTITY)]
        if not remaining or len(picks) == limit:
            return False
        picked = min(remaining, key=priority)
        seen.update((field, picked[field]) for field in IDENTITY)
        directions[picked['ga'], picked['natural'] > 1] += 1
        picks.append(picked)
        return True

    order = sorted(options, key=lambda key: (len(options[key]), key))
    first = set()
    for file in sorted(cells, key=lambda name: (sum(len(options[key]) for key in cells[name]), name)):
        for key in order:
            if key[0] == file and take(key):
                first.add(key)
                break
    remaining = [key for key in order if key in first or take(key)]
    while remaining and len(picks) < limit:
        remaining = [key for key in remaining if take(key)]
    return picks


def next_incumbents(options, prior, limit=L2_LIMIT):
    """Fill the least covered direction, then file × stratum, using only prior identities and counts."""
    directions = Counter(map(panel.category, prior))
    cells = Counter((row['logic_file'], row['stratum']) for row in prior)
    queues = defaultdict(list)
    for key, rows in options.items():
        for row in rows:
            queues[panel.category(row), key].append(row)
    for queue in queues.values():
        queue.sort(key=lambda row: row['id'], reverse=True)
    chosen, seen = [], set()
    while queues and len(chosen) < limit:
        def priority(group):
            direction, key = group
            return directions[direction], cells[key], len(queues[group]), queues[group][-1]['id']

        group = min(queues, key=priority)
        row = queues[group].pop()
        if not queues[group]:
            del queues[group]
        identity = {(field, token(row, field)) for field in IDENTITY}
        if seen.isdisjoint(identity):
            seen.update(identity)
            chosen.append(row)
            direction, key = group
            directions[direction] += 1
            cells[key] += 1
    return chosen


def census_delta(coverage, prior):
    raw = verified(SCREEN, panel.L_PIN)
    original = parse(raw)
    require(sha(raw) == prior['screen_sha256'] and coverage['census_sha256'] == original['census_sha256']
            and coverage['files'].keys() == original['files'].keys(), 'different L2 census')
    for name, info in coverage['files'].items():
        old = original['files'][name]
        require(info['keys'] == old['keys'] and info['by_stratum'].keys() == old['by_stratum'].keys(), 'source drift')
        info['selected_l'] = old['selected']
        info['eligible_delta'] = {cell: counts.get('eligible', 0) - old['by_stratum'][cell].get('eligible', 0)
                                  for cell, counts in info['by_stratum'].items()}
        require(max(info['eligible_delta'].values()) <= 0, 'newly eligible L2 key')
    coverage['delta_from_l'] = dict(
        l_screen_sha256=sha(raw), source_files=0, source_keys=0,
        reasons={key: coverage['reasons'].get(key, 0) - original['reasons'].get(key, 0)
                 for key in coverage['reasons'].keys() | original['reasons'].keys()},
        **{key: coverage[key] - original[key] for key in ('eligible_cells', 'selected_cells', 'selected_files', 'selected')})


def draw(group='L'):
    raw = verified(census.OUTPUT, '44453664903')
    require(sha(raw) == CENSUS, 'different source census')
    expected = {path: item for path, item in parse(raw)['files'].items() if item['reason'] == 'check_serialized_release'}
    kernels, blocked, proof, releases = history()
    prior = after_l(kernels, blocked, proof, releases) if group == 'L2' else None
    files, options, totals = {}, {}, Counter()
    for job in inventory.tables(RELEASES):
        release, _, prefix = job
        header = releases[release]['tables'][prefix]
        file = f"gfx942/{inventory.matching(release)}/{header['file']}"
        require(file not in files, 'repeated logic file')
        files[file], choices = screen(job, blocked, header, expected[file])
        options.update(choices)
        for count in files[file]['by_stratum'].values():
            totals.update(count)
    require(files.keys() == expected.keys(), 'missing serialized tables')
    rows = next_incumbents(options, prior['rows']) if prior else choose(options)
    selected = Counter((row['logic_file'], row['stratum']) for row in rows)
    for file, info in files.items():
        info['selected'] = {cell: selected[file, cell] for cell in info['by_stratum']}
    for field in (*IDENTITY, 'id'):
        values = {token(row, field) for row in rows}
        require(len(values) == len(rows) and values.isdisjoint(blocked.get(field, set())), group + ' overlap: ' + field)
    chosen = {row['uid']: kernels[row['release'], row['index']] for row in rows}
    for kernel in chosen.values():
        kernel.pop('aliases')
    coverage = dict(schema='eval10/logic-screen/1', census_sha256=CENSUS, reasons=totals, files=files,
                    scope='First exclusion reason per exact source key; candidate keys are not attempted launches.',
                    eligible_cells=len(options), selected_cells=len(selected), selected=len(rows),
                    selected_files=len({row['logic_file'] for row in rows}))
    if prior:
        census_delta(coverage, prior)
    frame = dict(schema='eval10/library/1', cohort=group, seed=SEED, limit=L2_LIMIT if prior else LIMIT,
                 history=proof, releases=releases,
                 census_sha256=CENSUS, screen_sha256=sha(compact(coverage)),
                 primary=dict(method='Fp', comparator='F0', seed=10036 if prior else 10034, draws=10000,
                              population=f'all priced {group} rows'),
                 secondary=['GA x direction', 'dtype', 'layout', 'size_class', 'macro_class'],
                 eligibility='Through G and Equality alias closure. Strict split on the serialized incumbent. '
                             'Retain all EqBias options; GridBased minimum hash per UID, stratum and direction. '
                             'Prioritize files then file x stratum; no substitution, no timed screening.',
                 limits=dict(allocation=LIMITS['allocation'], logical=strata.SPACE, padded=strata.PREFERENCE),
                 rows=rows, kernels=chosen)
    if prior:
        frame.update(schema='eval10/library/2', kernels_sha256=sha(compact(chosen)),
                     eligibility='Through L and aliases. Same L screen and candidate hashes. Least covered GA x direction, '
                                 'then file x stratum across L and current draw. No price or label input.',
                     regularity=dict(population='1->2 only, plan order', method='Spearman with resampled midranks',
                                     outcome='first-pass median_us[T] - median_us[S]',
                                     predictor='workspace_bytes[T] - workspace_bytes[S]', alongside='median_us[S]',
                                     seed=10036, draws=10000, confirm='workspace 2.5th percentile > 0.5'))
    return frame, coverage


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--panel', choices=('L', 'L2'), default='L')
    parser.add_argument('--index', action='store_true')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.index:
        for job in inventory.tables(EXTRA):
            print(inventory.index_table(job, cache_root=DATA / 'l-index'))
    frame, coverage = draw(args.panel)
    records = {'screen': coverage, 'plan': frame}
    if args.panel == 'L2':
        records['kernels'] = frame.pop('kernels')
    for name, content in records.items():
        path = panel.OUT / f'{args.panel.lower()}-{name}.json'
        raw = compact(content)
        require(len(raw) < 5_000_000, 'oversized publication')
        print(path.name, sha(raw), len(raw), flush=True)
        save(path, raw, args.write)
    print(coverage['reasons'], coverage['selected_files'], coverage['selected_cells'])
    print(Counter((row['ga'], row['natural']) for row in frame['rows']))
