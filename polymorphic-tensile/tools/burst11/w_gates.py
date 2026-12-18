"""Usage: in the B24 cpu11 export: tools/gfx1201_10/cpu.sh ABS_PATH/w_gates.py [--chunks 1..4]."""

import argparse
import json

from cpu11 import wire, witness
from graph_origami.evidence import encode
from receipts import checked_job, parse, receipt, require, sha, stamp
from w_bind import DEADLINE, E88, PUBLIC, gate, inputs
from w_panel import chunks
from w_read import clocks


def chunk(tag, plan, earlier):
    folder, expected, evidence = checked_job(tag)
    require(expected == plan and stamp(earlier) <= stamp(evidence['start']) < stamp(evidence['end']) <= stamp(DEADLINE),
            'different freeze, overlap or late chunk')
    return folder, evidence


def process(folder, job, phase, previous, end, pids):
    case = job['id']
    report, checksum = receipt(folder, case, phase, job['stdin'][phase].encode(), [])
    require(stamp(previous) <= stamp(report['start']) < stamp(report['end']) <= stamp(end)
            and report['pid'] not in pids, 'reused process or bad boundary')
    pids.add(report['pid'])
    samples = list(map(parse, (folder / phase / (case + '.clocks')).read_bytes().splitlines()))
    return checksum, report['end'], samples


def verify(limit):
    frame, cases, proofs, roster = inputs()
    plan = gate()
    require(plan == parse((PUBLIC / 'wh-gate.json').read_bytes()), 'wrong public gate')
    jobs = {job['id']: job for job in roster}
    records, process_hashes, batches = {}, {}, []
    earlier = parse((PUBLIC / 'd25-audit.json').read_bytes())['run']['end']
    for tag, _, group in list(chunks(list(cases), 'gate'))[:limit]:
        folder, evidence = chunk(tag, plan, earlier)
        require(sorted(path.stem for path in (folder / 'gate').glob('*.json')) == sorted(group), 'wrong gate batch')
        previous, pids, samples = evidence['start'], set(), []
        for key in group:
            case = cases[key]
            proof = proofs[case['index']]
            checksum, previous, readings = process(folder, jobs[key], 'gate', previous, evidence['end'], pids)
            samples.extend(readings)
            path = folder / 'gate' / key
            stdout, stderr = (path.with_suffix(suffix).read_bytes() for suffix in ('.stdout', '.stderr'))
            view, raw_hash, reader_hash = witness.adapt(stdout, stderr, plan['binding'])
            record = wire.receive(case, proof, 'gate', view, stderr)
            require(record['transcript'] == reader_hash, 'gate wire mismatch')
            wire.replay(case, proof, record)
            records[key] = record
            process_hashes[key] = dict(tag=tag, process=checksum, raw=raw_hash, reader=reader_hash,
                                       stdout=sha(stdout), stderr=sha(stderr), header=sha(record['header'].encode()))
        evidence.update(clocks=clocks(samples), cases=group)
        batches.append(evidence)
        earlier = evidence['end']
    if limit == 4:
        require(list(records) == frame['replicate'], 'incomplete W gates')
    return dict(registration=E88, jobs=batches, processes=process_hashes, records_sha256=sha(encode(records)),
                records=records)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chunks', type=int, choices=range(1, 5), default=4)
    print(json.dumps(verify(parser.parse_args().chunks), sort_keys=True, indent=2, allow_nan=False))
