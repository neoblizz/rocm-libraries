#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.registry [--write]  # offline exposure closure through L2"""

import argparse
from collections import defaultdict
from math import ceil
from pathlib import Path

from detaxis.registry import expand
from eval10 import library, panel
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import IDENTITY, compact, save
from perfwave9.panel_d import token


OUT = ROOT / 'graph/eval11'
DATA = Path.home() / 'pt-data/codex-eval11'
REGISTRY = OUT / 'history.json'
HISTORY_SHA256 = 'c5ca8bf2ddae8acd1c26e46321e298862b2a8b90177fd2e36c2c689f625ef940'
BASE = '268675db651c93441d66d8cce1babe4f32e12e74'
FIELDS = (*IDENTITY, 'macro')
REFUSED = {'L12': dict(plan='f4ab7b41f5b8d9984d6f58fb58ea76e688a95c920ea945cefed34d5a988702de',
                       refusal='43499303acc54c33321b6178d81ee32efdb562a291f0b9a451c73c71cf9df88f',
                       owner='codex-tcov11', request='d805c051ebf4fb7b5f6d4cb2688490bddb0fd50a',
                       steering='536f2a0273c6f0b76cfdd2ea5d3f96afb2f9521e')}


def withdrawal(group, plan_digest):
    """Only a pinned, whole-panel pre-timing refusal can close an unpriced plan."""
    require(group in REFUSED, 'no steering withdrawal')
    record = REFUSED[group]
    raw = verified(path(group, 'refusal.json'), 'HEAD')
    evidence = parse(raw)
    require(group == evidence['panel'] and plan_digest == record['plan'] == evidence['plan_sha256']
            and sha(raw) == record['refusal'] and evidence['timed_slots'] == 0 and evidence['rejections'],
            'different refusal or registration')
    witness = path(group, 'terminal.json')
    key = witness.relative_to(ROOT.parent).as_posix()
    pins = git('log', '--diff-filter=A', '--format=%H', '--', key).splitlines()
    require(len(pins) == 1, 'missing or ambiguous withdrawal')
    git('merge-base', '--is-ancestor', pins[0], 'origin/pt/codex-eval11')
    terminal = verified(witness, pins[0])
    frozen = parse(verified(ROOT / 'orchestration/ledger/frozen.json', 'HEAD'))
    data = parse(terminal)
    require(sha(terminal) == frozen[key]['sha256'] and terminal == verified(witness, 'HEAD')
            and all(data[field] == value for field, value in record.items()) and data['panel'] == group
            and data['status'] == 'refused_before_timing' and data['timed_slots'] == 0 and data['scored'] is False
            and data['registered'] == len(evidence['rejections']) + data['completed_untimed'] + data['unvisited']
            and data['multiples'] == sha(verified(path(group, 'multiples.json'), 'HEAD')), 'unbound terminal witness')
    require(not any(path(group, suffix).exists() for suffix in ('gate.json', 'release.json', 'commitment.json',
                'trace.json', 'labels.jsonl', 'reveal.json', 'score.json')), 'withdrawal conflicts with acquisition')
    owner = 'origin/pt/' + record['owner']
    git('merge-base', '--is-ancestor', record['request'], owner)
    git('merge-base', '--is-ancestor', record['steering'], 'origin/pt/claude-steer-11')
    forecast = f"polymorphic-tensile/graph/{record['owner']}/held-{group.lower()}.json"
    require(not git('log', '-1', '--format=%H', owner, '--', forecast), 'forecast on withdrawn panel')
    return dict(record, status=data['status'], timed_slots=0, terminal_sha256=sha(terminal), revision=pins[0])


def include(blocked, rows):
    for row in rows:
        for field in FIELDS:
            blocked[field].add(token(row, field))


def crosscheck(blocked, rows):
    hits = {}
    for field in IDENTITY:
        values = {token(row, field) for row in rows}
        hits[field] = len(values & blocked[field])
        require(len(values) == len(rows) and not hits[field], 'overlap or duplicate ' + field)
    require(len({row['id'] for row in rows}) == len(rows), 'duplicate case')
    return hits


def ordered(blocked):
    return {key: sorted(values) for key, values in blocked.items()}


def rebuild():
    kernels, blocked, proof, releases = library.history()
    library.after_l(kernels, blocked, proof, releases)
    prior = panel.plan('L2')
    require(prior['history'] == proof and prior['releases'] == releases, 'changed history before L2')
    crosscheck(blocked, prior['rows'])
    include(blocked, prior['rows'])
    expand(list(kernels.values()), blocked)
    proof['sha256']['graph/eval10/l2-plan.json'] = panel.L2_PLAN
    proof['sha256']['graph/eval10/l2-kernels.json'] = prior['kernels_sha256']
    proof['including_l2'] = {key: len(values) for key, values in blocked.items()}
    proof['including_l2_sha256'] = sha(encode(ordered(blocked)))
    for phase in (5, 6, 7):
        source = f'graph/steer{phase}/exposure-ledger.json'
        raw = verified(source, BASE)
        proof['sha256'][source] = sha(raw)
        for partition in parse(raw)['keys'].values():
            for field in IDENTITY:
                blocked[field].update(partition[field])
    expand(list(kernels.values()), blocked)
    panels = {group: panel.plan(group)['rows'] for group in panel.REGISTRATIONS}
    require(sum(map(len, panels.values())) == 4394, 'phase-10 denominator')
    for field in IDENTITY:
        values = {token(row, field) for rows in panels.values() for row in rows}
        require(len(values) == 4394 and values <= blocked[field], 'phase-10 gap: ' + field)
    keys = ordered({key: blocked[key] for key in FIELDS})
    return dict(schema='eval11/exposures/1', base=BASE, history=proof, panel_sizes={group: len(rows)
                for group, rows in panels.items()}, keys=keys, counts={key: len(values) for key, values in keys.items()},
                keys_sha256=sha(compact(keys)))


def history():
    raw = REGISTRY.read_bytes()
    require(sha(raw) == HISTORY_SHA256, 'wrong exposure registry')
    book = parse(raw)
    keys = book['keys']
    require(sha(compact(keys)) == book['keys_sha256'] and set(keys) == set(FIELDS), 'exposure drift')
    return {key: set(values) for key, values in keys.items()}, sha(raw)


def path(group, artifact):
    return OUT / f'{group.lower()}-{artifact}'


def plan(group, revision='HEAD'):
    def source(name):
        file = path(group, name + '.json')
        return file.read_bytes() if revision is None else verified(file, revision)

    raw = source('plan')
    frame = parse(raw)
    if group == 'L15':
        from eval11.blind import STREAM_JOBS

        jobs = source('jobs')
        screen = source('screen')
        require(sha(jobs) == STREAM_JOBS and frame['cohort'] == group and parse(jobs)['plan_sha256'] == sha(raw)
                and frame['screen_sha256'] == sha(screen) and parse(screen)['evidence']['history'] == HISTORY_SHA256
                and frame['packets_sha256'] == sha(source('packets'))
                and replicas(frame['rows'], group) == frame['replicate'], 'changed L15 registration')
        return frame, sha(raw)
    require(frame['cohort'] == group and frame['history']['registry_sha256'] == HISTORY_SHA256,
            'wrong panel or exposure base')
    require(frame['screen_sha256'] == sha(source('screen')), 'screen changed')
    panel.attach_kernels(frame, source('kernels'))
    require(replicas(frame['rows'], group) == frame['replicate'], 'changed replica set')
    crosscheck(history()[0], frame['rows'])
    return frame, sha(raw)


def replicas(rows, group):
    strata = defaultdict(list)
    for row in rows:
        rank = sha(f"pw11-{group}-replicate:{row['uid']}".encode('ascii'))
        strata[row['noise_cell']].append((rank, row['id']))
    return sorted(case for cell in strata.values() for _, case in sorted(cell)[:max(2, ceil(len(cell) / 10))])


def publish(frame, kernels, screen, write):
    group = frame['cohort']
    require(frame['rows'] and len(kernels) == len(frame['rows']), 'missing incumbents')
    frame = dict(frame, kernels_sha256=sha(compact(kernels)), screen_sha256=sha(compact(screen)),
                 replicate=replicas(frame['rows'], group))
    for name, value in [('screen', screen), ('kernels', kernels), ('plan', frame)]:
        raw = compact(value)
        target = path(group, name + '.json')
        require(len(raw) < 5_000_000, 'oversized ' + target.name)
        save(target, raw, write)
        print(target.name, sha(raw), len(raw))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    result = rebuild()
    raw = compact(result)
    require(len(raw) < 5_000_000 and sha(raw) == HISTORY_SHA256, 'registry drift')
    save(REGISTRY, raw, parser.parse_args().write)
    print(sha(raw), len(raw), result['counts'], result['panel_sizes'])
