#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.local_run gate|measure  # E27, always via gpu-lock.sh."""

import argparse
from datetime import datetime
import fcntl
from pathlib import Path
import shutil
import subprocess
import sys
import time

from eval11 import g1, gf, registry, release, timed
from gfx1201_9.worker import device_check
from gfx1201_10.audit import snapshot
from gfx1201_axis.worker import ENV, LOCK, PTQ
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import compact, save


STEERING = ROOT / 'sessions/codex-eval11/ORCHESTRATOR.md'
STOP = Path.home() / 'pt-local/no-local-gpu'
BATCH = 12
MODULE = 'eval11.local_run'
GPU = dict(sku='RX 9070 XT', arch='gfx1201', power_cap_w=None, measured_clocks=None, idle_pct=None,
           hip_clock_property_khz=int(g1.DEVICE[-1]), host_units=32, analytical_cus=64)


def steering():
    return sha(STEERING.read_bytes()) if STEERING.exists() else 'absent'


def folder(mode):
    return registry.DATA / ('gf-final' if mode == 'measure' else 'gf-' + mode)


def order(config, mode):
    cases = config['replicate']
    require(sorted(config['jobs']) == cases and cases, 'GF requires every replica')
    passes = ['first', 'repeat'] if mode == 'measure' else ['gate']
    return [(phase, case) for phase in passes for case in cases]


def lines(file):
    return list(map(parse, file.read_bytes().splitlines())) if file.exists() else []


def prefix(config, mode, records, chunks):
    planned = order(config, mode)
    require([(item['phase'], item['case']) for item in records] == planned[:len(records)], 'GF non-prefix')
    offset = 0
    for chunk in chunks:
        count = chunk['count']
        batch = records[offset:offset + count]
        require(chunk['offset'] == offset and 0 < count <= BATCH and len(batch) == count and
                all(item['phase'] == chunk['phase'] for item in batch) and
                sha(b''.join(map(compact, batch))) == chunk['receipts_sha256'], 'unsealed GF chunk')
        offset += count
    require(offset == len(records), 'unlogged GF dispatch')
    return planned[offset:]


def previous(mode, config):
    directory = folder(mode)
    records = lines(directory / 'receipts.jsonl')
    chunks = lines(directory / 'ledger/ledger.jsonl')
    pending = prefix(config, mode, records, chunks)
    require({file.name for file in (directory / 'raw').iterdir()} ==
            {item['phase'] + '-' + item['case'] for item in records}, 'incomplete attempt; do not rerun')
    return records, chunks, pending


def preflight(mode):
    from eval11 import final_repeat

    require(not STOP.exists() and not gf.path('commitment.json').exists(), 'stopped or already timed')
    directory = folder(mode)
    pin = git('rev-parse', 'HEAD')
    publication = release.push(gf.PUBLISHER, pin)
    config_raw = verified(gf.path('jobs.json'), pin)
    config = parse(config_raw)
    require(compact(gf.jobs(config['registration'])) == config_raw, 'GF command drift')
    signatures = g1.binaries()
    require(sha(encode(signatures)) == config['build']['signatures_sha256'], 'unverified G1 images')
    freeze, prices = None, {}
    if mode == 'measure':
        from eval11 import local_release

        receipt = local_release.check(parse((final_repeat.OLD / 'start.json').read_bytes())['commit'])
        timed.order(receipt, publication)
        for owner, witness in receipt['peers'].items():
            fresh = release.observe(owner, 'GF', witness['revision'])
            require(release.frozen(owner, 'GF', fresh) == release.frozen(owner, 'GF', witness)
                    and fresh['pushed'] == witness['pushed'], 'amended peer before GF')
            prices[owner] = witness['sha256']
        freeze = sha(compact(receipt))
    else:
        require(not gf.path('gate.json').exists(), 'gate already published')
    meta = dict(mode=mode, commit=pin, publication=publication, freeze=freeze, prices=prices, jobs_sha256=sha(config_raw),
                probe=signatures['probe'], ptq=sha(verified(PTQ, pin)), driver=sha(verified(Path(__file__), pin)),
                lock=sha(verified(LOCK, pin)), device=GPU)
    start = directory / 'start.json'
    if mode == 'measure':
        final_repeat.prepare(meta, config)
        return
    if start.exists():
        prior = parse(start.read_bytes())
        require(dict(prior, publication=publication) == meta, 'resume only the original GF publication')
    else:
        (directory / 'raw').mkdir(mode=0o700, parents=True)
        (directory / 'bin').mkdir()
        save(directory / 'bin/ptq', verified(PTQ, pin), True)
        save(start, compact(meta), True)


def dispatch(mode, phase, case, job, freeze, gates):
    target = folder(mode) / 'raw' / (phase + '-' + case)
    environment = dict(ENV, PT_G1_LOCKED='1')
    if mode == 'measure':
        require(freeze and gates, 'missing GF freeze or gate')
        environment['PT_PERFWAVE_FROZEN'] = freeze
    command = job['command'].encode()
    require(not STOP.exists(), 'local GPU stopped')
    with target.open('xb') as stream:
        started = time.time_ns()
        deadline = time.monotonic() + 60
        with subprocess.Popen([g1.PROBE, mode], env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE) as proc:
            payload = command + b'\n'
            while True:
                try:
                    stdout, stderr = proc.communicate(payload, timeout=.1)
                    break
                except subprocess.TimeoutExpired:
                    payload = None
                    if STOP.exists() or shutil.disk_usage('/').free < 2**30 or time.monotonic() >= deadline:
                        proc.kill()
                        stdout, stderr = proc.communicate()
                        break
        ended = time.time_ns()
        raw = stdout + b'\nSTDERR\n' + stderr
        stream.write(raw)
    if proc.returncode != 0:
        failure = dict(phase=phase, case=case, start_ns=started, end_ns=ended, command_sha256=sha(command),
                       raw_sha256=sha(raw), rc=proc.returncode)
        save(folder(mode) / 'nonzero.json', compact(failure), True)
    require(proc.returncode == 0, 'G1 probe exit; no replacement')
    result = g1.receive(job, raw, mode == 'measure')
    if gates:
        require(result['gates'] == gates[case], 'different output from blind gate')
    return dict(phase=phase, case=case, start_ns=started, end_ns=ended, command_sha256=sha(command),
                raw_sha256=sha(raw), rc=proc.returncode, **result)


def locked(mode, expected):
    from eval11 import final_repeat, recovery

    begin = time.monotonic()
    descriptors = [int(entry.name) for entry in Path('/proc/self/fd').iterdir()
                   if entry.resolve() == Path.home() / 'pt-locks/gpu-local.lock']
    require(len(descriptors) == 1 and steering() == expected and not STOP.exists(), 'GPU lock or steering changed')
    fcntl.flock(descriptors[0], fcntl.LOCK_EX | fcntl.LOCK_NB)
    directory = folder(mode)
    start = parse((directory / 'start.json').read_bytes())
    pin = git('rev-parse', 'HEAD')
    original = start
    if mode == 'measure':
        start = parse(final_repeat.RESUME.read_bytes())
        git('merge-base', '--is-ancestor', start['commit'], pin)
        pin = start['commit']
        verified(Path(recovery.__file__), pin)
        verified(Path(final_repeat.__file__), pin)
    private = directory / 'bin/ptq'
    require(pin == start['commit'] and start['mode'] == mode and start['probe'] == sha(g1.PROBE.read_bytes())
            and start['driver'] == sha(verified(Path(__file__), pin)) and start['lock'] == sha(verified(LOCK, pin))
            and start['ptq'] == sha(private.read_bytes()) == sha(verified(PTQ, pin)), 'changed GF run')
    git('merge-base', '--is-ancestor', pin, gf.PUBLISHER)
    config_raw = verified(gf.path('jobs.json'), pin)
    require(sha(config_raw) == start['jobs_sha256'], 'changed jobs after lock')
    config = parse(config_raw)
    prior, ledger, pending = previous(mode, config)
    if start is not original:
        final_repeat.validate(original, parse(recovery.CONTINUATION.read_bytes()), start, config, prior, ledger)
        require(sha(recovery.FAILED.read_bytes()) == parse(verified(recovery.RECORD, pin))['failed_raw'], 'failed raw drift')
    recovery.headroom()
    gates = None
    if mode == 'measure':
        subprocess.run([PTQ, 'check-frozen', gf.path('release.json')], check=True, stdout=subprocess.DEVNULL)
        frozen = verified(gf.path('release.json'), pin)
        gate_raw = verified(gf.path('gate.json'), pin)
        require(sha(frozen) == start['freeze'] and sha(gate_raw) == parse(frozen)['gate_sha256'], 'unfrozen GF jobs')
        gates = {row['case']: row['gates'] for row in parse(gate_raw)['records']}
    phase = pending[0][0]
    label = f'gf-{phase}-{time.time_ns()}'
    gap = device_check(label + '-gap', registry.DATA)
    snapshot(gap)
    time.sleep(2)
    initial = device_check(label + '-start', registry.DATA)
    snapshot(initial)
    batch = []
    with (directory / 'receipts.jsonl').open('ab') as stream:
        for run, case in pending[:BATCH]:
            if run != phase or steering() != expected or STOP.exists() or time.monotonic() - begin > 180:
                break
            if not recovery.ready():
                print('D22: stopped before next case', flush=True)
                break
            raw = compact(dispatch(mode, phase, case, config['jobs'][case], start['freeze'], gates))
            stream.write(raw)
            stream.flush()
            batch.append(raw)
    require(batch, 'no GF dispatches')
    time.sleep(1)
    final = device_check(label + '-end', registry.DATA)
    snapshot(final)
    elapsed = time.monotonic() - begin
    require(0 < elapsed < 300, 'GF lock budget')
    chunk = dict(session='codex-eval11', kind='eval11_gf_' + phase, phase=phase, offset=len(prior), count=len(batch),
                 commit=pin, freeze=start['freeze'], steering=expected, before_gap=gap, initial=initial, final=final,
                 lock_s=elapsed, receipts_sha256=sha(b''.join(batch)))
    subprocess.run([sys.executable, private, 'ledger-add', compact(chunk).decode()], check=True, stdout=subprocess.DEVNULL)
    print(phase, 'sealed', len(prior) + len(batch), flush=True)


def verify(mode, evidence, config, gates=None):
    require(not verify_sealed(mode, evidence, config, gates), 'incomplete GF suite')


def verify_sealed(mode, evidence, config, gates=None):
    records, chunks, start = evidence['records'], evidence['chunks'], evidence['start']
    pending = prefix(config, mode, records, chunks)
    require(mode == start['mode'] and start['device'] == GPU
            and start['jobs_sha256'] == sha(compact(config)) and bool(gates) == bool(start['freeze']) == (mode == 'measure'),
            'incomplete GF suite')
    publication = start['publication']
    require(start['commit'] == publication['revision'] and publication['branch'] == gf.PUBLISHER, 'unpublished run')
    previous_end = release.chronology(publication)[2].timestamp() * 1e9
    pin = start['commit']
    if 'continuation' in evidence:
        from eval11 import recovery

        require(mode == 'measure', 'no S15 exception for gate')
        resumed = evidence['continuation']
        restart = recovery.validate(start, resumed, config, records, chunks)
    if 'resolution' in evidence:
        from eval11 import final_repeat

        require('continuation' in evidence, 'D23 requires both earlier runs')
        final = evidence['resolution']
        resolved = final_repeat.validate(start, resumed, final, config, records, chunks)
    for chunk in chunks:
        if 'continuation' in evidence and chunk['offset'] == recovery.OFFSET:
            require(previous_end < restart, 'recovery chronology')
            previous_end, pin = restart, resumed['commit']
        if 'resolution' in evidence and chunk['offset'] == final_repeat.SEALED:
            require(previous_end < resolved, 'D23 chronology')
            previous_end, pin = resolved, final['commit']
        for key in ('before_gap', 'initial', 'final'):
            snapshot(chunk[key])
        require(chunk['kind'] == 'eval11_gf_' + chunk['phase'] and chunk['commit'] == pin and
                chunk['freeze'] == start['freeze'] and 0 < chunk['lock_s'] < 300, 'GF chunk mismatch')
        for item in records[chunk['offset']:chunk['offset'] + chunk['count']]:
            case = item['case']
            require(sha(config['jobs'][case]['command'].encode()) == item['command_sha256'] and item['rc'] == 0
                    and item['device'] == g1.DEVICE and previous_end < item['start_ns'] < item['end_ns']
                    and not item['failed'] and item['pairs'].keys() == ({'ST', 'SU'} if gates else set()), 'GF dispatch')
            fingerprints = item['gates']
            require(fingerprints.keys() == set('STU') and fingerprints['S'] == fingerprints['U'] and
                    fingerprints['S'][0] == fingerprints['T'][0] and all(len(patterns) == 4 and
                    all(code == 8 for code, bits in patterns) for patterns in fingerprints.values()) and
                    (not gates or gates[case] == fingerprints), 'GF fingerprint drift')
            previous_end = item['end_ns']
        require(previous_end <= datetime.fromisoformat(chunk['time']).timestamp() * 1e9, 'GF ledger chronology')
    return pending


def collect(mode):
    directory = folder(mode)
    start = parse((directory / 'start.json').read_bytes())
    pin = start['commit']
    config = parse(verified(gf.path('jobs.json'), pin))
    records, chunks, pending = previous(mode, config)
    require(not pending, 'incomplete GF run')
    for item in records:
        raw = (directory / 'raw' / (item['phase'] + '-' + item['case'])).read_bytes()
        result = g1.receive(config['jobs'][item['case']], raw, mode == 'measure')
        require(sha(raw) == item['raw_sha256'] and all(item[key] == value for key, value in result.items()), 'raw drift')
    evidence = dict(schema='eval11/gf-run/1', start=start, chunks=chunks, records=records)
    if (directory / 'continuation.json').exists():
        evidence['continuation'] = parse((directory / 'continuation.json').read_bytes())
    if (directory / 'resolution.json').exists():
        evidence['resolution'] = parse((directory / 'resolution.json').read_bytes())
    gates = None
    if mode == 'measure':
        gates = {item['case']: item['gates'] for item in parse(verified(gf.path('gate.json'), pin))['records']}
    verify(mode, evidence, config, gates)
    require(len(compact(evidence)) < 5_000_000, 'oversized GF run')
    return evidence


def main(mode):
    from eval11 import recovery

    expected = steering()
    require(not STOP.exists(), 'local GPU stopped')
    recovery.headroom()
    subprocess.run(['unshare', '-mc', '--keep-caps', 'sh', '-ec',
                    'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec "$@"', 'sh',
                    sys.executable, '-B', '-m', MODULE, mode, '--prepare'], check=True)
    config = parse(gf.path('jobs.json').read_bytes())
    while previous(mode, config)[2]:
        require(steering() == expected and not STOP.exists(), 'check new steering or workstation ban')
        recovery.headroom()
        subprocess.run([LOCK, '-w', '120', sys.executable, '-B', '-m', MODULE, mode, '--locked', expected], check=True)
        time.sleep(3)
    if mode == 'gate':
        result = collect(mode)
        raw = compact(result)
        save(gf.path('gate.json'), raw, True)
        ledger = dict(session='codex-eval11', kind='eval11_gf_gate', panel='GF', sha256=sha(raw),
                      commit=result['start']['commit'], evidence='graph/eval11/gf-gate.json', **GPU,
                      bodies=len(result['records']), arm_patterns=12 * len(result['records']), timed_calls=0)
        subprocess.run([PTQ, 'ledger-add', compact(ledger).decode()], check=True)
        print('GF gate', sha(raw))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('gate', 'measure'))
    parser.add_argument('--prepare', action='store_true')
    parser.add_argument('--locked')
    args = parser.parse_args()
    if args.prepare:
        preflight(args.mode)
    elif args.locked:
        locked(args.mode, args.locked)
    else:
        main(args.mode)
