#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx950_11.receipt [--write --ledger]"""

import argparse
from pathlib import Path
import re

from gfx950_11.census import DATA, OUT, ledger
from graph_origami.evidence import encode, parse, require, sha
from perfwave9.panel import save


OUTPUT = OUT / 'inventory.json'


def identity(record):
    agent, = record['agents']
    card, = record['cards'].values()
    hip = record['hip']
    require(record['pci_match'] and record['idle'] and all(re.fullmatch('[0-9a-f]{64}', record[key])
            for key in ('node_sha256', 'bus_sha256', 'hip_sha256')), 'idle PCI binding')
    require(hip['product'] == agent['product'].strip() == 'AMD Instinct MI355X' and agent['arch'] == 'gfx950'
            and agent['cu'] == 256 and int(record['pci_id'], 16) == int(record['agent_chip'])
            and card['compute_mode'] == 'SPX' and card['memory_mode'] == 'NPS1', 'different product or partition')
    require(agent['max_mhz'] > 0 and all(card[key] > 0 for key in ('sclk_mhz', 'mclk_mhz', 'power_cap_w')),
            'missing clocks or cap')
    require(hip['driver'] > 0 and hip['runtime'] // 100000 == 702 and record['rocm'] == '7.2.0'
            and re.fullmatch('[0-9.]+', record['driver']), 'different SDK or driver')
    sku = card['sku']
    if not sku or sku.upper() in ('UNKNOWN', 'NA', 'N/A', 'N-A', 'NOT', 'NONE'):
        sku = None
    require(not sku or re.fullmatch('[A-Za-z0-9-]+', sku), 'unknown SKU format')
    return dict(device='gfx950', node_sha256=record['node_sha256'], bus_sha256=record['bus_sha256'],
                pci_chip_id=record['pci_id'], cu=agent['cu'], max_mhz=agent['max_mhz'], power_cap_w=card['power_cap_w'],
                compute_mode=card['compute_mode'], memory_mode=card['memory_mode'], sku=sku,
                hip=hip, hip_sha256=record['hip_sha256'], rocm=record['rocm'], driver=record['driver'])


def receipt(directory):
    raw = (directory / 'receipt.json').read_bytes()
    record = parse(raw)
    require((directory / 'result').read_text().strip() == '0' and (directory / 'started').read_bytes()
            == (directory / 'id').read_bytes(), 'failed job')
    for key, name in (('worker', 'slurm_worker.py'), ('inventory', 'inventory.py')):
        require(record[key + '_sha256'] == sha((directory / name).read_bytes()), 'worker drift')
    require(record['inventory_sha256'] == sha(Path(__file__).with_name('inventory.py').read_bytes()), 'inventory drift')
    binding = identity(record)
    card, = record['cards'].values()
    version = re.search(r'^\s*version:\s*([0-9.]+)', (directory / 'profiler-version').read_text(), re.M)
    require(record['rocprofv3'] and version, 'missing profiler version')
    return dict(schema='gfx950-11/inventory/1', binding=binding, raw_sha256=sha(raw),
                worker_sha256=record['worker_sha256'], inventory_sha256=record['inventory_sha256'],
                start=record['start'], end=record['end'], idle=record['idle'], pci_match=record['pci_match'],
                sclk_mhz=card['sclk_mhz'], mclk_mhz=card['mclk_mhz'], rocprofv3_version=version[1],
                counter_collection_tested=False, sku_unavailable=binding['sku'] is None,
                timing_admitted=False, gate='inventory only; Q1 timing requires a known board SKU')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result = receipt(DATA / 'inventory/out')
    save(OUTPUT, encode(result), args.write)
    print(sha(OUTPUT.read_bytes()), result['binding']['pci_chip_id'], result['gate'])
    if args.ledger:
        ledger('inventory', OUTPUT, result)


if __name__ == '__main__':
    main()
