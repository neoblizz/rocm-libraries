#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m usotail.reader channel-map PIN stage|run bare 1 HOST|publish|check RAW_SHA."""

from contextlib import ExitStack
from itertools import combinations
import json
from pathlib import Path
import re
import subprocess
import sys

from guard import check, digest, encode, read, sha, utc, write
from kstart.worker import authorize, compact
from usotail import service, worker
from usotail.pack import pack, unpack


ROOT = worker.ROOT
STEP, KEY = 'channel-map', 'reader'
PLAN = 'graph/origami/usotail/reader.json'
SOURCE = 'tools/usotail/reader.cpp'
FILES = (*worker.COMMON, SOURCE, 'tools/usotail/reader.py', 'tools/usotail/service.py', 'tools/usotail/pack.py',
         PLAN, 'graph/origami/usotail/ledger6.json')
SDK = 'e9d1a11bd42a9658fd14deadfba5f961b1c4462b6112d1d9967e47c2dc5ab25d'
DEFS = 'a4f129653c1f1ea35458a09c81eb8f6e2be3be62661ec5bbd4b5aadceb11a2e5'
BITS = tuple(range(2, 28))


def offsets():
    values = [0] + [1 << bit for bit in BITS] + [(1 << first) | (1 << second)
                                                 for first, second in combinations(BITS, 2)]
    state = 94206
    for _ in range(128):
        state = (1664525 * state + 1013904223) % 2**32
        values.append(state >> 4 & ~3)
    check(len(values) == len(set(values)) == 480, 'incomplete offsets')
    return values


def design():
    return dict(schema='usotail/channel-map/1', key=dict(id=KEY, lane='bare', kernel='usotail_map', arch='gfx942'),
                allocation=service.DEVICE, runtime=service.RUNTIME, sdk=SDK, definitions=DEFS,
                compiled='3fd704ad6b1ac2015567995fa77c92601ccb61c946c78bda83038036cd420cda',
                binary='13843eb51195282792bef240699b0854ecd5ebf3fc1f32195f0fbc58deb1cc06',
                objects='private reader only; no library or GEMM', regions=2, alignment=2**28,
                grid=[304, 64], repeat=512, offsets=offsets(), metrics=['TCC_READ', 'TCC_REQ'],
                rule='One region: infer XOR columns from zero and one-hot; all other points and second region confirm.',
                required='Both counters, all 8 XCDs, >=90% dominance and same peak; all 16 labels, zero map errors.',
                interaction='positive natural-minus-padded log(ON/OFF) of max-load multipliers >= log(1.05)',
                alternative='Unidentified map: no affirmative price or interaction claim, no fitting.')


def bound(pin, plan, approval, sources):
    revisions = {'probe': pin, 'acquisition': pin}
    lines = [approval['permits'][step][name] for step in revisions for name in ('line', 'issued')]
    check(encode(approval) == encode(authorize(revisions, lines, approval['checked'])), 'unapproved reader')
    check(encode(plan) == encode(design()) and sources[SOURCE] == plan['compiled'], 'reader design')
    return dict(step=STEP, registration=pin, key=plan['key'], path='kernel-independent/XCD/TCC/offsets',
                binary=plan['binary'], compiled=plan['compiled'], runtime=plan['runtime'], allocation=service.DEVICE,
                sources=sources, approval=approval, argv=['./frame', f'receipts/{KEY}/counters'])


def execute():
    check(Path.cwd() == ROOT == worker.STORAGE / 'work' / STEP, 'wrong reader root')
    plan = read(ROOT / PLAN)
    sources = {name: digest(ROOT / name) for name in FILES}
    check(digest(ROOT / 'frame') == plan['binary'] and digest(ROOT / 'frame.cpp') == plan['compiled'], 'reader ABI')
    check(not list((ROOT / 'inputs').iterdir()), 'no GEMM inputs')
    env = dict(PATH='/opt/rocm/bin:/usr/bin:/bin', HOME=str(Path.home()), LD_LIBRARY_PATH='/opt/rocm/lib', LC_ALL='C')
    links = subprocess.check_output(['ldd', '-r', './frame'], env=env, stderr=subprocess.STDOUT, text=True)
    check(not re.search(r'not found|undefined symbol', links), 'unresolved reader')
    resolved = [Path(path).resolve() for path in re.findall(r' => (\S+) \(0x', links)]
    for lib, expected in [('libamdhip64.so', service.RUNTIME), ('librocprofiler-sdk.so', SDK)]:
        path = Path('/opt/rocm/lib') / lib
        check(digest(path) == expected and resolved.count(path.resolve()) == 1, 'wrong reader linkage')
    check(digest(Path('/opt/rocm/share/rocprofiler-sdk/counter_defs.yaml')) == DEFS, 'wrong counter definitions')
    folder = ROOT / 'receipts'
    folder.mkdir(exist_ok=True)
    with ExitStack() as stack:
        service.resource(stack)
        print('READY', utc(), flush=True)
        line = sys.stdin.readline()
        request = json.loads(line)
        pins = bound(request['registration'], plan, request['approval'], sources)
        check(line == compact(pins), 'unbound reader')
        record = service.attempt(folder / KEY, pins, env, lambda target: pack(target / 'counters'))
        print(compact(record), end='', flush=True)


def outputs():
    lines = ['READER gfx942 304 64 70226015']
    for pool in range(2):
        lines.append(f'ORIGIN {pool} 0')
        for offset in offsets():
            value = (1 + offset // 4 + 17 * pool) * 512 % 2**32
            lines.append(f'CHECK {pool} {offset} {value}')
    return service.SINGLE + '\n'.join(lines) + '\nEND\n'


def axes(line):
    fields = line.split(' ')
    result = []
    for token in fields[2:]:
        name, width = token.split(':')
        name = name.upper().removeprefix('DIMENSION_')
        check((name, width) in [('XCC', '8'), ('INSTANCE', '16')], 'unregistered dimension ' + name)
        result.append(name)
    check(fields[:1] == ['METRIC'] and sorted(result) == ['INSTANCE', 'XCC'], 'wrong channel inventory')
    return fields[1], result.index('XCC')


def matrix(line, counter, axis):
    label, *tokens = line.split(' ')
    check(label == counter and len(tokens) == 128, 'wrong matrix')
    result = [[None] * 16 for _ in range(8)]
    for token in tokens:
        check(re.fullmatch(r'(?:0|[1-9][0-9]?):(?:0|[1-9][0-9]?):(?:0|[1-9][0-9]{0,8})', token), 'matrix entry')
        fields = list(map(int, token.split(':')))
        domain, channel = fields[axis], fields[1 - axis]
        check(domain < 8 and channel < 16 and result[domain][channel] is None, 'repeated or invalid cell')
        result[domain][channel] = fields[2]
    return result


def decode(pmc):
    raw = unpack(pmc)
    check(raw.endswith('\n') and '\r' not in raw, 'counter line endings')
    lines = iter(raw[:-1].split('\n'))
    inventory = [axes(next(lines)) for _ in range(2)]
    check(sorted(key for key, _ in inventory) == ['TCC_READ', 'TCC_REQ'], 'metrics')
    decoder = dict(inventory)
    previous, origin, result = -1, None, []
    for offset in offsets() * 2:
        dispatch = next(lines)
        check(re.fullmatch(r'DISPATCH(?: (?:0|[1-9][0-9]*)){4}', dispatch), 'bad dispatch')
        index, *identity = map(int, dispatch.split()[1:])
        check(index > previous and (origin is None or identity == origin), 'changed kernel, agent, queue or order')
        previous, origin = index, identity
        readings = [matrix(next(lines), label, decoder[label]) for label in ('TCC_READ', 'TCC_REQ')]
        result.append((offset, readings))
    check(next(lines, None) is None, 'extra counters')
    return result


def validate(record, pins, previous):
    from usotail import acquire, natural
    right = acquire.envelope(record, pins, previous)
    natural.positive_clocks(record)
    end = record['end']
    if end['outcome'] == 'busy':
        return right, dict(refusal='prelaunch_busy')
    check(end['status'] == 0 and end['outcome'] == 'complete' and end['stderr_sha256'] == sha(b'')
          and record['stdout'] == outputs(), 'missing output or wrong reader')
    return right, dict(refusal=None, counts=decode(record['pmc']))


def controller(pin, action, *args):
    from graph_origami.evidence import git, verified
    from usotail import acquire, exposure
    from usotail.registry import DATA, RESULTS
    previous = acquire.revision(pin)
    sources = {name: sha(verified(name, pin)) for name in FILES}
    check(encode(exposure.document()) == verified(RESULTS / 'ledger6.json', pin), 'not re-admitted')
    plan = read(ROOT / PLAN)
    check(encode(plan) == encode(design()), 'reader plan')
    if action == 'stage':
        reserved = plan | dict(arch='gfx942', release=dict(images={}))
        acquire.stage(STEP, reserved, sources, DATA / 'map-frame/out', ROOT / SOURCE)
        return
    if action == 'run':
        lane, count, host = args
        check(lane == 'bare' and count == '1' and not (DATA / 'capture' / STEP / KEY).exists(), 'no repeats')
        acquire.session(STEP, lane, host, [KEY], {'probe': pin, 'acquisition': pin},
                        lambda key, approval: bound(pin, plan, approval, sources), validate, previous, 'usotail.reader')
        return
    path = RESULTS / 'reader-raw.json'
    if action == 'publish' and not args:
        raw = acquire.capture(STEP, pin, {KEY: None})
    else:
        check(action == 'check' and len(args) == 1, 'unknown action')
        git('merge-base', '--is-ancestor', pin, args[0])
        verified(path, args[0])
        raw = read(path)
    check(set(raw) == {'registration', 'attempts'} and raw['registration'] == pin, 'reader registration')
    item, = raw['attempts']
    expected = bound(pin, plan, item['begin']['pins']['approval'], sources)
    right, result = validate(item, expected, previous)
    check(result['refusal'] is None and (not args or right < acquire.revision(args[0]) + 1), 'no reader results')
    if not args:
        write(path, raw)
    print(len(result['counts']), 'reader dispatches')
    return result['counts']


if __name__ == '__main__':
    check(sys.argv[1] == STEP, 'wrong reader')
    if sys.argv[2:] == ['bare']:
        execute()
    elif sys.argv[2:] == ['register']:
        write(ROOT / PLAN, design())
    else:
        controller(*sys.argv[2:])
