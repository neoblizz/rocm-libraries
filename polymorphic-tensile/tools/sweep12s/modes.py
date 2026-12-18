#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m sweep12s.modes s12-inv01 [--write]."""

import argparse
import re

from graph_origami.evidence import parse, require, sha
from perfwave9.panel import compact, save
from sweep12s.register import DATA, OUT


def task(folder):
    raw = (folder / 'receipt.json').read_bytes()
    record = parse(raw)
    node = (folder / 'node').read_text().strip()
    require(record['node_sha256'] == sha(node.encode()) and record['pci_only'] and
            record['id'] == (folder / 'started').read_text().strip(), 'unbound inventory')
    buses = dict((bus.lower(), slot) for slot, bus in re.findall(
        r'GPU\[(\d+)\]\s*:\s*PCI Bus:\s*([0-9a-f:.]+)', (folder / 'bus').read_text(), re.I))
    agents = record['agents']
    counts = sorted(set(agent['cu'] for agent in agents))
    require(agents and len(buses) == len(record['cards']) and len(counts) == 1, 'incomplete or heterogeneous inventory')
    cards = {}
    for index in range(len(agents)):
        identity = parse((folder / f'hip{index}').read_bytes())
        witness = parse((folder / f'pci{index}.json').read_bytes())
        address = identity['bus']
        slot = buses[address]
        require(slot not in cards and witness['vendor'] == '0x1002', 'PCI mapping')
        cards[slot] = dict(record['cards'][slot], pci=witness, cu=counts[0], ordinal=index,
                           runtime=identity['runtime'], driver=identity['driver'], bus_sha256=sha(address.encode()))
    require(cards.keys() == record['cards'].keys(), 'missing device')
    return dict(job=record['id'], node_sha256=record['node_sha256'], receipt_sha256=sha(raw), devices=cards,
                rocm=record['rocm'], idle=record['idle'], start=record['start'], end=record['end'],
                exit=int((folder / 'result').read_text()), bound='binding' in record)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tag')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    require(re.fullmatch('s12-inv[0-9]{2}', args.tag), 'invalid inventory')
    root = DATA / args.tag
    summary = dict(array=(root / 'id').read_text().strip(), tasks={})
    for marker in sorted((root / 'out').glob('[0-9]/result')):
        result = task(marker.parent)
        summary['tasks'][marker.parent.name] = result
        print(result['job'], result['node_sha256'][:12], len(result['devices']),
              {(card['compute_mode'], card['memory_mode'], card['cu']) for card in result['devices'].values()})
    require(summary['tasks'], 'no tasks to summarize')
    save(OUT / (args.tag + '.json'), compact(summary), args.write)
