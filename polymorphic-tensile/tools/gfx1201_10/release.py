#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx1201_10.release [--write]. Seal actual packets before timing."""

import argparse
from collections import Counter
import subprocess

from gfx1201_axis.worker import PTQ
from gfx1201_9.panel import json_lines, read_lines
from gfx1201_9.receipt import decode, packet
from gfx1201_10.audit import chunk, logs
from gfx1201_10.gates import completed
from gfx1201_10.worker import EXTRA, FROZEN, PROTOCOL, RECEIPTS, checked, forecast, order, signatures
from gfx1201_10.panel import DATA, INVENTORY, OUT, PRICES, RULE, SESSION
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified


ASSEMBLY = 'b6b46a7f7287ccc5f40d5f9eb749c6a78b93cfaa'
ADMISSIONS = OUT / 'admissions.jsonl'
JOBS = OUT / 'jobs.jsonl'
RELEASE = OUT / 'release.json'
MANIFESTS = (PRICES, RULE, PROTOCOL, ADMISSIONS, JOBS)


def attest():
    project = ROOT / 'tools/gfx1201_10'
    current = signatures(DATA, INVENTORY, [*EXTRA, project / 'gates.py', project / 'release.py', project / 'audit.py',
                                           ROOT / 'tools/gfx1201_9/score.py'])
    old = parse(verified(PROTOCOL, ASSEMBLY))['signatures']
    for key, value in old.items():
        if key == 'sources':
            for name, checksum in value.items():
                if name != 'tools/gfx1201_10/worker.py':
                    require(current[key][name] == checksum, 'probe source drift')
        else:
            require(current[key] == value, 'executable or library drift')
    return current


def packets(item, receipt):
    case, price, proof = item
    require(receipt['status'] == 'ok' and receipt['id'] == case['id'] and receipt['uid'] == case['uid']
            and receipt['index'] == case['solution_index'], 'not the registered launch')
    normalized = bytes.fromhex(receipt['normalized'])
    digests = {}
    for tag in price['arms']:
        raw = bytearray(normalized)
        raw[4:8] = price['ends'][tag]['word'].to_bytes(4, 'little')
        require(packet(case, price, tag, raw.hex()) == normalized, 'changed packet')
        text = proof[tag]['code'] if tag in ('panel', 'strip') else case['code']
        digests[tag] = dict(bytes=sha(raw), text=text)
    return dict(packets=digests, identity=receipt['identity'], grid=case['grid'], threads=case['threads'],
                uid=case['uid'], id=case['id'], index=case['solution_index'], active=case['starts'] > 1)


def job(run, item, receipt):
    price = item[1]
    return dict(run=run, **packets(item, receipt), proposal=price['proposal'],
                log_latency={key: value['log_ratio'] for key, value in price['contrasts'].items()})


def capture(items):
    admissions = completed()
    require(admissions.keys() == items.keys() and not RECEIPTS.exists(), 'expected complete untimed panel')
    for key, item in items.items():
        entry = admissions[key]
        raw = (DATA / entry['chunk'] / key).read_bytes()
        stdout, stderr = raw.split(b'\nSTDERR\n')
        require(sha(raw) == entry['transcript'] and all(entry[name] == value for name, value in
                decode(*item, stdout, stderr, False).items()), 'untimed gate drift')
    return [admissions[key] for key in items]


def pilot_review():
    grouped = {}
    for row in read_lines(ADMISSIONS):
        require(row['run'] == 'pilot' and row['event_us'] == row['enqueue_us'] == [], 'not untimed')
        grouped.setdefault(row['chunk'], []).append(row)
    logged = logs(('pilot',))
    require(logged.keys() == grouped.keys(), 'missing pilot ledger')
    exceptions = {}
    for label, entry in logged.items():
        rows = sorted(grouped[label], key=lambda row: row['t0'])
        chunk(entry, rows, logged, pilot=True)
        if entry['final']['dxg_holders']:
            exceptions[label] = dict(first=entry['first'], last=entry['last'], n=len(rows),
                                     holders=entry['final']['dxg_holders'], digest=entry['receipts_sha256'])
    return dict(batches=len(grouped), final_holders=exceptions,
                disposition='untimed identity and correctness only; all timed runs must re-gate, '
                            'with no unresolved final holder, signed chunk and ledger')


def release(items, jobs, build):
    active = [row for row in jobs if row['run'] == 'primary' and row['active']]
    require(len(active) == 240 and len(items) == 264 and len(jobs) == 356, 'unexpected support')
    pairs = sorted({key for row in active for key in row['log_latency']})
    return dict(session=SESSION, forecasts=FROZEN, probe=ASSEMBLY, signatures=build, pilots=pilot_review(),
                plan={str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in MANIFESTS},
                units='ln(after/before) latency; positive slower; predictions.jsonl also supplies cycles',
                packet='SHA256 of pointer-free v3 with unmodified word; text excludes terminal link padding; '
                       'clone uses the on packet. identity includes all launch words and gated output hashes.',
                primary=dict(contrast='strict/on', estimator='serial_l2', reference='zero', n=len(active),
                             population='one primary per active body; no replica pooling or controls',
                             statistic='median |predicted - measured| minus median |measured| in natural log units',
                             interval='paired body draws with replacement, seed 1217, 10000, percentile 2.5 and 97.5',
                             pass_iff='complete active receipts and upper bound < 0'),
                secondary=dict(comparators=['stock', 'traffic'], contrasts=pairs,
                               stock_exact_zero={key: [row['id'] for row in active if key in row['log_latency']
                                                      and row['log_latency'][key]['stock'] == 0] for key in pairs},
                               recovery='also count |recovery/on| <= between-run term alone; no parity by abstention',
                               gate='S9.4 uses per-contrast resolved wins over every negative prediction; '
                                    'report both all negatives and subset above twice the between-run floor'),
                protocol=parse(RULE.read_bytes())['protocol'], runs=Counter(row['run'] for row in jobs))


def check(items, live=True):
    checked(RELEASE)
    checked(JOBS)
    commit = git('log', '-1', '--format=%H', '--', str(RELEASE))
    git('merge-base', '--is-ancestor', FROZEN, commit)
    if live:
        git('merge-base', '--is-ancestor', commit, 'origin/pt/' + SESSION)
    specification = parse(verified(RELEASE, commit))
    for name, digest in specification['plan'].items():
        require(sha(verified(name, commit)) == digest, 'unsealed plan')
    admissions = unique((row['id'], row) for row in read_lines(ADMISSIONS))
    jobs = [job(run, items[key], admissions[key]) for run, key in order(items)]
    build = attest() if live else specification['signatures']
    for name, digest in build['sources'].items():
        require(sha(verified(name, commit)) == digest, 'acquisition source drift')
    require(json_lines(jobs) == JOBS.read_bytes() and release(items, jobs, build) == specification,
            'forecast, packet or acquisition drift')
    return admissions


def main(write):
    checked(PROTOCOL)
    items = forecast()
    receipts = capture(items) if write else read_lines(ADMISSIONS)
    publish(ADMISSIONS, json_lines(receipts), write)
    admissions = unique((row['id'], row) for row in receipts)
    jobs = [job(run, items[key], admissions[key]) for run, key in order(items)]
    publish(JOBS, json_lines(jobs), write)
    build = attest() if write else parse(RELEASE.read_bytes())['signatures']
    publish(RELEASE, encode(release(items, jobs, build)), write)
    if write:
        for path in (RELEASE, JOBS):
            subprocess.run([PTQ, 'freeze', path], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    main(parser.parse_args().write)
