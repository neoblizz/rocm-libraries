#!/usr/bin/env python3
"""Usage: from eval11.shadow_trace import validate. Replay complete E95 traces without the private filesystem."""

from eval10.timed import blob
from eval11 import release, shadow, shadow_forecast, shadow_plan, shadow_raw, shadow_release
from gfx1201_axis.worker import WARNING
from graph_origami.evidence import encode, git, parse, require, sha, verified
from perfwave9.panel import compact


B34 = 'd5bff977b4763ba897a4c351a1952ab75cd7ead5'
COMMAND = '3db8db431afbcdac9cbf7233ef8b12f969c54c50d7b2ae64269fcbf16bd0b397'


def authorization(plan, seal, pin, receipt, release_pin):
    peer = receipt['peers'][shadow_forecast.OWNER]
    require(pin == B34 and seal == COMMAND and plan['release'] == dict(revision=release_pin, sha256=sha(compact(receipt)))
            and plan['forecast'] == dict(revision=peer['revision'], sha256=peer['sha256'])
            and plan['gates_sha256'] == receipt['runner_gates_sha256']
            and plan['evaluator_gates_sha256'] == receipt['gate_sha256'], 'not the W3c/E95/B34 freeze chain')
    files = parse(blob(shadow_raw.B29, 'polymorphic-tensile/graph/burst11/wh-gate.json'))['files']
    gate = parse(blob(shadow_release.B31, 'polymorphic-tensile/graph/burst11/wh-gates.json'))
    for job in gate['jobs']:
        files[f"jobs/{job['tag']}/receipt.json"] = job['hashes']['receipt.json']
    for key, record in gate['processes'].items():
        for ext in ('stdout', 'stderr'):
            files[f"jobs/{record['tag']}/gate/{key}.{ext}"] = record[ext]
    require(plan['files'] == files, 'B34 command omits or replaces a gate file')


def transport(records):
    return sha(encode([[phase, row['id'], row['raw_transcript']]
                       for phase in shadow_plan.EVENTS for row in records[phase]]))


def custody(trace):
    heads = trace['submitted_from']
    require(heads.keys() == {chunk['prior']['submitted_from'] for chunk in trace['chunks']}, 'unobserved submission')
    for revision, publication in heads.items():
        git('merge-base', '--is-ancestor', B34, revision)
        git('merge-base', '--is-ancestor', revision, shadow_plan.BURST)
        starts = [shadow_raw.stamp(chunk['start']) for chunk in trace['chunks']
                  if chunk['prior']['submitted_from'] == revision]
        require(publication['revision'] == revision and publication['branch'] == shadow_plan.BURST
                and release.chronology(publication)[1].timestamp() <= min(starts), 'late W submission')
    proof = trace['transport']
    pin = proof['revision']
    git('merge-base', '--is-ancestor', B34, pin)
    git('merge-base', '--is-ancestor', pin, shadow_plan.BURST)
    require(proof['branch'] == shadow_plan.BURST and proof['sha256'] == transport(trace['records'])
            and proof['sha256'].encode() in blob(pin, 'polymorphic-tensile/notes/codex-burst11.md')
            and release.chronology(proof)[1].timestamp() >= shadow_raw.stamp(trace['chunks'][-1]['end']),
            'W transport not sealed by the runner')


def process(case, proof, row, gate, binding, wire):
    require(row['header'] == gate['header'] and row['packets'] == gate['packets'] and row['gates'] == gate['gates']
            and row['image'] == gate['image'] and row['uid'] == gate['uid'] == case['uid'], 'W gate fingerprint change')
    wire.replay(case, proof, row)
    card = binding['devices']['0']
    prefix = f"DEVICE gfx1201 32 {card['runtime']} {card['driver']} {binding['max_mhz'] * 1000} "
    device, tail = row['header'].split('\n', 1)
    require(device == prefix + card['product'], 'wrong W reader device')
    parts = [prefix + card['reported_product'] + '\n', tail]
    for slot, event, host in zip(wire.slots(case, row['phase']), row['event_us'], row['enqueue_us'], strict=True):
        parts.append('SLOT %d %d %d ' % slot + f'1 {event:.9f} {host:.9f}\n')
    diagnostic = WARNING if row['stderr'] == 'two_signals' else b''
    raw = (''.join(parts) + 'END\n').encode()
    require(row['raw_transcript'] == sha(raw + b'\nSTDERR\n' + diagnostic), 'W raw transcript drift')


def windows(chunks, ordered, publication, deadline):
    require(len(chunks) == len(ordered) == 8 and len({chunk['job'] for chunk in chunks}) == 8,
            'W must have eight distinct jobs')
    previous = release.chronology(publication)[1].timestamp()
    limit = shadow_raw.stamp(deadline)
    durations = []
    for chunk, (tag, _, _) in zip(chunks, ordered, strict=True):
        start, end = shadow_raw.stamp(chunk['start']), shadow_raw.stamp(chunk['end'])
        require(chunk['tag'] == tag and previous <= start < end <= limit and end - start <= 600,
                'W late or overlapping job')
        durations.append(end - start)
        previous = end
    wall = previous - shadow_raw.stamp(chunks[0]['start'])
    return dict(span_s=wall, suite_s=sum(durations), inter_job_gaps_s=wall - sum(durations),
                first_s=sum(durations[:4]), repeat_s=sum(durations[4:]), idle_pct=None,
                telemetry='Slurm admission idle; clock samples, not a continuous utilization trace')


def order(rows, cases, tag, start, end, phase):
    require(len(rows) == len(cases) == shadow_raw.CHUNK, 'W incomplete batch')
    previous = shadow_raw.stamp(start)
    for row, case in zip(rows, cases, strict=True):
        require((row['id'], row['phase'], row['tag']) == (case['id'], phase, tag) and
                previous <= shadow_raw.stamp(row['start']) < shadow_raw.stamp(row['end']) <= shadow_raw.stamp(end)
                and len(row['event_us']) == len(row['enqueue_us']) == 144, 'wrong W process, order or slots')
        previous = shadow_raw.stamp(row['end'])


def validate(trace, receipt, release_pin):
    frame, digest, jobs = shadow_forecast.inputs()
    publication = trace['publication']
    pin = publication['revision']
    plan, seal = shadow_raw.command('timed', pin, frame, digest, jobs)
    authorization(plan, seal, pin, receipt, release_pin)
    gate = parse(verified(shadow_raw.GATE, release_pin))
    require(trace['kind'] == 'timed' and trace['panel'] == 'W' and trace['command_sha256'] == seal
            and trace['plan_sha256'] == receipt['plan_sha256'] == digest and trace['submissions'] == {pin: publication}
            and trace['binding_sha256'] == gate['binding_sha256'] == receipt['venue']['binding_sha256']
            and publication['branch'] == shadow_plan.BURST and receipt['gate_sha256'] == sha(compact(gate)),
            'W trace, command or gate mismatch')
    records = trace['records']
    require(records.keys() == shadow_plan.EVENTS.keys() and all(len(rows) == shadow.SIZE for rows in records.values()),
            'W requires two full passes')
    schedule = list(shadow_raw.schedule('timed', plan['cases']))
    times = windows(trace['chunks'], schedule, publication, plan['deadline'])
    custody(trace)
    proofs = shadow_raw.proof_map(frame, jobs)
    wire = shadow.wire()
    for chunk, (tag, argv, start) in zip(trace['chunks'], schedule, strict=True):
        shadow_raw.submission(chunk, 'timed', pin, seal, trace['submissions'], None)
        selection = slice(start, start + shadow_raw.CHUNK)
        phase = argv[-2]
        rows = records[phase][selection]
        cases = frame['rows'][selection]
        order(rows, cases, tag, chunk['start'], chunk['end'], phase)
        for case, row, blind in zip(cases, rows, gate['records']['gate'][selection], strict=True):
            process(case, proofs[case['index']], row, blind, plan['binding'], wire)
    return times
