#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph2_compare.py [--check] [--peer COMMIT] (read frozen Git blobs only)."""

import argparse
import json
import math
import re
import subprocess
from collections import defaultdict
from dataclasses import replace
from statistics import median

from codex_graph2 import IDENTIFY
from codex_graph2_common import locked_roster
from codex_graph2_freeze import OUT, ROOT, check, digest, publish, records, snapshot, table
from codex_graph2_score import paired


PEER = '5f3004ab67b87ff7726a3a76fe060280e0eb3cb3'
ROSTER = '0fba287aab89eb15aab932b66d2f009048088b82d6daa4a77286ad0d18aa8147'
FREEZE = 'graph/edits/graph-mag-heldout-frozen.json'
PRICES = 'graph/eval/graph-mag-predictions.csv'
DESIGN = 'data/graph_mag_idset_gfx1201.csv'
CELLS = 'data/graph_mag_id_cells_gfx1201.csv'
DIGESTS = {
    FREEZE: '4b021ad792033f6754d3cced625416c3a7534adc6b72020b43514dce4d0d3c70',
    PRICES: 'd0b00ace74e0b87285b46524435d26d7db0667597fb40dea796d1768eeed1d68',
    DESIGN: 'db90561d74c93cafe3d6b7624a8f9c3eb639eca77ecf8d686605567ab37ef3ec',
    CELLS: 'cd8db31749c87407a27c22bada710b1365cd6c6a50a2fc3a80173305e05b5fde',
    'graph/eval/graph-mag-predictions.json': 'd6050caf81912a9b15d9c675c9fa69efe5e7a516549b287a2db9542fa2a87a7c',
}
FLOOR_PREFIX = ('measured', 'median |null', 'cost-window null', 'source SD of N/A')


def peer_revision():
    """Locate the freeze after a history rewrite; peer_files still binds every byte."""
    def exists(ref):
        return subprocess.run(['git', 'rev-parse', '--quiet', '--verify', ref + '^{commit}'],
                              cwd=ROOT, stdout=subprocess.DEVNULL).returncode == 0

    if exists(PEER):
        return PEER
    branch = 'refs/remotes/origin/pt/graph-mag'
    commits = subprocess.check_output(['git', 'log', '-2', '--diff-filter=A', '--format=%H',
                                       branch if exists(branch) else 'HEAD', '--', FREEZE], cwd=ROOT).splitlines()
    check(len(commits) == 1, 'need one peer freeze; fetch origin/pt/graph-mag or specify --peer COMMIT')
    return commits[0].decode('ascii')


def git_blob(revision, path):
    check(re.fullmatch('[a-f0-9]{40}', revision), 'use a full commit ID')
    return subprocess.check_output(['git', 'cat-file', 'blob', f'{revision}:polymorphic-tensile/{path}'], cwd=ROOT)


def peer_files(revision):
    data = {path: git_blob(revision, path) for path in DIGESTS}
    check(all(digest(data[path]) == expected for path, expected in DIGESTS.items()), 'unpublished peer bytes')
    record = json.loads(data[FREEZE])
    check(record['predictions'] == dict(path=PRICES, rows=893, sha256=DIGESTS[PRICES]), 'wrong freeze')
    inputs = record['inputs']
    for path, expected in inputs['tools'].items():
        check(digest(git_blob(revision, path)) == expected, 'peer tool drift')
    for key in ('measurements', 'constants'):
        path = inputs[key]['path']
        data[path] = git_blob(revision, path)
        check(digest(data[path]) == inputs[key]['sha256'], 'peer input drift')
    check(data['graph/measurements.csv'] == snapshot('graph/measurements.csv'), 'different canonical panel')
    return data


def verify_design(design, cells):
    reserved = {(cell.rows, cell.depth) for cell, _ in IDENTIFY.values()}
    seen, kept = set(), set()
    for (_, plan), (_, result) in zip(records(design), records(cells), strict=True):
        fields = ('cell_id', 'M', 'N', 'K', 'dtype', 'rho_band', 'token_band', 'k_band')
        check(all(plan[key] == result[key] for key in fields), 'changed peer ID')
        check(plan['layout'] == 'TN' and plan['batch'] == '1' and plan['cell_id'] not in seen
              and not {(int(plan[key]), int(plan['K'])) for key in ('M', 'N')}.intersection(reserved),
              'identification overlap')
        seen.add(plan['cell_id'])
        check(result['retained'] in ('0', '1'), 'invalid retention')
        if result['retained'] == '1':
            check(result['rounds0'] == result['rounds1'] == '15' and result['pin'].isdigit(), 'peer repeats')
            kept.add(plan['cell_id'])
    check(len(seen) == 108 and len(kept) == 92, 'different peer identification population')


def verify_price(row, base):
    family = 'streamk+ws' if base['case'] in ('streamk', 'work_stealing') else base['case']
    kind = ('ws' if base['edit_id'] == 'ws_SQ' else 'sk') if family == 'streamk+ws' else (
        'kring' if family == 'codegen_kring' else 'camp')
    problem = '|'.join(base[key] for key in ('arch', 'M', 'N', 'K', 'batch'))
    floor = int(bool(base['noise_pct']) and base['noise_kind'].startswith(FLOOR_PREFIX))
    check(all(row[key] == base[key] for key in ('mid', 'case', 'meas_pct', 'noise_pct', 'rho_band', 'token_band'))
          and row['problem'] == problem and row['family'] == family and row['kind'] == kind
          and row['noise_is_floor'] == str(floor), 'peer binding')
    check(row['id_gated_anchored_abstain'] == row['id_gated_structure_abstain'] in ('0', '1'), 'gate mask')
    abstain = row['id_gated_structure_abstain'] == '1'
    prices = {}
    for arm in ('structure', 'anchored'):
        normal, gated = [float(row[f'id_{tag}{arm}_pct']) for tag in ('', 'gated_')]
        check(all(-100 < value < math.inf for value in (normal, gated)), 'nonphysical peer price')
        if row['rho_band'] == 'memory' or kind in ('sk', 'ws'):
            check(not abstain and normal == gated, 'ineligible abstention')
        if abstain:
            check(abs(gated) <= 0.000101, 'nonzero abstention')
        prices['peer_' + arm] = normal
        prices['peer_gated_' + arm] = 0.0 if abstain else gated
    return prices, abstain


def read_peer(revision):
    data = peer_files(revision)
    verify_design(data[DESIGN], data[CELLS])
    active = {row['mid']: row for _, row in records(data['graph/measurements.csv'])
              if row['valid'] == 'yes' and not row['exclude']}
    output = {}
    for line, row in records(data[PRICES]):
        check(row['mid'] in active, 'unexpected or repeated peer ID')
        prices, abstain = verify_price(row, active.pop(row['mid']))
        output[row['mid']] = (line, prices, abstain, row['rho_band'])
    check(not active and len(output) == 893, 'incomplete peer support')
    return output


def comparisons(revision):
    check(digest((OUT / 'common-roster.csv').read_bytes()) == ROSTER, 'changed comparison roster')
    peers = read_peer(revision)
    for entry, item, own in locked_roster(True):
        line, other, abstain, band = peers.pop(entry['mid'])
        prices = {key: own[key] for key in ('zero', 'prior', 'identified')} | other
        yield dict(**entry, peer_line=line, band=band, peer_abstain=abstain, **other), item, prices


def groups(row, item):
    if row['panel'] == 'option-B':
        yield 'option-B', 'all'
        yield 'option-B', item.case
        return
    yield 'historical', 'all'
    yield 'historical', item.case
    if row['scope'] != 'indexed':
        return
    yield 'indexed', 'all'
    yield 'indexed', item.case
    yield 'indexed-mask', 'abstained' if row['peer_abstain'] else 'priced'
    if item.case == 'removal':
        yield 'indexed-removal', row['band']
    if item.case == 'stream':
        yield 'indexed-stream', 'g>1' if item.regime.gsu > 1 else 'g=1'
        yield 'indexed-stream', 'static' if item.edit in ('hybrid_static', 'sk3') else item.edit


def loss(price, measured):
    return abs(math.log1p(price / 100) - math.log1p(measured / 100))


def statistics(panel):
    cohorts = defaultdict(list)
    for row, item, prices in panel:
        for label in groups(row, item):
            cohorts[label].append((row, item, prices))
    for (label, family), samples in sorted(cohorts.items()):
        records, archived, forecasts = zip(*samples)
        items = [replace(item, delta_pct=row['canonical_pct']) for item, row in zip(archived, records, strict=True)]
        for name in forecasts[0]:
            prices = [entry[name] for entry in forecasts]
            summary = paired(items, prices)
            gated = name.startswith('peer_gated_')
            gains = [loss(entry[name], item.delta_pct) - loss(entry['identified'], item.delta_pct)
                     for item, entry in zip(items, forecasts, strict=True)]
            alternate = [loss(entry[name], item.delta_pct) for item, entry in zip(archived, forecasts, strict=True)]
            yield dict(panel=label, family=family, model=name, n=len(items), problems=summary['groups'],
                       abstained=sum(row['peer_abstain'] for row in records) if gated else 0,
                       med_abs_log=summary['med_abs_log'], zero=summary['zero_med_abs_log'],
                       problem_log=summary['problem_log'], problem_zero=summary['problem_zero'],
                       rho=None if gated else summary['rho'], within_1pp=summary['within_1pp'],
                       local_reduction_log=median(alternate), local_better=sum(gain > 0 for gain in gains),
                       local_tied=gains.count(0), local_worse=sum(gain < 0 for gain in gains))


def run(revision, verify):
    panel = list(comparisons(revision))
    summary = list(statistics(panel))
    publish(OUT / 'peer-rows.csv', table([row for row, *_ in panel]), verify)
    publish(OUT / 'peer-scores.csv', table(summary), verify)
    for row in summary:
        if row['panel'] in ('indexed', 'option-B') and row['model'] in ('identified', 'peer_structure'):
            print('{panel}:{family} {model} n={n} med={med_abs_log:.6f} zero={zero:.6f}'.format(**row))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--peer')
    args = parser.parse_args()
    run(peer_revision() if args.peer is None else args.peer, args.check)
