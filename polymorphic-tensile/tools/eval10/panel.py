#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval10.panel inputs|jobs [--panel E|F|G|L|L2] [--write]"""

import argparse
from collections import Counter, defaultdict
from math import ceil, prod
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from graph_origami.evidence import ROOT, parse, require, sha, verified
from perfwave9.panel import compact, save
from perfwave9.panel_e import PATH, exact_cell
from perfwave9.protocol import BLOCKS, HOT, WARM, bind, endpoint, inputs
from perfwave9.schedule import command, comparisons, helpers, receipt


OUT = ROOT / 'graph/eval10'
PIN = '2301a8476b96fe88d551786bb8d5f4279d09affd'
PLAN = 'c70dd922bd589a06d4fa94303a17cffb2283715837ce602fe11ebce1cbe15cdc'
PACKETS = OUT / 'e-packets.tsv'
JOBS = OUT / 'e-jobs.json'
F_PIN = '26faa6a8a6374dc14383f34d62bf68bf65c41ac6'
F_PLAN = '4d77ad449ad4261c356f0c9d05ceec95fb43efda1676af2f53f10810edb2a33c'
G_PIN = '6f3734fd3325174fcf9c53cae972cee9b16338e6'
G_PLAN = '0d18144c327e14ece19a30585dc3e2d54aa8bfe58b648c4cb1e60e84cb6bbcb2'
L_PIN = 'bc6bb46321dd8fc9aaf0a3a2bf502593f9f3a88b'
L_PLAN = '235a70a8a4e8c5b1511a22d079b28b75eecc1b91519cb2291d486eb82223733d'
L2_PIN = 'df5e1a39ac83846969d4a48d9759b4e17f923d6a'
L2_PLAN = '81523268f90701c98f68f8b731122a33fdf1776ddf9636a51d70aa3d2ccec68a'
L2_KERNELS = OUT / 'l2-kernels.json'
LIBRARY = ('L', 'L2')
REGISTRATIONS = {'E': (PATH, PIN, PLAN), 'F': (OUT / 'f-plan.json', F_PIN, F_PLAN),
                 'G': (OUT / 'g-plan.json', G_PIN, G_PLAN), 'L': (OUT / 'l-plan.json', L_PIN, L_PLAN),
                 'L2': (OUT / 'l2-plan.json', L2_PIN, L2_PLAN)}


def plan(group='E'):
    path, pin, digest = REGISTRATIONS[group]
    raw = verified(path, pin)
    require(sha(raw) == digest, 'changed registration')
    frame = parse(raw)
    if group == 'L2':
        attach_kernels(frame, verified(L2_KERNELS, pin))
    return frame


def attach_kernels(frame, raw):
    require('kernels' not in frame and sha(raw) == frame['kernels_sha256'], 'kernel directory drift')
    frame['kernels'] = parse(raw)
    require(frame['kernels'].keys() == {row['uid'] for row in frame['rows']}, 'incomplete kernel directory')


def plan_digest(frame):
    if frame['cohort'] == 'L2':
        require(sha(compact(frame['kernels'])) == frame['kernels_sha256'], 'kernel directory drift')
        return sha(compact({key: value for key, value in frame.items() if key != 'kernels'}))
    return sha(compact(frame))


def strict(row, kernel):
    arms = {arm: endpoint(row, kernel, arm) for arm in 'ST'}
    require(arms['S']['gsu'] == row['natural'] and arms['T']['gsu'] == row['parts'] != row['natural']
            and all(item['mode'] == 1 and not item['wgm'] and item['mask'] == 3 for item in arms.values()),
            'not the registered strict split edit')
    return arms


def pack_input(frame):
    return ('\n'.join(inputs(frame, resolve=strict, strided=frame['cohort'] in ('F', *LIBRARY))) + '\n').encode()


def category(row):
    if 'logic_file' in row:
        return f"GA{row['ga']}/" + ('g1' if row['natural'] == 1 else 'g>1')
    if row['ga'] == 2 and 'stratum' in row:
        return row['stratum'] + ('/g1' if row['natural'] == 1 else '/g>1')
    if row['ga'] == 3 and row['natural'] == 1 and row['parts'] in (4, 8):
        return 'GA3/forced' + str(row['parts'])
    return exact_cell(row)


def replicas(rows, cohort='E'):
    groups = defaultdict(list)
    for row in rows:
        rank = sha((f'pw10-{cohort}-replicate:' + row['uid']).encode('ascii'))
        groups[category(row)].append((rank, row['id']))
    return sorted(case for group in groups.values() for _, case in sorted(group)[:ceil(len(group) / 10)])


def price_coverage(frame, forecast_sha256, priced, fallbacks, unpriced):
    cases = {row['id'] for row in frame['rows']}
    require(frame['cohort'] in LIBRARY and len(cases) == len(frame['rows']) and not set(priced).intersection(unpriced)
            and set(priced).union(unpriced) == cases and fallbacks.keys() <= cases
            and all(isinstance(reason, str) and reason.strip() for reason in unpriced.values()),
            'missing or ambiguous pricing disposition')
    rows = {}
    for row in frame['rows']:
        case = row['id']
        require(row['ga'] == 2 or case not in fallbacks, 'inline native fallback')
        rows[case] = dict(uid=row['uid'], logic_file=row['logic_file'], cell=category(row),
                          stratum=row['band'] + '/' + row['stratum'], natural=row['natural'], parts=row['parts'],
                          priced=case in priced, unpriced_reason=unpriced.get(case), native_fallback=fallbacks.get(case))
    return dict(schema='eval10/library-coverage/1', plan_sha256=plan_digest(frame), forecast_sha256=forecast_sha256,
                census_sha256=frame['census_sha256'], screen_sha256=frame['screen_sha256'],
                stratum='input/output/layout/macro_class/size_class (maxMN/K)',
                summary=dict(sampled=len(cases), priced=len(priced), unpriced=len(unpriced),
                             unpriced_reasons=Counter(unpriced.values()), native_fallback=Counter(fallbacks.values()),
                             sampled_files=len({row['logic_file'] for row in rows.values()}),
                             priced_files=len({rows[case]['logic_file'] for case in priced})), rows=rows)


def strided_build(frame, text, build, *, releases=None):
    log = Path.home() / 'pt-data/codex-eval10/f-build.log'
    checks = log.read_text().splitlines()
    require(len(checks) == 6 and all(re.fullmatch('[0-9a-f]{64}', value) for value in checks), 'batch build')
    with TemporaryDirectory() as scratch:
        root = Path(scratch) / 'src'
        subprocess.run([ROOT / 'tools/eval10/build.sh', root], check=True, stdout=subprocess.DEVNULL)
        require(checks[0] == sha((root / 'pack.cpp').read_bytes()) and checks[3] == sha((root / 'probe.cpp').read_bytes())
                and checks[2] == build['libraries']['tensilelite/libtensilelite-host.so'] and checks[5] == build['hip'],
                'batch generator or host drift')
    if frame['cohort'] in LIBRARY:
        from eval10.library import RELEASES
        releases = RELEASES
    if releases is not None:
        build.update(helpers=helpers(frame, text, releases=releases), probe_inputs=True)
    else:
        build.update(helpers=helpers(frame, text))
    build.update(pack_source=checks[0], pack=checks[1], probe_source=checks[3], probe=checks[4])


def jobs(frame, text):
    group = frame['cohort']
    _, pin, digest = REGISTRATIONS[group]
    require(plan_digest(frame) == digest, 'wrong registration')
    strided = group in ('F', *LIBRARY)
    packets = bind(frame, text, resolve=strict)
    images = {row['release']: frame['releases'][row['release']]['images'] for row in frame['rows']}
    build = receipt('', text, images)
    if strided:
        strided_build(frame, text, build)
    build['input_sha256'] = sha(pack_input(frame))
    modes = (2, 3) if group in LIBRARY else (2,) if group == 'F' else (3,)
    tasks = strict_tasks(frame, packets, modes, lambda row, arms, pairs: command(row, arms, pairs, strided=strided))
    selected = replicas(frame['rows'], group)
    expected = {'E': (506, 52), 'F': (132, 15), 'G': (756, 77), 'L': (1000, 101), 'L2': (2000, 202)}[group]
    require((len(tasks), len(set(selected))) == expected and len(set(selected)) == len(selected), 'incomplete holdout')
    return dict(schema='eval10/strict-jobs/1', registration=pin, plan_sha256=digest, build=build,
                blocks=BLOCKS, warm=WARM, hot=HOT, jobs=tasks, replicate=selected)


def strict_tasks(frame, packets, modes, make_command):
    tasks = {}
    for row in frame['rows']:
        case, cell = row['id'], row['cell']
        arms = packets[case]
        _, pairs = comparisons(arms, {'gsu_strict': 'STU'})
        require(pairs == ['ST'] and row['ga'] in modes
                and all(len(arm['launches']) == 1 + int(row['ga'] == 2 and arm['gsu'] > 1) for arm in arms.values()),
                'wrong physical contrast')
        tasks[case] = dict(release=row['release'], weight=prod(cell[field] for field in ('M', 'N', 'K', 'batch')),
                           command=make_command(row, arms, pairs))
    return tasks


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['inputs', 'jobs'])
    parser.add_argument('--panel', choices=REGISTRATIONS, default='E')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    frame = plan(args.panel)
    if args.step == 'inputs':
        print(pack_input(frame).decode(), end='')
    else:
        prefix = args.panel.lower()
        schedule = jobs(frame, (OUT / f'{prefix}-packets.tsv').read_text())
        raw = compact(schedule)
        save(OUT / f'{prefix}-jobs.json', raw, args.write)
        print(sha(raw), len(schedule['jobs']), Counter(category(row) for row in frame['rows']
                                                     if row['id'] in schedule['replicate']))
