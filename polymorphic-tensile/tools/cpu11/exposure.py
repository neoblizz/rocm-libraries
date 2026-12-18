"""Usage: from cpu11.exposure import audit. Replay public W2a/D25c exposure audits after sealing."""

import math

from cpu11 import contrast, forecast, qualification, resolution, supply, w2, w2_replay, wire, witness
from cpu11.qualification import digest, stamp
from graph_origami.evidence import encode, git, parse, require, sha, verified


B7 = 'b88b63c2650478102e841c4e3697d560cac404bc'


def scale():
    """Compare predictions alone to W1's minimum observable shift, not to the qualification criteria."""
    prices = list(map(parse, verified(forecast.PRICES, w2.FREEZE).splitlines()))
    require([row['id'] for row in prices] == list(resolution.IDS), 'not the exposed forecast')
    above = {}
    for pair in wire.PAIRS:
        above[pair] = {method: [row['id'] for row in prices
                                if abs(row['contrasts'][pair]['log_ratio'][method]) > contrast.BETWEEN]
                       for method in ('zero', *forecast.METHODS)}
    return dict(minimum_between_log=contrast.BETWEEN, above=above,
                interpretation='If measured exactly as predicted. Not a resolution count, filter or E56 condition.')


def ledger(pin, tag, prior, binding, kind):
    lines = supply.blob(pin, 'orchestration/ledger/ledger.jsonl').splitlines()
    records = [parse(line) for line in lines if ('"' + tag + '"').encode() in line]
    start, end = [record for record in records if record.get('tag') == tag]
    require(all(prior.items() <= record.items() and record['binding'] == binding and record['gpu'] == '0'
                and record['transport'] == 'slurm' for record in (start, end))
            and all(start[key] == end[key] for key in ('job', 'started', 'meta'))
            and start['kind'] == kind + '-start' and end['kind'] == kind + '-exit' and end['returncode'] == 0,
            'different job, device or command seal')
    begin, finish = stamp(start['time']), stamp(end['time'])
    require(int(git('show', '-s', '--format=%ct', prior['commit'])) <= stamp(start['started']) <= begin
            < finish <= begin + 600, 'invalid public job chronology')
    return dict(job=start['job'], start=start['time'], end=end['time'], cards=start['meta'],
                prior=prior, ledger_pair_sha256=sha(encode([start, end])))


def historical():
    public, plans = w2_replay.gate()
    priors = {}
    for kind, pin in [('gate', B7), ('timed', w2_replay.B8)]:
        tag = 'w-' + kind
        plan, priors[tag], _ = qualification.sealed(pin, 'graph/burst11/' + tag + '.json')
        require(plan == plans[kind], 'changed W2a plan')
    return dict(priors=priors, binding=plans['timed']['binding'], device=public['device'],
                gate=public['transcripts']['gate'])


def job(proof, prior, card, phases, earliest):
    start, end = map(stamp, (proof['start'], proof['end']))
    committed = int(git('show', '-s', '--format=%ct', prior['commit']))
    require(proof['prior'] == prior and max(earliest, committed) <= start < end <= start + 600,
            'wrong freeze, chronology or job boundary')
    physical = proof['cards'][card['smi']]
    require(all(physical[key] == card[key] for key in ('sku', 'power_cap_w')) and
            all(physical[key] > 0 for key in ('sclk_mhz', 'mclk_mhz')), 'different card or missing telemetry')
    receipts = proof['hashes']
    require(all(digest(receipts[key]) for key in ('receipt.json', 'preflight.json',
                                                 'orchestration/ledger/ledger.jsonl', 'bus', 'use', 'pids')),
            'missing Q1 receipt')
    expected = {phase + '/' + key for phase in phases for key in resolution.IDS}
    processes = proof['processes']
    require(processes.keys() == expected and len(set(processes.values())) == len(expected)
            and all(map(digest, processes.values())), 'incomplete or reused process receipt')
    return end


def panel(score):
    for phase, sample in zip(wire.EVENTS, score['passes'], strict=True):
        require(sample.keys() == set(resolution.IDS), 'incomplete exposed controls')
        for key, row in sample.items():
            require(row['id'] == key and row['phase'] == phase and row['repeat_count'] == 12 and
                    row['deltas'].keys() == set(wire.PAIRS), 'wrong body, pass, blocks or contrasts')
            for pair, delta in row['deltas'].items():
                floor = max(row['noise_sd'], row['null_median_abs'], *(row['mirror'][arm] for arm in pair.split('/')))
                require(math.isfinite(delta['log_ratio']) and math.isfinite(floor) and 0 <= floor == delta['floor'],
                        'invalid ratio or within-body floor')
    replayed = contrast.panel(*score['passes'])
    require(all(score[key] == value for key, value in replayed.items()), 'control panel does not reproduce')
    return replayed


def audit(receipt, commands):
    """Never apply the qualification limits to the earlier descriptive exposure."""
    prospective = 'd25' in commands
    prefix = 'd25-' if prospective else 'w-'
    card = commands['binding']['devices']['0']
    gate, timed = receipt['gate'], receipt['run']
    require(gate['tag'] == prefix + 'gate' and timed['tag'] == prefix + 'timed' and gate['job'] != timed['job'],
            'wrong gate or event job')
    barrier = job(gate, commands['priors'][gate['tag']], card, ['gate'], 0)
    end = job(timed, commands['priors'][timed['tag']], card, wire.EVENTS, barrier)
    score = receipt['score']
    require(sha(encode(score)) == receipt['score_sha256'] and score['device'] == commands['device']
            and score['freeze'] == w2.FREEZE, 'unbound control score')
    streams = score['transcripts']
    require(streams.keys() == {'gate', *wire.EVENTS} and streams['gate'] == commands['gate'] and all(
            hashes.keys() == set(resolution.IDS) and all(map(digest, hashes.values())) for hashes in streams.values()),
            'wrong gate, case or transcript')
    if 'd25d' in commands:
        require(gate == commands['gate_proof'], 'changed pre-trial gate evidence')
        original, canonical = witness.headers(commands['binding'])
        record = score['d25d']
        views = record['reader_transcripts']
        require(record['reported_header'] == original.decode() and record['reader_header'] == canonical.decode()
                and record['binding_sha256'] == sha(encode(commands['binding'])) and views.keys() == streams.keys(),
                'wrong D25d product or binding')
        for phase, hashes in streams.items():
            require(views[phase].keys() == hashes.keys() and all(
                digest(view) and (view == hashes[key]) == (original == canonical) for key, view in views[phase].items()),
                'missing or mislabeled reader hashes')
        require(views['gate'] == commands['reader_gate'], 'different canonical gate')
    result = panel(score)
    if prospective:
        require(end <= stamp(commands['d25']['rule']['deadline']), 'late trial')
        decision = resolution.criterion(*score['passes'])
        require(decision == receipt['decision'], 'E56 does not reproduce')
        result['decision'] = decision
    else:
        require('decision' not in receipt, 'pre-D25 job cannot qualify W')
    return result


def recorded(pin, receipt, commands):
    """Cross-check the runner's two job envelopes against the public ptq pairs at disclosure."""
    result = audit(receipt, commands)
    jobs = {}
    for name, kind in [('gate', 'gate'), ('run', 'timed')]:
        proof = receipt[name]
        record = ledger(pin, proof['tag'], proof['prior'], commands['binding'], kind)
        require(all(record[key] == proof[key] for key in ('job', 'start', 'end', 'cards', 'prior')),
                'different public job receipt')
        jobs[name] = record
    return result, jobs
