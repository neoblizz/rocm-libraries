#!/usr/bin/env python3
"""Usage: python3 -B tools/review13_e3r.py ORIGINAL_EVIDENCE REPLICATION_DIR [EVIDENCE_PIN].

Without EVIDENCE_PIN, audit only the preflight. With it, replay both raw
campaigns. No track code, computed scores or reported verdicts are inputs.
"""

import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re

from review13_e3 import (blob, check_evidence, check_protocol, digest, integer, interval,
                        lane_rows, launch_records, paired_errors, pinned, rank_summary,
                        read_run, require, sha, summarize)


LANES = (3, 4, 6, 7)
INDICES = {index for index in range(400) if index % 8 in LANES}
BASE = 'e009a331dc50693b225466541ecdc72993bce279766e0026ba11184e2d74c02a'
ORIGINAL = 'ce755fad08b63f48c45de0aae1e1736a11fe9ea6bf8b2e0d49d17210d0da3d3c'
REPLICATION = '1dd80e0d16522118dd1c1eaa67624037be648c9ff92cc4bbadff503abc7966b8'
FLIGHT = '7d27b49410811dad89862792045cbaff029f7f0a04b2aeb396140c91938c6bf2'
RELAY = '2026-12-18T15:16:56-08:00'
SAFETY = ('low disk', 'pool on hold')
TIMEOUT = 'barrier timeout'


def compare_loader(original, replication):
    def trace(folder, label, check):
        raw = (folder / 'loader' / (label + '.json')).read_bytes()
        result = pinned(raw, check['result_sha256'])
        require(result['code'] == 0 and not result['stderr'], 'relocation failed')
        return re.sub(rb'\(0x[0-9a-f]+\)', b'(ADDR)', raw).replace(b'/e3r/bundle/', b'/e3/bundle/')

    prior = json.loads((original / 'preflight.json').read_bytes())
    current = pinned((replication / 'preflight.json').read_bytes(), FLIGHT)
    old_checks, new_checks = prior.pop('checks'), current.pop('checks')
    require(dict(prior, preflight_source_sha256=sha((replication / 'e3_f9.py').read_bytes())) == current
            and old_checks.keys() == new_checks.keys() and len(new_checks) == 59, 'changed F9 inputs')
    for label, check in new_checks.items():
        old = old_checks[label]
        require(dict(old, result_sha256=check['result_sha256']) == check and
                trace(original, label, old) == trace(replication, label, check), 'loader drift: ' + label)


def inputs(original, replication):
    require(check_evidence(original, ORIGINAL) == 4448, 'wrong original tree')
    spec = pinned((replication / 'replication.json').read_bytes(), REPLICATION)
    for name in ('stage.sha256', 'dry.jsonl', 'F9.md', 'library-manifest.json'):
        require((replication / name).read_bytes() == (original / name).read_bytes(), 'changed ' + name)
    for line in (original / 'stage.sha256').read_text().splitlines():
        checksum, name = line.split('  ')
        require(sha((replication / name).read_bytes()) == checksum, 'changed stage: ' + name)
    for name in ('e3r.py', 'e3r_barrier.py', 'e3_f9.py'):
        require((replication / name).read_bytes() == blob('e738a2ba4b8', 'sessions/codex-p13-cli/' + name),
                'changed controller: ' + name)
    require((replication / 'e3r-prereg.md').read_bytes() == blob('9b683f1937a', 'orchestration/specs/e3r-prereg.md'),
            'changed A1')
    compare_loader(original, replication)
    panel, bench, frozen = check_protocol(replication / 'bundle', BASE)
    previous, _, costs, observations, missing = read_run(original / 'bundle', BASE)
    require(panel == previous and missing.keys() == INDICES and len(observations) == 200,
            'original complement changed')
    participants = []
    for lane in LANES:
        identities = [[row['index'], row['edit_id'], row['solution_uid']] for row in panel[lane::8]]
        participants.append(dict(lane=lane, gpu=lane, rows_sha256=digest(identities)))
    require(spec['participants'] == participants and spec['base_protocol_sha256'] == BASE and
            spec['preflight_sha256'] == FLIGHT and spec['barrier_timeout_ns'] == 600 * 10**9,
            'wrong replication inputs')
    return spec, panel, bench, frozen, costs, observations


def barrier(run, spec, start, stop):
    """Verify each publication against its own guard and the common release."""
    campaign = digest(start)
    first = start['barrier_start_ns']
    require(integer(first) and start['admission']['kfd']['end_ns'] <= first <= stop['workers'][0]['start_ns']
            and re.fullmatch('[0-9a-f]{32}', start['nonce']), 'campaign admission')
    deadline = first + spec['barrier_timeout_ns']
    decision = pinned((run / 'barrier.json').read_bytes(), stop['barrier_sha256'])
    resolved, cancel = decision['resolved_ns'], decision['reason']
    require(decision['campaign_sha256'] == campaign and integer(resolved) and
            first <= resolved <= stop['workers_end_ns'] and
            (cancel in SAFETY or (cancel == TIMEOUT and resolved >= deadline) or
             (cancel is None and resolved < deadline)), 'invalid decision')
    arrivals, guard_ends, witnesses = [], [], []
    for worker, participant in zip(stop['workers'], spec['participants'], strict=True):
        lane = worker['lane']
        folder = run / f'lane-{lane}'
        status = pinned((folder / 'status.json').read_bytes(), worker['status_sha256'])
        entry = pinned((folder / 'arrival.json').read_bytes(), status['arrival_sha256'])
        guard = pinned((folder / 'guard.json').read_bytes(), status['guard_sha256'])
        begin, end = interval(entry)
        events = list(guard['attempts'])
        if 'before' in guard:
            events.append(guard['before']['meta'])
        events.extend(guard[key] for key in ('device', 'halt') if key in guard)
        guard_end = max(interval(event)[1] for event in events)
        guard_ends.append(guard_end)
        refusal = status['reason'] if status['state'] == 'prebench_refusal' else None
        expected = dict(participant, campaign_sha256=campaign, guard_sha256=status['guard_sha256'],
                        start_ns=status['start_ns'], end_ns=end, reason=refusal)
        require(digest(expected) == digest(entry) == status['arrival_sha256'] and
                worker['start_ns'] <= begin <= guard_end <= end <= status['end_ns'], 'wrong arrival')
        arrivals.append(digest(entry))
        if cancel is None:
            require(end <= resolved and refusal not in SAFETY, 'unsafe release')
        if 'release_sha256' in status:
            require(cancel is None and refusal is None and status['release_sha256'] == stop['barrier_sha256'],
                    'wrong release')
            if status['spans']:
                span = status['spans'][0]
                path = run / 'geometry' / f"{span['index']:03}" / 'witness.json'
                witness = pinned(path.read_bytes(), span['geometry_sha256'])
                witnesses.append(interval(witness['calls'][0])[0])
                require(resolved <= span['start_ns'] <= witnesses[-1], 'early work')
            else:
                require(resolved <= status['held_ns'], 'premature hold')
        else:
            require(not status['spans'], 'work without release')
            if refusal is None:
                held = status['held_ns']
                require(status['state'] == 'stopped' and held >= end and
                        (status['reason'] in SAFETY or (status['reason'] == TIMEOUT and held >= deadline)),
                        'unexplained barrier exit')
    require(decision['arrivals_sha256'] == ([] if cancel else arrivals), 'different arrivals')
    gap = min(witnesses) - max(guard_ends) if witnesses else None
    require(gap is None or gap >= 0, 'guard/witness overlap')
    return dict(campaign=campaign, cancellation=cancel, guard_to_witness_ns=gap,
                release_after_ns=resolved - first, witnessing_lanes=len(witnesses))


def replay(original, replication, evidence_pin):
    if evidence_pin:
        count = check_evidence(replication, evidence_pin)
    spec, panel, bench, frozen, prior_costs, prior = inputs(original, replication)
    run = replication / 'bundle/run'
    if not evidence_pin:
        require(not run.exists(), 'expected preflight only')
        return dict(claim=spec['claim'], protocol=REPLICATION, assigned=len(INDICES), preflight=FLIGHT)
    start, stop, bounds = launch_records(run, REPLICATION, frozen, LANES)
    require(datetime.fromisoformat(start['time']).timestamp() + 52 >= datetime.fromisoformat(RELAY).timestamp(),
            'launch before relay')
    proof = barrier(run, spec, start, stop)
    costs, observed, missing = [], {}, {}
    for worker in stop['workers']:
        cost, rows, failures = lane_rows(run, REPLICATION, bench, frozen, worker, bounds)
        costs.append(cost)
        observed.update(rows)
        missing.update(failures)
    require(observed.keys() | missing.keys() == INDICES and not observed.keys() & missing.keys() and
            not observed.keys() & prior.keys(), 'missing or repeated index')
    require({item.name for item in run.glob('lane-*')} ==
            {f'lane-{lane}{suffix}' for lane in LANES for suffix in ('', '.log')}, 'wrong lane artifacts')
    for index in prior:
        identifier = panel[index]['edit_id']
        for name in (f'geometry/{index:03}', f'records/{index:03}.json', f'slots/{index:03}',
                     f'slots/{identifier}.json', f'slots/{identifier}.lock'):
            require(not (run / name).exists(), 'attempt outside replication')
    errors = paired_errors(panel, observed)
    return dict(claim=spec['claim'], protocol=REPLICATION, evidence_files=count, barrier=proof,
                lane_ns=costs, missing=missing, decisions=dict(Counter(row['decision'] for row in observed.values())),
                wins=sorted(index for index in observed if observed[index]['decision'] == 'win'),
                observation_sha256=digest(sorted(observed.items())), eligible_indices_sha256=digest(list(errors)),
                paired_differences_sha256=digest(list(errors.values())),
                **summarize(panel, observed, costs, campaign='E3R'), descriptive=rank_summary(panel, observed),
                pooled_descriptive=summarize(panel, prior | observed, prior_costs + costs, campaign='pooled'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('replication', type=Path)
    parser.add_argument('pin', nargs='?')
    args = parser.parse_args()
    print(json.dumps(replay(args.original, args.replication, args.pin), indent=2, allow_nan=False))
