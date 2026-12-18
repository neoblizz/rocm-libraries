"""Usage: tools/cover11/cpu.sh python3 -B -m sign12.diagnose. Revealed inputs only."""

from functools import lru_cache
from math import log, log1p
from pathlib import Path
import subprocess

from attr11 import native
from busyrate9 import predict
from eval10 import panel
from graph_origami import backend, extensions
from graph_origami.evidence import ROOT, encode, parse, require, sha, unique, verified
from model12 import pricing, replay, work
from perfwave9 import protocol
from perfwave9.forecast import graph_input


BASE = '025c04005f2c2f65447cef3e850ebe3eee632cc4'
S33 = ('L3', 'L4', 'L5', 'L6', 'L8', 'L9', 'L11', 'L14')
SWEEP = tuple(f'P{number:02d}' for number in range(1, 11))
OUT = ROOT / 'graph/codex-sign12'
DATA = Path.home() / 'pt-data/codex-sign12'


def blob(group, suffix, sweep_pin):
    require(group in (*S33, 'SG', *SWEEP), 'not an exposed panel')
    name = group.lower() + '-' + suffix
    if group in SWEEP:
        path = f'polymorphic-tensile/graph/codex-sweep12p/{name}'
        return subprocess.check_output(['git', 'show', f'{sweep_pin}:{path}'], cwd=ROOT.parent)
    folder = 'eval11' if group in S33 else 'eval12'
    return verified(ROOT / 'graph' / folder / name, BASE)


def read(group, sweep_pin):
    names = ['plan.json', 'kernels.json', 'release.json', 'packets.tsv', 'commitment.json', 'labels.jsonl']
    raw = {name: blob(group, name, sweep_pin) for name in names}
    hashes = {key: sha(value) for key, value in raw.items()}
    frame, released, seal = (parse(raw[key]) for key in ('plan.json', 'release.json', 'commitment.json'))
    labels = unique((label['case'], label) for label in map(parse, raw['labels.jsonl'].splitlines()))
    require(hashes['plan.json'] == released['plan_sha256'] and hashes['packets.tsv'] == released['packets_sha256']
            and hashes['labels.jsonl'] == seal['labels_sha256'] and group == seal['panel'] == frame['cohort']
            and list(labels) == [row['id'] for row in frame['rows']] and labels.keys() == released['rows'].keys(),
            'unmatched forecast, labels or order')
    panel.attach_kernels(frame, raw['kernels.json'])
    return frame, raw['packets.tsv'].decode('ascii'), labels, released['rows'], hashes


def launches(frame, text):
    """Read both serialized main launches, including in mixed-ABI sweep plans."""
    packets = protocol.packets(text)
    for row in frame['rows']:
        for arm, count in [('S', row['natural']), ('T', row['parts'])]:
            main = packets.pop((row['id'], arm, 0))
            helper = packets.pop((row['id'], arm, 1), None)
            cell = row['cell']
            require(main['raw'][1] & 0x3fff == main['gsu'] == count and main['natural'] == row['natural']
                    and main['raw'][3] == main['groups'] == row['tiles'] * count
                    and main['raw'][4:8] == [cell['M'], cell['N'], 1, cell['K']]
                    and main['symbol'] == row['symbol'] and bool(helper) == (count > 1 and row['ga'] == 2)
                    and main['width'] == frame['kernels'][row['uid']]['threads'], 'unbound geometry')
    require(not packets, 'extra launch')


@lru_cache(maxsize=1)
def native_post():
    return native.helper(backend.binding(predict.NATIVE))[0]


def charge(row, recipe, packet, control, bill, cycles):
    if row['ga'] == 3:
        return work.native_charge(row, recipe, packet, cycles, bill['fp8'], control)
    cell, _ = graph_input(row, recipe, packet, pricing.inputs()[2], predict.NATIVE)
    arguments = backend.arguments(recipe, cell)
    require(sha(encode(arguments)) == control['spec'] and len(packet['launches']) == 2, 'wrong GA2 split')
    options = extensions.options(backend.binding(predict.NATIVE), control['launch'], 'all')
    options.compute_clocks_ghz = pricing.reduction.profiles()[0]
    return native_post()(*backend.native(arguments, revision=predict.NATIVE), options)


def reprice(group, frame, text, released):
    verified('tools/model12/pricing.py', replay.FREEZE)
    verified(pricing.CONFIG, replay.FREEZE)
    packets = pricing.bind(frame, text)
    records = {}
    for row, (case, price, bills, controls) in zip(frame['rows'], pricing.calculate(
            frame, packets, power_cap_w=750, cus=304), strict=True):
        method, delta = price['default'], price['predicted_delta']
        comparison = 'P1' if group == 'SG' else method
        require(row['id'] == case and method and (released[case].get(comparison) == delta or
                (comparison == 'Fp8' and comparison not in released[case] and group in ('L3', 'L5', 'L9'))),
                'changed P1 or unregistered transfer')
        records[case] = dict(predicted=delta, method=method)
        if group != 'SG' or row['natural'] == 1:
            continue
        before, after = [price['cycles'][arm][method] for arm in 'ST']
        fee = charge(row, frame['kernels'][row['uid']]['recipe'], packets[case]['S'], controls['S'], bills['S'], before)
        require(0 < fee < before, 'invalid split-only charge')
        records[case].update(before=before, after=after, charge=fee, main_log=log(after / (before - fee)),
                             reduction_log=log((before - fee) / before),
                             clock_log=log1p(delta / 100) - log1p(price['delta_pct']['F0'] / 100),
                             misses=[controls[arm]['misses'] for arm in 'ST'])
    return records


def collect(group, sweep_pin):
    frame, text, labels, released, hashes = read(group, sweep_pin)
    launches(frame, text)
    estimates = reprice(group, frame, text, released) if group not in SWEEP else None
    output = []
    for row in frame['rows']:
        case, cell = row['id'], row['cell']
        label, prior = labels[case], released[case]
        require(all(row[key] == label[key] for key in ('body', 'uid', 'problem', 'ga', 'natural', 'parts')),
                'unmatched exposed label')
        size = frame['kernels'][row['uid']]['recipe']['size']
        split = max(row['natural'], row['parts'])
        ratio = cell['K'] / (cell['DU'] * split)
        flag = label['resolved']
        observation = label['observed']
        historical = prior['Fp' if row['ga'] == 3 else 'F0'] if group in S33 else None
        estimate = estimates[case] if estimates else dict(predicted=prior['P1'])
        output.append(dict(panel=group, case=case, ga=row['ga'], split=split, edit='add' if row['natural'] == 1 else 'remove',
                           operand=cell['dtype'] + '/' + cell['dtypeB'], out=row['out'], layout=row['layout'],
                           scale=row.get('scale_ab'), lsu=size['LocalSplitU'], pgr=size['PrefetchGlobalRead'],
                           trips=ratio, tiles=row['tiles'], macro=cell['MT0'] * cell['MT1'],
                           geometry=[cell[key] for key in ('M', 'N', 'K', 'MT0', 'MT1', 'DU')],
                           historical=historical, observed=observation, resolved=flag,
                           gain=flag and observation < 0, loss=flag and observation > 0, **estimate))
    return output, hashes
