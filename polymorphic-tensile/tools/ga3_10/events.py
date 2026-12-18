#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.events EVENT_DIR [--write]. Private wall stamps to body medians."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean, median, stdev

import numpy as np

from ga3_10.audit import audit, transcript
from ga3_10.frame import OUT, PARTS
from graph_origami.evidence import publish, require, sha, unique
from perfwave9.panel import compact


STAGES = OUT / 'stages.jsonl'
REPEATS = OUT / 'repeats.jsonl'
WAVE = ('main', 'setup', 'write', 'nonwinner', 'winner', 'handoff', 'read_add', 'output')
WALL = ('main', 'setup', 'write', 'sync', 'read_add', 'output', 'drain')
TAIL = ('entry_delay', 'prefix', 'last_entry')


def relative(values, epoch):
    return (values - epoch).view('<i4').astype(np.int64)


def stages(raw, tiles, width, parts):
    """One epoch for a single dispatch; no subtraction across separate launches."""
    count = width // 64
    slots = np.frombuffer(raw, dtype='<u4').reshape(tiles * parts, 4, 8)
    require(not slots[:, count:, :].any(), 'inactive lanes')
    active = slots[:, :count, :].reshape(-1, 8)
    keys = active[:, 7]
    writer = active[:, 3] != 0
    winner = active[:, 4] != 0
    require(np.all(active[:, [0, 1, 6]]) and np.array_equal(winner | (parts == 1), active[:, 5] != 0), 'missing markers')
    stamps = relative(active[:, :7], active[0, 0])
    start, main, ready, fenced, elected, reduced, end = stamps.T
    require(np.all((start <= main) & (main <= end)) and end.max() - start.min() < 2**31, 'invalid prefix')
    if parts == 1:
        require(not keys.any() and not active[:, 2:5].any() and np.all((main <= reduced) & (reduced <= end)),
                'unexpected direct path')
        frontiers = [start.min(), main.max(), reduced.max(), reduced.max(), reduced.max(), reduced.max(), end.max(), end.max()]
        intervals = [main - start, reduced - main, None, None, None, None, None, end - reduced]
    else:
        require(np.all(active[:, 2]) and np.all(ready >= main) and np.all(end >= ready)
                and np.array_equal(writer, ~winner if parts == 2 else np.ones_like(writer)), 'invalid roles')
        require(np.all(keys % 4 == 0) and np.all(keys < 4 * count * tiles), 'key range')
        indices = keys // 4
        require(np.all(np.bincount(indices, minlength=count * tiles) == parts)
                and np.all(np.bincount(indices[winner], minlength=count * tiles) == 1), 'synchronizer multiplexing')
        supplied = np.where(writer, fenced, ready)
        require(np.all((ready <= supplied) & (supplied <= end)), 'partial order')
        latest = np.full(count * tiles, supplied.min(), dtype=np.int64)
        np.maximum.at(latest, indices, supplied)
        picked, done = elected[winner], reduced[winner]
        unhidden = picked - latest[indices[winner]]
        require(np.all(unhidden >= 0) and np.all(picked <= done) and np.all(done <= end[winner]), 'winner order')
        frontiers = [start.min(), main.max(), ready.max(), supplied.max(), picked.max(), done.max(), end[winner].max(), end.max()]
        intervals = [main - start, ready - main, fenced[writer] - ready[writer], end[~winner] - supplied[~winner],
                     picked - supplied[winner], unhidden, done - picked, end[winner] - done]
    spans = np.diff(frontiers)
    require(np.all(spans >= 0), 'frontier order')
    tail_start = start[main.argmax()]
    tail = np.array([tail_start - start.min(), main.max() - tail_start, start.max() - start.min()])
    return dict(wall=spans, tail=tail, wave=np.array([np.median(values) if values is not None else 0. for values in intervals]),
                waves=len(active), span=frontiers[-1] - frontiers[0])


def contrast(anchor, change):
    first, second = (np.asarray(samples).reshape(8, 2) for samples in (anchor, change))
    ratios = second.mean(axis=1) / first.mean(axis=1)
    mirrors = [100 * float(np.median(abs(arm[:, 0] - arm[:, 1]) / arm.mean(axis=1))) for arm in (first, second)]
    return dict(observed=100 * (median(ratios.tolist()) - 1), floor=max(mirrors), sd_pp=100 * stdev(ratios.tolist()))


def combine(sequence, original, observer, rejected):
    require(len(sequence) + len(rejected) == len(original) == len(observer) == 16, 'visit count')
    require(sequence, 'no valid clock capture')
    times = dict(original_us=median(original), observer_us=median(observer),
                 inflation=median([copy / source for copy, source in zip(observer, original, strict=True)]),
                 sd_us=stdev(map(mean, np.asarray(original).reshape(8, 2).tolist())),
                 captures=len(sequence), waves=int(sum(item['waves'] for item in sequence)), rejected=rejected,
                 span_us=float(median([item['span'] for item in sequence])) / 100)
    for field, names in (('wall', WALL), ('wave', WAVE), ('tail', TAIL)):
        values = np.median(np.array([item[field] for item in sequence]), axis=0) / 100
        times[field] = dict(zip(names, values.tolist(), strict=True))
    return times


def process(batch):
    folder, receipt, jobs, copies = batch
    records = []
    with (folder / 'ticks.bin').open('rb') as stream:
        for case, witnesses, events in transcript(folder, jobs, copies, receipt):
            job = jobs[case]
            valid, original, observer, rejected = (defaultdict(list) for _ in range(4))
            for block, slot, parts, baseline, altered, size, digest in events:
                original[parts].append(baseline)
                observer[parts].append(altered)
                raw = stream.read(size)
                require(sha(raw) == digest, 'stamp hash mismatch')
                try:
                    result = stages(raw, job['tiles'], job['width'], parts)
                except ValueError as error:
                    rejected[parts].append([block, slot, str(error)])
                else:
                    valid[parts].append(result)
            arms = {parts: combine(valid[parts], original[parts], observer[parts], rejected[parts]) for parts in PARTS}
            contrasts = {parts: contrast(original[1], original[parts]) for parts in PARTS[1:]}
            records.append(dict(case=case, uid=job['uid'], body=copies[case]['body'], natural=job['natural'],
                                gpu=receipt['gpu'], gates=sha(compact(witnesses)), arms=arms, pairs=contrasts))
        require(not stream.read(1), 'trailing capture')
    return records


def replay(directory, write):
    jobs, copies, batches, summary = audit(directory)
    inputs = [(folder, receipt, {case: jobs[case] for case in receipt['cases']},
               {case: copies[case] for case in receipt['cases']}) for folder, receipt in batches.items()
              if receipt['mode'] == 'events']
    rows = {False: [], True: []}
    with ProcessPoolExecutor(3) as pool:
        for batch, results in zip(inputs, pool.map(process, inputs), strict=True):
            rows[batch[1]['repeated']].extend(results)
    for repeat, items in rows.items():
        indexed = unique((item['case'], item) for item in items)
        if not repeat:
            require(indexed.keys() == jobs.keys(), 'missing first pass')
        if summary['start']['mode'] == 'events':
            destination = REPEATS if repeat else STAGES
            publish(destination, b''.join(compact(indexed[case]) for case in sorted(indexed)), write)
        else:
            require(not write, 'pilot data cannot be used to calibrate')
        print('replica' if repeat else 'primary', len(items), 'clock rejects',
              Counter(error for item in items for arm in item['arms'].values() for _, _, error in arm['rejected']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    replay(args.directory, args.write)
