#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m usotail.fullgate local-full SHA stage|run local 1|publish|check RAW_SHA."""

from contextlib import ExitStack
import json
from pathlib import Path
import shutil
import sys

from guard import check, digest, encode, read, sha, utc, write
from kstart.worker import authorize, compact
from usotail import worker


STEP = 'local-full'
ROOT = worker.ROOT
FULL = 'graph/origami/usotail/local-release.json'
FILES = [*worker.files('local-gate'), FULL, 'tools/usotail/fullgate.py']


def inputs():
    plan, cases = worker.inputs('local-gate')
    full = read(ROOT / FULL)
    images = full['images']
    check(full['design'] == worker.DESIGN and full['plan'] == sha(encode(plan)) and len(images) == 309
          and all(images[key] == value for key, value in plan['release']['images'].items()), 'local release changed')
    plan['release']['images'] = images
    return plan, cases


def bound(pin, plan, case, approval, sources):
    permit = approval['permits']['panel']
    lines = [permit['line'], permit['issued']]
    check(encode(approval) == encode(authorize({'panel': pin}, lines, approval['checked'])), 'not approved')
    key, launch = case
    return dict(step='local-gate', registration=pin, staging=STEP, path='OFF-heuristic/same-function/packet-replay',
                key=key, approval=approval, sources=sources, binary=plan['binary'], compiled=plan['compiled'],
                runtime=plan['runtime'], release_sha256=sha(encode(plan['release'])), command=['gate', *launch, '-'])


def execute():
    check(Path.cwd() == ROOT == worker.STORAGE / 'work' / STEP, 'staging directory')
    plan, cases = inputs()
    with ExitStack() as stack:
        gpu = worker.locked('local', stack)
        env = worker.runtime(plan)
        directory = ROOT / 'receipts'
        directory.mkdir(exist_ok=True)
        print('READY ' + utc(), flush=True)
        line = sys.stdin.readline()
        request = json.loads(line)
        key = request['key']['id']
        sources = {path: digest(ROOT / path) for path in FILES}
        pins = bound(request['registration'], plan, cases[key], request['approval'], sources)
        check(compact(pins) == line, 'wrong release, packet or gate')
        print(compact(worker.attempt(directory / key, pins, gpu, env)), end='', flush=True)


def controller(pin, action, *args):
    from graph_origami.evidence import git, verified
    from usotail import acquire, natural
    from usotail.registry import DATA, LIBRARY, LOCAL, RESULTS

    acquire.setup('local-gate', natural.DRIVER)
    natural.refusal(False)
    plan, cases = inputs()
    previous = acquire.revision(pin)
    sources = {name: sha(verified(name, pin)) for name in FILES}
    if action == 'stage':
        target = DATA / 'work' / STEP
        target.mkdir()
        for name in FILES:
            (target / name).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(ROOT / name, target / name)
        for name in ('frame', 'frame.cpp'):
            shutil.copy2(DATA / 'local2' / name, target / name)
        shutil.copytree(LIBRARY[LOCAL], target / 'inputs')
        return
    if action == 'run':
        check(args == ('local', '1'), 'one local gate per window')
        pending = [key for key in cases if not (DATA / 'capture' / STEP / key).exists()]
        acquire.session(STEP, 'local', None, pending[:1], {'panel': pin},
                        lambda key, approval: bound(pin, plan, cases[key], approval, sources),
                        acquire.validate, previous, 'usotail.fullgate')
        return
    path = RESULTS / 'local-full-raw.json'
    if action == 'publish' and not args:
        records = acquire.capture(STEP, pin, cases)
    else:
        check(action == 'check' and len(args) == 1, 'bad action')
        git('merge-base', '--is-ancestor', pin, args[0])
        verified(path, args[0])
        records = read(path)
    check(set(records) == {'registration', 'attempts'} and records['registration'] == pin, 'registration')
    rows, approvals = [], set()
    for case, record in zip(cases.values(), records['attempts'], strict=True):
        approval = record['begin']['pins']['approval']
        approvals.add(sha(encode(approval['permits'])))
        expected = bound(pin, plan, case, approval, sources)
        previous, result = acquire.validate(record, expected, previous)
        rows.append(dict(key=case[0], **result))
    check(len(approvals) == 1 and (not args or previous < acquire.revision(args[0]) + 1), 'publication order')
    if not args:
        write(path, records)
    print(sum(not row['refusal'] for row in rows), 'complete of', len(rows))
    return rows


if __name__ == '__main__':
    check(sys.argv[1] == STEP, 'local release gate only')
    if sys.argv[2:] == ['local']:
        execute()
    else:
        controller(*sys.argv[2:])
