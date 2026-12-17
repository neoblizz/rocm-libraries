#!/usr/bin/env python3
"""Usage: [tools/codex_remap/locked.sh] tools/handoff_probes.py ROOT {cap,control,transpose} CELL [--r9] [--acquire]

Replay the existing gfx1201 correctness checks on rebuilt hosts, never the timing
chunks. See notes/codex-handoff9.md for the private ROOT layout. A rebuild has
its own provenance; do not overwrite pinned historical plans or transcripts.
"""

import argparse
import json
import os
from pathlib import Path
import sys

from handoff_series import RANGES, resolve


TOOLS = Path(__file__).resolve().parent


def check_host(root, directory, series):
    path = (root / 'build' / directory).resolve(strict=True)
    tip = resolve(RANGES[series][2]).decode()
    if (path.parent / 'commit').read_text().strip() != tip:
        raise ValueError(f'wrong export for {series}')
    return tip


def cap(root, name, acquire, control, suffix):
    os.environ.update(COL_PANEL='ring' if control else 'square', COL_BUILD_ROOT=str(root / 'build'),
                      COL_DATA_ROOT=str(root))
    sys.path.insert(0, str(TOOLS / 'col_ring'))
    import hostcheck as gate

    gate.ensure(name in gate.NAMES, 'outside the handoff panel')
    tip = check_host(root, 'handoff', 'col-band-cap' + suffix)
    check_host(root, 'release', 'col-band-cap' + suffix)
    archive = gate.read_record()
    panel = gate.validate(archive)
    manifest, build = gate.fingerprint()
    gate.ensure(manifest == archive['manifest'], 'wrong device manifest')
    info = dict(tip=tip, build=build, host=gate.digest(gate.HOST.read_bytes()),
                columns=gate.digest(gate.COLUMNS.read_bytes()))
    path = root / (name + '.json')
    if acquire:
        item = manifest[str(gate.CELLS[name].index)]
        with path.open('x') as output:
            lines = [gate.invoke(name, item, arm, fill).replace(str(gate.BUILD), '$BUILD')
                     for arm, fill in gate.CALLS]
            json.dump(dict(info=info, traces=lines), output)
    receipt = gate.load(path.read_text())
    gate.ensure(receipt['info'] == info, 'cap build drift')
    gate.check(name, receipt['traces'], archive, panel)
    return info


def transpose(root, name, acquire, suffix):
    os.environ['COL_TRANSPOSE_STORAGE'] = str(root)
    sys.path.insert(0, str(TOOLS / 'col_transpose'))
    import run as gate
    from checks import ARCHIVE

    gate.ensure(name in gate.PANEL, 'outside the handoff panel')
    tip = check_host(root, 'handoff', 'col-transpose' + suffix)
    parent = check_host(root, 'release', 'uso2-start-count' + suffix)
    info, original = gate.fingerprint(tip[:11]), gate.plan()
    for field in ('images', 'sources'):
        gate.ensure(info[field] == original[field], f'transpose {field} drift')
    if acquire:
        gate.acquire(name, -1, info)
    current = gate.check_gate(name, gate.read(name, -1, info), info)
    reference = gate.load(ARCHIVE.read_text())['cells'][name]['gate']
    gate.ensure(current == gate.check_gate(name, reference, original), 'different packets or outputs')
    return dict(info, tip=tip, parent=parent)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('panel', choices=('cap', 'control', 'transpose'))
    parser.add_argument('cell')
    parser.add_argument('--r9', action='store_true', help='require the refreshed test-only stack on both sides')
    parser.add_argument('--acquire', action='store_true')
    args = parser.parse_args()
    if args.acquire and os.environ.get('PANEL_UNDER_LOCK') != '1':
        parser.error('acquire through tools/codex_remap/locked.sh')
    root = args.root.resolve(strict=True)
    suffix = '-r9' if args.r9 else ''
    if args.panel == 'transpose':
        info = transpose(root, args.cell, args.acquire, suffix)
    else:
        info = cap(root, args.cell, args.acquire, args.panel == 'control', suffix)
    print(args.panel, args.cell, 'packets and outputs match', json.dumps(info, sort_keys=True))


if __name__ == '__main__':
    main()
