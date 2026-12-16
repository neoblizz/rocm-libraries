#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_compare.py [--check] (requires the two pinned Git revisions).

Same-outcome prior comparison. Run only the reviewed, pinned graph-core code
in a private temporary tree. Never run a moving branch or execute input data.
"""

import argparse
import sys
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from codex_graph_audit import FIRST, records, text
from codex_graph_evidence import OUT, check, collect, publish, table
from codex_graph_model import metrics, pattern, trace, widths


EVALUATION = 'a5287ab0774aa85d9e249759ee6a292fcfc89ffe'
V3 = '8ac4c8e47ea5952de6a5328bb739a71811569bb8'
COVERAGE = 'e6bef3f4fed7fce376ba1bab4360a8239438c675'
DECISIONS = '0f454eb8040e338aa2beab89e3c2b0ec8664231e'
SCORECARD = 'ba543d92523a7c00558cca0d6e22a8b1fffada06'
GATED = '92b1072857a258166a4909a34e51ea2e15bcf3b3'
PRECISE = '4b7f69db69dc02f873eabe08ba181924a2cf1a0c'
ACTIONS = {
    'uso1': 'clamp', 'uso2_col': 'column', 'v1_su0': 'clamp', 'v1b_su0': 'clamp',
    'v2_su0_incumbent': 'clamp', 'env_su0': 'clamp', 'env_map0': 'map0', 'env_map1': 'map1',
    'uso_col_col': 'column', 'uso_col_uso1': 'clamp', 'uso_col_map0': 'map0',
    'sk_sk3': 'sk3', 'sk_sk5_ws': 'hybrid_static', 'ws_QA': 'queue', 'ws_SA': 'steal',
    'ws_SQ': 'steal_increment',
}


def matches(revision):
    local = {(row.source, row.edit): row for row in collect() if row.scope == 'test'
             and 'null CI fails' not in row.detail}
    for peer in records(revision, 'graph/measurements.csv').values():
        edit = peer['edit_id']
        action = ACTIONS.get(edit)
        if edit.startswith(('remap_r2_', 'remap_strip_')):
            action = 'clamp' if edit.endswith('off') else edit.split('_')[-1]
        row = local.get((peer['source'], action))
        if not row or peer['valid'] != 'yes':
            continue
        reference = 'add_node(StreamK,WA=queue)' if row.reference == 'queue' else ''
        check(peer['base_edit'] == reference, 'different reference: ' + row.key)
        if edit.startswith(('env_', 'uso_col_')) and row.count != 1:
            continue
        check(abs(row.delta_pct - float(peer['meas_pct'])) <= 0.00051, 'outcome drift: ' + row.key)
        regime = row.regime
        check(regime.problem == (peer['arch'], *[int(peer[key]) for key in ('M', 'N', 'K', 'batch')]),
              'different problem: ' + row.key)
        check(regime.tile == tuple(int(peer[key]) for key in ('MT0', 'MT1', 'DU')), 'different tile: ' + row.key)
        check(regime.layout == peer['transA'] + peer['transB'], 'different layout: ' + row.key)
        check(regime.gsu == int(peer['GSU_inc'] or 1), 'different GSU: ' + row.key)
        if row.case == 'stream':
            panel = row.edit
            if (widths(peer['dtype'].replace('fp8', 'f8'))[:2] != widths(regime.dtype)[:2]
                    or regime.ws_bytes != 4):
                panel = 'width mismatch (diagnostic)'
        elif ((regime.stagger, regime.mapping, regime.shift)
              != tuple(int(peer[key]) for key in ('SU', 'mapping', 'shift'))):
            panel = 'stagger mismatch (diagnostic)'
        elif row.study in ('r2', 'r2-col'):
            panel = row.study + '-' + row.edit
        elif row.study.endswith('-bench'):
            panel = 'remap-' + ('clamp' if row.edit == 'clamp' else 'prepacked')
        elif row.study.startswith('graph_edit'):
            panel = 'v1-v1b-v2-clamp'
        else:
            panel = 'single-repeat-' + row.case
        yield panel, row, peer


def load_peer(directory, revision):
    check(revision in (FIRST, EVALUATION, '59a75479b6f', '33466f469a0', V3, COVERAGE, DECISIONS, SCORECARD,
                       GATED, PRECISE),
          'unreviewed model revision')
    tools = Path(directory) / 'tools'
    tools.mkdir()
    for module in ('graph_core', 'graph_core_ingest', 'feature_enable', 'streamk_corpus', 'logic_param_stats'):
        check(module not in sys.modules, 'run each peer revision in a fresh process')
        path = f'tools/{module}.py'
        (Path(directory) / path).write_text(text(revision, path))
    sys.path.insert(0, str(tools))
    import graph_core
    import graph_core_ingest

    return graph_core, graph_core_ingest


def compare(directory):
    graph_core, graph_core_ingest = load_peer(directory, FIRST)
    prior = graph_core.load_constants(None)
    for panel, row, peer in matches(FIRST):
        cell = graph_core_ingest.row_cell(peer)
        cell.pop('base_us', None)
        cell, _, refusals = graph_core.apply_edit(cell, graph_core.parse_edit(peer['base_edit']))
        check(not refusals, 'refused base: ' + row.key)
        result = graph_core.predict(cell, graph_core.parse_edit(peer['edit']), prior)
        check(result.get('delta_pct') is not None and not result['refusals'], 'unpriced edit: ' + row.key)
        yield row, dict(panel=panel, key=row.key, mid=peer['mid'], context=pattern(row),
                        independent_pct=trace(row.regime, row.edit).delta(), core_pct=result['delta_pct'],
                        observed_pct=row.delta_pct, noise_pct=row.noise_pct)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        paired = list(compare(directory))
    check(len(paired) == len({row.key for row, _ in paired}), 'duplicate treatment')
    publish(OUT / 'paired-priors.csv', table([result for _, result in paired]), args.check)
    panels = defaultdict(list)
    for row, result in paired:
        panels[result['panel']].append((row, result))
    print('panel, n; rho/median_abs_log/in_noise/within_1pp for independent, then core')
    for panel, pairs in sorted(panels.items()):
        samples, predictions = zip(*pairs)
        summary = []
        for price in ('independent_pct', 'core_pct'):
            stats = metrics(samples, [record[price] for record in predictions])
            summary.append('/'.join('NA' if stats[key] is None else f'{stats[key]:.4f}'
                                    for key in ('rho', 'med_abs_log', 'within_noise', 'within_1pp')))
        print(panel, len(samples), *summary)


if __name__ == '__main__':
    main()
