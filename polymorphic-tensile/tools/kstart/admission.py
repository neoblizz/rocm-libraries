#!/usr/bin/env python3
"""Usage: imported by kstart.panel; CPU release joins and dispatch preflight."""

from graph_origami.evidence import encode, parse, require, sha, verified
from graph_origami.fresh import numeric
from graph_origami.panel import uid_string
from kstart.registry import (DATA, FIELDS, KEYS, LEDGER, STEER, STORE, blob, collision, exclusions,
                             release)
from kstart.worker import DESIGN, schedule


def natural(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def preflight(plan, stage='gate', freeze=None):
    rows, kernels = plan['rows'], plan['kernels']
    require(stage in ('probe', 'gate', 'measure') and {row['uid'] for row in rows} == kernels.keys(),
            'missing or extra registered kernel')
    for row in rows:
        kernel = kernels[row['uid']]
        recipe = kernel['recipe']
        launch = row['launch']
        require(len(launch) == 12 and all(natural(value) for value in
                [row['index'], recipe['index'], *launch[:3], *launch[4:6], *launch[7:]])
                and 0 < launch[5] == numeric(row['uid']) and uid_string(launch[5]) == row['uid'] == recipe['uid']
                and launch[4] == recipe['index'] == row['index'], 'launch UID or index mismatch')
        aliases = kernel['aliases']
        require(all(natural(item['index']) for item in aliases) and aliases.count(
            {key: row[key] for key in ('uid', 'index', 'symbol')}) == 1, 'no unique release alias')
    return schedule(stage, plan, freeze)


def macro(kernel):
    size = kernel['recipe']['size']
    height, width, _ = size['macroTile']
    return f'gfx942|bf16|{height}|{width}|{size["depthU"]}'


def crosswalk(kernels, blocked):
    """Join even soft index, UID and symbol proxies *before* checking any candidate."""
    indices = {}
    for key in sorted(blocked['index']):
        arch, number = key.split('|')
        if arch != 'gfx942':
            continue
        require(str(int(number)) == number, 'noncanonical historical index')
        kernel = kernels.get(int(number))
        indices[key] = None if kernel is None else dict(body=kernel['abi']['text_sha256'],
                                                        macro=macro(kernel), aliases=kernel['aliases'])
    matches = []
    for index, kernel in kernels.items():
        recipe = kernel['recipe']
        fields = dict(index=f'gfx942|{index}', uid=str(numeric(recipe['uid'])), symbol=recipe['symbol_sha256'],
                      body=kernel['abi']['text_sha256'])
        hits = [field for field, value in fields.items() if value in blocked[field]]
        if hits:
            matches.append(dict(index=index, hits=hits, body=fields['body']))
    bodies = {match['body'] for match in matches}
    for index, kernel in kernels.items():
        body, recipe = kernel['abi']['text_sha256'], kernel['recipe']
        if body in bodies:
            blocked['body'].add(body)
            blocked['macro'].add(macro(kernel))
            blocked['index'].add(f'gfx942|{index}')
            blocked['uid'].add(str(numeric(recipe['uid'])))
            blocked['symbol'].add(recipe['symbol_sha256'])
    return dict(indices=indices, direct_hits=matches, bodies=len(bodies),
                expanded_indices=sum(kernel['abi']['text_sha256'] in bodies for kernel in kernels.values()),
                expanded_macros=sorted({macro(kernel) for kernel in kernels.values()
                                        if kernel['abi']['text_sha256'] in bodies}))


def check_exposure(rows, selected, device):
    _, kernels, original = release()
    require(encode(device) == encode(original), 'different release')
    ledger = blob(STEER, 'graph/steer5/exposure-ledger.json')
    history = (DATA / 'keys.json').read_bytes()
    require(sha(ledger) == LEDGER and sha(history) == KEYS, 'different history')
    tiers = {tier: dict(total=len(values['index']), gfx942=[key for key in values['index']
                                                           if key.startswith('gfx942|')])
             for tier, values in parse(ledger)['keys'].items()}
    tiers['review'] = parse(history)['gfx942']['indices']
    require(not tiers['review'], 'unresolved reviewer indices')
    blocked, _ = exclusions()
    joined = crosswalk(kernels, blocked)
    probe_bytes = verified(STORE / 'probe.json', DESIGN)
    probe = parse(probe_bytes)
    candidates = verified(STORE / 'probe-candidates.json', DESIGN)
    require(len(preflight(probe, 'probe')) == 8 and probe['device'] == device and
            sha(candidates) == probe['exposure']['candidates_sha256'], 'wrong probe')
    for group, registry in [(probe['rows'], probe['kernels']), (rows, selected)]:
        for row in group:
            kernel = kernels[row['index']]
            require(encode(registry[row['uid']]) == encode(kernel) and row['macro'] == macro(kernel)
                    and not collision(row, kernel, blocked) and not any(
                        f'gfx942|{alias["index"]}' in blocked['index'] for alias in kernel['aliases']),
                    'release crosswalk collision')
    for candidate, row in zip(parse(candidates), probe['rows'], strict=True):
        require(all(candidate[name] == row[name] for name in ('id', 'arch', *FIELDS)), 'different probe candidates')
    reserved = {name: {row[name] for row in probe['rows']} for name in FIELDS}
    for kernel in probe['kernels'].values():
        for alias in kernel['aliases']:
            for name in ('uid', 'index', 'symbol'):
                reserved[name].add(alias[name])
            reserved['macro'].add(macro(kernels[alias['index']]))
    for row in rows:
        require(not any(row[name] in reserved[name] for name in FIELDS), 'probe key overlap')
        for alias in selected[row['uid']]['aliases']:
            require(not any(alias[name] in reserved[name] for name in ('uid', 'index', 'symbol'))
                    and macro(kernels[alias['index']]) not in reserved['macro'], 'probe alias overlap')
    return dict(ledger_indices=tiers, release_join=joined, design=DESIGN, probe_sha256=sha(probe_bytes),
                probe_candidates_sha256=sha(candidates), reserved={key: sorted(values) for key, values in reserved.items()},
                aliases=sum(len(kernel['aliases']) for kernel in selected.values()))
