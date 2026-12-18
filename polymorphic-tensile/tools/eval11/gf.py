#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.gf  # masked CPU capacity check, not a registration."""

from collections import Counter, defaultdict
from math import prod

from eval10.timed import blob
from eval11 import additions, local_history as history, registry
from gfx1201_axis import frame
from graph_origami.evidence import encode, git, parse, require, sha, verified
from graph_origami.panel import local_kernel, uid_string
from perfwave9.panel import compact
from steer8.regime import auto_gsu


G1 = '007d9fce8540d2c0d3aa90f1aa78c8a3714dc75c'
SEED = 11007
HOST_UNITS = 32
LIMIT = 240
MINIMUM = 96


def historical_bindings(receipt):
    raw = verified(frame.OUT / 'receipts.jsonl', registry.BASE)
    words = [int(line.split()[5]) for row in map(parse, raw.splitlines())
             for line in row['stdout'].splitlines() if line.startswith('BIND ')]
    require(receipt['receipts_sha256'] == sha(raw) and len(words) == receipt['binds'] == 2594
            and set(words) == {receipt['traversal']} and receipt['host_units'] == HOST_UNITS
            and all(word >> 22 == HOST_UNITS for word in words), 'different historical device geometry')


def candidate(entry, item, state, problem, directory):
    size = item['sizeMapping']
    kernel = local_kernel(item)
    height, width, batch, depth = entry['shape']
    tile_m, tile_n, _ = size['macroTile']
    tiles = -(-height // tile_m) * -(-width // tile_n) * batch
    params = dict(mt0=tile_m, mt1=tile_n, du=size['depthU'], wg_threads=prod(size['workGroup']),
                  ga=size['globalAccumulation'], gsu=size['globalSplitU'])
    natural = auto_gsu(params, height, width, depth, batch, HOST_UNITS)
    require(batch == 1 and entry['ga'] == params['ga'] == 2 and entry['tiles'] == tiles
            and entry['stored'] == params['gsu'] == state['GlobalSplitU'] == -1
            and entry['natural'] == natural and entry['parts'] == (1 if natural > 1 else 2)
            and entry['band'] == 'GA2/auto/' + ('remove' if natural > 1 else 'add'), 'unexpected split or grid')
    uid = uid_string(int(entry['uid']))
    require(uid == kernel['uid'] == state['SolutionUID'] and entry['index'] == kernel['index']
            and entry['symbol'] == kernel['symbol_sha256'], 'wrong release key')
    row = dict(entry, uid=uid, M=height, N=width, K=depth, batch=batch, stratum=entry['band'],
               dtype=frame.TOKENS[problem['DataType']], dest=frame.TOKENS[problem['DestDataType']],
               layout=kernel['transA'] + kernel['transB'], size_class=frame.size_class(height, width, depth))
    row['problem'] = history.identity(row, directory)['problem']
    row['id'] = 'gf11-' + sha(compact([SEED, uid, row['problem']]))[:16]
    return row


def material():
    git('merge-base', '--is-ancestor', G1, 'origin/pt/codex-add11')
    census_raw = blob(G1, 'polymorphic-tensile/graph/add11/g1-census.json')
    census = parse(census_raw)
    historical_bindings(census['host'])
    directory, blocked, history_sha = history.load()
    audit = census['exposure']
    shapes = sorted({tuple(map(int, key.split('|')[1:4])) for key in blocked['problem']})
    require(sha(compact(shapes)) == audit['shapes_sha256'] and sha(compact(sorted(blocked['index']))) ==
            audit['indices_sha256'] and sha(encode(directory)) == census['release_sha256'], 'different G1 universe')
    raw = (registry.DATA.parent / 'codex-add11/g1-candidates.jsonl').read_bytes()
    require(sha(raw) == census['candidate_sha256'], 'different published G1 candidate set')
    by_file = defaultdict(dict)
    for item in map(parse, raw.splitlines()):
        if item['stored'] == 1:
            continue
        key = (tuple(item['shape']), item['index'])
        require(key not in by_file[item['file']], 'duplicate exact incumbent')
        by_file[item['file']][key] = item
    tables = parse(verified('graph/gfx1201-10/inventory.json', registry.BASE))['tables']
    require(census['tables'] == tables and len(tables) == 12 and by_file.keys() <= tables.keys(), 'changed release')
    rows = []
    for name, roster in by_file.items():
        problem, states, records, exact, meta = frame.read_table(frame.SOURCE / name)
        require(all(tables[name][key] == value for key, value in meta.items()), 'unbound table')
        for record in exact:
            index = record['index']
            key = (tuple(record['key']), index)
            if key in roster:
                item = records[index]
                row = candidate(roster.pop(key), item, states[item['libraryLogicIndex']], problem, directory)
                history.check([row], directory, blocked)
                rows.append(row)
        require(not roster, 'G1 row not in serialized table')
    require(len(rows) == len({row['id'] for row in rows}) == 2775 and
            len({row['code'] for row in rows}) == census['distinct_body_supply']['GA2']['auto_or_split'] == 341,
            'G1 candidate denominator')
    source = dict(revision=G1, census_sha256=sha(census_raw), candidates_sha256=sha(raw), history_sha256=history_sha)
    return rows, directory, blocked, source


def match(pool, directory, blocked):
    """For G1 the body → unpadded text map is bijective; other identities must refine that partition."""
    available = [row for row in pool if not any(history.identity(row, directory)[key] in blocked[key]
                                              for key in history.AXES)]
    for field in ('code', 'symbol', 'index', 'uid'):
        mapping = {}
        for row in available:
            require(mapping.setdefault(row[field], row['body']) == row['body'], 'non-unique body per ' + field)
    chosen = additions.match(available)
    require(0 < len(chosen) <= LIMIT, 'changed matching capacity')
    counts = Counter(row['stratum'] for row in chosen)
    screen = dict(eligible=len(available), eligible_texts=len({row['code'] for row in available}),
                  eligible_problems=len({row['problem'] for row in available}), matched=len(chosen),
                  files=len({row['file'] for row in chosen}), directions=counts,
                  hits=history.check(chosen, directory, blocked))
    return sorted(chosen, key=lambda row: row['id']), screen


if __name__ == '__main__':
    rows, directory, blocked, source = material()
    _, counts = match(rows, directory, blocked)
    print('Before pilot exclusions and ABI checks, not GF:', counts)
