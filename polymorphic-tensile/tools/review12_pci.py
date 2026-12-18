#!/usr/bin/env python3
"""Usage: python3 -B tools/review12_pci.py BURST_REV TAG ... (private receipts, no timings or host output)."""

import json
from pathlib import Path
import re
import sys

from review9_clock import blob, require, sha


DATA = Path.home() / 'pt-data'
RULES = {'gfx1201': ('0x7550', '0xc0', 64, 304, 16695296, 16),
         'mi300x': ('0x74a1', '0x00', 304, 750, 201310208, 192),
         'mi355x': ('0x75a3', '0x00', 256, 1400, 301973504, 288)}


def inspect(revision, tag):
    require(re.fullmatch('[rdm]12-[a-z0-9-]+', tag), 'invalid campaign tag')
    folder = DATA / 'codex-burst12/jobs' / tag / 'out'
    raw = (folder / 'receipt.json').read_bytes()
    record = json.loads(raw)
    require(record['id'] == (folder.parent / 'id').read_text().strip(), 'job ID')
    require(record['worker'] == sha((folder / 'worker.py').read_bytes()) ==
            sha(blob(revision, 'orchestration/slurm_worker.py')), 'worker drift')
    require(not record['cpu_only'] and record['pci_only'] and record['idle'] and record['matches'], 'admission')
    binding = record['binding']
    device = record['device']
    pci, revision_id, cus, cap, pool, gib = RULES[device]
    require(binding['device'] == device and binding['cu'] == cus and binding['node_sha256'] == record['node_sha256'],
            'bound device')
    if device == 'gfx1201':
        for previous in ('inventory-zero', 'd25-admit9'):
            old = DATA / 'codex-burst11/jobs' / previous / 'out/receipt.json'
            require(json.loads(old.read_bytes())['node_sha256'] != record['node_sha256'], 'previous venue')
    buses = re.findall(r'GPU\[(\d+)\]\s*:\s*PCI Bus:\s*([\da-f:.]+)\s*$', (folder / 'bus').read_text(), re.I | re.M)
    lookup = {index: address.lower() for index, address in buses}
    require(len(buses) == len(lookup) == len(set(lookup.values())) and set(lookup) == set(record['cards']), 'SMI')
    devices = binding['devices']
    require(devices and len(devices) + len(binding.get('excluded', {})) == len(lookup), 'incomplete roster')
    for logical, fixed in devices.items():
        hip = json.loads((folder / ('hip' + logical)).read_bytes())
        witness = json.loads((folder / ('pci' + logical + '.json')).read_bytes())
        card = record['cards'][fixed['smi']]
        require(lookup[fixed['smi']] == hip['bus'] and sha(hip['bus'].encode()) == fixed['bus_sha256'], 'bus mapping')
        require(fixed['pci'] == dict(witness, global_pool_kib=pool) and witness['vendor'] == '0x1002'
                and witness['device'] == pci and witness['revision'] == revision_id
                and pool * 1024 <= witness['vram_bytes'] <= gib * 2**30, 'PCI witness')
        require(card['power_cap_w'] == fixed['power_cap_w'] == cap and card['sku'] == fixed['sku']
                and min(card['sclk_mhz'], card['mclk_mhz']) > 0, 'telemetry')
        if device != 'gfx1201':
            require(card['compute_mode'] == 'SPX' and card['memory_mode'] == 'NPS1', 'partition')
    print(tag, record['id'], device, pci, revision_id, len(devices), cap, sha(raw)[:16])
    return binding


def audit(revision, *tags):
    require(tags, 'supply tag(s)')
    first, *rest = [inspect(revision, tag) for tag in tags]
    require(all(item == first for item in rest), 'different venue or device binding')


if __name__ == '__main__':
    audit(*sys.argv[1:])
