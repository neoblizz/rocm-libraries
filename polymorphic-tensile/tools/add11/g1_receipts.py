#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m add11.g1_receipts (E33 public GF admission, masked CPU)."""

from datetime import datetime, timedelta
import json
from statistics import median

from add11 import admission, forecast, replay
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact


FREEZE = '81712203437e1319906db9d205a858d599bb77f2'
ADMISSION = 'd5665843e91f5f1d93d780916453fc7dedd449bf'
RELEASE = '478ec00a2436bb8c16b480246028fa0f6bcb4389'
PRICES = ROOT / 'graph/add11/gf-prices.json'
RECORD = ROOT / 'graph/edits/codex-add11-gf-forecast.json'
DEVICE = ['gfx1201', '32', '70226015', '70226015', '2520000']


def chunks(evidence, jobs, freeze=None, *, resume_at=None, repeat_epoch=None):
    phases = ['first', 'repeat'] if freeze else ['gate']
    order = [(phase, case) for phase in phases for case in jobs['replicate']]
    return check_order(evidence, jobs, freeze, order, resume_at=resume_at, repeat_epoch=repeat_epoch)


def check_order(evidence, jobs, freeze, order, *, resume_at, repeat_epoch):
    records, start = evidence['records'], evidence['start']
    require(start['mode'] == ('measure' if freeze else 'gate') and start['freeze'] == freeze and
            start['jobs_sha256'] == sha(compact(jobs)) and
            [(entry['phase'], entry['case']) for entry in records] == order, 'different pass order')
    pin = start['commit']
    require((resume_at is None) == ('continuation' not in evidence), 'unbound GF continuation')
    switches = {}
    if resume_at is not None:
        require(freeze and 0 < resume_at < len(jobs['replicate']) and evidence['continuation']['commit'] != pin,
                'not a GF continuation boundary')
        switches[resume_at] = evidence['continuation']['commit']
    if repeat_epoch is not None:
        index, revision = repeat_epoch
        require(resume_at is not None and len(jobs['replicate']) < index < len(records) and
                revision != pin and revision not in switches.values(), 'not a repeat continuation')
        switches[index] = revision
    require(switches.keys() <= {chunk['offset'] for chunk in evidence['chunks']}, 'not a GF continuation boundary')
    offset = 0
    for chunk in evidence['chunks']:
        pin = switches.get(offset, pin)
        count = chunk['count']
        batch = records[offset:offset + count]
        require(0 < count <= 12 and 0 < chunk['lock_s'] < 300 and chunk['offset'] == offset and
                chunk['freeze'] == freeze and chunk['commit'] == pin and len(batch) == count and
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


def ledger_digest(chunks):
    """Recreate PTQ's ordinary JSON with time appended last."""
    ledger = bytearray()
    for chunk in chunks:
        stamped = parse(compact(chunk))
        stamped['time'] = stamped.pop('time')
        ledger.extend((json.dumps(stamped) + '\n').encode())
    return sha(ledger)


def prefix(evidence, stop):
    sealed = stop['sealed']
    records = evidence['records']
    chunks = [chunk for chunk in evidence['chunks'] if chunk['offset'] < sealed]
    original = records[:sealed] + (stop['unsealed'] if stop['mode'] == 'gate' else [])
    require(0 < sealed < len(records) and sum(chunk['count'] for chunk in chunks) == sealed and
            sha(b''.join(map(compact, original))) == stop['receipts_sha256'], 'GF receipt prefix drift')
    require(ledger_digest(chunks) == stop['ledger_sha256'], 'GF PTQ prefix drift')
    return len(chunks)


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
    proof['sealed_chunks_before_interruption'] = prefix(evidence, stop)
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


def released():
    git('merge-base', '--is-ancestor', RELEASE, admission.PEER)
    proof, gates, jobs, document, record = check()
    raw = replay.blob(RELEASE, 'GF', 'release.json')
    receipt = parse(raw)
    peer = receipt['peers']['codex-add11']
    registration = receipt['registration']
    digest = sha(verified(PRICES, FREEZE))
    registered = datetime.fromisoformat(registration['pushed'])
    deadline = datetime.fromisoformat(document['deadline'])
    published = datetime.fromisoformat(peer['pushed'])
    require(peer['revision'] == FREEZE and peer['sha256'] == digest and
            datetime.fromisoformat(registration['committed']) + timedelta(minutes=45) == deadline and
            registered <= datetime.fromisoformat(peer['committed']) <= published <= deadline and
            published <= datetime.fromisoformat(peer['verified_at']), 'GF deadline or forecast drift')
    require(receipt['panel'] == document['cohort'] == 'GF' and receipt['gate_sha256'] == proof['sha256'] and
            receipt['replicate'] == jobs['replicate'] and registration['revision'] == document['plan'] and
            registration['bound_arms_sha256'] == document['bound_map_sha256'] and
            all(document[key] == receipt[key] for key in ('components_sha256', 'primary', 'hashes', 'methods',
                                                         'plan_sha256', 'packets_sha256')) and
            receipt['components_sha256'] == sha(verified(PRICES.with_name('gf-components.jsonl'), FREEZE)),
            'changed GF release')
    prices = {case: dict(zip(document['methods'], item['delta_pct'][forecast.EDIT]['edit'], strict=True))
              for case, item in document['rows'].items()}
    require(len(prices) == 229 and prices == receipt['rows'], 'different transmitted prices')
    proof.update(release=RELEASE, receipt_sha256=sha(raw), registration=registration['pushed'],
                 publication=peer['pushed'], seconds_to_push=(published - registered).total_seconds())
    return proof, receipt, gates, jobs, document, record


if __name__ == '__main__':
    print(released()[0])
