#!/usr/bin/env python3
"""Usage: report.py TRUSTED_DATA_DIR RUN_DIR [--expect-run ID] [--export NEW_DIR] (verified ABBA)."""

import argparse
import csv
from pathlib import Path
from statistics import mean, stdev

from evidence import CELLS, ITERS, PANEL_ID, Contract, require


def delta(numerator, denominator):
    return 100 * (numerator / denominator - 1)


def summarize(contract, records):
    for cell in CELLS:
        samples = {arm: [[] for _ in range(6)] for arm in 'AQS'}
        for (key, arm, phase, block, _), record in records.items():
            if key == cell and phase == 'time':
                samples[arm][block].append(record['us'])
        require(all(len(pair) == 2 for blocks in samples.values() for pair in blocks), 'incomplete blocks')
        for contrast in ('QA', 'SA', 'SQ'):
            changed, base = (samples[arm] for arm in contrast)
            times = [value for pair in changed for value in pair]
            controls = [value for pair in base for value in pair]
            paired = [delta(mean(pair), mean(control)) for pair, control in zip(changed, base, strict=True)]
            null = max(abs(delta(last, first)) for first, last in base)
            floor = max(1.0, null, 100 * stdev(times) / mean(times), 100 * stdev(controls) / mean(controls),
                        stdev(paired))
            average = delta(mean(times), mean(controls))
            minimum = delta(min(times), min(controls))
            prediction = contract.plan[cell]['prediction'][contrast]
            verdict = ('faster' if max(average, minimum) < -floor else
                       'slower' if min(average, minimum) > floor else 'unresolved')
            yield dict(cell=cell, pair=contrast, predicted_pct=prediction,
                       base_us=mean(controls), base_sd_us=stdev(controls), edit_us=mean(times),
                       edit_sd_us=stdev(times), mean_pct=average, min_pct=minimum,
                       paired_sd_pp=stdev(paired), null_pct=null, floor_pct=floor, result=verdict)


def slots(contract, records):
    for (cell, arm, phase, block, position), result in records.items():
        variant = contract.plan[cell]['arms'][arm]
        steals = ';'.join(' '.join(map(str, vector)) for vector in result.get('steals', []))
        yield dict(cell=cell, arm=arm, phase=phase, block=block, position=position,
                   index=contract.build['pins'][cell + arm]['index'], uid=variant['uid'],
                   grid=variant['grid'], items=variant['items'], workspace=variant['workspace'],
                   hot_iters=ITERS[cell] if phase == 'time' else '', us=result.get('us', ''),
                   norm=result.get('norm', ''), stolen_by_victim=steals)


def save(path, rows):
    with path.open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator='\n')
        writer.writeheader()
        for row in rows:
            writer.writerow({key: round(value, 7) if key != 'norm' and isinstance(value, float) else value
                             for key, value in row.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('run', type=Path)
    parser.add_argument('--expect-run', default=PANEL_ID)
    parser.add_argument('--export', type=Path)
    args = parser.parse_args()
    study = Contract(args.data)
    observations = study.replay(args.run, args.expect_run)
    rows = list(summarize(study, observations))
    print('Cell Pair    Pred   Mean    Min   Floor   Result')
    for row in rows:
        print('{cell:>4} {pair:>4} {predicted_pct:7.2f} {mean_pct:6.2f} {min_pct:6.2f} '
              '{floor_pct:7.2f}   {result}'.format(**row))
    if args.export:
        args.export.mkdir()
        save(args.export / 'codex_ws_measured.csv', rows)
        save(args.export / 'codex_ws_slots.csv', list(slots(study, observations)))
