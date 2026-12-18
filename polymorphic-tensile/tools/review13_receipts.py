#!/usr/bin/env python3
"""Usage: python3 -B tools/review13_receipts.py ROSTER PREFLIGHT CHECKPOINT (published E1c only)."""

from collections import Counter
import json
from math import isfinite, log, log1p
from pathlib import Path
import re
from statistics import median
import sys

from review13_e1c import require, roster, sha


def digest(value):
    return sha((json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False,
                           allow_nan=False) + '\n').encode())


def parse(raw, command, uid, stages):
    lines = [line.strip() for line in raw.decode().splitlines()]
    indices = [index for index, line in enumerate(lines) if re.match(r'^\[\d+\]:', line)]
    require(len(indices) == 1 and lines[indices[0]].startswith('[0]:'), 'ambiguous result')
    index = indices[0]
    names = [cell.strip() for cell in lines[index][4:].split(',')]
    values = [cell.strip() for cell in lines[index + 1].split(',')]
    require(len(names) == len(values) == len(set(names)), 'bad columns')
    row = dict(zip(names, values))

    def listing(field):
        prefix = '--' + field + ':'
        matches = [line[len(prefix):].strip() for line in lines if line.startswith(prefix)]
        require(len(matches) == 1 and matches[0], 'bad listing: ' + field)
        return matches[0]

    def option(flag):
        return command[command.index(flag) + 1]

    require(listing('Solution UID') == uid and listing('Solution index') == option('--solution_index'),
            'wrong loaded identity')
    kernels = listing('kernel name').split(';')
    require([sha(stage.strip().encode()) for stage in kernels] == stages, 'wrong stages')
    split = option('--splitk') if '--splitk' in command else None
    require(row.get('splitK') == split, 'wrong split')
    name = listing('Solution name')
    suffix = f' (Custom tuning: GSU: {split})'
    require((name.endswith(suffix) and name.count('Custom tuning:') == 1) if split
            else 'Custom tuning:' not in name, 'wrong override annotation')
    for field in ('m', 'n', 'k', 'batch_count', 'transA', 'transB', 'a_type', 'b_type',
                  'c_type', 'd_type', 'compute_type'):
        require(row[field] == option(('-' if len(field) == 1 else '--') + field), 'wrong problem')
    require(row['use_gpu_timer'] == '1' and float(row['alpha']) == 1 and float(row['beta']) == 0,
            'wrong timing profile')
    require(not re.search(rb'\b(error\w*|fail\w*|unsupported|invalid|exception|abort\w*|nan)\b',
                          raw, re.I), 'diagnostic')
    elapsed = float(row['us'])
    require(isfinite(elapsed) and elapsed > 0, 'invalid time')
    return elapsed


def replay(plan, flight, root):
    jobs, freeze = roster()
    require(plan['binaries'] == flight['library_manifest']['binaries'] == freeze['binaries'], 'binaries')
    require(plan['label_source_sha256'] == freeze['sample'], 'label source')
    require(len(plan['order']) == len(set(plan['order'])) == len(plan['cases']) == 272, 'roster')
    require(flight['bench_input_sha256'] == digest(plan), 'preflight roster')
    library = digest(flight['library_manifest'])
    require(library == flight['library_manifest_sha256'], 'library manifest')
    context = digest(flight)
    manifests = [digest(dict(plan, provenance=device, library_manifest_sha256=library))
                 for device in flight['devices']]
    counts, gaps = Counter(), []
    for index, identifier in enumerate(plan['order']):
        job, source, case = jobs[index], freeze['rows'][index], plan['cases'][identifier]
        lane = index % 8
        stages = {arm: [stage['symbol'] for stage in source['witness'][arm]['stages']] for arm in 'ST'}
        commands = [['hipblaslt-bench', *source['flags'][arm], *freeze['flags']] for arm in 'ST' * 5]
        identity = dict(index=index, case=job['case'], lane=lane, solution_uid=job['uid'],
                        stage_digests=stages, argv=commands)
        require(all(case[key] == value for key, value in identity.items()), 'plan drift')
        record = root / 'records' / f'{index:03}.json'
        if not record.exists():
            counts['missing'] += 1
            continue
        row = json.loads(record.read_bytes())
        if row['pending'] or row['decision'] == 'error':
            counts['refused'] += 1
            continue
        expected = dict(identity, schema='optgraph.verify/1', verifier='bench', edit_id=identifier,
                        verifier_git=plan['verifier_git'], provenance=flight['devices'][lane],
                        label_source_sha256=freeze['sample'], context_sha256=context,
                        manifest_sha256=manifests[lane], library_manifest_sha256=library,
                        binary_sha256=freeze['binaries']['hipblaslt-bench'], repeats=5, pending=False)
        require(all(row[key] == value for key, value in expected.items()), 'receipt identity')
        receipt = (root / 'slots' / (identifier + '.json')).read_bytes()
        require(sha(receipt) == row['receipt_sha256'], 'receipt digest')
        state = json.loads(receipt)
        require(state['slots'] == row['slots'] and state['attempted'] == len(row['slots']) == 10
                and state['failure'] is None and state['pending'] is None, 'bad terminal state')
        times = []
        for ordinal, arm in enumerate('ST' * 5):
            raw = (root / 'slots' / f'{index:03}' / f'{ordinal}-{arm}.log').read_bytes()
            elapsed = parse(raw, commands[ordinal], job['uid'], stages[arm])
            require(row['slots'][ordinal] == dict(slot=ordinal, arm=arm, code=0, sha256=sha(raw),
                                                   us=elapsed), 'slot witness')
            times.append(elapsed)
        require(times == state['samples'] and row['pairs_us'] == [dict(S=base, T=edited)
                for base, edited in zip(times[::2], times[1::2])], 'samples differ')
        base, edited = median(times[::2]), median(times[1::2])
        ratio, research = log(edited / base), log1p(job['observed'] / 100)
        require((base, edited, ratio) == (row['s_median_us'], row['t_median_us'], row['ln_ratio']),
                'summary differs')
        gaps.append(abs(ratio - research))
        counts['ties'] += int(ratio == 0)
        if ratio * research > 0:
            counts['gains' if research < 0 else 'losses'] += 1
    agree = counts['gains'] + counts['losses']
    print(dict(counts), 'complete', len(gaps), 'agree', agree, '/272', 'pass', agree >= 255,
          'median absolute log gap', median(gaps) if gaps else None)


if __name__ == '__main__':
    roster_path, flight_path, checkpoint = map(Path, sys.argv[1:])
    replay(json.loads(roster_path.read_bytes()), json.loads(flight_path.read_bytes()), checkpoint)
