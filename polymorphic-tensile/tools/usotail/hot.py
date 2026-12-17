#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m usotail.hot local-hot PIN stage|run local 1|publish|check RAW_SHA."""

from contextlib import ExitStack
import json
import math
from pathlib import Path
import shutil
import sys

from guard import check, digest, encode, read, sha, utc, write
from kstart.worker import authorize, compact
from splitx.protocol import WARNING
from usotail import fullgate, worker
from usotail.frame import parse_frame


STEP = 'local-hot'
PANEL = '221454f1dc9b9f2f7302ba94b6413e500f9a9c0e'
GATED = '1e8bef89d970fdbd76bb6c8ac073abffaff4b149'
ROOT = worker.ROOT
PRE = 'graph/origami/usotail/local-pre.json'
RAW = 'graph/origami/usotail/local-full-raw.json'
FILES = [*fullgate.FILES, PRE, RAW, 'tools/usotail/hot.py', 'tools/usotail/local.py',
         'tools/usotail/natural.py', 'tools/usotail/exposure.py']


def price(row, key, methods):
    check(encode(row['key']) == encode(key) and row['refusal'] is None, 'missing or mismatched forecast')
    off, on = row['off']['cycles'], row['on']['cycles']
    delta, percent = row['delta_cycles'], row['delta_pct']
    check(set(off) == set(on) == set(delta) == set(methods) and set(percent) == {*methods, 'zero'}
          and all(type(value) in (float, int) and math.isfinite(value)
                  for table in (off, on, delta, percent) for value in table.values()), 'invalid prices')
    check(percent['zero'] == 0 and all(min(off[name], on[name]) > 0 and delta[name] == on[name] - off[name]
          and percent[name] == 100 * delta[name] / off[name] for name in methods), 'inconsistent delta')
    return percent


def inputs():
    plan, original = fullgate.inputs()
    forecasts, raw = read(ROOT / PRE), read(ROOT / RAW)
    check(raw['registration'] == PANEL and forecasts['design'] == worker.DESIGN
          and forecasts['design_sha256'] == digest(ROOT / 'graph/origami/usotail/local.json')
          and forecasts['cohort'] == 'local' and len(original) == len(raw['attempts']) == len(forecasts['rows']) == 6,
          'wrong gate or price cohort')
    cases = {}
    for offset, (key, launch) in enumerate(original.values()):
        gate = raw['attempts'][offset]
        pins = gate['begin']['pins']
        check(encode(pins['key']) == encode(key) and encode(pins['command']) == encode(['gate', *launch, '-'])
              and gate['end']['outcome'] == 'complete' and gate['end']['status'] == 0, 'gate identity')
        prior = parse_frame(gate['stdout'], 'gate', launch)
        forecast = price(forecasts['rows'][offset], key, ('stock', 'ext'))
        cases[key['id']] = key, launch, prior, forecast
    return plan, cases


def revisions(pin):
    return {'panel': PANEL, 'acquisition': pin}


def bound(pin, plan, case, approval, sources):
    permits = revisions(pin)
    lines = [approval['permits'][step][field] for step in permits for field in ('line', 'issued')]
    check(encode(approval) == encode(authorize(permits, lines, approval['checked'])), 'not approved')
    key, launch, prior, forecast = case
    return dict(step=STEP, registration=pin, path='OFF-heuristic/same-function/packet-replay', key=key,
                approval=approval, sources=sources, binary=plan['binary'], compiled=plan['compiled'],
                runtime=plan['runtime'], release_sha256=sha(encode(plan['release'])), forecast=forecast,
                gate=GATED, freeze=worker.PRE, command=['measure', *launch, prior['identity']])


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
        check(compact(pins) == line, 'wrong release, packet or acquisition')
        print(compact(worker.attempt(directory / key, pins, gpu, env)), end='', flush=True)


def matched(raw, stage, launch, prior):
    result = parse_frame(raw, stage, launch, prior['identity'])
    check(encode(result | {'slots': []}) == encode(prior), 'changed validation, gate summary or device')
    return result


def validate(record, expected, previous, case):
    from usotail import acquire
    right = acquire.envelope(record, expected, previous)
    end = record['end']
    check(record['pmc'] is None and end['stderr_sha256'] in (sha(b''), sha(WARNING.encode())), 'unapproved output')
    if end['outcome'] == 'busy':
        return right, dict(refusal='prelaunch_busy')
    check(end['outcome'] == 'complete' and end['status'] == 0, 'failed acquisition')
    key, launch, prior, forecast = case
    result = matched(record['stdout'], 'measure', launch, prior)
    return right, dict(refusal=None, key=key, prices=forecast, slots=result['slots'])


def setup(pin):
    from graph_origami.evidence import git, verified
    from usotail import acquire, local
    acquire.revision(pin)
    git('merge-base', '--is-ancestor', GATED, pin)
    verified(PRE, worker.PRE)
    gates = local.checked(GATED)
    plan, cases = inputs()
    check(encode([item[2] for item in cases.values()]) == encode([row['validation'] for row in gates]),
          'gate replay disagrees')
    return plan, cases, {path: sha(verified(path, pin)) for path in FILES}


def controller(pin, action, *args):
    from graph_origami.evidence import git, verified
    from usotail import acquire
    from usotail.registry import DATA, LIBRARY, LOCAL, RESULTS
    plan, cases, sources = setup(pin)
    previous = acquire.revision(pin)
    folder = DATA / 'capture' / STEP
    target = DATA / 'work' / STEP
    if action == 'stage':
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
        pending = [key for key in cases if not (folder / key).exists()]
        check(pending, 'already launched')
        case = cases[pending[0]]
        acquire.session(STEP, 'local', None, pending[:1], revisions(pin),
                        lambda key, approval: bound(pin, plan, cases[key], approval, sources),
                        lambda *items: validate(*items, case), previous, 'usotail.hot')
        return
    path = RESULTS / 'local-hot-raw.json'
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
        previous, result = validate(record, expected, previous, case)
        check(result['refusal'] is None, 'prelaunch deferral not a measurement')
        rows.append(result)
    check(len(approvals) == 1 and (not args or previous < acquire.revision(args[0]) + 1), 'publication order')
    if not args:
        write(path, records)
    print(len(rows), 'complete local timings')
    return rows


if __name__ == '__main__':
    check(sys.argv[1] == STEP, 'local natural timing only')
    if sys.argv[2:] == ['local']:
        execute()
    else:
        controller(*sys.argv[2:])
