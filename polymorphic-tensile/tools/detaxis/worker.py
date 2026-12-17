#!/usr/bin/env python3
"""Usage: detaxis.acquire runs python3 -u -B -m detaxis.worker axis|column|time under gpu-lock.sh."""

from contextlib import ExitStack
import json
from pathlib import Path
import re
import subprocess
import sys

from detaxis.packet import FIELDS, launch
from guard import check, digest, encode, read, sha, utc
from kstart.worker import authorize, compact
from usotail import service


ROOT = Path(__file__).resolve().parents[2]
STORE = Path.home() / 'pt-data/codex-detaxis'
OUT = ROOT / 'graph/detaxis'
DEVICE = dict(service.DEVICE, physical='2')
COMMON = ('orchestration/gpu-lock.sh', 'tools/demand/guard.py', 'tools/graph_origami/evidence.py',
          'tools/graph_origami/fresh_probe.cpp', 'tools/kstart/worker.py', 'tools/kstart/frame.py',
          'tools/kstart/acquire.py', 'tools/splitx/collect.py', 'tools/splitx/protocol.py',
          'tools/usotail/frame.py', 'tools/usotail/worker.py', 'tools/usotail/service.py',
          'tools/detaxis/worker.py', 'tools/detaxis/acquire.py', 'tools/detaxis/frame.py',
          'tools/detaxis/packet.py', 'tools/detaxis/assemble.sh', 'tools/detaxis/frame.cpp', 'tools/detaxis/build.sh')


def cohort(stage):
    check(stage in ('axis', 'column', 'time'), 'unknown step')
    return 'column' if stage == 'time' else stage


def design(stage):
    name = cohort(stage)
    return [f'graph/detaxis/{prefix}{name}.json' for prefix in ('', 'cpu-', 'screen-', 'CANDIDATES-')]


def files(stage):
    paths = [*COMMON, *design(stage), f'graph/detaxis/control-{stage}.json']
    if stage == 'time':
        paths.append('graph/detaxis/freeze.json')
    return paths


def inputs(stage):
    plan, cpu, screen, candidates = (read(ROOT / path) for path in design(stage))
    name = cohort(stage)
    grants = read(OUT / f'control-{stage}.json')
    labels = ('panel', 'freeze', 'acquisition') if stage == 'time' else ('panel',)
    check(set(grants) == set(labels) and all(re.fullmatch('[0-9a-f]{40}', pin) for pin in grants.values()),
          'wrong approval map')
    permits = {label: grants[label] for label in labels}
    check(plan['cohort'] == cpu['cohort'] == name and plan['physical'] == 2 and plan['visible'] == 1
          and plan['lane'] == 'bare' and cpu['target']['hip'] == DEVICE['runtime']
          and cpu['libraries'] == plan['libraries'] and screen['ledger'] == plan['ledger']
          and cpu['plan_sha256'] == screen['plan_sha256'] == sha(encode(plan))
          and screen['candidates_sha256'] == sha(encode(candidates)), 'wrong release or lane')
    rows = plan['rows']
    check(rows and all(len({row[field] for row in rows}) == len(rows)
                       for field in ('id', 'uid', 'symbol', 'index', 'body', 'problem')), 'duplicate cases')
    freeze = read(OUT / 'freeze.json') if stage == 'time' else None
    if freeze:
        check(freeze['panel'] == grants['panel'] and freeze['plan_sha256'] == sha(encode(plan))
              and len(freeze['rows']) == len(rows), 'forecast scope')
    cases = {}
    for position, (row, candidate) in enumerate(zip(rows, candidates, strict=True)):
        key = {field: row[field] for field in FIELDS}
        check(encode(key) == encode({field: candidate[field] for field in FIELDS})
              and re.fullmatch(r'd7-[a-f0-9]{16}', row['id']) and row['arch'] == 'gfx942'
              and encode(launch(row, plan['kernels'][row['uid']], name)) == encode(row['launch']), 'unbound packet')
        prior = '-'
        if stage == 'time':
            entry = freeze['rows'][position]
            check(encode(entry['key']) == encode(key), 'forecast changed')
            if entry['refusal'] is not None:
                continue
            prior = entry['identity']
            check(re.fullmatch('[0-9a-f]{64}', prior), 'no accepted gate')
        cases[row['id']] = row, prior
    check(cases, 'no cases')
    return plan, cpu['target'], permits, cases


def bound(stage, pin, plan, target, permits, case, approval, sources):
    lines = [approval['permits'][step][field] for step in permits for field in ('line', 'issued')]
    check(encode(approval) == encode(authorize(permits, lines, approval['checked']))
          and re.fullmatch('[0-9a-f]{40}', pin), 'approval drift')
    row, prior = case
    key = dict({field: row[field] for field in FIELDS}, lane='bare', release=row['release'])
    return dict(stage=stage, driver=pin, key=key, approval=approval, sources=sources,
                path='OFF-heuristic/same-function/packet-replay', plan_sha256=sha(encode(plan)),
                release_sha256=sha(encode(plan['release'][row['release']])), allocation=DEVICE,
                libraries=plan['libraries'], runtime=target['hip'], compiled=target['compiled'], binary=target['binary'],
                argv=['./frame', stage, *row['launch'], prior])


def runtime(plan, target):
    build = STORE / 'host/build-gfx942'
    for path, key in (('frame', 'binary'), ('frame.cpp', 'compiled')):
        check(digest(ROOT / path) == target[key], 'wrong frame build')
    env = dict(PATH='/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/bin:/bin', HOME=str(Path.home()), LC_ALL='C',
               LD_LIBRARY_PATH=f'{build}/library:{build}/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib',
               OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
    linked = subprocess.check_output(['ldd', '-r', ROOT / 'frame'], env=env, text=True, stderr=subprocess.STDOUT)
    check(not re.search(r'not found|undefined symbol', linked), 'unresolved library')
    resolved = [Path(item).resolve() for item in re.findall(r' => (\S+) \(0x', linked)]
    for name, expected in {**plan['libraries'], '/opt/rocm/lib/libamdhip64.so': target['hip']}.items():
        path = build / name
        check(resolved.count(path.resolve()) == 1 and digest(path) == expected, 'wrong loaded library')
    environments = {}
    for kind, release in plan['release'].items():
        path = ROOT / 'inputs' / kind
        check(not path.is_symlink() and all(item.is_file() and not item.is_symlink() for item in path.iterdir())
              and {item.name: digest(item) for item in path.iterdir()} == release['images'], 'device release changed')
        environments[kind] = dict(env, HIPBLASLT_TENSILE_LIBPATH=str(path))
    return environments


def execute(stage, action):
    check(Path.cwd() == ROOT == STORE / 'work' / stage, 'wrong staging directory')
    plan, target, permits, cases = inputs(stage)
    environments = runtime(plan, target)
    if action == 'verify':
        print('VERIFIED', len(cases), sha(encode(plan)))
        return
    check(action == 'bare', 'wrong execution lane')
    service.GPU, service.DEVICE = DEVICE['physical'], DEVICE
    directory = ROOT / 'receipts'
    directory.mkdir(exist_ok=True)
    with ExitStack() as stack:
        service.resource(stack)
        print('READY', utc(), flush=True)
        for position, line in enumerate(sys.stdin):
            request = json.loads(line)
            key = request['key']['id']
            sources = {path: digest(ROOT / path) for path in files(stage)}
            pins = bound(stage, request['driver'], plan, target, permits, cases[key], request['approval'], sources)
            check(position < 6 and line == compact(pins), 'unbound or long request')
            record = service.attempt(directory / key, pins, environments[pins['key']['release']])
            print(compact(record), end='', flush=True)
            if record['end']['outcome'] != 'complete':
                break


if __name__ == '__main__':
    execute(*sys.argv[1:])
