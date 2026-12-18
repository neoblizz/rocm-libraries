#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12.equality [--write]. Native X3 Equality D27 only."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cov12 import census, history, operands
from eval10 import library, panel, strata
from eval12 import preflight
from graph_origami.evidence import ROOT, encode, parse, require, sha, verified
from model12 import pricing
from perfwave9 import inline
from perfwave9.panel import compact, save
from sk11 import fresh
from xcov11 import inventory, releases, residual, wire


PIN = 'c397afe5c4d'
PRIOR = 'graph/xcov11/residual-485902289c6.json'
OUT = census.OUT / 'equality-screen.json'
EDIT = ROOT / 'graph/edits/codex-cov12-equality-screen.json'


def directory():
    tables = residual.sources()[0]
    original = parse(verified(PRIOR, census.EVAL))['equality']
    covered = parse(verified(census.OUTPUT, PIN))['files']
    pending = {path for path, item in covered.items() if item['first_reason'] == 'no_released_X3_Equality_matcher'}
    require(original.keys() == pending and len(pending) == 13, 'not the original 13 Equality files')
    records = []
    for job in inventory.tables(sorted(tables)):
        name, _, prefix = job
        header, items, choices = residual.equality(job, tables[name])
        path = header['path']
        require(header.items() <= original[path].items() and header['family'] == 'Equality' and path in pending
                and header['source'] == covered[path]['source'] and header['keys'] == covered[path]['keys'],
                'unbound Equality source or serialized index')
        pending.remove(path)
        header['prefix'] = prefix
        records.append((header, items, choices))
    require(not pending, 'missing Equality table')
    return records


def target(header, item):
    if header['class_name'] == 'x3f':
        return 'float-plain' if header['unbound_float_epilogue'] else 'float'
    return 'packed' if item['bias'] else 'packed-plain'


def candidate(header, item, shape, issue, blocked):
    reason = issue or inventory.schedule(item, blocked)
    if reason:
        return reason, None
    reason, row = inventory.candidate(shape, item, blocked)
    frame = 'L'
    if reason == 'allocation_bound':
        frame = 'F'
        require(shape[2] == 1 and 4 * ((shape[0] + shape[1]) * shape[3] + shape[0] * shape[1]) >
                library.LIMITS['allocation'], 'not allocation-only')
        reason, row = strata.candidate(shape, item, blocked)
        if row is None:
            return 'physical:' + reason, None
        refusal = inline.refusal(row, max(row['natural'], row['parts']))
        if refusal:
            return 'physical:' + refusal, None
        recipe = item['recipe']
        row['cell']['dtypeB'] = item['dtypeB']
        row.update(code=item['abi']['code'], scale_ab=item['scale_ab'], scale_cd=item['scale_cd'],
                   bias=item['bias'], swizzle='A' if recipe['swizzleA'] else 'B' if recipe['swizzleB'] else '')
        row['band'] = '/'.join([item['dtype'], item['dtypeB'], item['out'], row['layout']])
    if row is None:
        return reason, None
    if row['ga'] != 2 or (row['natural'], row['parts']) not in ((1, 2), (2, 1)):
        return 'outside_GA2', None
    require(fresh.fresh(row, blocked), 'incomplete exclusion')
    file, extension = header['path'], header['class_name']
    case = 'cov12-' + sha(compact([file, row['uid'], row['problem']]))[:16]
    row.update(id=case, logic_file=file, wire=extension, stratum=frame)
    row['noise_cell'] = panel.category(row)
    return 'candidate_' + frame, row


def scan(records, blocked):
    files, receipts, leads = {}, {}, []
    for header, items, keys in records:
        path, name, extension = header['path'], header['release'], header['class_name']
        category, = {target(header, item) for item in items.values()}
        reasons, batch, kernels = Counter(), [], {}
        for shape, index, issue in keys:
            item = items[index]
            reason, row = candidate(header, item, shape, issue, blocked)
            reasons[reason] += 1
            if row:
                require(kernels.setdefault(row['uid'], item) == item, 'ambiguous UID')
                batch.append(row)
        entry = files[path] = dict(**census.partition(path), category=category, header=header, first=reasons,
                                   native_d27=None, candidates=len(batch), accepted=[])
        require(sum(reasons.values()) == header['keys'], 'lost keys')
        if not batch:
            continue
        if category == 'float-plain':
            entry['unbound'] = [{'index': row['index'], 'problem': row['problem'], 'id': row['id']} for row in batch]
            continue
        if extension not in receipts:
            receipts[extension] = preflight.probe(extension)
        executable = receipts[extension][0]
        with TemporaryDirectory() as directory, patch.object(releases, 'extension', {name: extension}.__getitem__):
            (Path(directory) / name).symlink_to(releases.folder(name), target_is_directory=True)
            survivors, entry['native_d27'] = preflight.eligible(dict(rows=batch, kernels=kernels), extension,
                                                               executable, directory)
            for row in survivors:
                item = kernels[row['uid']]
                require(pricing.default(row, item, abi=wire.abi(dict(rows=[row])), power_cap_w=750, cus=304) == 'F0',
                        'not a P1 GA2-other candidate')
                entry['accepted'].append(row['id'])
                leads.append((row, item))
    return files, {name: receipt for name, (_, receipt) in receipts.items()}, leads


def build(revisions):
    records = directory()
    blocked, entries, _, proof = operands.reclose(records, revisions)
    files, receipts, leads = scan(records, blocked)
    counts = defaultdict(Counter)
    for row in files.values():
        counts[row['category']].update(files=1, keys=row['header']['keys'], candidates=row['candidates'],
                                       accepted=len(row['accepted']), possible_files=int(bool(row['accepted'])))
    inputs = dict(prior=sha(verified(PRIOR, census.EVAL)), model=census.MODEL, source=PIN, selectors=receipts,
                  modules={module: sha(verified('tools/' + module, PIN)) for module in
                           ('xcov11/residual.py', 'xcov11/wire.py', 'eval12/preflight.py', 'model12/pricing.py')})
    result = dict(schema='cov12/equality/1', files=files, counts=counts, closure=proof, inputs=inputs,
                  leads=sha(compact(leads)), registration=False,
                  scope='CPU-only pre-wire census. No exposure, selection for timing, price or substitution.')
    return result, leads, blocked, entries


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    revisions = parse(OUT.read_bytes())['closure']['tips'] if OUT.exists() else history.tips()
    report = build(revisions)[0]
    record = dict(schema='cov12/guard/1', id='codex-cov12-equality-screen', regime='P1 GA2 X3 Equality, gfx942 304 CU',
                  nodes=['GlobalSplitU', 'GRID_FILL', 'WORKSPACE', 'TIME'], structural_changes=[],
                  edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'],
                  ops=['require original Equality matcher, UID and exact key', 'test protected GSU edit'],
                  graph_path='Equality -> same launch -> D27 -> protected GSU -> P1 F0 if bound and proved',
                  predicted_delta=None, measured_delta=None,
                  evidence=dict(screen=sha(compact(report)), counts=report['counts'], inputs=report['inputs']))
    save(OUT, compact(report), args.write)
    save(EDIT, encode(record), args.write)
    print(sha(compact(report)), dict(report['counts']))
