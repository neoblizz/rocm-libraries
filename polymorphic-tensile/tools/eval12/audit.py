#!/usr/bin/env python3
"""Usage: masked python3 -B -m eval12.audit seal|reveal PANEL RUN_DIR. Push the seal before reveal."""

import argparse
from pathlib import Path
import runpy

from eval10 import audit, gate, report
from eval10.release import origin_push
from eval11 import audit as prior
from eval11.release import chronology
from eval12 import forecast, pool, release, timed
from eval12.history import path
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9 import trace
from perfwave9.panel import compact, save
from perfwave9.worker import PTQ


def validate(group, evidence):
    start, end = evidence['start'], evidence['end']
    trace.metadata([start['before'], end['after']])
    publication, seal, pin = start['publication'], start['seal'], start['commit']
    gpus = pool.timed_lanes(group)
    require(start['mode'] == group and start['lane'] == group.lower() and start['gpus'] == gpus and
            start['initial'] == end['codes'] == [0] * len(gpus) and publication['branch'] == seal['branch'] == pool.branch(group) and
            pin == publication['revision'] and start['committed'] == publication['committed'] ==
            git('log', '-1', '--no-walk', '--format=%cI', pin), 'incomplete pool run')
    git('merge-base', '--is-ancestor', seal['revision'], pin)
    record = release.check(group, pin)
    require(verified(path(group, 'release.json'), seal['revision']) == compact(record) and
            sha(compact(record)) == start['freeze'] and record['jobs_sha256'] == start['jobs_sha256'] and
            record['prices_sha256'] == start['prices'] and len(record['rows']) == start['jobs'], 'changed freeze')
    blind = parse(verified(path(group, 'gate.json'), pin))
    require(evidence['device'] == blind['device'], 'different device or runtime')
    report.check_gates(evidence, blind)
    windows = evidence['windows']
    require(windows['first_batch_bracket'] == audit.chronology(publication, windows, evidence['batches']) and
            windows['clock_bracket_s'][0] >= chronology(seal)[1].timestamp() + 60 and
            trace.stamp(start['started']) > chronology(seal)[1].timestamp(), 'D13 clock margin')
    return record


def collect(group, folder):
    start, end = [gate.read(folder / (name + '.json')) for name in ('start', 'end')]
    config = timed.config_for(group, gate.read(path(group, 'jobs.json')))
    entries = trace.ledger(folder, start, path(group, 'release.json'), 'eval12-' + group)
    gpus = pool.timed_lanes(group)
    proof, counts = gate.transcripts(folder, config['jobs'], config['replicate'], timed=True, gpus=gpus)
    windows = trace.windows(folder, start, end, counts)
    windows['after_barrier_s'] = audit.barriers(folder, proof['batches'], entries, gpus=gpus)
    windows['first_batch_bracket'] = audit.chronology(start['publication'], windows, proof['batches'])
    windows['ptq'] = runpy.run_path(str(PTQ))['tranche_summary'](entries)
    require('GPU idle' in windows['ptq'] and 'n/a' not in windows['ptq'], 'missing ptq samples')
    evidence = dict(schema='eval12/evidence/1', start=start, end=end, ledger=entries, windows=windows,
                    gate_fingerprint_changes=[], **proof)
    validate(group, evidence)
    return evidence


def observe_publication(witness):
    fresh = origin_push(witness['branch'], witness['revision'])
    require(all(witness[key] == value for key, value in fresh.items() if key not in ('verified_at', 'verified_tip')),
            'publication changed')
    return fresh


def permission(group):
    seal = forecast.publication(path(group, 'commitment.json'))
    if pool.sweep(group):
        witness = forecast.publication(path(group, 'release.json'))
        receipt = release.check(group, witness['revision'])
        expected = forecast.P1
        if group == 'SG2':
            from sweep12p import sign
            expected = git('rev-parse', sign.PIN)
        require(receipt['witnesses']['builder']['revision'] == expected and
                chronology(witness)[1] < chronology(seal)[1], 'D17 requires a pinned mechanical forecast')
        observed = {group: dict(release=witness, sha256=sha(compact(receipt)),
                                builder=observe_publication(receipt['witnesses']['builder']))}
        return dict(schema='sweep12p/reveal/1', commitment=seal, all_registered=observed, rule='D17')
    names = git('ls-tree', '-r', '--name-only', 'HEAD', '--', 'polymorphic-tensile/graph/eval12').splitlines()
    plans = sorted(ROOT.parent / name for name in names if name.endswith('-plan.json'))
    require(plans and set(plans) == set(pool.OUT.glob('*-plan.json')), 'unexpected plan set')
    observed = {}
    for file in plans:
        frame = parse(verified(file, 'HEAD'))
        panel = frame['cohort']
        require(file == path(panel, 'plan.json') and panel not in observed, 'ambiguous plan')
        frozen = path(panel, 'release.json')
        require(frozen.is_file(), 'D3: forecast open on ' + panel)
        witness = forecast.publication(frozen)
        receipt = release.check(panel, witness['revision'])
        require(receipt['plan_sha256'] == sha(compact(frame)), 'D3: plan changed')
        observed[panel] = dict(release=witness, sha256=sha(compact(receipt)),
                               builder=observe_publication(receipt['witnesses']['builder']))
    require(group in observed, 'D3: missing registered plan')
    return dict(schema='eval12/reveal/1', commitment=seal, all_registered=observed)


def labels(group, evidence):
    pin = evidence['start']['commit']
    frame = parse(verified(path(group, 'plan.json'), pin))
    jobs = parse(verified(path(group, 'jobs.json'), pin))['jobs']
    if group == 'K2':
        require(all(row['kind'] == 'parallel' for row in frame['rows']) and len(frame['rows']) == 32,
                'not K2 parallel')
        frame = dict(frame, cohort='L15')
    elif group == 'LK':
        from eval12.long import selected_frame

        frame = selected_frame(frame, parse(verified(path(group, 'draw.json'), pin)))
    return prior.labels(frame, evidence, jobs)


def commitment(group, evidence, raw):
    start = evidence['start']
    return dict(schema='eval12/commitment/1', panel=group, labels_sha256=sha(raw),
                file=str(path(group, 'labels.jsonl').relative_to(ROOT)), timing_revision=start['commit'],
                receipt_sha256=start['freeze'], forecast_sha256=start['prices'])


def disclose(group, folder, reveal):
    witness = permission(group) if reveal else None
    evidence = collect(group, folder)
    raw = labels(group, evidence)
    record = commitment(group, evidence, raw)
    label_path, trace_path = path(group, 'labels.jsonl'), path(group, 'trace.json')
    require(not label_path.exists() and not trace_path.exists(), 'already revealed')
    require(max(len(raw), len(compact(evidence))) < 5_000_000, 'oversized evidence')
    save(path(group, 'commitment.json'), compact(record), not reveal)
    if reveal:
        require((folder / 'labels.jsonl').read_bytes() == raw, 'private labels changed after commitment')
        save(path(group, 'reveal.json'), compact(witness), True)
        save(trace_path, compact(evidence), True)
        save(label_path, raw, True)
    else:
        save(folder / 'labels.jsonl', raw, True)
    print(group, 'labels SHA-256', record['labels_sha256'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['seal', 'reveal'])
    parser.add_argument('group')
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    disclose(args.group, args.folder, args.action == 'reveal')
