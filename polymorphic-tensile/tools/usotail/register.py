#!/usr/bin/env python3
"""Usage: PYTHONPATH=polymorphic-tensile/tools python3 -B -m usotail.register gfx942|gfx1201 [--write]."""

import argparse
from collections import Counter, defaultdict
import subprocess
import sys
from tempfile import TemporaryDirectory
from pathlib import Path

from graph_origami.evidence import ROOT, encode, publish, require, sha
from graph_origami.fresh import numeric
from usotail.frame import packet_args
from usotail.registry import BASE, EDITS, FIELDS, LOCAL, PRIMARY, RESULTS, pool


IMAGES = {
    PRIMARY: ('d1cfa143a2ceae52d9e7630000b5efd924c4bb6c9a230a4157d191318e350aed',
              '36fb0b132fafa496996d2c5a433ed80f8fb3b10e8ea7966e67241d2ef89dc39d'),
    LOCAL: ('a1c419aeb58f55914e1045a2e34aa6c20a43c2df6546789fc576ba4fbda31a97',
            '3e75825df52d1e1883c3cbafc645cc5885bea31bd635572d105339eb1b825106'),
}
ARGS = {192: 'cc5862a5687e9c230ea3710b9a58a6fbe8a00967e4f3fc86feba4953f25d54cf',
        204: '1d0639021e5b9303c99d4578fd28648d9b09d69045a1c2d8b77ff696cc24d876',
        208: '6b88eb94f654dcac655ffc4caa1345f049f50a890cc5812b4e585cc05db35abc'}
COMPILED = 'ea0770b226921f0bcbcf7001e68a271c69c5b87b7a5550824e2f3a83d35b0b05'


def nearest(row):
    cell = row['cell']
    return abs(cell['M'] - 2048) + abs(cell['N'] - 2048), row['id']


def cohorts(arch, rows):
    closest = {}
    for row in sorted(rows, key=nearest):
        if row['cell']['DU'] in (128, 64):
            closest.setdefault(row['body'], row)
    if arch == LOCAL:
        return {'local': list(closest.values())}
    probe, panel = [], []
    for step in (128, 64):
        by_macro = defaultdict(list)
        for row in closest.values():
            if row['cell']['DU'] == step:
                by_macro[row['macro']].append(row)
        ordered = sorted(by_macro.values(), key=lambda group: (len(group), nearest(group[0])))
        probe.extend(group[0] for group in ordered[:4])
        available = [row for group in ordered[4:] for row in group]
        panel.extend(sorted(available, key=lambda row: row['id'])[:24])
    return dict(probe=probe, panel=panel)


def validate(plans, kernels):
    exposures = {}
    for name, rows in plans.items():
        keys = defaultdict(set)
        for row in rows:
            kernel = kernels[row['index']]
            require(type(row['index']) is int and row['uid'] == kernel['recipe']['uid']
                    and kernel['abi']['args_sha256'] == ARGS[kernel['abi']['packed']]
                    and row['launch'] == packet_args(row, kernel) and row['launch'][5] == numeric(row['uid']),
                    'launch identity drift')
            for field in FIELDS:
                keys[field].add(row[field])
        require(rows and all(len(keys[field]) == len(rows) for field in FIELDS if field not in ('arch', 'macro')),
                'case, problem, UID, index, symbol or body repeated')
        for row in rows:
            for alias in kernels[row['index']]['aliases']:
                for field in ('uid', 'index', 'symbol', 'macro'):
                    keys[field].add(alias[field])
        for previous in exposures.values():
            require(all(keys[field].isdisjoint(previous[field]) for field in FIELDS if field != 'arch'),
                    'probe/panel leakage')
        exposures[name] = keys


def selection(arch, rows, kernels):
    plans = cohorts(arch, rows)
    for name, selected in plans.items():
        selected.sort(key=lambda row: (-row['cell']['DU'], row['id']))
        counts = Counter()
        for row in selected:
            kernel = kernels[row['index']]
            step = row['cell']['DU']
            row['lane'] = ('local' if arch == LOCAL else
                           ('scheduled' if name == 'panel' and counts[step] % 2 else 'bare'))
            counts[step] += 1
            row['launch'] = packet_args(row, kernel)
            size = kernel['recipe']['size']
            row['placement'] = dict(driver='MN'[size['staggerUMapping']], shift=size['staggerStrideShift'],
                                    k_step=step << size['staggerStrideShift'],
                                    starts=[(number * step) << size['staggerStrideShift'] for number in range(row['starts'])],
                                    wgm=size['workGroupMapping'], xcc=size['workGroupMappingXCC'])
    validate(plans, kernels)
    return plans


def documents(arch):
    rows, kernels, device, exposure = pool(arch)
    if arch == LOCAL:
        device['libraries']['rocroller/librocroller.so'] = '0d28ab740d11615ef349bfb2b5bd2fad7e2897178dc41a41c4fbc3cfb8153392'
    plans = selection(arch, rows, kernels)
    library = device['libraries']['library/libhipblaslt.so']
    files, designs = {}, {}
    for name, selected in plans.items():
        candidates = [dict({field: row[field] for field in FIELDS}, build=library, declared_soft=[]) for row in selected]
        with TemporaryDirectory() as work:
            path = Path(work) / 'frame.json'
            path.write_bytes(encode(candidates))
            report = subprocess.check_output([sys.executable, '-B', 'tools/steer5/exposure_ledger.py', 'admit', path,
                                              '--ledger-sha256', exposure['steer5/exposure-ledger'], '--release', library],
                                             cwd=ROOT)
        files[RESULTS / (name + '-candidates.json')] = candidates
        plan = dict(schema='usotail/registration/1', name=name, arch=arch, release=device,
                    binary=IMAGES[arch][0], runtime=IMAGES[arch][1], compiled=COMPILED,
                    screen=dict(exposure, candidates_sha256=sha(encode(candidates)), admit_sha256=sha(report)),
                    kernels={row['uid']: kernels[row['index']] for row in selected}, rows=selected,
                    counts=dict(Counter(str(row['cell']['DU']) for row in selected)),
                    benchmark='same OFF default GridBased pick, no GSU override, matched hot packets',
                    pattern_check='skipped: database unset', baseline=BASE, candidate=BASE,
                    blocks=10, warm=4, slots_per_block=4, bootstrap=20000, seed=94206)
        files[RESULTS / (name + '.json')] = plan
        designs[name] = dict(sha256=sha(encode(plan)), counts=plan['counts'], lanes=dict(Counter(row['lane'] for row in selected)))
    edit = dict(schema='codex-usotail/registration/1', edit_ops=['add_node(USO,mode=1)'],
                nodes=['USO', 'StaggerU', 'K_START_SPREAD', 'L2_REQUEST_BALANCE', 'TIME'],
                edges=['clamp:USO1->StaggerU', 'perf:StaggerU->K_START_SPREAD',
                       'K_START_SPREAD -> L2_REQUEST_BALANCE', 'L2_REQUEST_BALANCE -> TIME'],
                regime=dict(arch=arch, dtype='f16', GSU=1, K=2048, layout='TN' if arch == LOCAL else 'TT'),
                predicted_delta=dict(path='USO1 -> one K start -> higher peak/mean read pressure (hypothesis)',
                                     time=None, status='cohorts only; separate forecast required before acquisition'),
                measured_delta=None, evidence=designs)
    files[EDITS / f'codex-usotail-{arch}.json'] = edit
    return files


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=[PRIMARY, LOCAL])
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    outputs = documents(args.arch)
    if args.write:
        RESULTS.mkdir(exist_ok=True)
    for path, document in outputs.items():
        publish(path, encode(document), args.write)
