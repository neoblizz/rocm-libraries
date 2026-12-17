"""Usage: from polymorphic-tensile, PYTHONPATH=tools python3 -B -m gfx1201_axis.worker freeze|run [--until N]."""

import argparse
from collections import Counter
from datetime import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from detaxis.axis import AXES
from detaxis.packet import uid_number
from gfx1201_axis.frame import BUILD, DATA, INVENTORY, OUT, SAMPLE, SESSION, line
from graph_origami.evidence import ROOT, encode, require, sha
from graph_origami.panel import DEFAULT_RELEASE, uid_string


FREEZE = OUT / 'freeze.json'
AMENDMENT = OUT / 'termination.json'
WARNING = b'Warning: Resource leak detected by SharedSignalPool, 2 Signals leaked.\n'
PTQ = ROOT / 'orchestration/bin/ptq'
LOCK = ROOT / 'orchestration/gpu-lock.sh'
LEDGER = ROOT / 'orchestration/ledger/libsample_gfx1201.jsonl'
STEERING = ROOT / 'sessions' / SESSION / 'ORCHESTRATOR.md'
PROBE = DATA / 'axis'
ENV = dict(HOME=os.environ['HOME'], PATH='/opt/rocm/bin:/usr/local/bin:/usr/bin:/bin',
           HIPBLASLT_TENSILE_LIBPATH=str(DEFAULT_RELEASE),
           LD_LIBRARY_PATH=f'{BUILD}/library:{BUILD}/tensilelite:/opt/rocm/lib')
SOURCES = ('gfx1201_axis/frame.py', 'gfx1201_axis/worker.py', 'gfx1201_axis/local.patch',
           'gfx1201_axis/build.sh', 'graph_core.py', 'graph_origami/evidence.py', 'graph_origami/fresh.py',
           'graph_origami/panel.py', 'graph_origami/fresh_probe.cpp', 'detaxis/assemble.sh',
           'detaxis/frame.cpp', 'detaxis/axis.py', 'detaxis/packet.py')
HEX = r'[0-9a-f]{64}'


def load(path):
    return [json.loads(text) for text in path.read_text().splitlines()]


def signatures():
    paths = [ROOT / 'tools' / name for name in SOURCES] + [LOCK, ROOT / 'bench/gfx1201/gpu_busy_check.sh']
    images = [BUILD / name for name in ('library/libhipblaslt.so', 'tensilelite/libtensilelite-host.so')]
    linked = subprocess.check_output(['ldd', PROBE], text=True, env=ENV)
    require(all(str(path) + '.1 ' in linked for path in images) and 'not found' not in linked, 'wrong host libraries')
    files = sorted(path for path in DEFAULT_RELEASE.iterdir() if path.is_file())
    device = {path.name: sha(path.read_bytes()) for path in files}
    require(all(device[info['release']] == info['release_sha256']
                for info in json.loads(INVENTORY.read_bytes())['files'].values()), 'release drift')
    return dict(sample_sha256=sha(SAMPLE.read_bytes()), inventory_sha256=sha(INVENTORY.read_bytes()),
                worker_sha256=sha(Path(__file__).read_bytes()), probe_sha256=sha(PROBE.read_bytes()),
                assembled_sha256=sha((DATA / 'axis.cpp').read_bytes()),
                sources={str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in paths},
                host={str(path.relative_to(BUILD)): sha(path.read_bytes()) for path in images},
                device_files=len(files), device_manifest_sha256=sha(encode(device)))


def freeze():
    require(not LEDGER.exists(), 'cannot register after acquisition')
    record = dict(frozen_at=datetime.now().astimezone().isoformat(timespec='seconds'),
                  release_source='9adc6cf75025dfc31a29d9a20cd549ba87c15ea9',
                  incumbent='Typed GridBased ExactLogic match AND same top-1 OFF index, UID and symbol; no retries or swaps.',
                  axis_rule='One effective start: both. Otherwise mapping 0: columns, mapping 1: rows. GSU=LSU=1.',
                  uso1_rule='Same algo, only high 16 stagger bits cleared. Both axes.',
                  gates='detaxis exact ones, duplicate rows and duplicate columns, full bit comparisons and replay. '
                        'Float zero bias, alpha=2^-10, beta=0. Missing gates are not passes. No timings.',
                  endpoints='Preserved-set inclusion, exact equality, USO1 both; distinct symbols and UIDs.',
                  **signatures())
    with FREEZE.open('xb') as stream:
        stream.write(encode(record))
    subprocess.run([PTQ, 'freeze', FREEZE], check=True)


def check_frozen():
    subprocess.run([PTQ, 'check-frozen', FREEZE], check=True)
    subprocess.run([PTQ, 'check-frozen', AMENDMENT], check=True)
    spec = json.loads(FREEZE.read_bytes())
    amendment = json.loads(AMENDMENT.read_bytes())
    prefix = b''.join(LEDGER.read_bytes().splitlines(keepends=True)[:3])
    require(amendment['freeze_sha256'] == sha(FREEZE.read_bytes())
            and amendment['invalid_prefix_sha256'] == sha(prefix)
            and amendment['warning_sha256'] == sha(WARNING), 'inconsistent amendment')
    spec['worker_sha256'] = spec['sources']['tools/gfx1201_axis/worker.py'] = amendment['worker_sha256']
    for key, value in signatures().items():
        require(spec[key] == value, 'changed since freeze: ' + key)
    for path in (FREEZE, SAMPLE, INVENTORY, AMENDMENT):
        committed = subprocess.check_output(['git', 'show', 'HEAD:polymorphic-tensile/' + str(path.relative_to(ROOT))], cwd=ROOT)
        require(path.read_bytes() == committed, 'freeze is not committed')


def classify(case, differences):
    keys = [tag + '_' + axis for tag in ('su_on', 'uso1') for axis in AXES]
    require(set(differences) == set(keys) and all(type(value) is int and 0 <= value < case['M'] * case['N']
                                                 for value in differences.values()), 'bad mismatch counts')
    observed = {key: 'FAIL' if differences[key] else 'pass' for key in keys}
    actual = [axis for axis in AXES if not differences['su_on_' + axis]]
    protected = case['prediction']['axis_su_on']
    return dict(observed=observed, differences=differences, axis_ok=set(protected) <= set(actual),
                axis_exact=protected == actual, uso1_ok=all(not differences['uso1_' + axis] for axis in AXES))


def decode(case, stdout):
    lines = iter(stdout.splitlines())

    def take(pattern):
        match = re.fullmatch(pattern, next(lines, ''))
        require(match is not None, 'unexpected gate output')
        return match.groups()

    runtime, driver, clock = map(int, take(r'DEVICE gfx1201 32 (\d+) (\d+) (\d+)'))
    take(f"PICK {case['solution_index']} {uid_number(case['uid'])} {case['symbol']}")
    differences, binding, identity = {}, [], ''
    for pattern in ('exact', *AXES):
        for arm, tag in enumerate(('su_on', 'uso1')):
            if pattern == 'exact':
                word = case['words'][arm]
                binding.append(list(map(int, take(fr"BIND {arm} {case['grid']} {case['threads']} {word} (\d+) (\d+)"))))
                identity += str(word)
            mismatch, nonzero, digest = take(fr'GATE {pattern} {arm} (\d+) ([1-9]\d*) ({HEX})')
            identity += digest
            require(int(nonzero) <= case['M'] * case['N'], 'nonzero count')
            if pattern == 'exact':
                require(int(mismatch) == 0 and int(nonzero) == case['M'] * case['N'], 'unit reference')
            else:
                differences[tag + '_' + pattern] = int(mismatch)
    require(binding[0] == binding[1], 'different launch')
    take('IDENTITY ' + sha(identity.encode()))
    take('END')
    require(next(lines, None) is None, 'trailing output')
    return dict(status='ok', runtime=runtime, driver=driver, clock_khz=clock, traversal=binding[0][0],
                packet_bytes=binding[0][1], **classify(case, differences))


def termination(stderr):
    require(stderr in (b'', WARNING), 'diagnostic on stderr')
    return 'two_signals' if stderr else 'empty'


def gate(case):
    args = [case[key] for key in ('dest', 'M', 'N', 'K', 'layout', 'dtype', 'solution_index')]
    args.extend([uid_number(case['uid']), case['symbol'], case['grid'], case['threads'], *case['words']])
    started = time.time()
    raw = DATA / 'logs' / case['id']
    raw.parent.mkdir(exist_ok=True)
    require(not raw.exists(), 'refusing duplicate attempt')
    try:
        proc = subprocess.run([PROBE, *map(str, args)], env=dict(ENV, PT_AXIS_LOCKED='1'),
                              capture_output=True, timeout=90)
        text = proc.stdout.decode(errors='replace')
        payload = proc.stdout + b'\nSTDERR\n' + proc.stderr
        code = proc.returncode
    except subprocess.TimeoutExpired as exc:
        text, payload, code = '', (exc.stdout or b'') + (exc.stderr or b''), -9
    raw.write_bytes(payload)
    result = dict(status='invalid', rc=code)
    if code == 0:
        try:
            diagnostic = termination(proc.stderr)
            result = dict(decode(case, text), stderr=diagnostic)
        except ValueError as error:
            result['reason'] = str(error)
    else:
        picked = re.search(fr'^PICK (\d+) (\d+) ({HEX})$', text, re.M)
        if code == 1 and picked and text.endswith('REJECT OFF pick mismatch\n'):
            result.update(status='different_incumbent', picked_index=int(picked[1]),
                          picked_uid=uid_string(int(picked[2])), picked_symbol=picked[3])
        else:
            reason = re.search(r'^REJECT ([a-zA-Z0-9 -]{1,48})$', text, re.M)
            result['reason'] = reason[1] if reason else 'no completed gate'
    return dict(id=case['id'], uid=case['uid'], solution_index=case['solution_index'], t0=round(started, 6),
                dt=round(time.time() - started, 6), log_sha256=sha(payload), **result)


def batch(cases, start, end):
    require(os.environ.get('PT_AXIS_LOCKED') == '1', 'use run under gpu-lock')
    records = []
    with LEDGER.open('a') as stream:
        for case in cases[start:end]:
            record = gate(case)
            stream.write(line(record))
            stream.flush()
            records.append(record)
            if len(records) >= 3 and all(row['status'] == 'invalid' for row in records[-3:]):
                break


LOCKED = r'''
set -eu
rocm-smi --showuse > /dev/null 2>&1 || test -e /dev/dxg
command -v fuser >/dev/null
source bench/gfx1201/gpu_busy_check.sh
idle() {
    if fuser -s /dev/dxg || ! gpu_busy_check 2>/dev/null; then echo 'GPU busy' >&2; exit 3; fi
}
idle
PT_AXIS_LOCKED=1 PYTHONPATH=tools "$@"
idle
'''


def ledger_add(records):
    valid = [row for row in records if row['status'] == 'ok']
    elapsed = records[-1]['t0'] + records[-1]['dt'] - records[0]['t0']
    metrics = {key: sum(row[key] for row in valid) for key in ('axis_ok', 'axis_exact', 'uso1_ok')}
    summary = (f"{len(records)} attempts; {len(valid)} gated; {metrics['axis_ok']} preserved, "
               f"{metrics['axis_exact']} exact, {metrics['uso1_ok']} USO1 both")
    entry = dict(kind='libsample_gfx1201_axis', summary=summary, status=Counter(row['status'] for row in records),
                 kernels_per_hour=round(3600 * len(valid) / elapsed, 1), wall_s=round(elapsed, 3),
                 freeze_sha256=sha(FREEZE.read_bytes()), ledger_sha256=sha(LEDGER.read_bytes()),
                 amendment_sha256=sha(AMENDMENT.read_bytes()),
                 sku='Radeon RX 9070 XT', power_cap_w=None, clocks_khz=sorted({row['clock_khz'] for row in valid}),
                 idle_fraction=None, telemetry='HIP nominal only; WSL SMI unavailable; untimed', **metrics)
    subprocess.run([PTQ, 'ledger-add', line(entry)], check=True)
    print(summary, flush=True)


def run(cases, until):
    check_frozen()
    steering = STEERING.read_bytes() if STEERING.exists() else None
    records = load(LEDGER) if LEDGER.exists() else []
    require(0 <= len(records) < until <= len(cases), 'invalid acquisition bounds')
    require(all((row['id'], row['uid']) == (case['id'], case['uid']) for row, case in zip(records, cases)),
            'not a prefix of the registered sample')
    while len(records) < until:
        require((STEERING.read_bytes() if STEERING.exists() else None) == steering, 'steering changed')
        start = len(records)
        end = min(start + 24, until, (start // 200 + 1) * 200)
        subprocess.run([LOCK, '-w', '30', 'bash', '-c', LOCKED, 'axis', sys.executable, '-B', '-m',
                        'gfx1201_axis.worker', 'batch', '--start', str(start), '--until', str(end)],
                       check=True, cwd=ROOT)
        records = load(LEDGER)
        if len(records) == until or len(records) % 200 == 0 or len(records) != end:
            ledger_add(records)
        require(len(records) == end, 'incomplete batch; inspect diagnostics')
        if end != until:
            time.sleep(1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('freeze', 'run', 'batch'))
    parser.add_argument('--until', type=int, default=None)
    parser.add_argument('--start', type=int, default=0)
    args = parser.parse_args()
    cases = load(SAMPLE)
    if args.action == 'freeze':
        freeze()
    elif args.action == 'run':
        run(cases, len(cases) if args.until is None else args.until)
    else:
        batch(cases, args.start, args.until)
