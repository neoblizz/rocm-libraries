#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.final_repeat [--write]  # masked S17 attestation only."""

import argparse
from pathlib import Path

from eval10.timed import blob
from eval11 import g1, gf, local_release, local_run, recovery, registry, release
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save


E47 = 'd6d904a49585763a3ca6f4cf0f6402b055fd7540'
OLD = registry.DATA / 'gf-measure'
SEALED = 289
LOCKS = 25
ATTESTATION = gf.path('resolution.json')
RESUME = local_run.folder('measure') / 'resolution.json'


def prefix_bytes(path, count):
    with path.open('rb', buffering=0) as stream:
        lines = [stream.readline() for _ in range(count)]
    require(all(line.endswith(b'\n') for line in lines), 'truncated sealed receipts')
    return b''.join(lines)


def boundary(config, records, chunks):
    stop = parse(verified(gf.path('stop.json'), E47))
    prior, ledger = records[:SEALED], chunks[:LOCKS]
    pending = local_run.prefix(config, 'measure', prior, ledger)
    require(len(prior) == stop['sealed'] == SEALED and len(ledger) == stop['chunks'] == LOCKS
            and len(pending) == stop['unsealed'] + stop['remaining'] == 169 and stop['unsealed'] == 11
            and all(phase == 'repeat' for phase, _ in pending) and pending[11] == (stop['phase'], stop['case'])
            and stop['command_sha256'] == sha(config['jobs'][stop['case']]['command'].encode()), 'wrong D23 boundary')
    return dict(schema='eval11/gf-resolution/1', authority='S17 D23: one final continuation, no other attempts',
                stop=E47, stop_sha256=sha(compact(stop)), quarantined_receipts=stop['unsealed_receipts_sha256'],
                failed_raw=stop['raw_sha256'], sealed=SEALED, chunks=LOCKS, pending=len(pending),
                pending_sha256=sha(compact(pending)), receipts_sha256=sha(b''.join(map(compact, prior))),
                chunks_sha256=sha(b''.join(map(compact, ledger))), jobs_sha256=sha(compact(config)))


def package():
    stop = parse(verified(gf.path('stop.json'), E47))
    files = {}
    for name, digest in stop['artifacts'].items():
        if name == 'receipts.jsonl':
            continue
        raw = (OLD / name).read_bytes()
        require(sha(raw) == digest, 'changed E47 metadata')
        files[name] = raw
    files['receipts.jsonl'] = prefix_bytes(OLD / 'receipts.jsonl', SEALED)
    start, continuation = (parse(files[name + '.json']) for name in ('start', 'continuation'))
    config = parse(verified(gf.path('jobs.json'), start['commit']))
    records, chunks = (list(map(parse, files[name].splitlines())) for name in ('receipts.jsonl', 'ledger/ledger.jsonl'))
    require(len(chunks) == LOCKS and stop['commit'] == continuation['commit'], 'E47 ledger or driver changed')
    seal = boundary(config, records, chunks)
    recovery.validate(start, continuation, config, records, chunks)
    receipt = local_release.check(start['commit'])
    require(sha(compact(receipt)) == start['freeze'] and g1.binaries()['probe'] == start['probe']
            and sha(files['receipts.jsonl']) == seal['receipts_sha256'], 'changed E41 release or prefix')
    files['bin/ptq'] = verified(local_run.PTQ, start['commit'])
    for record in records:
        name = 'raw/' + record['phase'] + '-' + record['case']
        raw = (OLD / name).read_bytes()
        require(sha(raw) == record['raw_sha256'] and record['rc'] == 0 and record['command_sha256'] ==
                sha(config['jobs'][record['case']]['command'].encode()), 'changed sealed process')
        files[name] = raw
    return dict(seal, driver=sha(Path(local_run.__file__).read_bytes()), guard=sha(Path(__file__).read_bytes())), files


def validate(start, continued, resolution, config, records, chunks):
    pin = resolution['commit']
    git('merge-base', '--is-ancestor', E47, pin)
    git('merge-base', '--is-ancestor', pin, gf.PUBLISHER)
    permit = parse(verified(ATTESTATION, pin))
    recovery.validate(start, continued, config, records, chunks)
    expected = boundary(config, records, chunks)
    expected.update(driver=sha(blob(pin, Path(local_run.__file__).relative_to(ROOT.parent))),
                    guard=sha(blob(pin, Path(__file__).relative_to(ROOT.parent))))
    require(expected == permit and continued['commit'] == parse(verified(gf.path('stop.json'), E47))['commit']
            and dict(start, publication=resolution['publication'], commit=pin, driver=permit['driver']) == resolution
            and resolution['publication']['branch'] == gf.PUBLISHER and resolution['publication']['revision'] == pin,
            'D23 permit or command drift')
    return release.chronology(resolution['publication'])[2].timestamp() * 1e9


def prepare(meta, config):
    target = RESUME.parent
    require(target != OLD and not target.exists(), 'D23 attempt already consumed')
    for source in (__file__, local_run.__file__, recovery.__file__):
        verified(Path(source), meta['commit'])
    seal, files = package()
    require(verified(ATTESTATION, meta['commit']) == compact(seal), 'unpublished D23 attestation')
    target.mkdir(mode=0o700)
    for name, raw in files.items():
        path = target / name
        path.parent.mkdir(exist_ok=True)
        save(path, raw, True)
    records, chunks, _ = local_run.previous('measure', config)
    validate(parse(files['start.json']), parse(files['continuation.json']), meta, config, records, chunks)
    save(RESUME, compact(meta), True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    recovery.headroom()
    seal, _ = package()
    save(ATTESTATION, compact(seal), args.write)
    print('D23 sealed prefix', seal['sealed'], seal['pending'], sha(compact(seal)))
