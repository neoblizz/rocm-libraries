#!/usr/bin/env python3
"""Usage: bash tools/add11/g1-cpu.sh pilot [--write] (G1 exposed controls only)."""

import argparse
from collections import defaultdict
import subprocess

from add11 import g1, g1_price, g1_wire
from gfx1201_axis.worker import BUILD, ENV
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from graph_origami.panel import DTYPES
from perfwave9.panel import compact


HISTORY = '880fe99d905791ef24583acce169e164bf530daa'
WIRE = 'f7406fbec819fb47a822dafec4b5264cc78d9b09'
PREDICTION = ROOT / 'graph/edits/codex-add11-g1-forecast.json'
PILOT = g1.OUT / 'g1-pilot.json'
PACKETS = g1.OUT / 'g1-pilot.tsv'
PROBE = g1_wire.PROBE
TOOLS = ROOT / 'tools/add11'


def history():
    git('merge-base', '--is-ancestor', HISTORY, 'origin/pt/codex-eval11')
    raw = subprocess.check_output(['git', 'show', f'{HISTORY}:polymorphic-tensile/graph/eval11/local-history.json'],
                                  cwd=ROOT)
    report = parse(raw)
    prior = g1_wire.census()['exposure']
    shapes = sorted(tuple(map(int, key.split('|')[1:4])) for key in report['problem'])
    require(sha(compact(shapes)) == prior['shapes_sha256'] and sha(compact(report['index'])) == prior['indices_sha256'],
            'E22 and A19 disagree')
    return set(report['index']), set(shapes), sha(raw)


def exposed():
    blocked, problems, digest = history()
    identities, _, _ = g1.panel.release()
    require(sha(encode(identities)) == g1_wire.census()['release_sha256'], 'different device bodies')
    fresh = list(map(parse, verified(g1_price.SUPPLY, WIRE).splitlines()))
    fresh_shapes = {tuple(row['shape']) for row in fresh}
    groups = defaultdict(list)
    for name in g1_wire.census()['tables']:
        _, keys, records = g1_wire.table(name)
        for shape, index in keys.items():
            if index not in blocked or shape in fresh_shapes:
                continue
            item = records[index]
            size = item['sizeMapping']
            if size['globalSplitU'] != -1 or size['globalAccumulation'] != 2:
                continue
            natural, parts, tiles, band = g1.describe(size, shape)
            dest = DTYPES.index(item['problemType']['dType'])
            if g1.eligibility(item, shape, max(natural, parts), tiles, dest) != 'candidate':
                continue
            key = name.split('_')[4], size['ExpertSchedulingMode'], band
            sample = dict(file=name, shape=list(shape), **identities[index], natural=natural, parts=parts,
                          ga=2, stored=-1, tiles=tiles, band=band)
            groups[key].append((sha(compact(['G1', sample])), sample))
    chosen, used = [], set()
    for key in sorted(groups, key=lambda group: (len(groups[group]), group)):
        for _, sample in sorted(groups[key]):
            shape = tuple(sample['shape'])
            if sample['code'] not in used and shape not in used:
                chosen.append(dict(sample, id=f'g1-{len(chosen):02d}'))
                used.update([sample['code'], shape])
                break
    require(1 <= len(chosen) <= 16 and len({row['band'] for row in chosen}) == 2, 'invalid pilot')
    for field in ('index', 'uid', 'symbol', 'body', 'code'):
        values = {row[field] for row in chosen}
        require(len(values) == len(chosen) and values.isdisjoint(row[field] for row in fresh), 'pilot overlaps supply')
    return chosen, dict(pin=HISTORY, sha256=digest, prior_indices=len(blocked), prior_shapes=len(problems),
                        rule='one per dtype family x ESM x direction, scarce cells first, SHA256(G1,sample)')


def signatures():
    links = subprocess.check_output(['ldd', PROBE], env=ENV, text=True)
    images = [BUILD / rel for rel in ('library/libhipblaslt.so', 'tensilelite/libtensilelite-host.so')]
    require('not found' not in links and all(str(path) + '.1 ' in links for path in images), 'host links')
    manifest = {path.name: sha(path.read_bytes()) for path in g1_wire.LIB.iterdir() if path.is_file()}
    for info in g1_wire.census()['tables'].values():
        name = info['release']
        require(manifest[name] == info['release_sha256'] and
                manifest[name.removesuffix('.dat.zlib') + '.co'] == info['co_sha256'], 'changed release')
    return dict(probe=sha(PROBE.read_bytes()), assembled=sha(PROBE.with_suffix('.cpp').read_bytes()),
                host={str(path.relative_to(BUILD)): sha(path.read_bytes()) for path in images},
                device_manifest=sha(encode(manifest)), device_files=len(manifest),
                sources={name: sha((TOOLS / name).read_bytes()) for name in ('g1_pilot.py', 'g1_run.py',
                         'g1_wire.py', 'g1_price.py', 'g1-probe.patch', 'g1-build.sh')})


def freeze(write):
    samples, selection = exposed()
    frame = g1_wire.plan(samples)
    text = g1_wire.pack(frame)
    bound = g1_wire.bind(frame, text)
    prices, bills, refused = g1_price.price(frame, bound)
    require(not refused and len(samples) == len(prices), 'exposed pilot unavailable')
    document = dict(schema='add11/g1-pilot/1', wire=WIRE, selection=selection, samples=samples, frame=frame,
                    jobs=g1_wire.jobs(frame, bound), signatures=signatures(), packets_sha256=sha(text.encode()),
                    support_sha256=sha(verified(g1_price.PROOF, WIRE)))
    record = dict(schema='add11/g1/1', cohort='G1', regime='exposed gfx1201 batch-one static GA2, untimed',
                  ops=['protect S and T with USO1', 'replace automatic GSU by 1 if S split else 2'],
                  nodes=['GSU', 'GRID_FILL', 'REDUCTION_TRAFFIC', 'EXTRA_LAUNCH', 'TIME'], path=g1_price.PATH,
                  methods=g1_price.METHODS, predicted_delta=prices, components=bills, measured_delta=None,
                  evidence=dict(pilot_sha256=sha(encode(document)), packets_sha256=sha(text.encode()),
                                claim='A20 within-arm exact, uniform, replay and launch checks; no timing'),
                  deployment=False)
    print('pilot', len(samples), [(row['id'], row['natural'], row['parts']) for row in samples])
    publish(PILOT, encode(document), write)
    publish(PACKETS, text.encode(), write)
    publish(PREDICTION, encode(record), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    freeze(parser.parse_args().write)
