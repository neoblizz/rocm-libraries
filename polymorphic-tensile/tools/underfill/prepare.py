#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m underfill.prepare runtime|STAGE [--arch ARCH] [--pin SHA] [--write]."""

import argparse
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from graph_origami.evidence import ROOT, encode, git, publish, require, sha, verified
from splitx.protocol import approval_time, read, timestamp, utc
from underfill.collect import verify_files
from underfill.design import DESIGN
from underfill.protocol import (ARCH, DATA, GATES, OUT, PLAN, REGISTRATION, SOURCES, STAGES, approvals,
                                inputs, locked_plan, path, selection, validate_permit)


STEER = '7f277940cdb7bf3cb2b5eb3b800df48aeaa1f327'
LEDGER = '55a3897b33e23a0090f60c2a351c6f4a2b7511f9017acfda289c617033d38e3b'
PEER = '6a0f98dc10a823a1b9ef4489a8273d03e2690650'
BRANCH = 'origin/pt/codex-underfill'


def blob(pin, name):
    return subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/{name}'], cwd=ROOT)


def published(pin, parent=REGISTRATION):
    require(re.fullmatch(r'[0-9a-f]{40}', pin) and git('merge-base', parent, pin) == parent
            and git('merge-base', pin, BRANCH) == pin and git('merge-base', pin, 'HEAD') == pin,
            'unpublished or unrelated pin')
    return int(git('show', '-s', '--format=%ct', pin))


def screen():
    from splitcost.register import candidates
    from underfill.register import independent

    frame = locked_plan()
    report = dict(tool_pin=STEER, ledger_sha256=LEDGER, plan_sha256=PLAN, peer_pin=PEER, admitted={}, files={})
    git('merge-base', '--is-ancestor', STEER, 'origin/pt/graph-steer-7')
    git('merge-base', '--is-ancestor', PEER, 'origin/pt/codex-detaxis')
    with TemporaryDirectory() as directory:
        root = Path(directory)
        for version in (5, 6, 7):
            name = f'tools/steer{version}/exposure_ledger.py'
            tool = root / name
            tool.parent.mkdir(parents=True)
            tool.write_bytes(blob(STEER, name))
        ledger = root / 'ledger.json'
        ledger.write_bytes(blob(STEER, 'graph/steer7/exposure-ledger.json'))
        require(sha(ledger.read_bytes()) == LEDGER, 'not ledger 7 revision 2')

        def run(*args):
            return subprocess.check_output([sys.executable, '-B', tool, *args], text=True, cwd=root).splitlines()

        for arch, panel in frame['panels'].items():
            rows = [row for row in frame['rows'] if row['arch'] == arch]
            independent([row for row in rows if row['role'] == 'probe'],
                        [row for row in rows if row['role'] == 'panel'], panel['kernels'])
            entries = candidates(rows, panel)
            file = root / f'CANDIDATES-{arch}.json'
            raw = verified(OUT / file.name, DESIGN)
            require(raw == encode(entries), 'wrong candidate list')
            file.write_bytes(raw)
            report['files'][file.name] = sha(raw)
            release = panel['libraries']['library/libhipblaslt.so']
            result = run('admit', file.name, '--ledger', ledger.name, '--ledger-sha256', LEDGER, '--release', release)
            require(re.fullmatch(rf'{len(entries)} candidates: 0 VIOLATION, 0 SOFT, 0 warning, \d+ info', result[-3]),
                    'not admitted')
            report['admitted'][arch] = dict(release=release, mapping=panel['crosswalk_sha256'], summary=result[-3],
                                             output_sha256=sha(encode(result)))
        for peer in ('axis', 'column'):
            name = f'CANDIDATES-{peer}.json'
            raw = blob(PEER, 'graph/detaxis/' + name)
            (root / name).write_bytes(raw)
            report['files'][name] = sha(raw)
        joint = run('disjoint', *sorted(report['files']))
        require(joint == ['4 files: 0 shared keys, 0 index-only collisions (not failing)'], 'scope collision')
        report['disjoint'] = joint[0]
    return report


def runtime(write):
    publish(OUT / 'screen.json', encode(screen()), write)
    with TemporaryDirectory() as directory:
        source = Path(directory) / 'probe.cpp'
        original = verified('tools/splitx/probe.cpp', REGISTRATION)
        source.write_bytes(original[:original.index(b'static void timed(')])
        subprocess.run(['patch', '-s', '--batch', '--fuzz=0', '-p1', '-d', directory], check=True,
                       input=(ROOT / 'tools/underfill/driver.patch').read_bytes())
        combined = source.read_bytes() + (ROOT / 'tools/underfill/batch.cpp').read_bytes()
    require(combined == (DATA / 'probe.cpp').read_bytes(), 'generated source mismatch')
    executables = {arch: sha((DATA / ('batch-' + arch)).read_bytes()) for arch in ARCH.values()}
    builds = [folder for folder in DATA.glob('transport.*') if (folder / 'input/tools/underfill/busy.hpp').is_file()]
    build, = builds
    require((build / 'exit').read_text() == '0\n', 'incomplete build')
    for name in ('batch.cpp', 'busy.hpp', 'build.sh', 'driver.patch'):
        require((build / 'input/tools/underfill' / name).read_bytes() == (ROOT / 'tools/underfill' / name).read_bytes(),
                'remote source mismatch')
    require((build / 'input/tools/splitx/probe.cpp').read_bytes() == original, 'wrong driver')
    lines = (build / 'stdout').read_text().splitlines()
    names = ('./probe.cpp', './batch-gfx942', '/opt/rocm/lib/libamdhip64.so', '/opt/rocm/lib/librocprofiler-sdk.so',
             '/opt/rocm/share/rocprofiler-sdk/counter_defs.yaml')
    require(lines[0] == 'patching file probe.cpp' and lines[-1].startswith('Python '), 'build receipt')
    values = []
    for line, name in zip(lines[1:-1], names, strict=True):
        require(re.fullmatch('[0-9a-f]{64}  ' + re.escape(name), line), 'build input')
        values.append(line[:64])
    require(values[:2] == [sha(combined), executables['gfx942']], 'remote driver mismatch')
    record = dict(plan_sha256=PLAN, executables=executables, source_sha256=sha(combined),
                  sdk={Path(name).name: value for name, value in zip(names[2:4], values[2:4], strict=True)},
                  definitions=values[4])
    publish(OUT / 'runtime.json', encode(record), write)
    verify_files(locked_plan(), 'local')


def approval_order(permit):
    pin = permit['code_pin']
    require(published(pin) <= timestamp(permit['created_utc']), 'publication after permit')
    for item in permit['approvals']:
        require(published(item['pin']) <= approval_time(item['issued_utc'])
                and git('merge-base', item['pin'], pin) == item['pin'], 'approval before publication')


def prepare(stage, arch, pin, write):
    file = path(stage, arch)
    if not pin:
        require(not write or stage in GATES, 'specify the approved timed pin')
        pin = git('rev-parse', 'HEAD') if write else read(file)['code_pin']
    published(pin)
    decision = (ROOT / 'sessions/codex-underfill/ORCHESTRATOR.md').read_text()
    constants = read(path(stage, arch, 'request')).get('constants_pin') if stage not in GATES else None
    grants = approvals(stage, arch, pin, decision, constants)
    if stage not in GATES:
        from underfill.audit import decode
        decode(stage + '-gate', arch)
        for name in ('audit.py', 'cap.py', 'test_cap.py', 'freeze.py', 'registration.py'):
            verified('tools/underfill/' + name, pin)
    created = utc() if write else read(file)['created_utc']
    require(timestamp(created) <= timestamp(utc()), 'future permit')
    sources = {name: sha(verified(name, pin)) for name in SOURCES}
    artifacts = inputs(stage, arch)
    for name in artifacts:
        verified(name, pin)
    record = dict(schema='underfill/permit/1', stage=stage, arch=arch, code_pin=pin, approvals=grants,
                  created_utc=created, sources=sources, inputs=artifacts)
    approval_order(record)
    validate_permit(record, stage, arch)
    require(list(selection(locked_plan(), stage, arch)), 'empty scope')
    publish(file, encode(record), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('runtime', *STAGES))
    parser.add_argument('--arch', choices=ARCH.values())
    parser.add_argument('--pin')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.stage == 'runtime':
        runtime(args.write)
    else:
        prepare(args.stage, args.arch, args.pin, args.write)
