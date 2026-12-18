#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -m cover11.coverage [--extension x1] [--write --ledger]."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

from cover11 import census, inventory, releases, wire
from detaxis.registry import expand
from graph_origami.evidence import parse, require, sha
from perfwave9.panel import IDENTITY, compact, save, uid_number


def check_gate(rows, gate, jobs):
    require(gate['run']['jobs_sha256'] == sha(compact(jobs)) and not gate['replicates']
            and set(gate['rows']) == set(jobs['jobs']) == {row['id'] for row in rows}, 'incorrect blind cohort')
    for case in gate['rows'].values():
        require(not case['failed'] and not case['pairs'] and set(case['gates']) == {'S', 'T'}
                and all(len(checks) == 4 and all(code == 8 for code, _ in checks)
                        for checks in case['gates'].values()), 'failed, timed or incomplete proof')


def proofs(extension):
    manifests, proof_rows, kernels, receipts = {}, {}, {}, {}
    for path in sorted(census.OUT.glob(extension + '?-plan.json')):
        frame = parse(path.read_bytes())
        tag = frame['cohort']
        require(path.name == tag + '-plan.json' and not manifests.keys() & frame['releases'].keys(),
                'duplicate or renamed cohort')
        jobs = parse((census.OUT / (tag + '-jobs.json')).read_bytes())
        raw = (census.OUT / (tag + '-packets.tsv')).read_bytes()
        gate = (census.OUT / (tag + '-gate.json')).read_bytes()
        check_gate(frame['rows'], parse(gate), jobs)
        require(jobs['plan_sha256'] == sha(path.read_bytes()) and jobs['build']['packets_sha256'] == sha(raw),
                'changed packet stream or plan')
        packets = wire.bind(frame, raw.decode())
        receipts[tag] = dict(plan=jobs['plan_sha256'], packets=sha(raw), jobs=sha(compact(jobs)), gate=sha(gate))
        manifests.update(frame['releases'])
        for row in frame['rows']:
            case = row['id']
            require(case not in proof_rows and jobs['jobs'][case]['command'] == wire.command(row, packets[case], ['ST']),
                    'duplicate case or changed job')
            proof_rows[case] = {field: row[field] for field in (*IDENTITY, 'ga', 'release', 'index', 'logic_file')}
            kernel = frame['kernels'][row['uid']]
            kernels[row['release'], kernel['table'], row['index']] = kernel
    require(manifests and len(kernels) == len(proof_rows), 'missing or duplicate proof')
    return manifests, proof_rows, kernels, receipts


def close(proof_rows, kernels):
    """Solve UID ↔ ELF text ↔ symbol to a fixed point. Block all dispatched problem signatures too."""
    blocked = defaultdict(set)
    for row in proof_rows.values():
        for key in IDENTITY:
            blocked[key].add(str(uid_number(row[key])) if key == 'uid' else row[key])
    expand(kernels, blocked)
    aliases = {}
    for kernel in kernels:
        body = kernel['abi']['body']
        if body in blocked['body']:
            aliases[body] = kernel['aliases']
    require(set(aliases) == blocked['body'], 'exposure not found')
    return {key: sorted(blocked[key]) for key in IDENTITY}, aliases


def scan(args):
    job, expected, direct = args
    name, _, prefix = job
    header, items, choices = inventory.load(job)
    require(expected == header, 'proof table differs from indexed release')
    for index, kernel in direct.items():
        require(items[index] == kernel, 'proof incumbent differs from indexed release')
    axes, thin = {}, []
    for index, kernel in items.items():
        reason = inventory.schedule(kernel, None)
        recipe = kernel['recipe']
        axes[index] = reason or 'GA' + str(recipe['size']['globalAccumulation'])
        thin.append(dict(recipe={key: recipe[key] for key in ('uid', 'index', 'symbol_sha256')},
                         release=name, macro=kernel['macro'], abi=dict(body=kernel['abi']['body'])))
    counts = Counter(axes[index] for _, index in choices)
    report = dict(**header, index=sha((inventory.CACHE / name / (prefix + '.mpk')).read_bytes()),
                  schedules=Counter(axes.values()), keys_by_schedule=counts,
                  tested=Counter(axes[index] for index in direct),
                  bodies_distinct=len({kernel['abi']['body'] for kernel in thin}))
    return name, prefix, report, thin


def coverage(extension, workers):
    manifests, proof_rows, direct, receipts = proofs(extension)
    groups = releases.groups(extension)
    require(set(manifests) == set(groups), 'incomplete release set')
    reports, work = {}, []
    for name in sorted(groups):
        tables = manifests[name]['tables']
        require({file.name: sha(file.read_bytes()) for file in releases.folder(name).iterdir()}
                == manifests[name]['images'], 'changed device files')
        jobs = list(inventory.tables([name]))
        require({job[2] for job in jobs} == set(tables) and len(jobs) == len(groups[name]), 'missing table')
        reports[name] = dict(dtype=next(iter(groups[name].values()))['dtype'], **census.totals(groups[name]),
                             tables={}, schedules=Counter(), keys_by_schedule=Counter(), tested=Counter())
        for job in jobs:
            bound = {index: kernel for (release, prefix, index), kernel in direct.items() if (release, prefix)
                     == (name, job[2])}
            work.append((job, tables[job[2]], bound))
    kernels = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for name, prefix, report, thin in pool.map(scan, work):
            kernels.extend(thin)
            current = reports[name]
            current['tables'][prefix] = report
            for field in ('schedules', 'keys_by_schedule', 'tested'):
                current[field].update(report[field])
    for report in reports.values():
        require(sum(report['schedules'].values()) == report['solutions']
                and sum(report['keys_by_schedule'].values()) == report['exact_keys'], 'wrong source totals')
    require(sum(sum(report['tested'].values()) for report in reports.values()) == len(proof_rows), 'unbound proof')
    keys, aliases = close(proof_rows, kernels)
    files = {entry['path']: entry for group in groups.values() for entry in group.values()}
    totals = census.summarize(files)
    for field in ('schedules', 'keys_by_schedule', 'tested'):
        totals[field] = sum((report[field] for report in reports.values()), Counter())
    totals.update(tested_files=len({row['logic_file'] for row in proof_rows.values()}),
                  tested_bodies=len({row['body'] for row in proof_rows.values()}),
                  distinct_uid=len({kernel['recipe']['uid'] for kernel in kernels}),
                  distinct_body=len({kernel['abi']['body'] for kernel in kernels}),
                  distinct_symbol=len({kernel['recipe']['symbol_sha256'] for kernel in kernels}))
    return dict(schema='cover11/coverage/1', source=sha(census.OUTPUT.read_bytes()), releases=reports,
                extension=extension, totals=totals, proof_sha256=receipts, proofs=proof_rows, keys=keys, aliases=aliases,
                units='Unweighted table entries, before shape eligibility and historical exposure. '
                      'keys.uid uses decimal integers as strings; proofs.uid and aliases.uid use base62. '
                      'Union keys with historical exclusions and re-close across all releases before drawing.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extension', default='x1')
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result = coverage(args.extension, args.jobs)
    dest = census.OUT / (args.extension + '-exclusions.json')
    save(dest, compact(result), args.write)
    totals = result['totals']
    counts = {key: len(values) for key, values in result['keys'].items()}
    print(sha(dest.read_bytes()), counts, {key: value for key, value in totals.items() if key != 'keys_by_stratum'})
    if args.ledger:
        census.ledger(args.extension + '-coverage', dest, 'New serialized tables, not eligible or timed rows.',
                      excluded=counts, **totals)


if __name__ == '__main__':
    main()
