#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.recovery [--write]  # masked S15 attestation; no GPU."""

import argparse
from collections import Counter
from pathlib import Path
import shutil
import subprocess

from eval10.timed import blob
from eval11 import g1, gf, local_release, local_run, release
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save


E42 = '61048af5a47b53ffd56df5e10b895d19f2c10d52'
START = 'e4828e99fd983a860f398706919fbdd83245307c97cf75f4e016a195cb5c6d97'
RECORD = gf.path('recovery.json')
DIRECTORY = local_run.folder('measure')
CONTINUATION = DIRECTORY / 'continuation.json'
FAILED = DIRECTORY / 'e42-before-first-gate.raw'
OFFSET = 138
CHUNKS = 12


def ready():
    subprocess.run(['df', '-B1G', '--output=avail', '/'], check=True, stdout=subprocess.DEVNULL)
    return shutil.disk_usage('/').free >= 4 * 2**30


def headroom():
    require(ready(), 'D22: less than 4 GiB free')


def interrupted(raw, pause):
    stdout, stderr = raw.split(b'\nSTDERR\n')
    lines = stdout.decode().splitlines()
    counts = Counter(line.split()[0] for line in lines)
    require(sha(raw) == pause['failed_raw_sha256'] and sha(stderr) == pause['stderr_sha256']
            and b'No space left on device' in stderr and lines[0].split() == ['DEVICE', *g1.DEVICE]
            and lines[1] == 'CASE ' + pause['case'] and counts == Counter(DEVICE=1, CASE=1, ARM=3, PICK=3, BIND=3, SPACE=3)
            and counts == Counter(pause['stdout_counts']), 'not the single pre-timing E42 interruption')


def boundary(start, config, records, chunks):
    pause = parse(verified(gf.path('pause.json'), E42))
    prior, ledger = records[:OFFSET], chunks[:CHUNKS]
    pending = local_run.prefix(config, 'measure', prior, ledger)
    require(sha(compact(start)) == START and start['commit'] == pause['commit'] and
            start['freeze'] == pause['freeze'] and start['jobs_sha256'] == pause['jobs_sha256'] == sha(compact(config))
            and len(prior) == pause['sealed'] == OFFSET and len(ledger) == pause['chunks'] == CHUNKS
            and len(pending) == pause['pending'] == 320 and pending[0] == (pause['phase'], pause['case'])
            and sha(config['jobs'][pause['case']]['command'].encode()) == pause['command_sha256']
            and sha(b''.join(map(compact, prior))) == pause['receipts_sha256'], 'E42 prefix mismatch')
    return pause, sha(b''.join(map(compact, ledger)))


def attest():
    start = parse((DIRECTORY / 'start.json').read_bytes())
    pin = start['commit']
    config = parse(verified(gf.path('jobs.json'), pin))
    records = local_run.lines(DIRECTORY / 'receipts.jsonl')
    ledger = DIRECTORY / 'ledger/ledger.jsonl'
    chunks = local_run.lines(ledger)
    pause, digest = boundary(start, config, records, chunks)
    require(sha(b''.join(ledger.read_bytes().splitlines(keepends=True)[:CHUNKS])) == pause['ledger_sha256'],
            'private ledger prefix changed')
    local_run.prefix(config, 'measure', records, chunks)
    failed = pause['phase'] + '-' + pause['case']
    raw = DIRECTORY / 'raw'
    names = {row['phase'] + '-' + row['case'] for row in records}
    if not FAILED.exists():
        require(len(records) == OFFSET, 'failure not quarantined before continuation')
        names.add(failed)
    require({file.name for file in raw.iterdir()} == names, 'unexpected incomplete GF attempt')
    interrupted((FAILED if FAILED.exists() else raw / failed).read_bytes(), pause)
    for row in records[:OFFSET]:
        require(sha((raw / (row['phase'] + '-' + row['case'])).read_bytes()) == row['raw_sha256'], 'GF raw drift')
    receipt = local_release.check(pin)
    for file in (g1.__file__, gf.__file__, local_run.PTQ, local_run.LOCK):
        verified(Path(file), pin)
    require(sha(compact(receipt)) == start['freeze'] and g1.binaries()['probe'] == start['probe']
            and start['prices'] == {owner: peer['sha256'] for owner, peer in receipt['peers'].items()},
            'different E41 inputs')
    return dict(schema='eval11/gf-recovery/1', exception='S15: E42 only, pre-GATE ENOSPC', interruption=E42,
                pause_sha256=sha(compact(pause)), start_sha256=START, original=pin, original_driver=start['driver'],
                probe=start['probe'], jobs=start['jobs_sha256'], gate=receipt['gate_sha256'], freeze=start['freeze'],
                prices=start['prices'], sealed=OFFSET, pending=pause['pending'], canonical_ledger=digest,
                failed_raw=pause['failed_raw_sha256'], command=pause['command_sha256'], case=pause['case'],
                driver=sha(Path(local_run.__file__).read_bytes()), guard=sha(Path(__file__).read_bytes()))


def validate(start, resumed, config, records, chunks):
    pin = resumed['commit']
    permit = parse(verified(RECORD, pin))
    pause, digest = boundary(start, config, records, chunks)
    git('merge-base', '--is-ancestor', E42, pin)
    git('merge-base', '--is-ancestor', pin, gf.PUBLISHER)
    require(permit['canonical_ledger'] == digest and permit['pause_sha256'] == sha(compact(pause))
            and permit['start_sha256'] == START and permit['failed_raw'] == pause['failed_raw_sha256']
            and permit['guard'] == sha(blob(pin, Path(__file__).relative_to(ROOT.parent)))
            and permit['driver'] == resumed['driver'] == sha(blob(pin, Path(local_run.__file__).relative_to(ROOT.parent)))
            and dict(start, publication=resumed['publication'], commit=pin, driver=permit['driver']) == resumed
            and resumed['publication']['branch'] == gf.PUBLISHER and resumed['publication']['revision'] == pin,
            'S15 continuation drift')
    return release.chronology(resumed['publication'])[2].timestamp() * 1e9


def prepare(start, meta, config):
    for file in (Path(__file__), Path(local_release.__file__), Path(local_run.__file__)):
        verified(file, meta['commit'])
    require(verified(RECORD, meta['commit']) == compact(attest()), 'unpublished E42 recovery')
    resumed = parse(CONTINUATION.read_bytes()) if CONTINUATION.exists() else meta
    records = local_run.lines(DIRECTORY / 'receipts.jsonl')
    chunks = local_run.lines(DIRECTORY / 'ledger/ledger.jsonl')
    validate(start, resumed, config, records, chunks)
    require(dict(resumed, publication=meta['publication']) == meta, 'changed resume metadata')
    if not FAILED.exists():
        pause = parse(verified(gf.path('pause.json'), E42))
        (DIRECTORY / 'raw' / (pause['phase'] + '-' + pause['case'])).rename(FAILED)
    local_run.previous('measure', config)
    save(CONTINUATION, compact(resumed), not CONTINUATION.exists())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    headroom()
    evidence = compact(attest())
    save(RECORD, evidence, args.write)
    print('E42 prefix and interrupted command verified', sha(evidence))
