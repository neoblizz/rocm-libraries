#!/usr/bin/env python3
"""Usage: codex_review_skdesign3.py MAG_REV SERVICE_REV — check all 30 designs and 240 blind prices, CPU only."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from importlib import import_module
from itertools import combinations
import json
import math
import subprocess

from codex_review_archive2 import keyed
from codex_review_corefolds import load
from codex_review_disjoint import HISTORY
from codex_review_graphrows import ROOT, Snapshot, exact
from codex_review_mag import DESIGN, PEER, digest, dimensions, pair, project
from codex_review_mag_guard import MANIFEST, reader
from codex_review_mag_id import close
from codex_review_serial import bounds, interval
from codex_review_skprobe3 import inputs
from codex_review_queue import require
from codex_review_tier3 import PLAN, PRIOR, REMOTE


P3 = 'data/feature_enable_p3_cells_gfx942.csv'
TYPES = {'0': ('f32', 4), '7': ('bf16', 2), '11': ('fp8', 1)}
ARM = 'add_node(StreamK)'
FIELDS = 'tiles iters grid_used whole segs dp_path sk_path fix fix_bytes n_inside traffic_sk bw_tier_Bpus tier'.split()
FIELDS += ['t_est_us', 'degraded', 'stratum']
STUDY_CSVS = '88e558aa434a262e8b0c8ed7cf0f52a27e06c62c7b90b084302e76112737d120'
SERVICE_CSVS = '79bc00ab546ef2304f294b74f2716dd74d19564798effa53a750defb12d026af'


def orientations(shapes):
    return shapes | {(width, height, depth) for height, width, depth in shapes}


def operands(shapes):
    return {(side, depth) for side, _, depth in orientations(shapes)}


def csv_additions(snapshot):
    revisions = subprocess.check_output(['git', 'diff', '--no-renames', '--name-status', HISTORY, snapshot.rev, '--',
                                         'polymorphic-tensile/*.csv'], text=True, cwd=ROOT).splitlines()
    require(all(line.startswith('A\tpolymorphic-tensile/') for line in revisions), 'modified history')
    paths = [line.split('/', 1)[1] for line in revisions]
    return {path: digest(snapshot, path) for path in paths}


def study_csvs(files):
    service = {path for path in files if path.startswith('graph/codex-2/')}
    study = files.keys() - service
    frames = [(study, STUDY_CSVS)]
    if service:
        frames.append((service, SERVICE_CSVS))
    for paths, expected in frames:
        inventory = ''.join(f'{files[path]}  {path}\n' for path in sorted(paths))
        require(len(paths) == 12 and sha256(inventory.encode()).hexdigest() == expected, 'unexpected CSV roster')
    return sorted(study)


def history(source, service, plan):
    explicit, _ = project(Snapshot(HISTORY))
    with reader(source, ('graph_core', 'graph_mag_design'), ()) as (design, _):
        design.PT = str(ROOT / 'polymorphic-tensile')
        design.BASE_REF = HISTORY
        problems, reserved, _, _, manifest, count = design.used_problems()
        require(manifest == MANIFEST and count == 185 and explicit <= problems, 'base frame')
        require(problems == orientations(problems) and reserved == operands(problems), 'axis reservations')
    parent = Snapshot(source.rev + '^')
    revisions = study_csvs(csv_additions(parent))
    additions = {dimensions(row, 'MNK') for path in (DESIGN, PLAN) for row in parent.csv(path).values()}
    current = problems | orientations(additions)
    for name in revisions:
        for row in parent.csv(name).values():
            if 'problem' in row:
                _, height, width, depth, _ = row['problem'].split('|')
                require(tuple(map(int, (height, width, depth))) in current, name)
            elif 'M' in row:
                require(dimensions(row, 'MNK') in additions, name)
            else:
                roster = PLAN if 'split' in name else DESIGN
                require(row['cell_id'] in {cell['cell_id'] for cell in parent.csv(roster).values()}, name)
    print('base + additions CSVs, symmetrized problems and operand pairs', count + len(revisions), len(current),
          len(operands(current)))
    for name, sha in REMOTE.items():
        path = f'graph/codex-2/{name}.txt'
        require(digest(service, path) == sha, path)
        found = Counter(tuple(map(int, line.split()[3:6])) for line in service.text(path).splitlines()
                        if line.startswith('BIND '))
        require(found == ({} if name == 'service' else {shape: 2 for shape in PEER}), name)
    current |= orientations(PEER)
    cases = {key: dimensions(row, 'MNK') for key, row in plan.items()}
    shapes = set(cases.values())
    require(len(shapes) == 30 and not current & shapes and not operands(current) & operands(shapes), 'design collision')
    common = [(left, right) for left, right in combinations(cases, 2)
              if operands({cases[left]}) & operands({cases[right]})]
    print('disjoint from extended frame', len(current), len(operands(current)), 'internal operand overlap', common)


def config(row, kernel):
    dtype, size = TYPES[kernel['pt_DataType']]
    group = 'Equality' if kernel['cell'] in ('8', '11') else 'GridBased'
    exact(kernel, group='gfx942/' + group, cu=304, ws_bpe=4, pt_DataTypeA=kernel['pt_DataType'],
          pt_DataTypeB=kernel['pt_DataType'], pt_DestDataType=kernel['pt_DataType'],
          pt_TransposeA=row['transA'] == 'T', pt_TransposeB=row['transB'] == 'T')
    exact(row, MT0=kernel['mt0'], MT1=kernel['mt1'], DU=kernel['depthu'], dtype=dtype, kernel='K' + kernel['cell'])
    height, width, depth = dimensions(row, 'MNK')
    tile_a, tile_b, block = dimensions(row, ('MT0', 'MT1', 'DU'))
    tiles = math.ceil(height / tile_a) * math.ceil(width / tile_b)
    auto = kernel['gsu'] == '-1'
    split = int(kernel['gsu']) if not auto else import_module('feature_enable').auto_gsu(
        tiles, height, width, 1, depth, tile_a, tile_b, block, 304)
    require(split == 1 and kernel['occupancy'] == kernel['gsu'], 'incumbent split or occupancy')
    exact(row, tiles=tiles, iters=math.ceil(depth / block), GSU_inc=split)
    cell = dict(arch='gfx942', layoutA='natural', transA=row['transA'], transB=row['transB'], dtype=dtype, batch=1,
                M=height, N=width, K=depth, MT0=tile_a, MT1=tile_b, DU=block, bpe_d=size, ws_bpe=4, GSU_inc=1, GSU=1)
    if not auto:
        cell['occupancy'] = 1
    return cell


def check_path(graph, row, kernel, entry):
    cell = config(row, kernel)
    (base, _), (target, _) = pair(graph, cell, change=ARM)
    require(target['TPS'] == 'SK' and not target.get('WQS') and all(target[key] == base[key] for key in cell), 'edit')
    path = graph.streamk_structure(target)
    require(path and not path['degraded'] and path['gsu_eff'] == 1 and path['tier'] == 'MALL', 'service regime')
    close(entry['structure'], {field: path[field] for field in FIELDS}, row['cell'])
    require(entry['priced'] and entry['problem'] == list(dimensions(row, 'MNK')) and
            all(entry[key] == row[key] for key in ['kernel', 'stratum', 'declared']), 'entry mismatch')
    exact(row, **entry['probe'])
    exact(row, tiles=path['tiles'], iters=path['iters'], grid=path['grid_used'], whole=int(path['whole']),
          segs=path['segs'], sk_path=path['sk_path'], dp_path=path['dp_path'], probe_tiles=path['tiles'],
          probe_final=path['grid_used'], host_stratum=path['stratum'].split(':')[0], fix=round(path['fix'], 6),
          path_ratio=round(path['path_ratio'], 6), t_est_us=round(path['t_est_us'], 4),
          floor_us=round(path['traffic_sk'] / path['bw_tier_Bpus'], 4))
    tiles, workers, steps = path['tiles'], path['grid_used'], path['iters']
    require(path['dp_path'] == math.ceil(tiles / 304) * steps and path['sk_path'] == math.ceil(tiles*steps / workers),
            'critical path')
    stratum, ratio = row['stratum'], path['path_ratio']
    if stratum == 'W':
        require(ratio == 1 and workers == 304 and tiles == 304 * path['segs'] and not path['n_inside'], 'ladder')
    elif stratum == 'P':
        require(workers < tiles and path['n_inside'] and (ratio < 1 if row['declared'] == 'ratio<1' else ratio > 1),
                'partial split')
    elif stratum == 'S':
        require(workers == tiles * int(row['declared'].split('=')[1]) and tiles < 304, 'skinny split')
    else:
        require(stratum == 'C' and tiles == workers and path['whole'], 'control')
    return path


def percentage(path, constants, anchor=None):
    duration = path['t_est_us'] + constants['t_fixed_us'] if anchor is None else anchor
    work = max(.05 * duration, duration - constants['t_fixed_us'])
    extra = max(work * (path['path_ratio'] - 1), path['traffic_sk'] / path['bw_tier_Bpus'] - work)
    if path['whole'] and path['dp_path'] == path['sk_path']:
        extra = 0.
    extra += constants['sk_fixed_us'] + path['segs'] * constants['sk_tile_us']
    return max(-99., 100 * extra / duration)


def replay(source, plan, frozen):
    require(frozen['edit'] == ARM, 'action')
    limits = bounds(source)
    kernels = keyed(source.csv(P3).values(), 'cell')
    paths, held = {}, defaultdict(list)
    with load(source) as graph:
        prior = graph.load_constants(None)
        calibrated = prior | {key: item['value'] for key, item in json.loads(source.text(PRIOR))['constants'].items()}
        settings = dict(priors=prior, phase1_calibrated=calibrated)
        close(frozen['constants'], settings, 'published constants')
        for key, entry in zip(plan, frozen['cells'], strict=True):
            row = plan[key]
            path = check_path(graph, row, kernels[row['src_cell'],], entry)
            paths[key] = path
            if row['stratum'] == 'W' and not path['whole']:
                held['W with active floor rule'].append(key)
            if row['probe_reduction'] == 'parallel(DP)':
                held['parallel'].append(key)
            elif int(row['probe_skTiles']) < path['tiles'] and row['stratum'] == 'P':
                held['partial plus full tiles'].append(key)
            for name, vector in settings.items():
                for factor in (None, .5, 1, 2):
                    duration = path['t_est_us'] + vector['t_fixed_us']
                    anchor = None if factor is None else factor * duration
                    value = percentage(path, vector, anchor)
                    check = max(-99., 100 * graph.streamk_from_structure(path, vector, False, anchor))
                    close(value, check, 'structural formula')
                    published = (entry['structure_arm_pct'][name] if factor is None else
                                 entry['anchored_pct_at'][name][f'{factor:g}x_test'])
                    close(value, published, key, 5.001e-7)
                    low, high = interval(path, anchor or duration, False, limits, True)
                    require(low - 1e-9 <= value <= high + 1e-9, 'signed envelope')
                    if row['stratum'] == 'W' and factor is not None:
                        cost = vector['sk_fixed_us'] + vector['sk_tile_us'] * path['segs']
                        if value * anchor / 100 > cost + 1e-9:
                            held[f'W above pure overhead {name} {factor:g}'].append(key)
    require(Counter(row['stratum'] for row in plan.values()) == dict(W=10, P=10, C=3, S=7), 'strata')
    print('30 paths, 240 predictions', dict(held))
    return paths


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    parser.add_argument('service')
    args = parser.parse_args()
    source, plan, frozen = inputs(Snapshot(args.mag))
    replay(source, plan, frozen)
    history(source, Snapshot(args.service), plan)
