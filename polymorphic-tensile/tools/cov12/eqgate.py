#!/usr/bin/env python3
"""Usage: tools/cov12/pool.sh jobs|run|fetch eqf|eqs. After push: masked python3 -B -m cov12.eqgate observe eqf|eqs."""

import argparse
import os
from pathlib import Path
import shutil
import sys
import time

from eval10 import gate
from perfwave9.worker import PTQ, ROOT, committed, digest, output, require, write


DATA = Path.home() / 'pt-data/codex-cov12'
OUT = ROOT / 'graph/codex-cov12'
REGISTRATION = '5ca61fe8003'
BRANCH = 'origin/pt/codex-cov12'
SOURCE = Path(__file__).resolve()


def request(tag):
    from cov12 import controls, eqwire
    from graph_origami.evidence import parse, sha, verified

    frame = parse(verified(controls.path(tag, 'plan.json'), REGISTRATION))
    raw = eqwire.pack_input(frame)
    require(sha(raw) == frame['cpu']['inputs'], 'not the registered CPU input')
    sys.stdout.buffer.write(raw)


def jobs(tag, publish):
    from cov12 import controls, eqwire
    from graph_origami.evidence import parse, sha, verified
    from perfwave9.panel import compact, save

    plan = verified(controls.path(tag, 'plan.json'), REGISTRATION)
    frame = parse(plan)
    raw, build, tasks = eqwire.serialize(frame, remote=False)
    require(raw == verified(controls.path(tag, 'packets.tsv'), REGISTRATION) == (DATA / f'{tag}.tsv').read_bytes()
            and eqwire.pack_input(frame) == (DATA / f'{tag}.in').read_bytes()
            and sha(raw) == build['packets_sha256'] == frame['cpu']['packets']
            and build['helpers'] == frame['cpu']['helpers'] and build['input_sha256'] == frame['cpu']['inputs'],
            'different control serialization')
    result = dict(schema='cov12/blind/1', plan_sha256=sha(plan), build=build, jobs=tasks,
                  gate=sha(SOURCE.read_bytes()), pooled_packets=sha(raw), registration=REGISTRATION,
                  runtime={str(file.relative_to(ROOT)): digest(file) for file in gate.files(tag)[1:]})
    save(controls.path(tag, 'jobs.json'), compact(result), publish)
    print(tag, len(tasks), 'controls', sha(raw), 'jobs', sha(compact(result)))


def freeze(tag):
    path = gate.files(tag)[0]
    output(PTQ, 'check-frozen', path)
    pin = output('git', 'rev-parse', 'HEAD')
    output('git', 'merge-base', '--is-ancestor', pin, BRANCH)
    require(gate.read(path)['gate'] == digest(SOURCE), 'wrong runner')
    return pin, digest(path)


def observe(tag):
    pin, expected = freeze(tag)
    receipt = DATA / f'{tag}-observed.json'
    if not receipt.exists():
        write(receipt, dict(pin=pin, jobs=expected, observed=time.time()))
    value = gate.read(receipt)
    output('git', 'merge-base', '--is-ancestor', value['pin'], pin)
    require(value['jobs'] == expected, 'observed a different freeze')
    return value


def stage(tag, target):
    from perfwave9.stage import snapshot

    pin, _ = freeze(tag)
    require(time.time() - observe(tag)['observed'] >= 60, 'wait 60 seconds after observing the pushed freeze')
    jobs(tag, False)
    snapshot(target, pin, [*gate.files(tag), SOURCE])
    print(tag, 'blind snapshot', pin)


def live(tag):
    from cov12 import controls, d18
    from perfwave9.panel import compact

    observed = observe(tag)
    proof = controls.recheck(d18.tips())
    receipt = dict(freeze=observed, closure=proof, checked=time.time())
    require(receipt['checked'] - observed['observed'] >= 60, 'publication guard')
    (DATA / f'{tag}-d18.json').write_bytes(compact(receipt))
    print(tag, proof['tips'], proof['joint'])


def locked(tag, folder):
    os.environ['PATH'] = '/opt/rocm/bin:' + os.environ['PATH']
    gpu = int(os.environ['PT_GPU'])
    require(gpu in range(8) and str(gpu) == os.environ['HIP_VISIBLE_DEVICES'], 'missing pool pin')
    committed(SOURCE)
    path = gate.files(tag)[0]
    plan = gate.read(path)
    require(plan['gate'] == digest(SOURCE) and plan['runtime'] == {
        str(file.relative_to(ROOT)): digest(file) for file in gate.files(tag)[1:]}, 'unfrozen worker')
    gate.PANELS[tag] = digest(path), [gpu], DATA / ('abi3' + tag[-1])
    tasks, env, binary = gate.admitted(tag)
    start = dict(commit=output('git', 'rev-parse', 'HEAD'), jobs_sha256=digest(path), before=gate.metadata())
    require(not (Path.home() / 'pt-locks/pool/HOLD').exists() and shutil.disk_usage(DATA).free >= 4 * 2**30,
            'HOLD or insufficient pool headroom')
    folder.mkdir()
    gate.run_shard(folder, tag, [gpu], tasks, env, binary)
    write(folder / 'run.json', dict(**start, gpu=gpu, codes=[0], after=gate.metadata()))


def audit(tag, folder, publish):
    from cover11.coverage import check_gate
    from cov12 import controls
    from graph_origami.evidence import parse, sha, verified
    from perfwave9.panel import compact, save

    jobs(tag, False)
    check = gate.read(DATA / f'{tag}-d18.json')
    require(check['closure'] == controls.recheck(check['closure']['tips'])
            and check['checked'] - check['freeze']['observed'] >= 60, 'incorrect live closure or publication lag')
    gpu = gate.read(folder / 'run.json')['gpu']
    value = gate.audit_blind(folder, check['freeze']['jobs'], [gpu], gate.files(tag)[0])
    output('git', 'merge-base', '--is-ancestor', check['freeze']['pin'], value['run']['commit'])
    output('git', 'merge-base', '--is-ancestor', value['run']['commit'], BRANCH)
    frame = parse(verified(controls.path(tag, 'plan.json'), REGISTRATION))
    check_gate(frame['rows'], value, gate.read(gate.files(tag)[0]))
    value['d18'] = check
    save(controls.path(tag, 'gate.json'), compact(value), publish)
    print(tag, len(value['rows']) * 8, 'untimed checks;', value['device'], sha(compact(value)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('task', choices=['request', 'jobs', 'observe', 'stage', 'live', 'locked', 'audit'])
    parser.add_argument('tag', choices=['eqf', 'eqs'])
    parser.add_argument('--target', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    gate.OUT = OUT
    if args.task == 'request':
        request(args.tag)
    elif args.task == 'jobs':
        jobs(args.tag, args.write)
    elif args.task == 'observe':
        print(observe(args.tag))
    elif args.task == 'stage':
        stage(args.tag, args.target)
    elif args.task == 'live':
        live(args.tag)
    elif args.task == 'locked':
        locked(args.tag, DATA / args.tag)
    else:
        audit(args.tag, DATA / args.tag, args.write)
