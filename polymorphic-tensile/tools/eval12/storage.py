#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m eval12.storage [--write]. F-size GA2 supply only, no registration."""

import argparse
from collections import Counter

from eval10 import panel, strata
from eval12 import census, preflight
from eval12.history import DATA, history, path
from graph_origami.evidence import parse, require, sha, verified
from perfwave9 import inline
from perfwave9.panel import compact, save
from sk11 import fresh


def expanded(shape, kernel, blocked, extension):
    reason, prior = census.READERS[extension].candidate(shape, kernel, blocked)
    require(prior is None, 'unexpected L-eligible GA2 key')
    if reason != 'allocation_bound':
        return reason, None
    reason, row = strata.candidate(shape, kernel, blocked)
    if row is None:
        return reason, None
    if (row['ga'], row['natural'], row['parts']) != (2, 1, 2):
        return 'not_addition', None
    refusal = inline.refusal(row, row['parts'])
    if refusal:
        return refusal, None
    row['cell']['dtypeB'] = kernel['dtypeB']
    row.update(id='pw12-' + sha(compact([census.KEY_SEED, row['uid'], row['problem']]))[:16],
               code=kernel['abi']['code'], scale_ab=kernel['scale_ab'], scale_cd=kernel['scale_cd'])
    if extension == 'x3s':
        require(kernel['recipe']['swizzleA'] and not kernel['recipe']['swizzleB'], 'not packed A')
        row.update(swizzle='A', bias=kernel['recipe']['epilogue']['bias'],
                   band='/'.join([kernel['dtype'], kernel['dtypeB'], kernel['out'], row['layout']]))
    else:
        require(extension == 'x4m' and kernel['extension'] == extension, 'not mixed')
        row.update(extension=extension, epilogue=kernel['epilogue'], bias=kernel['bias'])
    return 'physical', row


def supply(extension, manifests, blocked, proof):
    prior = verified(path(extension, 'census.json'), 'HEAD')
    require('GA2/g1' not in parse(prior)['directions'] and parse(prior)['history'] == proof, 'wrong L screen')
    api = census.READERS[extension]
    counts, rows, files = Counter(), [], {}
    for job in census.tables(extension, manifests):
        file, header, items, keys = census.read(extension, job, manifests)
        guards = {index: api.schedule(item, blocked) for index, item in items.items()}
        batch, reasons = [], Counter()
        for shape, index in keys:
            kernel = items[index]
            if guards[index]:
                reasons[guards[index]] += 1
            elif shape[2] != 1 or kernel['recipe']['size']['globalAccumulation'] != 2:
                reasons['not_batch_one_GA2'] += 1
            else:
                reason, row = expanded(shape, kernel, blocked, extension)
                reasons[reason] += 1
                if row is not None:
                    row.update(logic_file=file, noise_cell='GA2/g1')
                    require(panel.category(row) == row['noise_cell'] and fresh.fresh(row, blocked), 'ineligible ST lead')
                    batch.append(row)
        counts.update(reasons)
        require(sum(reasons.values()) == len(keys), 'ST census mismatch')
        files[file] = dict(source=header['source'], table=header['table'], keys=len(keys), counts=reasons,
                           leads=len(batch), leads_sha256=sha(compact(batch)))
        rows.extend(batch)
    require(rows and len({row['id'] for row in rows}) == len(rows), 'empty or duplicate ST frame')
    report = dict(schema='eval12/expanded/1', history=proof, prior=sha(prior), extension=extension, files=files,
                  counts=counts, leads=census.summary(rows), leads_sha256=sha(compact(rows)),
                  change='Only previously allocation-bound batch-1 GA2 1->2. Use F address and workspace limits.')
    return report, rows


def run(write):
    blocked, _, manifests, proof = history()
    for extension in ('x3s', 'x4m'):
        report, leads = supply(extension, manifests[extension], blocked, proof)
        print(extension, report['leads'], flush=True)
        staged = preflight.screen(extension, report, leads, manifests[extension])
        save(path(extension, 'physical.json'), compact(report), write)
        save(path(extension, 'd27.json'), compact(staged), write)
        print(staged['endpoints'], staged['eligible'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    run(parser.parse_args().write)
