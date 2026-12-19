#!/usr/bin/env python3
"""Usage: imported by sweep12s.transport; test with pytest tools/sweep12s under the dxg mask."""

from copy import deepcopy
from types import ModuleType

from graph_origami.evidence import parse, require, sha, verified
from sweep12s.register import DATA, OUT, OWN


NODE = '2904c10d8f15e3cf6c967fd5b92170e82d7b7c1c5026c85b6f4a47e5e380c273'
SECOND = 'ae9e5ea847de0d1f78a327f2f9b7e3193dcf2bbcb26c8f2b4611bd759e17848b'
ALT = 'M3000108'
PRIMARY = 'M3000100'


def exclusions():
    summary = parse(verified(OUT / 's12-inv02.json', OWN))
    require(summary['array'] == '68907831' and set(summary['tasks']) == {'0', '1'}, 'wrong discovery')
    missing = {}
    for item in summary['tasks'].values():
        require(item['node_sha256'] == NODE and len(item['devices']) == 8, 'not the approved node')
        for slot, card in item['devices'].items():
            if not card['mclk_mhz'] or not card['sclk_mhz']:
                require(missing.setdefault(slot, card['bus_sha256']) == card['bus_sha256'], 'unstable PCI bus')
    require(set(missing) == {'0', '1'}, 'wrong permanent exclusions')
    return missing


def variant(raw, sku, worker=False, node=NODE):
    require(sku in (PRIMARY, ALT) and raw.count(PRIMARY.encode()) == 1, 'unexpected D21 source')
    if sku == PRIMARY:
        return raw
    raw = raw.replace(PRIMARY.encode(), ALT.encode())
    if not worker:
        return raw
    token = b'            missing = excluded(physical, card, bus_hash, historical)'
    require(raw.count(token) == 1, 'missing exclusion point')
    require(node in (NODE, SECOND), 'unknown M3000108 node')
    omitted = exclusions() if node == NODE else {}
    guard = f'''            require(record['node_sha256'] == {node!r} and len(assigned) == 8, 'wrong S5 node')
            omitted = {omitted!r}
            if physical in omitted:
                require(bus_hash == omitted[physical], 'changed excluded PCI bus')
                missing = ['S5 previously incomplete clock']
            else:
                require(bus_hash not in omitted.values() and not missing, 'S5 incomplete or excluded bus')'''
    return raw.replace(token, token + b'\n' + guard.encode())


def alternate(worker):
    summary = parse(verified(OUT / 's12-inv04.json', OWN))
    require(summary['array'] == '624091' and set(summary['tasks']) == {'0', '1'}, 'alternate discovery')
    module = ModuleType('alternate_worker')
    raw = variant(worker, ALT, True, SECOND)
    exec(compile(raw, 'alternate_worker.py', 'exec'), module.__dict__)
    matches = []
    for task, report in summary['tasks'].items():
        directory = DATA / 's12-inv04/out' / task
        original = (directory / 'receipt.json').read_bytes()
        require(sha(original) == report['receipt_sha256'] and report['node_sha256'] == SECOND and report['idle'],
                'wrong alternate receipt')
        record = parse(original)
        require(record['worker'] == sha(worker) and record['rocm'] == '7.2.3' and len(report['devices']) == 8,
                'wrong alternate inventory')
        identity = {card['bus_sha256']: card for card in report['devices'].values()}
        require(len(identity) == 8 and all(card['sku'] == ALT and card['compute_mode'] == 'SPX' and
                card['memory_mode'] == 'NPS1' and card['cu'] == 304 and card['power_cap_w'] == 750 and
                card['mclk_mhz'] > 0 and card['sclk_mhz'] > 0 and card['runtime'] == 70253211 and
                module.witnessed(dict(card['pci'], global_pool_kib=201310208), module.D21B)
                for card in identity.values()), 'incomplete native clocks, modes or PCI')
        matches.append(set(identity))
    require(matches[0] == matches[1], 'changed alternate buses')
    return sorted(matches[0])


def live_tests(worker, folder):
    module = ModuleType('alternate_worker')
    raw = variant(worker, ALT, True, SECOND)
    exec(compile(raw, 'alternate_worker.py', 'exec'), module.__dict__)
    record = parse((folder / 'receipt.json').read_bytes())
    identities = [dict(parse((folder / f'hip{index}').read_bytes()),
                       pci=parse((folder / f'pci{index}.json').read_bytes())) for index in range(8)]
    def bind(data):
        return module.binding(data, (folder / 'bus').read_text(), (folder / 'driver').read_text(), identities)
    result = bind(record)
    require(record['binding'] == dict(result, hip_sha256=record['binding']['hip_sha256']) and
            record['worker'] == sha(raw), 'alternate binding drift')
    for field, value in [('mclk_mhz', None), ('sclk_mhz', None), ('sku', PRIMARY), ('power_cap_w', 700),
                         ('node_sha256', NODE)]:
        changed = deepcopy(record)
        if field == 'node_sha256':
            changed[field] = value
        else:
            changed['cards']['0'][field] = value
        try:
            bind(changed)
        except ValueError:
            continue
        raise ValueError('alternate guard failed: ' + field)
    return sha(raw)


def inputs(worker, task):
    directory = DATA / 's12-inv02/out' / task
    inventory = parse(verified(OUT / 's12-inv02.json', OWN))['tasks'][task]
    raw = (directory / 'receipt.json').read_bytes()
    record = parse(raw)
    require(sha(raw) == inventory['receipt_sha256'] and record['worker'] == sha(worker) and
            record['node_sha256'] == NODE and record['pci_only'] and record['idle'], 'inventory receipt')
    identities = []
    for index in range(8):
        hip = parse((directory / f'hip{index}').read_bytes())
        pci = parse((directory / f'pci{index}.json').read_bytes())
        identities.append(dict(hip, pci=pci))
    module = ModuleType('s5_worker')
    exec(compile(variant(worker, ALT, True), 's5_worker.py', 'exec'), module.__dict__)
    return module, (record, (directory / 'bus').read_text(), (directory / 'driver').read_text(), identities), inventory


def reconstruct(worker, task):
    module, args, inventory = inputs(worker, task)
    result = module.binding(*args)
    for card in result['devices'].values():
        original = inventory['devices'][card['smi']]
        require(card['bus_sha256'] == original['bus_sha256'] and card['pci'] == dict(original['pci'], global_pool_kib=201310208)
                and all(card[key] == original[key] for key in ('driver', 'runtime', 'sku', 'power_cap_w')),
                'uncommitted historical witness')
    require(len(result['devices']) == 6 and len(result['excluded']) == 2, 'incorrect S5 subset')
    return result


def verify(worker):
    first = reconstruct(worker, '0')
    require(first == reconstruct(worker, '1'), 'different live inventories')
    module, args, _ = inputs(worker, '1')
    selected = next(iter(first['devices'].values()))['smi']
    checks = [(['node_sha256'], '0' * 64), (['agents', 0, 'cu'], 152),
              (['agents', 0, 'global_pool_kib'], 1), (['rocm'], '7.2.3'), (['idle'], False)]
    for key, value in [('sku', PRIMARY), ('sclk_mhz', None), ('mclk_mhz', None), ('compute_mode', 'CPX'),
                       ('memory_mode', 'NPS2'), ('power_cap_w', 600)]:
        checks.append((['cards', selected, key], value))
    for key, value in [('vendor', '0x0000'), ('device', '0x74a9'), ('revision', '0x01'), ('vram_bytes', 0)]:
        checks.append((['hip', 2, 'pci', key], value))
    checks.append((['hip', 2, 'runtime'], 70253211))
    for fields, value in checks:
        data = deepcopy(args)
        owner = data[3] if fields[0] == 'hip' else data[0]
        for field in fields[int(fields[0] == 'hip'):-1]:
            owner = owner[field]
        owner[fields[-1]] = value
        try:
            module.binding(*data)
        except ValueError:
            continue
        raise ValueError('accepted malformed witness: ' + str(fields))
    record, bus, driver, identities = deepcopy(args)
    for slot in exclusions():
        record['cards'][slot]['mclk_mhz'] = 1100
    require(module.binding(record, bus, driver, identities) == first, 'restored excluded device')
    return dict(worker_sha256=sha(variant(worker, ALT, True)), negatives=len(checks),
                recovered_clocks_still_excluded=True, binding=first)


if __name__ == '__main__':
    from sweep12s.transport import source
    from perfwave9.panel import compact

    checks = verify(source('orchestration/slurm_worker.py'))
    print(compact(checks).decode(), end='')
