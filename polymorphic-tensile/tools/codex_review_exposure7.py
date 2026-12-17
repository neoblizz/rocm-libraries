#!/usr/bin/env python3
"""Usage: tools/codex_review_exposure7.py [--keys]. Rebuild phase-six exclusions on CPU."""

import argparse
from collections import Counter, defaultdict
from math import ceil
import re

from codex_review_history6 import blob, key
from graph_origami.evidence import encode, git, parse, require, sha, unique, verified
from graph_origami.fresh import equality
from graph_origami.panel import LOGIC, uid_string, validate_uid


BASE = 'd611b122582978d5cc43b7bc5c80854277527d26'
PRIMARY = 'gfx942'
LOCAL = 'gfx1201'
FIELDS = ('body', 'symbol', 'uid', 'macro', 'problem', 'tile')


def pin(revision, branch):
    require(re.fullmatch('[0-9a-f]{10,40}', revision), 'expected a commit ID')
    full = git('rev-parse', '--verify', revision + '^{commit}')
    git('merge-base', '--is-ancestor', BASE, full)
    git('merge-base', '--is-ancestor', full, 'origin/' + branch)
    return full


def inverse(arch, images):
    return images[f'TensileLiteLibrary_lazy_{arch}_UidMapping.dat.zlib']


def identity(alias):
    index, symbol = alias['index'], alias['symbol']
    require(type(index) is int and index >= 0 and re.fullmatch('[0-9a-f]{64}', symbol), 'invalid identity')
    return index, validate_uid(alias['uid']), symbol


def keys(row, aliases, body, mapping):
    """Use aliases of the selected text, not just the selected alias of that text."""
    cell, arch = row['cell'], row['arch']
    require(arch == cell['arch'] and arch in (PRIMARY, LOCAL), 'wrong architecture')
    shape = tuple(cell[field] for field in ('M', 'N', 'K', 'batch'))
    tile = tuple(cell[field] for field in ('MT0', 'MT1', 'DU'))
    require(all(type(value) is int and value > 0 for value in (*shape, *tile)), 'bad cell')
    require(row['problem'] == key(arch, *shape) and row['macro'] == key(arch, cell['dtype'], *tile),
            'problem or macro drift')
    require(all(re.fullmatch('[0-9a-f]{64}', digest) for digest in (body, mapping)), 'bad digest')
    records = [identity(alias) for alias in aliases]
    require(identity(row) in records and len(records) == len({record[0] for record in records})
            == len({record[1] for record in records}), 'unbound or duplicate alias')
    return dict(body={body}, macro={row['macro']}, problem={row['problem']}, tile={key(arch, *tile)},
                index={key(arch, mapping, index) for index, _, _ in records},
                uid={uid for _, uid, _ in records}, symbol={symbol for _, _, symbol in records})


def extend(target, source):
    for field, values in source.items():
        target[field].update(values)


def counts(values):
    return {name: len(items) for name, items in sorted(values.items())}


def prior():
    pin(BASE, 'polymorphic-tensile')
    ledger = parse(blob(BASE, 'graph/steer5/exposure-ledger.json'))
    split = parse(blob(BASE, 'graph/splitx/plan.json'))
    crosswalk = parse(blob(BASE, 'graph/splitx/aliases.json'))
    require(sha(encode(split)) == crosswalk['plan_sha256'] and len(split['rows']) == 60, 'changed split plan')
    local_mapping = inverse(LOCAL, split['panels'][LOCAL]['images'])
    require(local_mapping == parse(blob(BASE, 'graph/origami/fresh.json'))['uid_mapping_sha256'],
            'historical release mismatch')
    history, stats = defaultdict(set), {}
    for tier in ('hard', 'soft'):
        values = ledger['keys'][tier]
        require(counts(values) == ledger['counts'][tier], 'incomplete ledger')
        for field in FIELDS:
            history[field].update(values[field] if field != 'uid' else (uid_string(int(uid)) for uid in values[field]))
        for pair in values['index']:
            arch, index = pair.split('|')
            require(arch == LOCAL and str(int(index)) == index, 'unknown historical index namespace')
            history['index'].add(key(arch, local_mapping, index))
    stats['ledger'] = counts(history)
    additions = defaultdict(set)
    for name, cases, bodies, aliases in (('demand/panel', 111, 111, 191), ('kstart/probe', 8, 8, 10),
                                       ('kstart/panel', 19, 19, 23), (PRIMARY, 25, 25, 32), (LOCAL, 35, 28, 41)):
        planned = defaultdict(set)
        if name in split['panels']:
            panel = split['panels'][name]
            mapping = inverse(name, panel['images'])
            rows = [row for row in split['rows'] if row['arch'] == name]
            groups = crosswalk['panels'][name]['groups']
            by_id = unique((tag, body) for body, group in groups.items() for tag in group['cases'])
            require(by_id.keys() == {row['id'] for row in rows}, 'partial crosswalk')
        else:
            panel = parse(blob(BASE, 'graph/origami/' + name + '.json'))
            mapping = inverse(PRIMARY, panel['device']['images'])
            rows = panel['rows']
        require(len(rows) == len({row['id'] for row in rows}) == cases
                and {row['uid'] for row in rows} == panel['kernels'].keys(), 'wrong support')
        for row in rows:
            kernel = panel['kernels'][row['uid']]
            body = kernel['abi']['text_sha256']
            if name in split['panels']:
                require(by_id[row['id']] == body and groups[body]['macro'] == row['macro'], 'crosswalk mismatch')
                group = groups[body]
            else:
                require(row.get('text', row.get('body')) == body, 'text mismatch')
                group = kernel
            extend(planned, keys(row, group['aliases'], body, mapping))
        require(len(planned['body']) == bodies and len(planned['uid']) == len(planned['index']) == aliases,
                'changed alias or text coverage')
        require(not (planned['body'] & additions['body']), 'shared historical text')
        stats[name] = counts({field: values - history[field] for field, values in planned.items()})
        extend(additions, planned)
    extend(history, additions)
    stats['union'] = counts(history)
    return dict(history), stats


def anchor(arch, uid, kernel, shape):
    recipe = kernel['recipe']
    size = recipe['size']
    rows, cols, batch, depth = shape
    height, width, single = size['macroTile']
    require(batch == single == 1 and uid == recipe['uid'] and recipe['arch'] == arch, 'wrong anchor')
    cell = dict(arch=arch, M=rows, N=cols, K=depth, batch=batch, MT0=height, MT1=width, DU=size['depthU'],
                dtype='bf16')
    return dict(uid=uid, arch=arch, index=recipe['index'], symbol=recipe['symbol_sha256'], cell=cell,
                macro=kernel['macro'], problem=key(arch, rows, cols, depth, batch))


def inventory(revision, exclusions):
    document = parse(blob(pin(revision, 'pt/codex-splitcost'), 'graph/splitcost/inventory.json'))
    require(document['base'] == BASE and set(document['panels']) == {PRIMARY, LOCAL}, 'wrong inventory')
    result = {}
    for arch, panel in document['panels'].items():
        mapping = inverse(arch, panel['images'])
        seen, shape_ids, support = defaultdict(set), defaultdict(list), Counter()
        layouts = ['NN', 'TN'] if arch == PRIMARY else ['TN']
        logic = {}
        for layout in layouts:
            source = panel['sources'][layout]
            raw = verified(LOGIC / source['path'], BASE)
            require(sha(raw) == source['sha256'], 'logic drift')
            problem, states, exact = equality(raw)
            require(problem['DataType'] == problem['DestDataType'] == 7 and not problem['TransposeB']
                    and bool(problem['TransposeA']) == (layout == 'TN'), 'dtype or layout')
            logic[layout] = states, unique((tuple(shape[:4]), choice[0]) for shape, choice in exact)
        max_under = 0
        for uid, kernel in panel['kernels'].items():
            states, choices = logic[kernel['layout']]
            state = states[kernel['logic_index']]
            size = kernel['recipe']['size']
            height, width, _ = size['macroTile']
            step = size['depthU']
            slots = size['CUOccupancy'] * (304 if arch == PRIMARY else 32)
            require((uid, height, width, step, 1) == tuple(state[name] for name in (
                'SolutionUID', 'MacroTile0', 'MacroTile1', 'DepthU', 'GlobalSplitU')), 'not the source incumbent')
            require(kernel['anchors'] and state['StreamK'] == 0 and state['GlobalSplitUAlgorithm'] == 'MultipleBuffer'
                    and size['globalSplitU'] == 1
                    and size['globalAccumulation'] == 2 and size['workspaceSizePerElemC'] == 4,
                    'unsupported incumbent')
            for shape in kernel['anchors']:
                require(choices[tuple(shape)] == kernel['logic_index'], 'different source choice')
                row = anchor(arch, uid, kernel, shape)
                extend(seen, keys(row, kernel['aliases'], kernel['abi']['text_sha256'], mapping))
                shape_ids[row['problem']].append([kernel['layout'], row['index']])
                rows, cols, _, depth = shape
                tiles = ceil(rows / height) * ceil(cols / width)
                under = 2 * tiles < slots
                parts = 4 if under else 2
                support['matched'] += 1
                if under:
                    max_under = max(depth, max_under)
                    support['long_under_before_caps'] += int(depth >= 6144)
                if (not any(value % 16 for value in shape[:2] + shape[3:]) and depth >= max(512, parts * step)
                        and depth <= 65536 and rows * cols * depth >= 1 << 26
                        and (rows + cols) * depth + 3 * rows * cols <= 256 << 20
                        and parts * rows * cols <= 32 << 20 and parts * tiles * height * width <= 64 << 20):
                    support[('long_under' if depth >= 6144 else 'short_under') if under else
                            ('near' if tiles < slots else 'full')] += 1
        require(dict(support) == panel['shipped'] and len(seen['body']) == panel['distinct']
                and len(panel['kernels']) == panel['available'], 'inventory support')
        for field, values in seen.items():
            if field != 'tile':
                require(not values & exclusions[field], 'historical ' + field)
        result[arch] = dict(aliases=counts(seen), support=support, max_under_K=max_under,
                            shared={case: ids for case, ids in shape_ids.items() if len(ids) > 1},
                            untyped_tile_intersection=len(seen['tile'] & exclusions['tile']))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--keys', action='store_true', help='emit exclusion keys rather than incremental counts')
    mode.add_argument('--inventory', metavar='C1_SHA', help='check committed anchors against source and exclusions')
    args = parser.parse_args()
    exclusions, report = prior()
    if args.inventory:
        report = inventory(args.inventory, exclusions)
    print(encode({field: sorted(values) for field, values in exclusions.items()} if args.keys else report).decode(),
          end='')
