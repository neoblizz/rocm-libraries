#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.jobs inputs|bind|jobs A [--draft | --write]"""

import argparse
from collections import Counter
from functools import partial
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from eval10 import library, panel, release
from eval11 import blind, registry
from graph_origami.evidence import ROOT, git, require, sha, verified
from perfwave9 import protocol, schedule, trace
from perfwave9.panel import compact, save


def typed(frame):
    group = frame['cohort']
    if group in blind.BUILDERS:
        from eval11 import followup

        owner = blind.BUILDERS[group]
        require(frame['forecasts'] == {owner: 'all'} and followup.PANELS[frame['extension']] == group,
                'unexpected wire owner')
        return followup.interface_for(frame['extension'], frame['cover_revision']).wire
    from eval11.extensions import api
    return api(frame['cover_revision']).wire


def pack_input(frame):
    if frame['cohort'] == 'A':
        return ('\n'.join(protocol.inputs(frame, resolve=panel.strict, strided=True)) + '\n').encode()
    return typed(frame).pack_input(frame)


def bind(frame, text):
    if frame['cohort'] == 'A':
        packets = protocol.bind(frame, text, resolve=panel.strict)
        make_command = partial(schedule.command, strided=True)
        reasons = release.fallback_reasons(frame, text)
    else:
        wire = typed(frame)
        packets = wire.bind(frame, text)
        make_command = wire.command
        reasons = {}
    tasks = panel.strict_tasks(frame, packets, (2, 3), make_command)
    require(len(tasks) == len(frame['rows']), 'case collision')
    for row in frame['rows']:
        case = row['id']
        identity, arms, pairs = trace.decode(tasks[case]['command'])
        require(case == identity and set(arms) == set('ST') and pairs == ['ST'] and arms['S'][0][1:] == arms['T'][0][1:]
                and all(arm[3] == 3 for arm in arms.values()), 'different body, edit or USO mask')
        if frame['cohort'] == 'A':
            require(int(arms['S'][1]) == 0 and int(arms['T'][1]) == row['workspace_bytes'], 'workspace stratum drift')
    return tasks, reasons


def build_receipt(frame, text):
    group = frame['cohort']
    wire = typed(frame)
    abi = frame['abi']
    require(group in blind.PROBES and abi == blind.PROBES[group] == wire.abi(frame), 'unknown typed probe')
    folder = registry.DATA.parent / blind.BUILDERS.get(group, 'codex-cover11')
    build = wire.receipt(frame, text, folder / f'pool-{abi}.log')
    if group in blind.BUILDERS:
        require(Path('/dev/dxg').samefile('/dev/null'), 'mask local device before serialization')
        source = folder / (frame['extension'] + '-src')
        require(sha((source / 'pack.cpp').read_bytes()) == build['pack_source'], 'different local packer')
        env = dict(os.environ, LD_LIBRARY_PATH=f'{wire.releases.GENERATOR}/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib')
        with TemporaryDirectory() as inputs:
            for name in frame['releases']:
                (Path(inputs) / name).symlink_to(wire.releases.folder(name), target_is_directory=True)
            local = subprocess.check_output([source / 'pack', inputs], input=pack_input(frame), env=env)
        require(local == text.encode(), 'local and pool packets differ')
    return build


def jobs(group, frame, digest, text, revision):
    tasks, reasons = bind(frame, text)
    images = {row['release']: frame['releases'][row['release']]['images'] for row in frame['rows']}
    if group == 'A':
        build = schedule.receipt('', text, images)
        panel.strided_build(frame, text, build, releases=library.RELEASES)
    else:
        build = build_receipt(frame, text)
        require(images == build['releases'], 'typed image drift')
    build['input_sha256'] = sha(pack_input(frame))
    return dict(schema='eval11/strict-jobs/1', registration=revision, plan_sha256=digest, build=build,
                blocks=protocol.BLOCKS, warm=protocol.WARM, hot=protocol.HOT, jobs=tasks,
                replicate=frame['replicate'], post_fallback_reasons=reasons)


def registration(group):
    relative = registry.path(group, 'plan.json').relative_to(ROOT.parent)
    revisions = git('log', '--format=%H', '--diff-filter=A', '--', str(relative)).splitlines()
    require(len(revisions) == 1, 'expected exactly one committed registration')
    return revisions[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('inputs', 'bind', 'jobs'))
    parser.add_argument('group')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--draft', action='store_true')
    action.add_argument('--write', action='store_true')
    args = parser.parse_args()
    group = args.group
    require(not args.draft or args.action != 'jobs', 'no jobs before publication')
    revision = None if args.draft else registration(group)
    frame, digest = registry.plan(group, revision)
    if args.action == 'inputs':
        sys.stdout.buffer.write(pack_input(frame))
        return
    path = registry.path(group, 'packets.tsv')
    text = (path.read_bytes() if args.draft else verified(path, revision)).decode()
    if args.action == 'bind':
        tasks, reasons = bind(frame, text)
        if args.draft and group in blind.BUILDERS:
            build_receipt(frame, text)
        print(group, len(tasks), sha(text.encode()), Counter(reasons.values()))
        return
    config = jobs(group, frame, digest, text, revision)
    raw = compact(config)
    require(len(raw) < 5_000_000, 'oversized job manifest')
    save(registry.path(group, 'jobs.json'), raw, args.write)
    print(group, sha(raw), len(config['jobs']), len(config['replicate']), Counter(config['post_fallback_reasons'].values()))


if __name__ == '__main__':
    main()
