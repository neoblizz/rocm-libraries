#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval10.refill [--write]

Replay the S12 price-mover supplement without changing the E and F scores.
"""

import argparse

from eval10 import panel, score, timed
from graph_origami.evidence import ROOT, encode, parse, require, sha, verified
from perfwave9.panel import save


SCORES = {'E': 'ecc2b513b9b', 'F': '7c0711a7c9a'}
OUTPUT = ROOT / 'graph/edits/codex-eval10-s12.json'


def support(group, frame, release):
    require(frame['cohort'] == release['panel'] == group and tuple(release['methods']) == score.METHODS[group]
            and release['rows'].keys() == {row['id'] for row in frame['rows']}, 'different S12 forecast')
    changed = []
    for row in frame['rows']:
        case = row['id']
        size = frame['kernels'][row['uid']]['recipe']['size']
        capacity = 304 * size['CUOccupancy']
        require(row['parts'] == (2 if row['natural'] == 1 else 1), 'different S12 intervention')

        def cohorts(parts):
            return (row['tiles'] * parts + capacity - 1) // capacity

        if row['natural'] > 1:
            require(size['globalSplitU'] == -1 and row['tiles'] * row['natural'] <= 304
                    and cohorts(row['natural']) == cohorts(row['parts']) == 1, 'not an automatic removal')
        moves = cohorts(row['natural']) != cohorts(row['parts'])
        prices = dict(zip(release['methods'], release['rows'][case], strict=True))
        require(moves == (prices[score.REFILL[group]] != prices['F2']), 'mover not explained by cohorts')
        if moves:
            changed.append(case)
    return changed


def supplement(group):
    revision = SCORES[group]
    release = verified(timed.path(group, 'release.json'), timed.ARCHIVED[group])
    active = support(group, panel.plan(group), parse(release))
    require(len(active) == {'E': 103, 'F': 84}[group], 'different S12 support')
    raw = verified(timed.path(group, 'labels.jsonl'), revision)
    labels = [parse(line) for line in raw.splitlines()]
    original = parse(verified(timed.path(group, 'score.json'), revision))
    require(original['source']['labels_sha256'] == sha(raw) and original['source']['release_sha256'] == sha(release)
            and [row['case'] for row in labels if row['predicted_pct'][score.REFILL[group]] != row['predicted_pct']['F2']]
            == active, 'S12 data drift')
    cells = {cell: score.restricted(group, [row for row in labels if row['cell'] == cell]) for cell in original['cells']}
    return dict(forecast_sha256=original['source']['forecast_sha256'], labels_sha256=sha(raw),
                unchanged_full_panel=original['key_secondary'], restricted=score.restricted(group, labels),
                changed_in_plan_order=active, by_cell=cells)


def record():
    return dict(schema='eval10/refill/1', architecture='gfx942', regime='S12, 750 W, strict USO1, incumbent GSU',
                nodes=['GlobalSplitU', 'SummationSplit', 'GRID_FILL', 'TIME'],
                edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'], structural_changes=[],
                ops=dict(weight='Replace F2 by F2 plus incremental main-frontier refill cost; no selection'),
                predicted_delta=dict(path='GlobalSplitU -> resident cohorts -> GRID_FILL -> TIME',
                    files=['graph/eval10/e-release.json', 'graph/eval10/f-release.json'],
                    support='H(T) != H(S), H(g) = ceil(tiles*g/(304*CUOccupancy)); exactly the two prices differing',
                    timing='Forecast-only support. Steering specified S12 before E label publication, after local E score.'),
                measured_delta={group: supplement(group) for group in SCORES},
                recovery=dict(decision='No enablement. Automatic removals exercise no refill term in these panels.'),
                evidence=['graph/eval10/e-labels.jsonl', 'graph/eval10/f-labels.jsonl', 'notes/codex-eval10.md E13/E14'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = record()
    raw = encode(result)
    save(OUTPUT, raw, args.write)
    print(sha(raw), {group: item['restricted']['changed'] for group, item in result['measured_delta'].items()})
