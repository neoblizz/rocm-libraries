#!/usr/bin/env python3
"""Usage: imported by sweep12s.transport; test with pytest tools/sweep12s under the dxg mask."""

from copy import deepcopy
from types import ModuleType

from graph_origami.evidence import parse, require, sha, verified
from sweep12s.register import DATA, OUT, OWN


NODE = '2904c10d8f15e3cf6c967fd5b92170e82d7b7c1c5026c85b6f4a47e5e380c273'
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


def variant(raw, sku, worker=False):
    require(sku in (PRIMARY, ALT) and raw.count(PRIMARY.encode()) == 1, 'unexpected D21 source')
    if sku == PRIMARY:
        return raw
    raw = raw.replace(PRIMARY.encode(), ALT.encode())
    if not worker:
        return raw
    token = b'            missing = excluded(physical, card, bus_hash, historical)'
    require(raw.count(token) == 1, 'missing exclusion point')
    guard = f'''            require(record['node_sha256'] == {NODE!r} and len(assigned) == 8, 'wrong S5 node')
            omitted = {exclusions()!r}
            if physical in omitted:
                require(bus_hash == omitted[physical], 'changed excluded PCI bus')
                missing = ['S5 previously incomplete clock']
            else:
                require(bus_hash not in omitted.values() and not missing, 'S5 incomplete or excluded bus')'''
    return raw.replace(token, token + b'\n' + guard.encode())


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
