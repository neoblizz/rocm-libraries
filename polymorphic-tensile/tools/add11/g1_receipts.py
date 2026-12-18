#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m add11.g1_receipts (E33 public GF admission, masked CPU)."""

from statistics import median

from add11 import admission, forecast, replay
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact


FREEZE = '81712203437e1319906db9d205a858d599bb77f2'
ADMISSION = 'd5665843e91f5f1d93d780916453fc7dedd449bf'
PRICES = ROOT / 'graph/add11/gf-prices.json'
RECORD = ROOT / 'graph/edits/codex-add11-gf-forecast.json'
DEVICE = ['gfx1201', '32', '70226015', '70226015', '2520000']


def chunks(evidence, jobs, freeze=None):
    records, start = evidence['records'], evidence['start']
    phases = ['first', 'repeat'] if freeze else ['gate']
    order = [(phase, case) for phase in phases for case in jobs['replicate']]
    require(start['mode'] == ('measure' if freeze else 'gate') and start['freeze'] == freeze and
            start['jobs_sha256'] == sha(compact(jobs)) and
            [(entry['phase'], entry['case']) for entry in records] == order, 'different pass order')
    offset = 0
    for chunk in evidence['chunks']:
        count = chunk['count']
        batch = records[offset:offset + count]
        require(0 < count <= 12 and 0 < chunk['lock_s'] < 300 and chunk['offset'] == offset and
                chunk['freeze'] == freeze and chunk['commit'] == start['commit'] and len(batch) == count and
                all(entry['phase'] == chunk['phase'] for entry in batch) and
                sha(b''.join(map(compact, batch))) == chunk['receipts_sha256'], 'unsealed or oversized acquisition')
        offset += count
    require(offset == len(records), 'unlogged calls')
    previous = 0
    for entry in records:
        require(previous < entry['start_ns'] < entry['end_ns'] and entry['rc'] == 0 and not entry['failed'] and
                entry['device'] == DEVICE and entry['command_sha256'] ==
                sha(jobs['jobs'][entry['case']]['command'].encode()), 'different or failed invocation')
        previous = entry['end_ns']
    elapsed = [chunk['lock_s'] for chunk in evidence['chunks']]
    return dict(records=len(records), chunks=len(elapsed), total_s=sum(elapsed), median_s=median(elapsed),
                maximum_s=max(elapsed))


def interrupted(records, stop):
    require(stop['mode'] == 'gate' and stop['sealed'] == 216 and stop['timed_calls'] == 0 and
            len(stop['unsealed']) == 12, 'not the E33 untimed interruption')
    for index, previous in enumerate(stop['unsealed'], start=stop['sealed']):
        resumed = records[index]
        require(previous.keys() == resumed.keys() and not previous['pairs'] and previous['phase'] == 'gate' and
                all(previous[key] == resumed[key] for key in previous.keys() - {'start_ns', 'end_ns'}) and
                previous['start_ns'] < previous['end_ns'] < resumed['start_ns'], 'changed repeated gate')


def check():
    git('merge-base', '--is-ancestor', ADMISSION, admission.PEER)
    git('merge-base', '--is-ancestor', FREEZE, 'origin/pt/codex-add11')
    prices, record = verified(PRICES, FREEZE), parse(verified(RECORD, FREEZE))
    document = parse(prices)
    forecast.validate(document)
    require(record['predicted_delta']['sha256'] == sha(prices) and record['measured_delta'] is None,
            'GF forecast changed')
    for name, expected in document['hashes'].items():
        require(sha(replay.blob(ADMISSION, 'GF', name)) == expected, 'GF registration changed')
    jobs = parse(replay.blob(ADMISSION, 'GF', 'jobs.json'))
    gate, interruption = [replay.blob(ADMISSION, 'GF', name) for name in ('gate.json', 'interruption.json')]
    evidence, stop = parse(gate), parse(interruption)
    require(jobs['bound_map_sha256'] == document['bound_map_sha256'] and
            document['peer'] == stop['commit'] == evidence['start']['commit'] and
            stop['jobs_sha256'] == document['hashes']['jobs.json'], 'different binding')
    proof = chunks(evidence, jobs)
    interrupted(evidence['records'], stop)
    gates = {}
    for entry in evidence['records']:
        case, patterns = entry['case'], entry['gates']
        require(not entry['pairs'] and patterns.keys() == set('STU') and patterns['S'] == patterns['U'] and
                patterns['S'][0] == patterns['T'][0] and all(len(values) == 4 and all(code == 8 for code, _ in values)
                for values in patterns.values()) and jobs['jobs'][case]['packets_sha256'] ==
                document['rows'][case]['packets_sha256'], 'GF failed gate or drift')
        gates[case] = patterns
    require(len(gates) == 229 and gates.keys() == document['rows'].keys(), 'different GF roster')
    proof.update(pin=ADMISSION, sha256=sha(gate), interruption_sha256=sha(interruption),
                 checked_untimed_repeats=len(stop['unsealed']), patterns=len(gates) * 12)
    return proof, gates, jobs, document, record


if __name__ == '__main__':
    print(check()[0])
