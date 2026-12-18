"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.receipts. Public W gates and evaluator release only."""

import re

from cpu11 import acquisition, exposure, heldout, supply, venue, wire, witness
from cpu11.qualification import BURST, digest, sealed, stamp
from graph_origami.evidence import encode, git, parse, require, sha
from perfwave9.panel import compact


B30 = 'ce07ae851924bbc8139e614822b1ea5253e23271'
B31 = 'fb9c84bc1b0bbfa2490d70a01e430bfa89ca448c'
B34 = 'd5bff977b4763ba897a4c351a1952ab75cd7ead5'
E94 = '43178fa8b1a81d7f394b64df036174b369b71aa2'
E95 = '40597fc501a688216d7776d98bb0cbb5cd96e835'
LEDGER = 'orchestration/ledger/ledger.jsonl'


def decode(case, proof, row, binding, phase):
    """Invert the W4f header projection. Check both transcript domains, the bindings and all slots."""
    original, reader = witness.headers(binding)
    header = row['header'].encode()
    require(row['id'] == case['id'] and row['phase'] == phase and header.startswith(reader), 'wrong W header or pass')
    lines = [original, header[len(reader):]]
    slots = () if phase == 'gate' else wire.slots(case, phase)
    for order, event, host in zip(slots, row['event_us'], row['enqueue_us'], strict=True):
        lines.append(b'SLOT %d %d %d ' % order + f'1 {event:.9f} {host:.9f}\n'.encode())
    output = b''.join([*lines, b'END\n'])
    diagnostic = wire.WARNING if row['stderr'] == 'two_signals' else b''
    view, raw_hash, reader_hash = witness.adapt(output, diagnostic, binding)
    require(raw_hash == row['raw_transcript'] and reader_hash == row['transcript'], 'W transcript drift')
    decoded = wire.receive(case, proof, phase, view, diagnostic)
    require(all(row[key] == value for key, value in decoded.items()), 'W decoded content drift')
    wire.replay(case, proof, decoded)
    return decoded, dict(tag=row['tag'], process=row['receipt_sha256'], raw=raw_hash, reader=reader_hash,
                         stdout=sha(output), stderr=sha(diagnostic), header=sha(header))


def prior_for(meta, prior, tip=None):
    """Only the last gate was submitted at a child of the instrument commit. No alias for timed jobs."""
    if prior['commit'] == B34:
        head = meta['prior']['submitted_from']
        require(re.fullmatch('[0-9a-f]{40}', head) and meta['prior'] == dict(prior, submitted_from=head),
                'different B34 freeze or submission')
        git('merge-base', '--is-ancestor', B34, head)
        git('merge-base', '--is-ancestor', head, tip)
        _, record, _ = sealed(head, 'graph/burst11/wh-timed.json')
        require(record['sha256'] == prior['sha256'] and venue.committed(head) <= stamp(meta['start']),
                'different or late timing command')
        return meta['prior']
    if meta['tag'] != 'wh-gate-04':
        return prior
    require(meta['job'] == '68905874' and prior['commit'] == acquisition.B29 and
            git('rev-parse', B30 + '^') == acquisition.B29, 'wrong fourth gate')
    files = [prior['prediction'], 'polymorphic-tensile/orchestration/ledger/frozen.json',
             'polymorphic-tensile/orchestration/slurm_worker.py', 'polymorphic-tensile/orchestration/bin/ptslurm',
             *(f'polymorphic-tensile/tools/burst11/{name}.py' for name in ('w', 'w_panel', 'w_bind', 'receipts'))]
    require(not git('diff', '--name-only', acquisition.B29, B30, '--', *files), 'changed B30 gate materials')
    return dict(prior, commit=B30)


def boundaries(rows, begin, end):
    for row in rows:
        require(begin <= stamp(row['start']) < stamp(row['end']) <= end and digest(row['receipt_sha256']),
                'overlap or missing process receipt')
        begin = stamp(row['end'])


def trace(source, frame, tip, kind, prior, earliest):
    git('merge-base', '--is-ancestor', prior['commit'], tip)
    git('merge-base', '--is-ancestor', tip, BURST)
    revisions = frame['submissions']
    keys = {prior['commit'], B30} if kind == 'gate' else {prior['commit']}
    phases = ('gate',) if kind == 'gate' else wire.EVENTS
    ids = source.plan['replicate']
    require(frame['schema'] == 'eval11/w-trace/1' and frame['panel'] == 'W' and frame['kind'] == kind and
            frame['plan_sha256'] == heldout.PLAN and frame['command_sha256'] == prior['sha256'] and
            frame['binding_sha256'] == source.plan['venue']['binding_sha256'] and revisions.keys() == keys and
            frame['publication'] == revisions[prior['commit']], 'W trace not bound to the submitted command')
    for pin, publication in revisions.items():
        require(publication['revision'] == pin and publication['branch'] == BURST and
                earliest <= venue.committed(pin) <= stamp(publication['pushed']), 'W submission chronology')
    records = frame['records']
    require(records.keys() == set(phases) and all([row['id'] for row in records[phase]] == ids for phase in phases),
            'incomplete or reordered W observations')
    batches = list(acquisition.chunks(ids, kind))
    chunks = frame['chunks']
    require([meta['tag'] for meta in chunks] == [tag for tag, _, _ in batches] and
            len({meta['job'] for meta in chunks}) == len(chunks), 'wrong W barrier order')
    ledger = supply.blob(tip, LEDGER).splitlines(keepends=True)
    jobs, receipts = {}, set()
    previous = earliest
    for (tag, argv, group), meta in zip(batches, chunks, strict=True):
        submitted = prior_for(meta, prior, tip)
        pair = exposure.ledger(tip, tag, submitted, source.commands['binding'], kind)
        raw = b''.join(line for line in ledger if tag.encode() in line and parse(line).get('tag') == tag)
        require(all(pair[key] == meta[key] for key in ('job', 'prior', 'cards', 'start', 'end')) and
                sha(raw) == meta['hashes'][LEDGER] and all(map(digest, meta['hashes'].values())), 'different W ledger')
        begin, end = stamp(meta['start']), stamp(meta['end'])
        require(max(previous, stamp(revisions[submitted['commit']]['pushed'])) <= begin < end <= stamp(venue.COMPLETION),
                'W chunk order or deadline')
        sample = [row for row in records[argv[-2]] if row['tag'] == tag]
        require([row['id'] for row in sample] == group, 'wrong W chunk membership')
        boundaries(sample, begin, end)
        receipts.update(row['receipt_sha256'] for row in sample)
        jobs[tag] = dict(pair, clocks=meta['clocks'], receipt_sha256=meta['hashes']['receipt.json'])
        previous = end
    require(len(receipts) == len(ids) * len(phases), 'reused process receipt')
    return jobs


def gates(source, frame, runner):
    decoded, processes = {}, {}
    for case, row in zip(source.plan['rows'], frame['records']['gate'], strict=True):
        key = case['id']
        decoded[key], processes[key] = decode(case, source.proofs[case['index']], row, source.commands['binding'], 'gate')
    jobs = [dict(meta, cases=group) for meta, (_, _, group) in zip(frame['chunks'],
            acquisition.chunks(source.plan['replicate'], 'gate'), strict=True)]
    require(runner['jobs'] == jobs and runner['processes'] == processes and runner['registration'] == heldout.E88 and
            sha(encode(decoded)) == runner['records_sha256'], 'different B31 process hashes or jobs')
    full = dict(runner, records=decoded)
    commitment = full.pop('audit_sha256')
    require(sha(encode(full)) == commitment, 'different reconstructed B31 audit')
    return decoded, sha(compact({key: item['header'] for key, item in processes.items()}))


def release(source):
    git('merge-base', '--is-ancestor', acquisition.E91, E94)
    git('merge-base', '--is-ancestor', E94, E95)
    git('merge-base', '--is-ancestor', E95, acquisition.EVAL)
    public = supply.blob(E94, 'graph/eval11/w-gate.json')
    runner = supply.blob(B31, 'graph/burst11/wh-gates.json')
    frame = parse(public)
    jobs = trace(source, frame, B31, 'gate', source.evidence['gate'], stamp(source.evidence['registered']))
    records, headers = gates(source, frame, parse(runner))
    record, prior, when = sealed(E95, 'graph/eval11/w-release.json')
    observed = parse(supply.blob(acquisition.E91, 'graph/eval11/w-forecast.json'))
    expected = dict(panel='W', decision='released', registration=observed['registration'], peers=observed['peers'],
                    forecast_sha256=source.evidence['witness']['sha256'], gate_revision=acquisition.B29,
                    gate_sha256=sha(public), gate_command_sha256=source.evidence['gate']['sha256'],
                    runner_gate_revision=B31, runner_gates_sha256=sha(runner), headers_sha256=headers,
                    plan_sha256=heldout.PLAN, jobs_sha256=heldout.JOBS, venue=source.plan['venue'], methods=heldout.METHODS,
                    primary=source.plan['primary'], secondary=source.plan['secondary'], repeat=source.plan['replicate'],
                    phases=list(wire.EVENTS), slots_per_process=len(wire.SLOTS), attempts=1, owner='codex-burst11')
    require(expected.items() <= record.items() and public == supply.blob(E95, 'graph/eval11/w-gate.json') and
            max(stamp(job['end']) for job in jobs.values()) <= venue.committed(E94) <= when <= venue.committed(E95),
            'wrong or premature evaluator release')
    require(all(sha(supply.blob(E95, f'tools/eval11/{name}.py')) == value for name, value in record['sources'].items()),
            'different evaluator method')
    return records, dict(release=prior, gate_jobs=jobs, gate_sha256=sha(public), runner_gates_sha256=sha(runner),
                         headers_sha256=headers)


def files(runner):
    additions = {f"jobs/{job['tag']}/receipt.json": job['hashes']['receipt.json'] for job in runner['jobs']}
    for key, process in runner['processes'].items():
        for stream in ('stdout', 'stderr'):
            additions[f"jobs/{process['tag']}/gate/{key}.{stream}"] = process[stream]
    return additions


def timing(source, admission):
    """Verify the only proposed timed command without opening any timed receipt."""
    git('merge-base', '--is-ancestor', B31, B34)
    git('merge-base', '--is-ancestor', B34, BURST)
    plan, prior, when = sealed(B34, 'graph/burst11/wh-timed.json')
    acquisition.schedule(source.plan, plan, 'timed')
    runner = parse(supply.blob(B31, 'graph/burst11/wh-gates.json'))
    require(plan['files'] == {**source.commands['files'], **files(runner)} and
            plan['worker_sha256'] == source.commands['worker_sha256'] and
            plan['gates_sha256'] == admission['runner_gates_sha256'] and
            plan['evaluator_gates_sha256'] == admission['gate_sha256'], 'different B34 kit or untimed gate')
    require(plan['forecast'] == dict(revision=acquisition.W3C, sha256=source.evidence['forecast']['sha256']) and
            plan['release'] == dict(revision=E95, sha256=admission['release']['sha256']) and
            venue.committed(E95) <= when <= venue.committed(B34) < stamp(venue.COMPLETION), 'B34 authority or chronology')
    return prior


if __name__ == '__main__':
    source = acquisition.preflight()
    rows, evidence = release(source)
    print('W untimed gates:', len(rows), 'release evidence:', sha(encode(evidence)))
    print('W timed command only:', timing(source, evidence)['sha256'])
