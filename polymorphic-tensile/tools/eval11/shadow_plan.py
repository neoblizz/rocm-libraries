#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.shadow_plan [PUBLIC_W1B_REV [--write]]  # hidden device."""

import argparse
from functools import lru_cache
from importlib import import_module
import sys
from tempfile import TemporaryDirectory
from pathlib import Path

from eval10.timed import blob
from eval11 import registry, shadow
from gfx1201_9.panel import json_lines
from gfx1201_9.worker import signatures
from gfx1201_10.audit import snapshot
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import compact, save


PROGRAM = '03a670a9f5e05483bbc43ce60efb1dc59225b983'
RELEASE = '88ff1d4daac'
GATE = '6d92916d324'
CHUNKS = '98ceebaa3a1'
COMMITMENT = '49b78b7a331'
SCORE = 'd18595041a4b2cbc73cab7d4bab86582cd1270e85e31b301dadeb78df8f92934'
EVENTS = dict(first='fc8cccbfa4ad14b0b6433f65ef58b9832d660bb674d3f713c1ba98f5e30ed9cc',
              repeat='f3741d6bd38d3d4781e909da20fb9f77937b93fbd44fd32d754ffca587c7d08e')
DEVICE = ('arch', 'gpu', 'wgp', 'driver', 'runtime', 'clock_khz')
OWNER = 'codex-cpu11'
PILOT = 'polymorphic-tensile/graph/cpu11/w1b-'
DECISION = 'polymorphic-tensile/graph/edits/codex-cpu11-w-controls.json'
JOBS = '24f6eff676a117a4e94468bcfb1802c52ed452ad5b40af0b2dc771d562bb995a'
PRIMARY = dict(contrast='B/N', estimator='total', references=['zero', 'issue'], n=shadow.SIZE,
               draws=10000, seed=shadow.BOOTSTRAP,
               statistic='median absolute error difference on paired first-pass log latency ratios',
               interval='paired percentile 95%, numpy default_rng integers over bodies with replacement',
               pass_iff='complete gates, two passes and valid controls; both upper bounds strictly below zero')


@lru_cache(maxsize=1)
def contrasts():
    git('merge-base', '--is-ancestor', PROGRAM, shadow.BRANCH)
    with TemporaryDirectory() as directory:
        package = Path(directory) / 'cpu11'
        package.mkdir()
        for name in ('wire.py', 'contrast.py'):
            suffix = 'polymorphic-tensile/tools/cpu11/' + name
            raw = blob(PROGRAM, suffix)
            require(raw == blob(shadow.CONTROL if name == 'wire.py' else RELEASE, suffix), 'changed W1 method')
            (package / name).write_bytes(raw)
        sys.path.insert(0, directory)
        try:
            module = import_module('cpu11.contrast')
            require(all(Path(item.__file__).parent == package for item in (module, module.wire)), 'wrong W1 source')
        finally:
            sys.path.pop(0)
    return module


def environment(pilot):
    expected = pilot['local']
    extra = [ROOT / name for name in expected['sources'] if name.startswith('tools/gfx1201_10/')]
    current = signatures(shadow.PROBE.parent, ROOT / 'graph/gfx1201-10/single/inventory.json', extra=extra)
    for source in expected['sources']:
        if source.startswith('tools/cpu11/'):
            current['sources'][source] = sha(blob(pilot['wire'], 'polymorphic-tensile/' + source))
    native = parse(verified('graph/gfx1201-10/single/probe.json', shadow.CONTROL))
    require(sha((shadow.PROBE.parent / 'native/events.cpp').read_bytes()) == native['signatures']['assembled'],
            'different native WGM probe')
    current.update(staging=sha((shadow.PROBE.parent / 'staging.hpp').read_bytes()), baseline=native['baseline_commit'])
    require(current == expected, 'W1 host libraries, source, binary or release changed')
    return sha(encode(current))


def verify_rows(rows, jobs, cases, proofs, phase, headers, device, previous):
    require(len(rows) == len(jobs) > 0, 'incomplete W1 chunk')
    for row, job in zip(rows, jobs, strict=True):
        name = job['id']
        require(row['id'] == name and row['phase'] == phase and row['rc'] == 0
                and row['command_sha256'] == sha(encode(job)), 'wrong W1 invocation')
        require(previous < row['start_ns'] < row['end_ns'] and row['start_free_bytes'] >= 4 << 30,
                'W1 command chronology or storage')
        require(all(row[key] == device[key] for key in DEVICE) and device['arch'] == 'gfx1201'
                and device['wgp'] == 32 and device['gpu'] == 'AMD Radeon RX 9070 XT', 'different W1 device')
        shadow.wire().replay(cases[name], proofs[name], row)
        if phase == 'gate':
            require(name not in headers, 'duplicate W gate')
            headers[name] = row['header']
        require(row['header'] == headers[name], 'changed W1 binding, image or gate')
        previous = row['end_ns']
    return previous


def controls(pin=None):
    git('merge-base', '--is-ancestor', COMMITMENT, shadow.BRANCH)
    pilot = shadow.controls(parse(shadow.peer('support.json')))
    fingerprint = environment(pilot)
    cases = {case['id']: case for case in pilot['cases']}
    proofs = {name: pilot['proofs'][str(case['solution_index'])] for name, case in cases.items()}
    ledger = blob(CHUNKS, 'polymorphic-tensile/orchestration/ledger/ledger.jsonl')
    logs = [parse(line) for line in ledger.splitlines() if b'cpu11_w1b_chunk' in line]
    require(len(logs) == 3 and [log['phase'] for log in logs] == ['gate', *EVENTS], 'missing W1b ledger')
    release = blob(RELEASE, PILOT + 'release.json')
    hashes = dict(gate=sha(blob(GATE, PILOT + 'gate.json')), **EVENTS)
    if pin:
        git('merge-base', '--is-ancestor', COMMITMENT, pin)
        git('merge-base', '--is-ancestor', pin, shadow.BRANCH)
        require(release == blob(pin, PILOT + 'release.json'), 'amended W1b release')
    previous = int(git('show', '-s', '--format=%ct', RELEASE)) * 10**9
    headers, entries = {}, {}
    device = {key: logs[0][key] for key in DEVICE}
    for log in logs if pin else logs[:1]:
        phase = log['phase']
        raw = blob(pin or GATE, PILOT + phase + '.json')
        require(sha(raw) == hashes[phase], 'W1b commitment mismatch')
        entry = parse(raw)
        meta, records = entry['meta'], entry['records']
        require(phase == entry['phase'] == meta['phase'] and all(log[key] == value for key, value in meta.items())
                and meta['sha256'] == sha(json_lines(records)) and meta['release_sha256'] == sha(release)
                and meta['forecast_commit'] == git('rev-parse', shadow.CONTROL) and meta['start_free_bytes'] >= 4 << 30
                and 0 < meta['lock_s'] < 300 and all(meta[key] == device[key] for key in DEVICE), 'unsealed W1b')
        for stage in ('before_gap', 'initial', 'final'):
            snapshot(meta[stage])
        git('merge-base', '--is-ancestor', RELEASE, meta['revision'])
        git('merge-base', '--is-ancestor', meta['revision'], CHUNKS)
        previous = verify_rows(records, pilot['jobs'], cases, proofs, phase, headers, device, previous)
        entries[phase] = records
    result = dict(control_release=pin, controls_sha256=hashes, device=device, environment_sha256=fingerprint)
    if not pin:
        return result
    method = contrasts()
    passes = [{row['id']: method.measure(cases[row['id']], row) for row in entries[phase]} for phase in EVENTS]
    score = dict(freeze=git('rev-parse', shadow.CONTROL), device=device, passes=passes, **method.panel(*passes),
                 transcripts={phase: {row['id']: row['transcript'] for row in rows} for phase, rows in entries.items()})
    decision = parse(blob(pin, DECISION))
    require(sha(encode(score)) == SCORE == sha(blob(pin, PILOT + 'score.json')) ==
            decision['evidence']['graph/cpu11/w1b-score.json'], 'W1b score differs from commitment')
    require(score['controls_clear'] is True and decision['measured_delta']['controls_clear'] is True,
            'W1b controls do not permit registration')
    return dict(result, score_sha256=SCORE)


def registration(pin):
    evidence = controls(pin)
    cases, proofs, jobs, screen = shadow.candidates()
    require(sha(compact(jobs)) == JOBS, 'W commands differ from E46')
    support = parse(shadow.peer('support.json'))
    plan = dict(schema='eval11/W/1', cohort='W', seed=shadow.SEED, wire_seed=shadow.WIRE_SEED, primary=PRIMARY,
                edit='positive_WGM_work_and_order', forecasts={OWNER: 'all'}, rows=cases, controls=evidence,
                jobs_sha256=JOBS, cases_sha256=sha(compact(cases)), screen_sha256=sha(compact(screen)),
                support_sha256=screen['support_sha256'], roster_sha256=support['roster_sha256'],
                paths_sha256=support['paths_sha256'], proofs_sha256=sha(compact(proofs)),
                replicate=[row['id'] for row in cases], contrasts=list(shadow.wire().PAIRS),
                secondary=['all contrasts vs zero and issue', 'G/N and J/B controls', 'U/N clone', 'first vs repeat',
                           'resolved fraction, rank, sign, predicted gains and S9.4', 'B/N by K and work budget'])
    return plan, screen, jobs


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', nargs='?')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.revision:
        bundle = registration(git('rev-parse', args.revision + '^{commit}'))
        for name, value in zip(('plan', 'screen', 'jobs'), bundle, strict=True):
            data = compact(value)
            require(len(data) < 5_000_000, 'W registration too large')
            save(registry.path('W', name + '.json'), data, args.write)
            print(name, len(data), sha(data))
    else:
        require(not args.write, 'no registration before public W1b')
        contrasts()
        print('Public W1b gate and environment only', controls()['environment_sha256'])
