"""Usage: in the pinned E41 export: tools/gfx1201_10/cpu.sh ABS_PATH/d21_build.py > d21-build.json."""

import json
from pathlib import Path
from types import SimpleNamespace

from d21 import ABIS
from d21_register import EXPORT, PIN, build_files, catalog, kit
from receipts import ROOT, read, require, sha
from w_register import verified


def report():
    results = {}
    for tag in ('probes-prepare', 'probes-build', 'probes-check'):
        folder, receipt = verified(tag)
        require(receipt['cpu_only'] and receipt['node_sha256'] == read(ROOT / 'graph/burst11/gfx1201-inventory.json')[
            'node_sha256'] and receipt['worker'] == sha((folder / 'worker.py').read_bytes()), 'wrong build allocation')
        results[tag] = dict(receipt, receipt_sha256=sha((folder / 'receipt.json').read_bytes()))
    sources, _ = verified('probes-prepare')
    outputs, _ = verified('probes-build')
    prepared = {name: digest for digest, name in
                (line.split() for line in (sources / 'sources.sha256').read_text().splitlines())}
    targets = {}
    for abi in [*dict.fromkeys(ABIS.values()), 'add', 'g1']:
        hashes = {Path(name).name: digest for digest, name in
                  (line.split() for line in (outputs / (abi + '.sha256')).read_text().splitlines())}
        pair = ('probe', 'control' if abi == 'add' else 'pack')
        require(len(hashes) == 7, 'incomplete build')
        for executable in pair:
            links = (outputs / (abi + '-' + executable + '.links')).read_text()
            require(hashes[executable + '.cpp'] == prepared[f'{abi}/{executable}.cpp'] and hashes[executable]
                    and links and 'undefined symbol' not in links and 'not found' not in links, 'binary or link drift')
        targets[abi] = hashes
    checks = {}
    for panel, abi in ABIS.items():
        _, data, _, source = kit(panel)
        args = SimpleNamespace(panel=panel, build='probes-build', pack='probes-check')
        files = build_files(args, data)
        require(files[f'd21/{abi}/{panel}.packets'] == source['files']['packets.tsv'], 'packet drift')
        preview = catalog(panel, data, source, list(range(8)))
        table = EXPORT / f'eval11/polymorphic-tensile/graph/eval11/{panel.lower()}-packets.tsv'
        checks[panel] = dict(abi=abi, source=source, tsv_lines=len(table.read_bytes().splitlines()),
                             matches_7_1_packer=True, example_eight_device_schedule=preview['schedule'])
    return dict(schema='burst11/build/1', release=PIN, rocm='7.1.0', results=results, binaries=targets, panels=checks,
                scope='Masked only. Exact packet reproduction, not timing, eligibility, or MI300X inventory.')


if __name__ == '__main__':
    print(json.dumps(report(), sort_keys=True, indent=2, allow_nan=False))
