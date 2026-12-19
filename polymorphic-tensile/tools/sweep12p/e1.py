"""Usage: tools/cover11/cpu.sh python3 -B -m sweep12p.e1 [--write]. CPU-only E1 draw, S40."""

import argparse
from collections import Counter, defaultdict
from random import Random

from eval12 import pool
from graph_origami.evidence import parse, require, sha, verified
from perfwave9.panel import compact, save


def draw():
    gains, losses, evidence = [], defaultdict(list), {}
    for index in range(1, 17):
        panel = f'P{index:02d}'
        files = {name: verified(pool.path(panel, name), 'HEAD')
                 for name in ('labels.jsonl', 'plan.json', 'kernels.json', 'jobs.json')}
        evidence[panel] = {name: sha(raw) for name, raw in files.items()}
        frame = parse(files['plan.json'])
        kernels = parse(files['kernels.json'])
        jobs = parse(files['jobs.json'])['jobs']
        for row, line in zip(frame['rows'], files['labels.jsonl'].splitlines(), strict=True):
            label = parse(line)
            case = row['id']
            require(case == label['case'], 'not original order')
            if not label['resolved']:
                continue
            kernel = kernels[row['uid']]
            cell = ('add' if row['natural'] == 1 else 'remove') + str(row['ga'])
            images = frame['releases'][row['release']]['images']
            main = kernel['table'] + '.co'
            item = dict(panel=panel, case=case, cell=cell, observed=label['observed'], release=row['release'],
                        wire=row['wire'], uid=row['uid'], main=main, image=images[main],
                        packets=jobs[case]['packets_sha256'], helpers={name: digest for name, digest in images.items()
                                                                    if name.endswith('.hsaco')})
            require(label['observed'] != 0, 'resolved tie')
            if label['observed'] < 0:
                gains.append(item)
            else:
                losses[cell].append(item)
    counts = Counter(item['cell'] for item in gains)
    require(counts == {'add2': 3, 'add3': 4, 'remove2': 94, 'remove3': 35}, 'different gains')
    rng = Random(12010)
    chosen = [row for key in sorted(counts) for row in rng.sample(losses[key], counts[key])]
    digest = sha('\n'.join(sorted(item['case'] for item in chosen)).encode())
    require(digest.startswith('b12ea63e990f'), 'different loss draw')
    rows = sorted(gains + chosen, key=lambda item: item['case'])
    require(len({row['uid'] for row in rows}) == 272, 'duplicate sample')
    return dict(schema='sweep12p/e1/1', scope='exposed identity feasibility only; no dispatch',
                seed=12010, cells=sorted(counts), losses_sha256=digest, sources=evidence, sample=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    record = draw()
    raw = compact(record)
    save(pool.path('P01', '').parent / 'e1-sample.json', raw, args.write)
    print(sha(raw), record['losses_sha256'], Counter(row['wire'] for row in record['sample']))
