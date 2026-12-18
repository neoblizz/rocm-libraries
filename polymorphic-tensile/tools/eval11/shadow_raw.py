#!/usr/bin/env python3
"""Usage: masked PYTHONPATH=tools python3 -B -m eval11.shadow_raw [--write]. Offline W gates only."""

import argparse
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import runpy
from statistics import median
from tempfile import TemporaryDirectory

from eval10.release import origin_push
from eval10.timed import REGISTRY, blob
from eval11 import release, shadow, shadow_forecast, shadow_plan
from eval11.registry import path
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save


B29 = '2da70e82ab04e7e8a38d0da70d342dda26980b2d'
B30 = 'ce07ae851924bbc8139e614822b1ea5253e23271'
GATE = path('W', 'gate.json')
PHASES = {'gate': ('gate',), 'timed': tuple(shadow_plan.EVENTS)}
CHUNK = 24


@contextmanager
def readers():
    """Use the pinned Slurm ledger and process parsers, not a live runner checkout."""
    with TemporaryDirectory(dir=ROOT) as temporary:
        for name in ('orchestration/slurm_worker.py', 'tools/burst11/receipts.py'):
            target = Path(temporary) / name
            target.parent.mkdir(parents=True)
            target.write_bytes(blob(B29, 'polymorphic-tensile/' + name))
        readers = runpy.run_path(str(target))
        yield readers['checked_job'], readers['receipt']


def stamp(text):
    instant = datetime.fromisoformat(text)
    require(instant.tzinfo is not None, 'missing W time zone')
    return instant.timestamp()


def schedule(kind, cases):
    require(len(cases) == len(set(cases)) == shadow.SIZE, 'wrong W order or size')
    for phase in PHASES[kind]:
        for start in range(0, shadow.SIZE, CHUNK):
            number = f'{start // CHUNK + 1:02d}'
            yield f'wh-{phase}-{number}', ['python3', '-B', '../../stage/w_panel.py', phase, number], start


def command(kind, pin, frame, digest, jobs):
    source = f'polymorphic-tensile/graph/burst11/wh-{kind}.json'
    git('merge-base', '--is-ancestor', B29, pin)
    git('merge-base', '--is-ancestor', pin, shadow_plan.BURST)
    raw = blob(pin, source)
    plan = parse(raw)
    cases = [case['id'] for case in frame['rows']]
    wanted = {tag: argv for tag, argv, _ in schedule(kind, cases)}
    require(sha(raw) == parse(blob(pin, REGISTRY))[source]['sha256'] and plan['commands'] == wanted
            and plan['kind'] == kind and plan['ordinals'] == ['0'] and plan['cases'] == cases
            and plan['deadline'] == shadow_plan.COMPLETION and plan['binding'] == frame['venue']['binding']
            and plan['qualification'] == frame['venue'] and plan['registration'] == shadow_forecast.REGISTRATION
            and plan['plan_sha256'] == digest and plan['jobs_sha256'] == shadow_plan.JOBS == sha(compact(jobs)),
            'unexpected W command or binding')
    gate = parse(blob(B29, 'polymorphic-tensile/graph/burst11/wh-gate.json'))
    require(plan['worker_sha256'] == sha(blob(B29, 'polymorphic-tensile/orchestration/slurm_worker.py'))
            and gate['files'].items() <= plan['files'].items() and plan['files']['stage/w-jobs.json'] == shadow_plan.JOBS
            and all(plan['files'][f'stage/{name}'] == sha(blob(B29, f'polymorphic-tensile/tools/burst11/{name}'))
                    for name in ('w.py', 'w_panel.py'))
            and all(plan['files']['w-images/' + job['image'] + '.hsaco'] == job['image'] for job in jobs),
            'different W stage or image')
    return plan, sha(raw)


def adapt(stdout, binding):
    """W4f reader view: require the literal B23 HIP 0 DEVICE line before changing just its fallback name."""
    card = binding['devices']['0']
    prefix = f"DEVICE gfx1201 32 {card['runtime']} {card['driver']} {binding['max_mhz'] * 1000} "
    original = (prefix + card['reported_product'] + '\n').encode()
    require(stdout.startswith(original) and card['reported_product'] == 'AMD Radeon Graphics'
            and card['product'] == 'AMD Radeon RX 9070 XT', 'W raw device drift')
    return (prefix + card['product'] + '\n').encode() + stdout[len(original):]


def proof_map(frame, jobs):
    raw = shadow.peer('paths.jsonl')
    require(sha(raw) == frame['paths_sha256'], 'W proof source changed')
    proofs = {item['index']: item for item in map(parse, raw.splitlines())}
    chosen = {case['index']: proofs[case['index']] for case in frame['rows']}
    require(sha(compact(chosen)) == frame['proofs_sha256'] and
            [shadow.wire().job(case, chosen[case['index']]) for case in frame['rows']] == jobs, 'wrong W jobs')
    return chosen


def clocks(samples):
    summary = {'samples': len(samples)}
    for key in ('sclk_mhz', 'mclk_mhz'):
        values = [sample[key] for sample in samples if key in sample]
        if values:
            summary[key] = dict(n=len(values), minimum=min(values), median=median(values), maximum=max(values))
    return summary


def batch(directory, receipt, meta, phase, start, inputs):
    frame, jobs, proofs = inputs
    previous = stamp(meta['start'])
    processes, samples, records = set(), [], []
    for index in range(start, start + CHUNK):
        case, job = frame['rows'][index], jobs[index]
        key = case['id']
        report, digest = receipt(directory, key, phase, job['stdin'][phase].encode(), [])
        require(previous <= stamp(report['start']) < stamp(report['end']) <= stamp(meta['end'])
                and report['pid'] not in processes, 'W missing barrier or reused process')
        processes.add(report['pid'])
        previous = stamp(report['end'])
        folder = directory / phase
        raw = {extension: (folder / (key + '.' + extension)).read_bytes() for extension in ('clocks', 'stdout', 'stderr')}
        require(report['files'] == {key + '.' + name: sha(data) for name, data in raw.items()}, 'W file drift')
        samples.extend(map(parse, raw['clocks'].splitlines()))
        view = adapt(raw['stdout'], frame['venue']['binding'])
        proof = proofs[case['index']]
        row = shadow.wire().receive(case, proof, phase, view, raw['stderr'])
        shadow.wire().replay(case, proof, row)
        records.append(dict(row, raw_transcript=sha(raw['stdout'] + b'\nSTDERR\n' + raw['stderr']),
                            receipt_sha256=digest, start=report['start'], end=report['end'], tag=meta['tag']))
    meta['clocks'] = clocks(samples)
    return records


def submission(meta, kind, pin, seal, witnesses, saved):
    """ptslurm records the pushed submission HEAD; the original frozen instrument must survive byte-for-byte."""
    prior = meta['prior']
    revision = prior['commit']
    source = f'polymorphic-tensile/graph/burst11/wh-{kind}.json'
    require(prior['prediction'] == source and prior['sha256'] == seal, 'different W command')
    last_gate = (kind, pin, meta['tag'], meta['job']) == ('gate', B29, 'wh-gate-04', '68905874')
    require(revision == (B30 if last_gate else pin), 'unregistered W submission revision')
    if revision not in witnesses:
        require(last_gate and git('rev-parse', B30 + '^') == B29, 'not the B30 fourth gate')
        files = (source, REGISTRY, 'polymorphic-tensile/orchestration/slurm_worker.py',
                 'polymorphic-tensile/orchestration/bin/ptslurm', *(f'polymorphic-tensile/tools/burst11/{name}.py'
                 for name in ('w', 'w_panel', 'receipts', 'w_bind')))
        require(all(blob(pin, name) == blob(revision, name) for name in files), 'W instrument changed')
        witnesses[revision] = saved[revision] if saved is not None else origin_push(shadow_plan.BURST, revision)
    witness = witnesses[revision]
    require(witness['revision'] == revision and witness['branch'] == shadow_plan.BURST and
            release.chronology(witness)[1].timestamp() <= stamp(meta['start']), 'W submission not pushed before job')


def collect(kind, publication, saved=None):
    pin = publication['revision']
    require(publication['branch'] == shadow_plan.BURST and (kind != 'gate' or pin == B29), 'W publisher')
    previous = release.chronology(publication)[1].timestamp()
    frame, digest, jobs = shadow_forecast.inputs()
    plan, seal = command(kind, pin, frame, digest, jobs)
    inputs = frame, jobs, proof_map(frame, jobs)
    witnesses = {pin: publication}
    chunks, records = [], {phase: [] for phase in PHASES[kind]}
    with readers() as (checked_job, receipt):
        for tag, argv, start in schedule(kind, plan['cases']):
            directory, frozen, meta = checked_job(tag)
            submission(meta, kind, pin, seal, witnesses, saved)
            require(frozen == plan and previous <= stamp(meta['start']) < stamp(meta['end']) <= stamp(plan['deadline']),
                    'W late, reordered or differently frozen job')
            previous = stamp(meta['end'])
            phase = argv[-2]
            records[phase].extend(batch(directory, receipt, meta, phase, start, inputs))
            chunks.append(meta)
    require(len({item['job'] for item in chunks}) == len(chunks) and
            all([row['id'] for row in rows] == plan['cases'] for rows in records.values()), 'missing or reused W job')
    return dict(schema='eval11/w-trace/1', panel='W', kind=kind, publication=publication, submissions=witnesses,
                command_sha256=seal,
                plan_sha256=digest, binding_sha256=frame['venue']['binding_sha256'], chunks=chunks, records=records)


def gate(write=False):
    observe = shadow_forecast.check()
    previous = {} if write else parse(verified(GATE, 'HEAD'))
    publication = origin_push(shadow_plan.BURST, B29) if write else previous['publication']
    require(release.chronology(observe['registration'])[1] <= release.chronology(publication)[1], 'gate before E88')
    result = collect('gate', publication, previous.get('submissions'))
    raw = compact(result)
    require(len(raw) < 5_000_000 and all(not row['event_us'] and not row['enqueue_us'] for row in
            result['records']['gate']), 'W admission must be untimed')
    save(GATE, raw, write)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    evidence = gate(parser.parse_args().write)
    print('W gates', [chunk['job'] for chunk in evidence['chunks']], len(evidence['records']['gate']), sha(compact(evidence)))
