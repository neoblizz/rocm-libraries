#!/usr/bin/env python3
"""Usage: tools/codex_review_gates8.py [--column RAW_SHA SCORE_SHA]. Replay bitwise receipts."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import re
from struct import pack, unpack

from codex_review_detaxis8 import (AXIS, FOLDER, TARGET, arguments, blob, encode, git, parse, pin, require,
                                   sha, unique)
from codex_review_natural7 import commit_time, decision, envelope


COLUMN = 'd86a15c8791da199b0d04f933e6abf7a7be04ac9'
PANEL_GRANTS = {'axis': '2026-12-17T14:42:05Z', 'column': '2026-12-17T14:54:00Z'}
IDENTITY = ('arch', 'body', 'id', 'index', 'macro', 'problem', 'symbol', 'uid')
COMMON = ('orchestration/gpu-lock.sh', 'tools/demand/guard.py', 'tools/graph_origami/evidence.py',
          'tools/graph_origami/fresh_probe.cpp', 'tools/kstart/acquire.py', 'tools/kstart/worker.py',
          'tools/kstart/frame.py', 'tools/splitx/collect.py', 'tools/splitx/protocol.py', 'tools/usotail/frame.py',
          'tools/usotail/worker.py', 'tools/usotail/service.py', 'tools/detaxis/worker.py', 'tools/detaxis/frame.py',
          'tools/detaxis/packet.py', 'tools/detaxis/acquire.py', 'tools/detaxis/assemble.sh', 'tools/detaxis/frame.cpp',
          'tools/detaxis/build.sh')


def product(rows, cols, depth, dtype):
    value = depth / 1024
    if dtype == 'bf16':
        word = pack('<f', value)[2:]
        require(unpack('<f', bytes(2) + word)[0] == value, 'not representable as BF16')
    else:
        word = pack('<e', value)
        require(dtype == 'f16' and unpack('<e', word)[0] == value, 'not representable as FP16')
    return sha(word * (rows * cols))


def gates(row, raw, names):
    rows, cols, depth, _, dtype, index, uid, symbol, grid, threads, _, _, *images = row['launch']
    require(raw.endswith('\n') and '\r' not in raw and len(images) == len(names) and set(names) == row['predictions'].keys(),
            'bad frame or missing prediction')
    lines = iter(raw[:-1].split('\n'))
    require(next(lines) == 'SINGLE 1 BUS_MATCH 1' and next(lines) == 'DEVICE gfx942 304 70226015 70226015 2100000'
            and next(lines) == f'PICK {index} {uid} {symbol}', 'unexpected pick, device or runtime')
    expected = product(rows, cols, depth, dtype)
    pieces, by_digest, by_packet, sizes = [], {}, {}, {}
    results = {name: {} for name in names}
    for pattern, extent in (('exact', 1), ('rows', rows), ('cols', cols), ('general', 1)):
        for number, (arm, image) in enumerate(zip(names, images, strict=True)):
            if pattern == 'exact':
                require(next(lines) == f'BIND {number} {grid} {threads} {image}', 'launch drift')
                pieces.append(image)
            match = re.fullmatch(rf'GATE {pattern} {number} (0|[1-9][0-9]*) ([1-9][0-9]*) ([a-f0-9]{{64}})', next(lines))
            require(match, 'misordered or missing gate')
            count, nonzero, digest = int(match[1]), int(match[2]), match[3]
            require(count <= rows * cols - rows * cols // extent and nonzero <= rows * cols
                    and (count != 0 or nonzero % extent == 0), 'impossible gate counts')
            require(sizes.setdefault(digest, nonzero) == nonzero and by_digest.setdefault((pattern, digest), count) == count
                    and by_packet.setdefault((pattern, image), digest) == digest, 'contradictory duplicate evidence')
            if pattern == 'exact':
                require(digest == expected and nonzero == rows * cols, 'incorrect product')
            pieces.append(digest)
            results[arm][pattern] = (count, nonzero, digest)
    signature = sha(''.join(pieces).encode('ascii'))
    require(next(lines) == 'IDENTITY ' + signature, 'gate identity mismatch')
    return signature, results, list(lines)


def captures(stage, publication, grants, prior=None):
    path = FOLDER + stage + '-raw.json'
    raw = parse(blob(publication, path))
    driver = pin(raw['driver'], TARGET)
    require(raw['driver'] == driver and set(raw) == {'driver', 'attempts'}, 'wrong raw document')
    git('merge-base', '--is-ancestor', driver, publication)
    cohort = 'axis' if stage == 'axis' else 'column'
    registration = pin(AXIS if cohort == 'axis' else COLUMN, TARGET)
    design = [FOLDER + prefix + cohort + '.json' for prefix in ('', 'cpu-', 'screen-', 'CANDIDATES-')]
    plan = parse(blob(registration, design[0]))
    cpu = parse(blob(registration, design[1]))
    control = FOLDER + 'control-' + stage + '.json'
    authorizations = parse(blob(driver, control))
    require(authorizations['panel'] == registration and authorizations.keys() == grants.keys()
            and all(blob(registration, name) == blob(driver, name) for name in design), 'wrong panel')
    permits = {}
    first = commit_time(driver)
    for label, issued in grants.items():
        grant = pin(authorizations[label], TARGET)
        git('merge-base', '--is-ancestor', grant, driver)
        date = datetime.fromisoformat(issued.replace('Z', '+00:00')).timestamp()
        require(date >= commit_time(grant), 'approval before registration')
        first = max(first, date)
        permits[label] = decision(label, grant, issued)
    files = [*COMMON, *design, control] + ([FOLDER + 'freeze.json'] if stage == 'time' else [])
    sources = {name: sha(blob(driver, name)) for name in files}
    require(all(sha(blob(publication, name)) == digest for name, digest in sources.items()), 'changed inputs')
    target = cpu['target']
    allocation = dict(count=1, lane='bare', match='SMI bus == HIP bus', ordinal=0, physical='2', runtime=target['hip'])
    previous = (first, 0)
    selected = [row for row in plan['rows'] if prior is None or row['id'] in prior]
    require(len(selected) == (34 if stage == 'axis' else 16), 'unexpected frame or partial gates')
    verified = {}
    for row, item in zip(selected, raw['attempts'], strict=True):
        case = {field: row[field] for field in IDENTITY}
        command = arguments(row, plan['kernels'][row['uid']], cohort == 'column')
        names = ('off', 'uso1', 'flip' if stage == 'axis' else 'e1')[:len(command) - 12]
        signature = prior[row['id']][0] if prior else '-'
        release = row['release']
        approval = dict(permits=permits, checked=item['begin']['pins']['approval']['checked'])
        pins = dict(allocation=allocation, approval=approval, argv=['./frame', stage, *command, signature],
                    key=dict(case, lane='bare', release=release), stage=stage, driver=driver, sources=sources,
                    binary=target['binary'], compiled=target['compiled'], runtime=target['hip'],
                    path='OFF-heuristic/same-function/packet-replay', plan_sha256=sha(encode(plan)),
                    release_sha256=sha(encode(plan['release'][release])), libraries=plan['libraries'])
        previous = envelope(item, pins, previous, commit_time(publication) + 1)
        require(item['end']['outcome'] == 'complete' and item['end']['status'] == 0, 'refusal or busy, not a pass')
        identity, results, suffix = gates(row, item['stdout'], names)
        if prior:
            require((identity, results) == prior[row['id']][:2], 'gate drift')
        else:
            require(suffix == ['END'], 'unexpected timing or trailing record')
        verified[row['id']] = identity, results, suffix, sha(encode(item))
    require(len(selected) == len(verified), 'duplicate attempt')
    evidence = dict(driver=driver, panel=registration, publication=publication, path=path,
                    raw_sha256=sha(encode(raw)), plan_sha256=sha(encode(plan)))
    return plan, verified, evidence


def check(stage, publication, score):
    publication, score = (pin(value, TARGET) for value in (publication, score))
    git('merge-base', '--is-ancestor', publication, score)
    plan, verified, evidence = captures(stage, publication, {'panel': PANEL_GRANTS[stage]})
    path = f'graph/edits/codex-detaxis-{stage}.json'
    graph = parse(blob(score, path))
    require(graph['evidence'] == evidence and graph['predicted_delta']['time'] is None, 'score sources')
    arms = unique(((entry['key']['id'], entry['arm']), entry) for entry in graph['arms'])
    checks, counts, pairs, violations = 0, Counter(), Counter(), []
    cells, breaks = defaultdict(lambda: dict(tested=0, broke=0, natural=0, natural_broke=0)), Counter()
    for row in plan['rows']:
        key = {name: row[name] for name in IDENTITY}
        identity, outcomes, _, digest = verified[row['id']]
        labels = {}
        for arm, prediction in row['predictions'].items():
            differences = {axis: outcomes[arm][axis][0] for axis in ('rows', 'cols')}
            failed = [axis for axis, count in differences.items() if count]
            broken = [axis for axis in failed if axis in prediction['preserved']]
            checks += len(prediction['preserved'])
            if broken:
                violations.append(dict(id=row['id'], arm=arm, axes=broken))
            observed = dict(differences=differences, failed=failed, violations=broken)
            entry = dict(key=key, layout=row['layout'], dtype=row['cell']['dtype'], arm=arm, prediction=prediction,
                         observed=observed, identity=identity, receipt_sha256=digest)
            require(encode(entry) == encode(arms.pop((row['id'], arm))), 'wrong graph observation')
            driver = prediction['driver'] if prediction['starts'] > 1 else 'single'
            if driver != 'single':
                cell = cells[row['layout'] + '/' + driver]
                broke = ('rows' if driver == 'M' else 'cols') in failed
                cell['tested'] += 1
                cell['broke'] += int(broke)
                cell['natural'] += int(arm == 'off')
                cell['natural_broke'] += int(arm == 'off' and broke)
                breaks[driver] += int(broke)
            labels[arm] = '+'.join(failed) or 'neither'
            counts['/'.join([arm, row['layout'], driver, labels[arm]])] += 1
        if 'flip' in labels:
            pairs[row['layout'] + '/' + labels['off'] + '->' + labels['flip']] += 1
    summary = dict(registered=len(verified), tested=len(verified), observed_arms=sum(counts.values()),
                   verdict='falsified' if violations else 'passed', time=None, counts=counts, paired=pairs,
                   violations=violations, missing=[], protected_checks=checks, discrimination=dict(cells),
                   unprotected_breaks=dict(breaks), supports_mechanism=not violations and all(breaks[name] for name in 'MN'))
    if stage == 'column':
        strata = defaultdict(lambda: dict(registered=0, tested=0, off_cols=0, e1_cols=0, e1_rows=0))
        for row in plan['rows']:
            group = strata[row['layout'] + '/' + row['stratum']]
            group['registered'] += 1
            group['tested'] += 1
            for field in ('off_cols', 'e1_cols', 'e1_rows'):
                name, axis = field.split('_')
                group[field] += int(verified[row['id']][1][name][axis][0] != 0)
        summary['column'] = dict(accepted=not any(cell['e1_cols'] for cell in strata.values()),
                                 discriminating=any(cell['e1_rows'] for cell in strata.values()), strata=dict(strata))
    require(not arms and encode(summary) == encode(graph['measured_delta']), 'different gate summary')
    return dict(graph_sha256=sha(encode(graph)), **summary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--column', nargs=2)
    args = parser.parse_args()
    report = check('column', *args.column) if args.column else check('axis', 'a1e5b0495dd', '618a3e10325')
    print(encode(report).decode(), end='')
