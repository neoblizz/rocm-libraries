"""Usage: imported by sweep12p.counters to identify one ordered, complete gate capture."""

from itertools import permutations
from statistics import median

from add11 import reader
from graph_origami.evidence import require


def attribute(rows, expected, metrics):
    stages = sorted({post for _, post, _ in expected})
    require(stages in ([0], [0, 1]) and len({row['id'] for row in rows}) == len(rows), 'invalid dispatches')
    matches = []
    for assignment in permutations({row['kernel'] for row in rows}, len(stages)):
        chosen = [row for row in rows if row['kernel'] in assignment]
        if len(chosen) == len(expected) and all(row['kernel'] == assignment[post] and
                reader.geometry(row) == tuple(grid) for row, (_, post, grid) in zip(chosen, expected)):
            matches.append(chosen)
    require(len(matches) == 1, 'incomplete or ambiguous ordered launch assignment')
    chosen, = matches
    require(all(left['end'] <= right['start'] and left['id'] < right['id'] and left['queue'] == right['queue']
                for left, right in zip(chosen, chosen[1:])), 'dispatch order')
    result = {}
    for row, (arm, post, _) in zip(chosen, expected):
        if 'SQ_WAVES_sum' in metrics:
            require(metrics[0] == 'SQ_WAVES_sum' and reader.valid_waves(row), 'wave mismatch')
        else:
            require(sum(row['counts'][metrics.index(f'PT_W_{index}')] for index in range(8)) ==
                    row['groups'] * (row['width'] // 64), 'per-XCD wave mismatch')
        result.setdefault(arm + ('-helper' if post else '-main'), []).append([row['end'] - row['start'], *row['counts']])
    require(all(len(values) == 8 for values in result.values()), 'incomplete launches')
    return {key: list(map(median, zip(*values))) for key, values in result.items()}
