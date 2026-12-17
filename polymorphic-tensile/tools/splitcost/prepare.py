#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitcost.prepare runtime|STAGE [STEP=FULL_SHA ...] [--arch ARCH] [--write]."""

import argparse
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from splitcost.collect import verify_files
from splitcost.inventory import BASE, HOST, LEDGER, LEDGER_HASH, LOCAL, PRIMARY
from splitcost.protocol import (DATA, DESIGN, ORIGINAL, OUT, PLAN, SOURCES, STAGES, SUPPLEMENT, approval,
                                inputs, permit_path, plan, read, validate_permit)
from splitcost.register import candidates
from splitcost.screen import screen
from splitcost.supplement import amendment
from splitx.protocol import approval_time, timestamp, utc


BRANCH = 'origin/pt/codex-splitcost'


def published(pin, parent=DESIGN):
    require(re.fullmatch('[0-9a-f]{40}', pin) and git('merge-base', parent, pin) == parent
            and git('merge-base', pin, BRANCH) == pin and git('merge-base', pin, 'HEAD') == pin,
            'unpublished, stale, or wrong branch pin')
    return int(git('show', '-s', '--format=%ct', pin))


def compiled():
    with TemporaryDirectory() as directory:
        output = Path(directory) / 'probe.cpp'
        subprocess.run(['patch', '--batch', '--fuzz=0', '-s', '-o', output, ROOT / 'tools/splitx/probe.cpp'],
                       input=verified('tools/splitcost/probe.patch', DESIGN), check=True)
        return sha(output.read_bytes())


def runtime(write):
    frame = plan()
    host = DATA / 'runtime/build-gfx942'
    executable = DATA / 'runtime/probe-gfx942'
    replacement = {name: sha((host / name).read_bytes()) for name in HOST}
    library = replacement[HOST[0]]
    rows = [row for row in frame['rows'] if row['arch'] == PRIMARY]
    panel = frame['panels'][PRIMARY]
    prior = parse(verified(OUT / 'CANDIDATES-gfx942.json', DESIGN))
    require(encode(prior) == encode(candidates(rows, panel)), 'C2 admission changed')
    admission = candidates(rows, panel | dict(libraries=replacement))
    require(admission == [item | dict(build=library) for item in prior], 'non-host change')
    path = OUT / 'CANDIDATES-runtime-gfx942.json'
    publish(path, encode(admission), write)
    subprocess.run([sys.executable, '-B', '-', 'admit', path, '--ledger', ROOT / LEDGER,
                    '--ledger-sha256', LEDGER_HASH, '--release', library], check=True, cwd=ROOT,
                   input=verified('tools/steer5/exposure_ledger.py', BASE))
    doc = dict(schema='splitcost/runtime/1', base=BASE, design=DESIGN, plan_sha256=PLAN,
               amendment='gfx942 host-only rebuild; unchanged tables, compiled GPU code and probes source',
               candidates_sha256=sha(encode(admission)), source_sha256=compiled(),
               executables=frame['executables'] | {PRIMARY: sha(executable.read_bytes())},
               libraries={PRIMARY: replacement, LOCAL: frame['panels'][LOCAL]['libraries']})
    require(sha((DATA / 'probe.cpp').read_bytes()) == doc['source_sha256'], 'wrong generated probe')
    publish(OUT / 'runtime.json', encode(doc), write)
    verify_files(frame, 'local')


def permit(stage, arch, steps, write):
    if stage in ORIGINAL:
        screen()
    else:
        amendment()
        verified(OUT / 'supplement.json', SUPPLEMENT)
    path = permit_path(stage, arch)
    steering = (ROOT / 'sessions/codex-splitcost/ORCHESTRATOR.md').read_text()
    approvals = [approval(steering, *item.split('=', 1)) for item in steps]
    require(approvals, 'explicit steering required')
    pin = (git('rev-parse', 'HEAD') if write else read(path)['code_pin']) if stage.endswith('-gate') else approvals[-1]['pin']
    published(pin)
    for decision in approvals:
        require(published(decision['pin']) <= approval_time(decision['issued_utc']) and
                git('merge-base', decision['pin'], pin) == decision['pin'], 'approval precedes registration')
    for source in ('tools/splitcost/prepare.py', 'tools/splitcost/audit.py', OUT / 'plan.json',
                   *[OUT / name for name in inputs(stage, arch)]):
        verified(source, pin)
    created = utc() if write else read(path)['created_utc']
    require(timestamp(created) <= timestamp(utc()), 'future permit')
    item = dict(schema='splitcost/permit/1', design=DESIGN, stage=stage, arch=arch, plan_sha256=PLAN, code_pin=pin,
                approvals=approvals, created_utc=created, sources={name: sha(verified(name, pin)) for name in SOURCES},
                inputs=inputs(stage, arch))
    validate_permit(item, stage, arch)
    publish(path, encode(item), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('runtime', *STAGES))
    parser.add_argument('steps', nargs='*')
    parser.add_argument('--arch', choices=(LOCAL, PRIMARY))
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.stage == 'runtime':
        runtime(args.write)
    else:
        permit(args.stage, args.arch, args.steps, args.write)
