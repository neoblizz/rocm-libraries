#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12.indexed [--write]. Reclose T0's indexed complement of C3."""

import argparse
from collections import Counter, defaultdict
import subprocess

from cov12 import census, d18, equality, supply
from eval10 import library, strata
from eval12 import census as audit, gaps
from graph_origami.evidence import ROOT, encode, parse, require, sha, verified
from perfwave9 import inline, inventory
from perfwave9.panel import compact, save, uid_number
from sk11 import fresh


PIN = '9d474b0f6ad'
COVERAGE = '07da093d4c98010732eae200d12d99c7675205a7'
OUT = census.OUT / 'supply-indexed.json'
EDIT = ROOT / 'graph/edits/codex-cov12-indexed.json'


def population():
    original = verified(census.OUTPUT, d18.PRIOR)
    files = parse(original)['files']
    indexed = {path for path, entry in files.items() if entry['stage'] in ('history', 'structural', 'wire')}
    ledger = subprocess.check_output(['git', 'show', COVERAGE +
                                      ':polymorphic-tensile/graph/codex-sweep12p/coverage.json'], cwd=ROOT)
    covered = set(parse(ledger)['files'])
    earlier = {name: verified(supply.path(name), '4f8659fc5d8') for name in supply.CLASSES}
    released = {row['logic_file'] for raw in earlier.values() for row in parse(raw)['rows']}
    require(len(indexed) == 25 and len(covered) == 150 and covered & files.keys() == released
            and len(released) == 7 and released < indexed, 'different C3 coverage crosswalk')
    inputs = dict(census=sha(original), eval=census.EVAL, model=census.MODEL, prior={key: sha(raw)
                  for key, raw in earlier.items()}, coverage_keys=sha(compact(sorted(covered))), coverage_pin=COVERAGE,
                  guards={name: sha(verified('tools/' + name, PIN)) for name in
                          ('eval10/library.py', 'eval10/strata.py', 'eval12/census.py', 'tcov11/dense.py',
                           'tcov11/serial.py', 'perfwave9/inline.py', 'cov12/d18.py')})
    return {path: files[path] for path in sorted(indexed - released)}, inputs, sorted(released)


def physical(shape, item, bare):
    rows, cols, batch, depth = shape
    require(batch == 1 and 4 * ((rows + cols) * depth + rows * cols) > library.LIMITS['allocation'],
            'not allocation-only')
    reason, row = strata.candidate(shape, item, bare)
    if not row:
        return reason, None
    parts = max(row['natural'], row['parts'])
    if row['ga'] == 3 and row['tiles'] * item['sync_per_wg'] > 409600 * 16:
        return 'synchronizer_capacity', None
    if parts not in ((2,) if row['ga'] == 2 else (2, 4, 8)):
        return 'outside_frozen_split_counts', None
    refusal = inline.refusal(row, parts)
    return (refusal, None) if refusal else ('eligible', row)


def scan(path, extension, items, keys, blocked, codes):
    bare = defaultdict(set)
    if extension == 'base':
        modes = library.modes(audit.census.BASE / path)
        guards = {index: library.schedule(item, bare, modes[item['logic_index']]) for index, item in items.items()}
        candidate = library.candidate
    else:
        reader = audit.READERS[extension]
        guards = {index: reader.schedule(item, bare) for index, item in items.items()}
        candidate = reader.candidate
    initial, stages, witnesses, available = Counter(), Counter(), [], []
    for shape, index in keys:
        item = items[index]
        reason = guards[index] or ('batch' if shape[2] != 1 else None)
        reason, row = (reason, None) if reason else candidate(shape, item, bare)
        initial['structural' if row else reason] += 1
        envelope = 'F' if reason == 'allocation_bound' else 'L'
        if envelope == 'F':
            reason, row = physical(shape, item, bare)
        witness = dict(shape=shape, index=index, envelope=envelope)
        if row:
            body = row['body']
            identity = dict(uid=str(uid_number(row['uid'])), symbol=row['symbol'], body=body,
                            code=codes[body], problem=row['problem'])
            hits = [key for key in (*fresh.ID, 'problem') if identity[key] in blocked[key]]
            witness.update(identity=identity, hits=hits, ga=row['ga'], natural=row['natural'], parts=row['parts'])
            reason = 'identity' if len(hits) > int('problem' in hits) else 'problem' if hits else 'fresh'
            if not hits:
                available.append((path, index, shape, row['ga'], row['natural']))
        witness['reason'] = reason
        stages[envelope + ':' + reason] += 1
        witnesses.append(witness)
    return initial, stages, witnesses, available


def build(revisions):
    files, inputs, previous = population()
    prior = parse(verified(gaps.OUTPUT, census.EVAL))['files']
    blocked, entries, manifests, closure = d18.close(equality.directory(), revisions)
    codes = {body: code for _, _, body, code in entries}
    require(all(codes[body] == code for _, _, body, code in entries), 'inconsistent text extents')
    totals, fresh_rows, seen = Counter(), [], set()
    for extension in sorted({entry['extension'] for entry in files.values()}):
        manifest = manifests[extension]
        for job in audit.tables(extension, manifest):
            name, _, prefix = job
            desc = manifest[name]['tables'][prefix]
            key = ('gfx942/' + inventory.matching(name) + '/' + desc['file'] if extension == 'base' else desc['path'])
            if key not in files:
                continue
            path, header, items, keys = audit.read(extension, job, manifest)
            entry = files[key]
            require(path == key and path not in seen and extension == entry['extension']
                    and len(keys) == entry['keys'] and header['source'] == entry['source'], 'wrong indexed file')
            seen.add(path)
            original, stages, witnesses, available = scan(path, extension, items, keys, blocked, codes)
            require(original == prior[path]['ignoring_history'] and sum(stages.values()) == len(keys),
                    'changed T0 key guards: ' + path)
            totals.update(stages)
            fresh_rows.extend(available)
            entry.update(release=name, table=header['table'], before=original, after=stages,
                         witnesses=witnesses, fresh=len(available))
    require(seen == files.keys(), 'missing file')
    print('indexed', len(seen), sum(totals.values()), totals, 'fresh', len(fresh_rows), fresh_rows[:5], flush=True)
    require(not fresh_rows, 'positive F leads need separate prospective D27 and proof')
    counts = dict(files=len(files), keys=sum(totals.values()), first=totals, unlocked=0,
                  owners=Counter(entry['owner'] for entry in files.values()))
    return dict(schema='cov12/indexed/1', inputs=inputs, files=files, counts=counts, previously_released=previous,
                closure=closure, registration=False, rows=[])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    cut = parse(OUT.read_bytes())['closure']['tips'] if OUT.exists() else d18.tips()
    result = build(cut)
    raw = compact(result)
    record = dict(schema='cov12/guard/1', id='codex-cov12-indexed', regime='P1 static 304 CU gfx942 indexed T0 minus C3',
                  nodes=['GlobalSplitU', 'GRID_FILL', 'WORKSPACE', 'TIME'], structural_changes=[],
                  ops=['attempt same-parent GSU edit', 'require protected physical bounds and fresh identities'],
                  edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'],
                  graph_path='indexed incumbent -> static/physical guards -> five-axis closure -> P1 only if fresh',
                  predicted_delta=None, measured_delta=None, evidence=dict(supply=str(OUT.relative_to(ROOT)),
                  sha256=sha(raw), counts=result['counts'], inputs=result['inputs']))
    save(OUT, raw, args.write)
    save(EDIT, encode(record), args.write)
    print(sha(raw))
