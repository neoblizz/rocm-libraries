#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12.padding [--write]. Audit C4-W witnesses, not substitution."""

import argparse
from collections import Counter

from cov12 import census, dense, freesize, history
from eval10 import strata
from eval12 import history as registry
from graph_origami.evidence import ROOT, encode, parse, require, sha
from perfwave9 import inventory
from perfwave9.panel import compact, save
from sk11 import fresh
from tcov11.inventory import text_index


OUT = census.OUT / 'freesize-accounting.json'
EDIT = ROOT / 'graph/edits/codex-cov12-freesize-accounting.json'


def bind(offer):
    records, images = {}, {}
    for path, release in offer['tables'].items():
        name = release['release']
        folder = freesize.directory(name)
        table, = [folder / (prefix + '.dat.zlib') for _, _, prefix in inventory.tables({name: folder})
                  if sha((folder / (prefix + '.dat.zlib')).read_bytes()) == release['table']]
        image = table.with_name(table.name.removesuffix('.dat.zlib') + '.co')
        symbols = text_index(image)
        images[path] = sha(image.read_bytes())
        for item in inventory.read(table)['solutions']:
            index = item['index']
            if index not in release['indices']:
                continue
            require((name, index) not in records, 'reused release index')
            body, code = symbols[item['kernelName']]
            size = item['sizeMapping']
            records[name, index] = dict(uid=str(item['solutionUid']), symbol=sha(item['kernelName'].encode()),
                                        body=body, code=code, tile=size['macroTile'][:2], ga=size['globalAccumulation'],
                                        bytes=size['workspaceSizePerElemC'], policy=size['tileProcessingStrategy'])
    return records, images


def check(shape, witness, item, blocked):
    height, width, batch, depth = shape
    problem = f'gfx942|{height}|{width}|{depth}|{batch}'
    natural = witness['natural']
    require(item['uid'] == witness['uid'] and item['policy'] == 'None' and batch == 1, 'invalid ranked launch')
    tile_m, tile_n = item['tile']
    area = (-(-height // tile_m) * tile_m) * (-(-width // tile_n) * tile_n)
    if item['ga'] in (2, 3):
        require(natural > 0 and item['bytes'] == 4 and witness['required'] == (4 * area * natural if natural > 1 else 0),
                'split workspace disagrees with ranked launch')
    parts = max(2, natural)
    logical, padded = 4 * height * width * parts, 4 * area * parts
    hits = [field for field in ('uid', 'symbol', 'body', 'code') if item[field] in blocked[field]]
    if problem in blocked['problem']:
        hits.append('problem')
    return dict(minimum=dense.minimum(shape), natural=natural, logical=logical, padded=padded, hits=hits,
                fits=logical <= strata.SPACE and padded <= strata.PREFERENCE)


def build():
    revisions = parse(OUT.read_bytes())['closure']['tips'] if OUT.exists() else history.tips()
    blocked, entries, _, proof = history.closure(revisions)
    decision, rank = parse(freesize.OUT.read_bytes()), parse(freesize.RANKED.read_bytes())
    require(decision['inputs']['ranking'] == sha(compact(rank)), 'changed ranking')
    records, images = bind(decision)
    identities = [[row[key] for key in ('uid', 'symbol', 'body', 'code')] for row in records.values()]
    fresh.close(blocked, entries + identities)
    proof['expanded'] = registry.digest({key: blocked[key] for key in fresh.packets.KEYS})
    files, counts, shapes = {}, Counter(), set()
    for path, row in rank['files'].items():
        checks = []
        for shape, witness in zip(decision['files'][path]['problems'], row['ranked'], strict=True):
            item = records[row['sibling'], witness['index']]
            audit = check(shape, witness, item, blocked)
            checks.append(audit)
            counts['all'] += 1
            if audit['minimum'] > strata.SPACE:
                counts['over_logical_floor'] += 1
                continue
            counts['in_frame'] += 1
            shapes.add(tuple(shape))
            counts['ranked_padding_fits'] += audit['fits']
            counts['ranked_exposed'] += bool(audit['hits'])
            counts['problem_exposed'] += 'problem' in audit['hits']
        files[path] = checks
    counts['distinct_in_frame'] = len(shapes)
    require((counts['all'], counts['in_frame'], len(shapes)) == (624, 474, 319), 'wrong logical cap')
    return dict(schema='cov12/padding/1', files=files, counts=counts, closure=proof, images=images,
                records={f'{name}/{index}': data for (name, index), data in sorted(records.items())},
                supply=sha(compact(decision)), scope='Actual S and hypothetical split padding of the ranked witness '
                'only. There is no selected FreeSize launch. No sibling is nominated, substituted or priced.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    document = build()
    save(OUT, compact(document), args.write)
    record = dict(freesize.edit(parse(freesize.OUT.read_bytes())), id='codex-cov12-freesize-accounting',
                  evidence=dict(audit=sha(compact(document)), counts=document['counts'], supply=document['supply']))
    save(EDIT, encode(record), args.write)
    print(sha(compact(document)), document['counts'])
