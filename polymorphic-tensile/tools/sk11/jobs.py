#!/usr/bin/env python3
"""Usage: tools/sk11/cpu.sh jobs [--write]. Bind masked packets, binary and per-GPU work."""

import argparse
from collections import Counter

from graph_origami.evidence import parse, require, sha
from perfwave9 import schedule, trace, worker
from perfwave9.panel import compact, save
from sk11 import census, packets


JOBS = census.OUT / 'jobs.json'
DEVICES = list(range(8))


def command(row, aa=True):
    packets.check_pair(row)
    rows, cols, batch, depth = row['shape']
    case = dict(row, cell=dict(M=rows, N=cols, K=depth, batch=batch, dtype='f64'), out='f64')
    ends = {}
    for arm, entry in row['arms'].items():
        main, *post = entry['launches']
        ends[arm] = dict(mode=1, force=0, wgm=0, mask=3, launches=[dict(main, space=entry['workspace']), *post])
    if aa:
        ends['A'] = ends['S']
    result = schedule.command(case, ends, ['ST', 'SA'] if aa else ['ST'])
    name, parsed, pairs = trace.decode(result)
    require(name == row['id'] and set(parsed) == set(ends) and set(pairs) == ({'SA', 'ST'} if aa else {'ST'}),
            'unexpected assignment')
    return result


def bind(rows, build):
    binding = parse(packets.REPORT.read_bytes())
    require(build['binding'] == sha(compact(binding)) and build['probe_inputs'] and
            build['releases'] == {name: release['files'] for name, release in binding['files'].items()}
            and binding['exposed_sha256'] == sha(packets.EXPOSED.read_bytes()), 'device provenance')
    assignments, counts = {}, Counter()
    for row in rows:
        stratum = row['layout'], row['kind']
        gpu = counts[stratum]
        counts[stratum] += 1
        height, width, _, depth = row['shape']
        assignments[row['id']] = dict(command=command(row), release=row['layout'], forced_gpu=gpu,
                                      weight=2 * height * width * depth, kind=row['kind'],
                                      **{key: row[key] for key in packets.KEYS})
    require(len(assignments) == 64 and len(counts) == 8 and set(counts.values()) == {8}, 'incomplete reservation')
    for shard in worker.partition(assignments, DEVICES).values():
        require(set(shard) == set(packets.LAYOUTS) and all(len(cases) == 2 and
                {assignments[case]['kind'] for case in cases} == set(packets.KINDS) for cases in shard.values()),
                'unbalanced GPU')
    return dict(schema='sk11/jobs/1', jobs=assignments, build=build, plan_sha256=binding['exposed_sha256'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    document = bind(parse(packets.EXPOSED.read_bytes())['rows'], parse((census.DATA / 'build.json').read_bytes()))
    payload = compact(document)
    save(JOBS, payload, args.write)
    print(len(document['jobs']), sha(payload))


if __name__ == '__main__':
    main()
