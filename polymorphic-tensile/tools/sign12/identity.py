"""Usage: tools/cover11/cpu.sh python3 -B -m sign12.identity [--write]. Untimed SG2 D27 only."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from eval11 import registry
from eval12 import census, history, preflight, sg2
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified
from perfwave9.panel import compact


ORDER = '0dda644f70fe74cfc52eeeb5eda0f0b6e648e6b17d99e73bd834560e2acbb1ae'
OUT = ROOT / 'graph/codex-sign12'


def reserve():
    receipt = parse(verified(sg2.OUT, 'HEAD'))
    raw = sg2.PRIVATE.read_bytes()
    require(sha(raw) == receipt['sha256'] and receipt['seed'] == 9421206, 'changed reserve')
    rows = parse(raw)
    ids = [row['id'] for row in rows]
    require(len(set(ids)) == len(rows) == receipt['n'] == 1000 and receipt['ordered_ids'] == sha(compact(ids)) == ORDER
            and Counter(map(sg2.stratum, rows)) == receipt['selected'] and len({row['logic_file'] for row in rows}) == 36
            and all(row['scale_ab'] == 'Scalar' for row in rows), 'changed SG2 population')
    return rows, receipt


def identity():
    rows, receipt = reserve()
    original = parse(verified(registry.path('L4', 'plan.json'), history.BASE))['releases']
    report = verified(history.path('x1', 'd27.json'), 'HEAD')
    require(sha(report) == receipt['d27'], 'changed predicate tables')
    source = parse(report)
    manifests = history.history()[2]['x1']
    chosen = {row['release']: manifests[row['release']] for row in rows}
    selector, build = preflight.probe('x1')
    require(build == source['build'], 'different D27 build')
    kernels, files, roster = {}, {}, defaultdict(list)
    for row in rows:
        roster[row['logic_file']].append(row)
    with TemporaryDirectory() as directory:
        for job in census.tables('x1', chosen):
            name, folder, prefix = job
            file, header, items, _ = census.read('x1', job, chosen)
            if file not in roster:
                continue
            link = Path(directory) / name
            if not link.exists():
                link.symlink_to(folder, target_is_directory=True)
            require(link.resolve() == folder.resolve() and header == original[name]['tables'][prefix]
                    and header['table'] == source['files'][file]['table'], 'different native table')
            batch = roster.pop(file)
            files[file] = dict(table=header['table'], n=len(batch))
            for row in batch:
                kernels[row['uid']] = items[row['index']]
        require(not roster and len(rows) == len(kernels), 'unbound incumbent')
        accepted, checks = preflight.eligible(dict(rows=rows, kernels=kernels), 'x1', selector, directory)
    require(accepted == rows and checks['flags'] == {'11111': 2000}, 'D27 identity failure; stop SG2')
    return dict(schema='sign12/d27/1', scope='Untimed, no price or live gate', reserve=receipt['sha256'],
                ordered_ids=ORDER, original_d27=sha(report), kernels=sha(compact(kernels)), n=len(rows),
                predicates=source['flags'], build=build, files=files, **checks)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = identity()
    publish(OUT / 'd27.json', encode(result), args.write)
    print(result['n'], result['flags'])
