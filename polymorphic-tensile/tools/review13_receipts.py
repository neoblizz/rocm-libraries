#!/usr/bin/env python3
"""Usage: python3 -B tools/review13_receipts.py ROSTER PREFLIGHT CHECKPOINT [--parse-only | --compare SCORE]."""

import argparse
from collections import Counter
import json
from math import isclose, isfinite, log, log1p
from pathlib import Path
import re
from statistics import median

from review9_clock import blob, require, sha


ROOTS = {'x1': 'codex-cover11/abi1', 'x3f': 'codex-xcov11/abi3f', 'x4e': 'codex-tcov11/abi4m'}


def digest(value):
    return sha((json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False,
                           allow_nan=False) + '\n').encode())


def parse(raw, command, uid, stages, *, bias_off_type=None):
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
    m, n, k = (int(row[axis]) for axis in 'mnk')
    bias_on = '--bias_vector' in command
    require(bias_on == (bias_off_type is None), 'unexpected bias mode')
    layout = dict(lda=m if row['transA'] == 'N' else k, ldb=k if row['transB'] == 'N' else n,
                  ldc=m, ldd=m, stride_a=m*k, stride_b=n*k, stride_c=m*n, stride_d=m*n,
                  grouped_gemm=0, rotating_buffer=0, flush=0, amaxD=0, swizzle_a=0, swizzle_b=0,
                  activation_type='none', bias_vector=int(bias_on),
                  bias_type=option('--bias_type') if bias_on else bias_off_type,
                  aux_type=row['d_type'])
    for key in ('scaleA', 'scaleB', 'scaleC', 'scaleD'):
        flag = '--' + key
        layout[key] = option(flag) if flag in command else '0'
    require(all(row[key] == str(value) for key, value in layout.items()), 'layout or epilogue drift')
    require(not re.search(rb'\b(error\w*|fail\w*|unsupported|invalid|exception|abort\w*|nan)\b',
                          raw, re.I), 'diagnostic')
    elapsed = float(row['us'])
    require(isfinite(elapsed) and elapsed > 0, 'invalid time')
    require(isclose(float(row['hipblaslt-Gflops']), 2*m*n*k*int(row['batch_count'])/(1000*elapsed),
                    rel_tol=0.01), 'rate mismatch')
    return elapsed


def replay(roster_path, flight_path, root, *, parse_only=False, compare=None):
    prereg = json.loads(blob('56fa9f74a38', 'graph/claude-steer-12/e1c-freeze.json'))
    def pinned(raw, key):
        require(sha(raw) == prereg[key + '_sha256'], 'D37 input changed: ' + key)
        return json.loads(raw)

    plan = pinned(roster_path.read_bytes(), 'roster')
    flight = pinned(flight_path.read_bytes(), 'preflight')
    freeze = pinned(blob(prereg['rows_ref'], 'graph/codex-sweep12p/e1b-freeze.json'), 'freeze')
    jobs = pinned(blob(prereg['rows_ref'], 'graph/codex-sweep12p/e1-sample.json'), 'label_source')['sample']
    require(len(jobs) == len(freeze['rows']) == len({job['case'] for job in jobs}) == 272, 'label count')
    require(freeze['order'] == ['ST'] * 5 and plan['verifier_git'] == prereg['verifier_git'], 'protocol')
    require(plan['binaries'] == flight['library_manifest']['binaries'] == freeze['binaries'], 'binaries')
    require(plan['label_source_sha256'] == freeze['sample'], 'label source')
    require(len(plan['order']) == len(set(plan['order'])) == len(plan['cases']) == 272, 'roster')
    require(flight['bench_input_sha256'] == digest(plan), 'preflight roster')
    library = digest(flight['library_manifest'])
    require(library == flight['library_manifest_sha256'], 'library manifest')
    context = digest(flight)
    manifests = [digest(dict(plan, provenance=device, library_manifest_sha256=library))
                 for device in flight['devices']]
    counts, ratios, evidence = Counter(), {}, {}
    for index, identifier in enumerate(plan['order']):
        job, source, case = jobs[index], freeze['rows'][index], plan['cases'][identifier]
        require(source['admitted'] and source['case'] == job['case'], 'label join')
        lane = index % 8
        stages = {arm: [stage['symbol'] for stage in source['witness'][arm]['stages']] for arm in 'ST'}
        commands = [['hipblaslt-bench', *source['flags'][arm], *freeze['flags']] for arm in 'ST' * 5]
        identity = dict(index=index, case=job['case'], lane=lane, solution_uid=job['uid'],
                        stage_digests=stages, argv=commands)
        require(identifier == digest([prereg['freeze_sha256'], job['case']]), 'wrong pair ID')
        require(all(case[key] == value for key, value in identity.items()), 'plan drift')
        record = root / 'records' / f'{index:03}.json'
        if not record.exists():
            counts['missing'] += 1
            continue
        journal = record.read_bytes()
        row = json.loads(journal)
        if row['pending'] or row['decision'] == 'error':
            counts['refused'] += 1
            continue
        require(row['decision'] in ('win', 'loss', 'unresolved'), 'missing terminal decision')
        library_root = '$DATA/codex-detaxis/host/build-gfx942'
        environment = dict(PT_GPU=str(lane), HIP_VISIBLE_DEVICES=str(lane), OMP_NUM_THREADS='1',
                           LD_PRELOAD=None, LD_AUDIT=None,
                           LD_LIBRARY_PATH=f'{library_root}/library:{library_root}/tensilelite:$ROCM/lib',
                           HIPBLASLT_TENSILE_LIBPATH=f"$DATA/{ROOTS[job['wire']]}/inputs/{job['release']}")
        expected = dict(identity, schema='optgraph.verify/1', verifier='bench', edit_id=identifier,
                        environment=environment, noise_floor_pct=0, bitwise_ok=None,
                        verifier_git=plan['verifier_git'], provenance=flight['devices'][lane],
                        label_source_sha256=freeze['sample'], context_sha256=context,
                        manifest_sha256=manifests[lane], library_manifest_sha256=library,
                        binary_sha256=freeze['binaries']['hipblaslt-bench'], repeats=5, pending=False)
        require(all(row[key] == value for key, value in expected.items()), 'receipt identity')
        receipt = (root / 'slots' / (identifier + '.json')).read_bytes()
        require(sha(receipt) == row['receipt_sha256'], 'receipt digest')
        state = json.loads(receipt)
        initial = dict(expected, argv=[], decision='error', s_median_us=None, t_median_us=None,
                       ln_ratio=None)
        del initial['pending']
        binding = dict(record=initial, commands=commands[:2], kernel_name='', solution_name='',
                       stages=stages, retain_stdout=True)
        require(state['schema'] == 'optgraph.checkpoint/1' and state['binding_sha256'] == digest(binding),
                'checkpoint belongs to a different invocation')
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
        ratio = log(edited / base)
        require((base, edited, ratio) == (row['s_median_us'], row['t_median_us'], row['ln_ratio']),
                'summary differs')
        counts['complete'] += 1
        ratios[index] = ratio
        evidence[f'{index:03}'] = dict(record_sha256=sha(journal), receipt_sha256=sha(receipt),
                                        logs_sha256=[slot['sha256'] for slot in row['slots']])
    if parse_only:
        print(dict(counts), 'parse only')
        return
    published = json.loads(compare.read_bytes()) if compare else None
    if published and 'evidence' in published:
        manifest = published['evidence']
        checksum = sha(json.dumps(evidence, sort_keys=True, separators=(',', ':')).encode())
        require(manifest['per_row'] == evidence and manifest['rows'] == len(evidence)
                and manifest['manifest_sha256'] == checksum, 'published evidence differs')
        print('manifest', checksum)
    score(jobs, ratios, prereg, published)


def score(jobs, ratios, prereg, published):
    totals, hits, gaps = Counter(), Counter(), []
    rows = []
    for index, job in enumerate(jobs):
        research = log1p(job['observed'] / 100)
        group = 'gains' if research < 0 else 'losses'
        labels = (group, job['cell'])
        totals.update(labels)
        row = dict(index=index, case=job['case'], cell=job['cell'], research_ln=research, agree=False)
        if index in ratios:
            ratio = ratios[index]
            gaps.append(abs(ratio - research))
            row.update(bench_ln=ratio, agree=ratio * research > 0)
            if row['agree']:
                hits.update(labels)
        rows.append(row)
    agree = hits['gains'] + hits['losses']
    cells = {key: [hits[key], totals[key]] for key in sorted(totals.keys() - {'gains', 'losses'})}
    summary = dict(rows=len(rows), counted=len(ratios), agree=agree, pass_at=prereg['pass_at'],
                   decision='PASS' if agree >= prereg['pass_at'] else 'FAIL', cells=cells,
                   gains_agree=[hits['gains'], totals['gains']], losses_agree=[hits['losses'], totals['losses']],
                   ties=sum(value == 0 for value in ratios.values()), median_abs_gap=median(gaps) if gaps else None)
    print(json.dumps(summary, sort_keys=True))
    if published is not None:
        for expected, reported in zip(rows, published['rows'], strict=True):
            require(('refusal' in reported) == ('bench_ln' not in expected) and
                    {key: value for key, value in reported.items() if key != 'refusal'} == expected,
                    f"published row differs: {expected['index']}")
        require(all(published['summary'][key] == value for key, value in summary.items()),
                'published summary differs')
        print('published rows and score match')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('roster', type=Path)
    parser.add_argument('preflight', type=Path)
    parser.add_argument('checkpoint', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--parse-only', action='store_true')
    mode.add_argument('--compare', type=Path, metavar='SCORE')
    args = parser.parse_args()
    replay(args.roster, args.preflight, args.checkpoint, parse_only=args.parse_only, compare=args.compare)
