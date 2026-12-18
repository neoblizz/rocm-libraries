#!/usr/bin/env python3
"""Usage: python3 -B tools/review13_e1c.py CLI_COMMIT (masked CPU; never launches bench)."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from review9_clock import blob, git, require, sha


DATA = Path.home() / 'pt-data'
ROOT = DATA / 'codex-sweep12p'
PACKAGE = 'projects/hipblaslt/utilities'


def roster():
    freeze = json.loads(blob('ba0e25cf448', 'graph/codex-sweep12p/e1b-freeze.json'))
    payload = (ROOT / 'e1.json').read_bytes()
    require(sha(payload) == freeze['payload'], 'changed research labels')
    jobs = json.loads(payload)
    require(len(jobs) == len(freeze['rows']) == len({job['case'] for job in jobs}) == 272, 'roster')
    require(sum(job['observed'] < 0 for job in jobs) == 136, 'gain count')
    require(freeze['order'] == ['ST'] * 5, 'order')
    for job, row in zip(jobs, freeze['rows']):
        require(row['admitted'] and row['case'] == job['case'] and job['flags'] == row['flags'],
                'wrong frozen case or commands')
    return jobs, freeze


def build_commands(job, bench_argv):
    flags = job['flags']['S']

    def option(name):
        return flags[flags.index(name) + 1]

    problem = {axis: int(option('-' + axis)) for axis in ('m', 'n', 'k')}
    problem['batch'] = int(option('--batch_count'))
    edit = {'problem': problem, 'solution_index': int(option('--solution_index')),
            'legal': True, 'reject_reasons': [], 'runtime_expressible': True,
            'param': 'GlobalSplitU', 'from': job['natural'], 'to': job['parts']}
    key = {name: option('--' + name) for name in ('transA', 'transB', 'a_type', 'b_type',
                                                 'c_type', 'd_type', 'compute_type')}
    key['uniform_summation_order'] = int(option('--uniform_summation_order'))
    key['bias_vector'] = int('--bias_vector' in flags)
    for name in ('scaleA', 'scaleB', 'scaleC', 'scaleD'):
        key[name] = int('--' + name in flags)
    return bench_argv(edit, key)


def preflight(commit):
    jobs, freeze = roster()
    revision = git('rev-parse', '--verify', commit + '^{commit}').decode().strip()
    with TemporaryDirectory(dir=DATA / 'codex-review-13') as folder:
        subprocess.run(['tar', '-xf', '-', '-C', folder], check=True,
                       input=git('archive', revision, PACKAGE + '/optgraph'))
        sys.path.insert(0, str(Path(folder) / PACKAGE))
        from optgraph.bench import bench_argv, parse_timing

        for job in jobs:
            commands = build_commands(job, bench_argv)
            expected = [['hipblaslt-bench', *job['flags'][arm], *freeze['flags']] for arm in 'ST']
            require(commands == expected, 'argv mismatch ' + job['case'])
        timed = ROOT / 'e1b-timed'
        records = list(map(json.loads, (timed / 'time.jsonl').read_bytes().splitlines()))
        require(len(records) == 184, 'E1b terminal count')
        for index, record in enumerate(records):
            job, row = jobs[index], freeze['rows'][index]
            require(record['index'] == index and record['case'] == job['case'], 'wrong capture')
            for slot, (arm, entry) in enumerate(zip('ST' * 5, record['slots'], strict=True)):
                raw = (timed / f'{index:03}-{slot}-{arm}.log').read_bytes()
                require(entry['arm'] == arm and entry['code'] == 0 and sha(raw) == entry['sha256'],
                        'wrong slot or bytes')
                stages = [stage['symbol'] for stage in row['witness'][arm]['stages']]
                command = ['hipblaslt-bench', *row['flags'][arm], *freeze['flags']]
                parse_timing(raw.decode(), command, '', job['uid'], stage_digests=stages)
    print(revision[:11], '272/272 argv pairs; 1840/1840 archived listings, UID + stages; no rescore')


if __name__ == '__main__':
    preflight(sys.argv[1])
