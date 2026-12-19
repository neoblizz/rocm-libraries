#!/usr/bin/env python3
"""Usage: masked python3 -B -m eval12.plan SG [--after ST ...] [--write]. PT_POOL_HOST required only to publish."""

import argparse
from collections import Counter
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from cover11.releases import GENERATOR
from eval10 import panel
from eval11 import registry
from eval12 import census, preflight, screen
from eval12.history import BASE, check, history, path
from graph_origami.evidence import parse, require, sha, verified
from perfwave9 import protocol, trace, worker
from perfwave9.panel import compact, save


P1 = '671aebfb541'
FABRIC = '7b48310691b804fc8af1811450a850521bde457e'
EXTENSIONS = dict(SG=['x1'], ST=['x3s', 'x4m'], LK=['x1'], FB=['x3f'])
PROBES = dict(x1=('codex-cover11', 'abi1'), x3s=('codex-xcov11', 'abi3s'), b1=('codex-cov12b', 'abi4m'),
              b4e=('codex-cov12b/b7', 'abi4aux'), b9g=('codex-cov12b', 'abi9grad'),
              x2v=('codex-cover11', 'abi2v'), x2i=('codex-cover11', 'abi2i'),
              x4e=('codex-tcov11', 'abi4m'), x4p=('codex-tcov11', 'abi4p'),
              x4m=('codex-tcov11', 'abi4m'), x3f=('codex-xcov11', 'abi3f'))
ORIGINAL = dict(x1='L4', x2v='L5', x2i='L6', x3s='L9', x4m='L13', x3f='L8')
GROUPS = dict(removals='x1', clip2='x1', clip3='x1', packed='x3s', mixed='x4m', native='x3f', parent='x1')
CONTRACTS = {
    'SG': dict(scope='scalar fp8 only; no sign-transfer claim beyond scalar fp8; non-fp8 removals untested (no fresh supply)',
               price='Fp8 on GA3; F0 on GA2', population='all removals, unresolved included',
               primary='mean(+1 called resolved faster, -1 called resolved slower, 0 otherwise) minus always-slower',
               gain_call='delta_pct < 0', precision='resolved true gain calls / all gain calls incl. unresolved',
               recall='resolved true gain calls / all resolved gains', historical=[73, 144, 448],
               pass_iff='lower > 0 and precision > .51 and recall > .16; undefined is not a pass',
               secondary='additions only: max(0,price) minus price, magnitude; zero is non-gain'),
    'ST': dict(scope='ST-F only: above L allocation cap, F physical address and workspace limits; L untested',
               primary='packed A (F2+GA3) - F0', pass_iff='at least 30 packed A and upper < 0',
               secondary='one mixed F8/Half case: descriptive only, no decision. No pooling.'),
    'LK': dict(scope='X1 GA3 1->2 parent, all D27 gates before screening',
               partition='M2 --screen-s long_ga3: total S F0 >= 262144 cycles; first min(n_long,n_short) per arm in plan order',
               primary='long F2+GA3 - Fp8', pass_iff='nonempty and upper < 0', secondary='short, same contrast'),
    'FB': dict(scope='X3f native f32 GA2 1->2 only, every admitted row whether or not the floor binds',
               primary='F2+GA3+fabric minus F2+GA3', pass_iff='upper < 0',
               secondary='fabric vs F0 and zero; synthetic 2^22 transfer check is not a calibration source')}


def frame_for(frame, extension):
    rows = [row for row in frame['rows'] if row['wire'] == extension]
    kernels = {row['uid']: frame['kernels'][row['uid']] for row in rows}
    require(rows and len(kernels) == len(rows), 'missing or duplicate extension body')
    return dict(frame, rows=rows, kernels=kernels, extension=extension, abi=PROBES[extension][1],
                kernels_sha256=sha(compact(kernels)))


def materials(group, previous, selection=None):
    if selection is None:
        blocked, entries, manifests, proof = history(previous)
        roster = [(name, row) for name, row in screen.reserved(group) if name in GROUPS]
        rows = [dict(row, stratum=name, wire=GROUPS[name]) for name, row in roster]
    else:
        blocked, entries, manifests, proof, rows = selection
    record = verified(screen.RECEIPT, 'HEAD')
    if group == 'ST':
        for row in rows:
            row['noise_cell'] = 'ST-F/' + row['stratum']
    require({row['wire'] for row in rows} == set(EXTENSIONS[group]), 'wrong ABI family')
    evidence = dict(schema='eval12/admission/1', joint=check(rows, blocked, entries), history=proof,
                    reservation_sha256=sha(record), directions=Counter(panel.category(row) for row in rows),
                    strata=Counter(row['stratum'] for row in rows), file_counts=Counter(row['logic_file'] for row in rows),
                    d27={})
    releases, kernels = {}, {}
    for extension in EXTENSIONS[group]:
        if extension == 'b9g':
            from sweep12p import gradient
            offer, source = gradient.supply()
            require(group == 'P19' and rows == offer['rows'] and source == proof['B9'], 'wrong B9 panel')
            evidence['d27'][extension] = source
            releases.update(offer['releases'])
            kernels.update(offer['kernels'])
            continue
        if extension == 'b4e':
            from sweep12p import auxiliary
            offer, source = auxiliary.supply()
            require(group == 'P17' and rows == offer['rows'] and source == proof['B8'], 'wrong B8 panel')
            evidence['d27'][extension] = source
            releases.update(offer['releases'])
            kernels.update(offer['kernels'])
            continue
        if extension == 'b1':
            from sweep12p import b1
            offer, digest = b1.supply(group)
            require(rows == offer['rows'] and proof['supply'] == digest, 'wrong B1 panel')
            evidence['d27'][extension] = digest
            releases.update(offer['releases'])
            kernels.update(offer['kernels'])
            continue
        if group != 'S05' and proof.get('C20'):
            from sweep12p.x3eq import supply
            offer, digest = supply()
            require(extension == 'x3s' and proof['supply'] == digest, 'wrong C20 carrier')
            evidence['d27'][extension] = digest
            for row in rows:
                releases[row['release']] = offer['releases'][row['release']]
                kernels[row['uid']] = offer['kernels'][row['uid']]
            continue
        if group == 'S05' and proof.get('C20'):
            from sweep12s.x3eq import supply
            offer, digest = supply(extension)
            require(proof['supply'][extension] == digest, 'C20 offer drift')
            evidence['d27'][extension] = digest
        elif extension in ('x4e', 'x4p'):
            from sweep12p.equality import supply
            offer = supply(extension)
            evidence['d27'][extension] = sha(compact(offer))
        if (group == 'S05' and proof.get('C20')) or extension in ('x4e', 'x4p'):
            for row in rows:
                if row['wire'] == extension:
                    releases[row['release']] = offer['releases'][row['release']]
                    kernels[row['uid']] = offer['kernels'][row['uid']]
            continue
        if extension in ('x2v', 'x2i'):
            from sweep12p import preflight as x2
            report = verified(x2.OUT / (extension + '-d27.json'), 'HEAD')
            require(parse(report)['census'] == sha(verified(path(extension, 'census.json'), 'HEAD')), 'X2 source drift')
            preflight.WIRES[extension] = preflight.typed
        else:
            report = verified(path(extension, 'd27.json'), 'HEAD')
            require(sha(report) == parse(record)['sources'][extension]['d27'], 'changed D27 source')
        evidence['d27'][extension] = sha(report)
        wanted = [row for row in rows if row['wire'] == extension]
        names = {row['release'] for row in wanted}
        chosen = {name: manifests[extension][name] for name in names}
        published = parse(verified(registry.path(ORIGINAL[extension], 'plan.json'), BASE))['releases']
        releases.update({name: published[name] for name in names})
        checks = parse(report)['files']
        if extension == 'x1' and proof.get('allocation') == 'X1-F':
            if group.startswith('S'):
                from sweep12s.physical import supply
            else:
                from sweep12p.physical import supply
            _, offer, manifest = supply()
            require(proof['physical_manifest'] == manifest, 'changed C9 binding')
            checks = offer['files']
            evidence['d27']['x1f'] = manifest
        for job in census.tables(extension, chosen):
            file, header, items, _ = census.read(extension, job, chosen)
            require(header == published[job[0]]['tables'][job[2]], 'different release than original gates')
            for row in wanted:
                if row['logic_file'] == file:
                    require(header['table'] == checks[file]['table'], 'wrong predicate table')
                    kernel = items[row['index']]
                    preflight.WIRES[extension].identity(row, kernel)
                    kernels[row['uid']] = kernel
    require(len(kernels) == len(rows), 'incomplete kernel directory')
    frame = dict(schema='eval12/plan/1', cohort=group, rows=rows, releases=releases,
                 extensions=EXTENSIONS[group], history=proof, screen_sha256=sha(compact(evidence)),
                 edit='gsu_strict', kernels_sha256=sha(compact(kernels)), contract=CONTRACTS[group],
                 primary=dict(seed=screen.SEEDS[group], draws=10000, order='plan', confidence='paired body percentile 95%',
                              magnitude='difference of medians of absolute natural-log T/S errors on first passes'),
                 replicate=registry.replicas(rows, group) if group != 'LK' else [],
                 repeat_rule='eval11.registry.replicas by noise_cell on timed population',
                 forecast=P1 if group != 'FB' else FABRIC)
    if len(EXTENSIONS[group]) == 1:
        extension, = EXTENSIONS[group]
        frame.update(extension=extension, abi=PROBES[extension][1])
    if group in ('P16', 'P19', 'P20'):
        frame['primary'].update(draws=0, confidence='singleton descriptive point only; no inference')
    if group == 'SG2':
        frame['forecast'] = proof['G2']
        frame['primary']['sign'] = frame['contract']['primary']
    if group == 'P18':
        from sweep12p import transfer
        parent, _ = transfer.intake(proof['tips']['origin/pt/codex-sweep12s'])
        require(rows == parent['rows'] and frame['kernels_sha256'] == parent['kernels_sha256'], 'different S07 rows')
        frame.update(replicate=parent['replicate'], repeat_rule='D30 unchanged S07 hash replicas')
    return frame, kernels, evidence


def serialize(frame, extension, remote):
    require(Path('/dev/dxg').samefile('/dev/null'), 'mask dxg first')
    owner, abi = PROBES[extension]
    wire = preflight.mixed if extension in ('x4e', 'x4p') else preflight.WIRES[extension]
    request = wire.pack_input(frame)
    home = Path.home() / 'pt-data' / owner
    source = home / (extension + '-src')
    with TemporaryDirectory() as directory:
        for name in {row['release'] for row in frame['rows']}:
            (Path(directory) / name).symlink_to(wire.releases.folder(name), target_is_directory=True)
        local = subprocess.check_output([source / 'pack', directory], input=request,
            env=dict(os.environ, LD_LIBRARY_PATH=f'{GENERATOR}/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib'))
    if remote:
        command = f'cd ~/pt-data/{owner}/{abi} && ~/pt-pool/ptpool.sh nogpu bash build.sh pack'
        peer = subprocess.check_output(['ssh', '-o', 'BatchMode=yes', '--', os.environ['PT_POOL_HOST'], command],
                                       input=request)
        require(local == peer, 'workstation and pool serialization differ')
    text = local.decode('ascii')
    build = wire.receipt(frame, text, home / ('pool-' + abi + '.log'))
    require(build['pack_source'] == sha((source / 'pack.cpp').read_bytes()) and build['packets_sha256'] == sha(local)
            and build['input_sha256'] == sha(request), 'different packer or packets')
    bound = wire.bind(frame, text)
    tasks = panel.strict_tasks(frame, bound, (2, 3), wire.command)
    for row in frame['rows']:
        case = row['id']
        identity, arms, pairs = trace.decode(tasks[case]['command'])
        require(identity == case and pairs == ['ST'] and arms.keys() == {'S', 'T'} and arms['S'][0][1:] == arms['T'][0][1:]
                and all(arm[3] == 3 for arm in arms.values()), 'changed incumbent, pair or USO')
        tasks[case].update(wire=extension, packets_sha256=sha(compact(bound[case])))
    return local, build, tasks


def placements(jobs):
    for field, first in [('forced_gpu', 4), ('timed_gpu', 0)]:
        for extension, lanes in [('x3s', range(first, 7)), ('x4m', [7])]:
            tasks = {case: dict(command=item['command'], weight=item['weight'], release=item['release'])
                     for case, item in jobs.items() if item['wire'] == extension}
            for gpu, shard in worker.partition(tasks, lanes).items():
                require(shard, 'empty ST-F lane')
                for batch in shard.values():
                    for case in batch:
                        jobs[case][field] = gpu
    require(all('timed_gpu' in item and 'forced_gpu' in item for item in jobs.values()), 'unplaced job')


def register(group, previous, remote, selection=None):
    frame, kernels, evidence = materials(group, previous, selection)
    jobs, packets, builds = {}, [], {}
    for extension in EXTENSIONS[group]:
        part = frame_for(dict(frame, kernels=kernels), extension)
        if extension == 'b9g':
            from sweep12p import gradient
            raw, builds[extension], tasks = gradient.serialize(part, remote)
        elif extension == 'b4e':
            from sweep12p import auxiliary
            raw, builds[extension], tasks = auxiliary.serialize(part, remote)
        elif extension == 'b1':
            from sweep12p import b1
            raw, builds[extension], tasks = b1.serialize(part, remote)
        elif group == 'S05' and frame['history'].get('C20'):
            from sweep12s import x3eq
            require(not remote, 'Slurm pack replay is separate')
            raw, builds[extension], tasks = x3eq.serialize(part)
            lanes = range(4) if extension == 'x3f' else range(4, 8)
            for gpu, shard in worker.partition(tasks, lanes).items():
                require(shard, 'unoccupied C20 lane')
                for cases in shard.values():
                    for case in cases:
                        tasks[case]['forced_gpu'] = gpu
        elif frame['history'].get('C20'):
            from sweep12p import x3eq
            raw, builds[extension], tasks = x3eq.serialize(part, remote)
        else:
            raw, builds[extension], tasks = serialize(part, extension, remote)
        if frame['history'].get('allocation') == 'X1-F':
            if group.startswith('S'):
                from sweep12s.physical import supply
            else:
                from sweep12p.physical import supply
            hashes = supply()[1]['packet_hashes']
            require(all(job['packets_sha256'] == hashes[case] for case, job in tasks.items()), 'C9 packet drift')
        if extension in ('x4e', 'x4p'):
            from sweep12p.equality import supply
            hashes = supply(extension)['packet_hashes']
            require(all(job['packets_sha256'] == hashes[case] for case, job in tasks.items()), 'C3 packet drift')
        jobs.update(tasks)
        packets.append(raw)
    stream = b''.join(packets)
    if group == 'ST':
        placements(jobs)
    elif selection is not None and len(frame['extensions']) > 1:
        from sweep12p.equality import place
        place(jobs, frame['extensions'])
    require(jobs.keys() == {row['id'] for row in frame['rows']}, 'incomplete jobs')
    frame['packets_sha256'] = sha(stream)
    if group == 'P18':
        require(frame['packets_sha256'] == frame['history']['D30']['packets_sha256'], 'D30 packet drift')
    config = dict(schema='eval12/jobs/1', builds=builds, jobs=jobs, replicate=frame['replicate'],
                  plan_sha256=sha(compact(frame)), packets_sha256=sha(stream),
                  blocks=protocol.BLOCKS, warm=protocol.WARM, hot=protocol.HOT)
    return {'screen.json': compact(evidence), 'kernels.json': compact(kernels), 'plan.json': compact(frame),
            'packets.tsv': stream, 'jobs.json': compact(config)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=EXTENSIONS)
    parser.add_argument('--after', nargs='+', default=[])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--preview', action='store_true')
    args = parser.parse_args()
    bundle = register(args.group, args.after, args.write)
    require(all(len(data) < 5_000_000 for data in bundle.values()), 'oversized registration')
    for name, data in bundle.items():
        if not args.preview:
            save(path(args.group, name), data, args.write)
        print(args.group, name, len(data), sha(data))
    print('jobs, repeats', len(parse(bundle['jobs.json'])['jobs']), len(parse(bundle['plan.json'])['replicate']))
