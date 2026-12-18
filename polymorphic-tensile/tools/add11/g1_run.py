#!/usr/bin/env python3
"""Usage: orchestration/gpu-lock.sh env PYTHONPATH=tools:tools/demand python3 -B -m add11.g1_run PILOT_PIN"""

import fcntl
from pathlib import Path
import subprocess
import sys
import time

from add11 import g1, g1_pilot as pilot
from gfx1201_9.worker import device_check, now
from gfx1201_10.audit import snapshot
from gfx1201_axis.worker import ENV, PTQ, termination
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from perfwave9 import trace
from perfwave9.panel import compact


STEERING = ROOT / 'sessions/codex-add11/ORCHESTRATOR.md'
STOP = Path.home() / 'pt-local/no-local-gpu'
RESULT = ROOT / 'graph/edits/codex-add11-g1.json'
RECEIPTS = g1.OUT / 'g1-gates.jsonl'


def permission(pin):
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-add11')
    require(git('rev-parse', 'HEAD') == pin and not STOP.exists(), 'unpublished or stopped')
    subprocess.run([PTQ, 'check-frozen', pilot.PREDICTION], check=True)
    record = parse(verified(pilot.PREDICTION, pin))
    raw = verified(pilot.PILOT, pin)
    document = parse(raw)
    require(sha(raw) == record['evidence']['pilot_sha256'] and document['signatures'] == pilot.signatures() and
            sha(verified(pilot.PACKETS, pin)) == document['packets_sha256'] == record['evidence']['packets_sha256'] and
            1 <= len(document['samples']) <= 16, 'unbound pilot')
    return document, record


def audit(job, stdout, stderr):
    diagnostic = termination(stderr)
    lines = iter(stdout.decode().splitlines())
    device = next(lines).split()
    require(device[:5] == ['DEVICE', 'gfx1201', '32', '70226015', '70226015'] and len(device) == 6 and
            int(device[5]) > 0, 'unexpected workstation')
    result = trace.validate(lines, job, False)
    require(next(lines, None) is None and not result['failed'] and not result['pairs'] and
            result['gates']['S'][0] == result['gates']['T'][0], 'bad launch, exact reference or uniformity')
    return dict(termination=diagnostic, device=device[1:], **result)


def idle(label):
    state = device_check(label, g1.DATA)
    snapshot(state)
    return state


def run(pin):
    started = time.monotonic()
    lock, = [int(path.name) for path in Path('/proc/self/fd').iterdir()
             if path.resolve() == Path.home() / 'pt-locks/gpu-local.lock']
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    require(not RESULT.exists() and not RECEIPTS.exists(), 'already attempted')
    document, record = permission(pin)
    steering = sha(STEERING.read_bytes())
    label = f'g1-{time.time_ns()}'
    before = idle(label + '-gap')
    time.sleep(2)
    initial = idle(label + '-before')
    directory = g1.DATA / label
    directory.mkdir()
    rows = []
    for sample in document['samples']:
        if STOP.exists() or sha(STEERING.read_bytes()) != steering or time.monotonic() - started > 500:
            break
        case = sample['id']
        job = document['jobs'][case]
        receipt = dict(case=case, started=now(), status='invalid', command_sha256=sha(job['command'].encode()))
        try:
            proc = subprocess.run([pilot.PROBE, 'gate'], env=dict(ENV, PT_G1_LOCKED='1'),
                                  input=(job['command'] + '\n').encode(), capture_output=True, timeout=40)
            raw = proc.stdout + b'\nSTDERR\n' + proc.stderr
            (directory / case).write_bytes(raw)
            receipt.update(rc=proc.returncode, raw_sha256=sha(raw))
            require(proc.returncode == 0, 'gate nonzero exit')
            receipt.update(status='ok', **audit(job, proc.stdout, proc.stderr))
        except (ValueError, StopIteration, subprocess.TimeoutExpired) as error:
            receipt['failure'] = type(error).__name__
        rows.append(receipt)
        print(label, case, receipt['status'], flush=True)
        if receipt['status'] != 'ok':
            break
    time.sleep(2)
    final = device_check(label + '-after', g1.DATA)
    payload = b''.join(map(compact, rows))
    count = sum(row['status'] == 'ok' for row in rows)
    meta = dict(kind='add11_g1_gate', session='codex-add11', chunk=label, forecast=pin, steering=steering,
                lock_s=time.monotonic() - started, before_gap=before, initial=initial, final=final,
                receipts_sha256=sha(payload), attempted=len(rows), passed=count, planned=len(document['samples']),
                timed_calls=0, sku='RX 9070 XT', arch='gfx1201', power_cap_w=None)
    subprocess.run([PTQ, 'ledger-add', compact(meta).decode()], check=True)
    publish(RECEIPTS, payload, True)
    record.update(gates=meta, forecast_sha256=sha(pilot.PREDICTION.read_bytes()))
    publish(RESULT, encode(record), True)
    snapshot(final)
    require(count == len(document['samples']) and meta['lock_s'] <= 550, 'incomplete pilot')


if __name__ == '__main__':
    run(sys.argv[1])
