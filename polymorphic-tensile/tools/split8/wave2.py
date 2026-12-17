#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m split8.wave2 [--write]. No outcome files."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from codex_review_library import read, unbundle
from detaxis.registry import blob
from graph_origami.evidence import encode, parse, publish, require, sha, unique
from split8.protocol import OUT, PANEL, PLAN, plan, uid_number
from split8.screen import ROOTS, problem


PEER = '5ec8ac6967c0da3130f3294314d2ec9c1f20afd3'
SAMPLE = 'orchestration/libsample/wave2/sample.json'
LIBS = {'GridBased-HHS': ROOTS['GridBased'],
        'GridBased2': Path.home() / 'pt-data/claude-steer-8/device2/Tensile/library/gfx942'}


def identities(releases):
    inventory = {}
    for kind, root in LIBS.items():
        files = sorted(root.iterdir())
        lines = ''.join(f'{sha(path.read_bytes())}  {path.name}\n' for path in files)
        require(dict(files=len(files), manifest_sha256=sha(lines.encode())) == releases[kind], 'changed wave 2')
        for image in sorted(root.glob('*.co')):
            with TemporaryDirectory() as scratch:
                bodies = unbundle(image, 942, Path(scratch))
            for solution in read(image.with_suffix('.dat.zlib'))['solutions']:
                size, name = solution['sizeMapping'], solution['kernelName']
                dtype = {'Half': 'f16', 'BFloat16': 'bf16'}[solution['problemType']['aType']]
                macro = '|'.join(map(str, ['gfx942', dtype, *size['macroTile'][:2], size['depthU']]))
                key = kind, solution['index']
                require(key not in inventory, 'repeated release index')
                inventory[key] = dict(uid=solution['solutionUid'], symbol=sha(name.encode()),
                                      macro=macro, body=sha(bodies[name]))
    return inventory


def screen(frame):
    published = parse(blob(PEER, 'orchestration/libsample/wave2/freeze.json'))
    raw = blob(PEER, SAMPLE)
    rows = unique((item['id'], item) for item in parse(raw)['sample'])
    require(sha(raw) == published['sample']['sha256'] and len(rows) == published['sample']['rows'] == 1445,
            'wave-2 panel changed')
    inventory = identities(published['libraries'])
    exposed = defaultdict(set)
    for item in rows.values():
        identity = inventory[item['lib'], item['index']]
        require(identity['uid'] == item['uid'] and identity['symbol'] == sha(item['kernel'].encode())
                and identity['macro'] == 'gfx942|' + item['dtype'] + '|' + item['mt'].replace('x', '|'),
                'wave-2 pick mismatch')
        for key, value in identity.items():
            exposed[key].add(value)
        exposed['problem'].add(problem(item['M'], item['N'], item['K']))

    def matches(identity):
        return sorted(key for key in exposed if identity[key] in exposed[key])

    def entry(row):
        return dict(row, uid=uid_number(row['uid']))

    direct = Counter(key for row in frame['rows'] for key in matches(entry(row)))
    family = list(inventory.values())
    for kernel in frame['kernels'].values():
        family.extend(dict(entry(alias), body=kernel['abi']['body']) for alias in kernel['aliases'])
    while True:
        count = sum(map(len, exposed.values()))
        for item in family:
            if any(item[key] in exposed[key] for key in ('uid', 'symbol', 'body')):
                for key in ('uid', 'symbol', 'body', 'macro'):
                    exposed[key].add(item[key])
        if sum(map(len, exposed.values())) == count:
            break
    rejected, kept = {}, []
    for row in frame['rows']:
        reasons = matches(entry(row))
        if reasons:
            rejected[row['id']] = reasons
        else:
            kept.append(row['id'])
    return dict(panel=PANEL, plan_sha256=PLAN, peer=PEER, sample=SAMPLE, sample_sha256=sha(raw),
                peer_n=len(rows), libraries=published['libraries'], direct=direct,
                exposed_sha256=sha(encode({key: sorted(values) for key, values in exposed.items()})),
                excluded=rejected, eligible=kept)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    frame = plan()
    result = screen(frame)
    publish(OUT / 'wave2.json', encode(result), parser.parse_args().write)
    print(result['direct'], 'kept', len(result['eligible']))
    for field in ('release', 'layout', 'natural', 'size_class', 'fill'):
        print(field, Counter(row[field] for row in frame['rows'] if row['id'] in result['eligible']))
