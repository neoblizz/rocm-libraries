#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m usotail.bare remainder PIN stage|run bare N HOST|publish|check RAW_SHA."""

from contextlib import ExitStack
import json
from pathlib import Path
import sys

from guard import check, digest, encode, read, sha, utc, write
from kstart.worker import compact
from usotail import service, worker
from usotail.frame import parse_frame


STEP, INITIAL = 'remainder', 'panel-gate'
ROOT = worker.ROOT
AMENDMENT = 'graph/origami/usotail/remainder.json'
FILES = [*worker.files(INITIAL), 'tools/usotail/service.py', 'tools/usotail/bare.py',
         'tools/usotail/attest.patch', AMENDMENT]


def subset(cases, original):
    result = {key: (identity | {'lane': 'bare'}, launch) for key, (identity, launch) in cases.items()
              if identity['lane'] == original}
    check(len(result) == 16, 'wrong remainder')
    return result


def amendment():
    plan, all_cases = worker.inputs(INITIAL)
    check(plan['runtime'] == service.RUNTIME, 'different MI300X runtime')
    return dict(schema='usotail/lane/1', decision='T5', approval=worker.DESIGN, plan_sha256=sha(encode(plan)),
                prior='scheduled setup refused before READY; no request, launch, gate or outcome; lane closed',
                changes='scheduled -> bare; add single-visible-device count and bus check only',
                allocation=service.DEVICE, applies_to_future='All remaining remote work uses this runtime and GPU.',
                compiled='1bf93052012d606fa360510a9676ea421b326b4698f4f591f7119f5655e2f273',
                binary='4508ffb73b17aed7155f3cde5142a88ea9213acc7d376d3fb25dcab132cff09d',
                rows=[case[0] for case in subset(all_cases, 'scheduled').values()])


def inputs():
    plan, all_cases = worker.inputs(INITIAL)
    change = read(ROOT / AMENDMENT)
    check(encode(change) == encode(amendment()), 'changed lane amendment')
    plan.update(binary=change['binary'], compiled=change['compiled'])
    return plan, subset(all_cases, 'scheduled')


def bound(pin, plan, case, approval, sources):
    pins = worker.bound(INITIAL, pin, plan, case, approval, sources)
    return pins | dict(amendment=STEP, allocation=service.DEVICE, argv=['./frame', *pins['command']])


def execute():
    check(Path.cwd() == ROOT == worker.STORAGE / 'work' / STEP, 'wrong staging root')
    plan, cases = inputs()
    directory = ROOT / 'receipts'
    directory.mkdir(exist_ok=True)
    with ExitStack() as stack:
        service.resource(stack)
        env = worker.runtime(plan)
        print('READY', utc(), flush=True)
        for line in sys.stdin:
            request = json.loads(line)
            key = request['key']['id']
            sources = {path: digest(ROOT / path) for path in FILES}
            pins = bound(request['registration'], plan, cases[key], request['approval'], sources)
            check(line == compact(pins), 'unbound request')
            record = service.attempt(directory / key, pins, env)
            print(compact(record), end='', flush=True)
            if record['end']['outcome'] != 'complete':
                break
            parse_frame(record['stdout'].removeprefix(service.SINGLE), 'gate', cases[key][1])


def validate(record, pins, previous):
    from usotail import acquire, natural
    right = acquire.envelope(record, pins, previous)
    natural.positive_clocks(record)
    end, raw = record['end'], record['stdout']
    check(record['pmc'] is None and end['stderr_sha256'] == sha(b''), 'unapproved output')
    if end['outcome'] == 'busy':
        return right, dict(refusal='prelaunch_busy')
    check(end['outcome'] == 'complete' and end['status'] == 0 and raw.startswith(service.SINGLE), 'invalid gate')
    gate = parse_frame(raw.removeprefix(service.SINGLE), 'gate', pins['command'][1:-1])
    return right, dict(refusal=None, validation=gate)


def controller(pin, action, *args):
    from graph_origami.evidence import git, verified
    from usotail import acquire, natural
    from usotail.registry import DATA, RESULTS
    original, cases, previous_sources = acquire.setup(INITIAL, natural.DRIVER)
    earlier = subset(cases, 'bare')
    plan, rest = inputs()
    sources = {name: sha(verified(name, pin)) for name in FILES}
    start = acquire.revision(pin)
    if action == 'stage':
        acquire.stage(STEP, plan, sources, DATA / 'checked-frame/out', DATA / 'checked.cpp')
        return
    if action == 'run':
        location, count, host = args
        check(location == 'bare' and 0 < int(count) <= 8, 'invalid request')
        pending = [key for key in rest if not (DATA / 'capture' / STEP / key).exists()]
        acquire.session(STEP, location, host, pending[:int(count)], acquire.PERMITS,
                        lambda key, approval: bound(pin, plan, rest[key], approval, sources),
                        validate, start, 'usotail.bare')
        return
    path = RESULTS / 'panel-gate-raw.json'
    if action == 'publish' and not args:
        documents = {'initial': acquire.capture(INITIAL, natural.DRIVER, earlier),
                     'remainder': acquire.capture(STEP, pin, rest)}
    else:
        check(action == 'check' and len(args) == 1, 'bad action')
        git('merge-base', '--is-ancestor', pin, args[0])
        verified(path, args[0])
        documents = read(path)
    check(set(documents) == {'initial', 'remainder'}, 'wrong lanes')
    result, approvals = {}, set()
    previous = acquire.revision(natural.DRIVER)
    for label, group, registration in [('initial', earlier, natural.DRIVER), ('remainder', rest, pin)]:
        data = documents[label]
        check(set(data) == {'registration', 'attempts'} and data['registration'] == registration, 'registration')
        previous = max(previous, acquire.revision(registration))
        for case, item in zip(group.values(), data['attempts'], strict=True):
            approval = item['begin']['pins']['approval']
            approvals.add(sha(encode(approval['permits'])))
            if label == 'initial':
                expected = worker.bound(INITIAL, registration, original, case, approval, previous_sources)
                previous, reading = acquire.validate(item, expected, previous)
                natural.positive_clocks(item)
            else:
                expected = bound(pin, plan, case, approval, sources)
                previous, reading = validate(item, expected, previous)
            check(reading['refusal'] != 'prelaunch_busy', 'deferred not launched')
            result[case[0]['id']] = dict(key=case[0], **reading)
    check(len(approvals) == 1 and (not args or previous < acquire.revision(args[0]) + 1), 'publication order')
    if not args:
        write(path, documents)
    print(sum(not row['refusal'] for row in result.values()), 'complete of', len(result))
    return [result[key] for key in cases]


if __name__ == '__main__':
    check(sys.argv[1] == STEP, 'bare remainder only')
    if sys.argv[2:] == ['bare']:
        execute()
    elif sys.argv[2:] == ['register']:
        write(ROOT / AMENDMENT, amendment())
    else:
        controller(*sys.argv[2:])
