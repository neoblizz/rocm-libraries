#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_fill_score.py [--check]  # M2 fixed-model external comparison."""

import argparse
from collections import defaultdict
from datetime import datetime
import json
from math import isfinite
from statistics import median
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch

from codex_mech import require
from codex_mech_bounds import split_bounds
from codex_mech_cross_split import ARMS, DESIGN, PROBES, SET, TARGET, roster
from codex_mech_graph import BASE, EDITS, MODEL, OUT, SCHEMA, publish, source
from codex_mech_panel import geometry, integer, rate
from codex_mech_peer_split import OURS, PEER_SHA, contrast, frozen
from codex_mech_replay import RAW, digest, exact, index, number, parse, pinned
from codex_mech_score import DRAWS, SEED, loss, summarize


COMPARE = '3829472704d4aa0204471e936f457a4b80996271'
CELLS = 'data/graph_mag2_m2_cells_gfx1201.csv'
MANIFEST = 'data/graph_mag2_m2_raw_manifest.txt'
TIMING = '767e3ab34dcf742b8fde41901f8d8c0d00199645'
PINS = {CELLS: '1fd251c0af04e2096e7f2320c76f39c1308abd98097ba5e1d697c98b42bbe8a6',
        MANIFEST: '0eb32833e30411f496800b48dcf2c4b4543abe720bf9f8ccd609ceec94619d3f'}
MODELS = ['ours', 'fill_wgp', 'fill_cu', 'nofill', 'off', 'wgp_cut', 'zero']
FIRST_START = '2026-12-16T16:55:03-08:00'
EXTENSION_TIME = '2026-12-16T16:56:09-08:00'


def read(path):
    require(TIMING and path in PINS, 'no verified M2 archive')
    raw = source(path, TIMING)
    require(digest(raw) == PINS[path], 'unverified M2 evidence')
    return raw


def audit(peer, raw_ledger):
    """Run the base's strict split parser against pinned M2 identities, with no changes to its gates."""
    import graph_mag_split as original

    require(pinned('tools/graph_mag_split.py') == source('tools/graph_mag_split.py', DESIGN), 'reader drift')
    root = RAW / 'graph-mag-2/m2raw'
    probes, shapes = roster(PROBES), roster(SET)
    plan, active, pins, names = {}, {}, {}, {}
    for key, probe in probes.items():
        pin = integer(probe['pin'])
        require(pins.setdefault(pin, probe['uid']) == probe['uid'] and
                names.setdefault(pin, probe['solname_sha']) == probe['solname_sha'], 'conflicting pin')
        rows, cols, depth = geometry(shapes[key], 'M N K')
        plan[key] = dict(shapes[key], M=rows, N=cols, K=depth)
        if probe['admitted'] == '1':
            active[key] = probe
    builds = {row['prov'] for row in probes.values()}
    require(len(builds) == 1, 'mixed builds')
    raw = read(MANIFEST)
    files = {name.split('  ')[1] for name in raw.decode().splitlines()}
    expected = {f'probe_{key}.txt' for key in probes} | {
        f'time_{key}_rep{rep}.txt' for key in active for rep in range(4)}
    require(original.manifest_text(root).encode() == raw and files == expected, 'unmatched raw files')
    with TemporaryDirectory() as directory:
        manifest = Path(directory) / 'manifest.txt'
        manifest.write_bytes(raw)
        with patch.multiple(original, PROV_PIN=builds.pop(), FREEZE_TS=peer['freeze_ts'], PIN_UID=pins,
                            SOLNAME_SHA=names, MANIFEST=str(manifest), MANIFEST_SHA=PINS[MANIFEST],
                            set_rows=lambda: {key: plan[key] for key in active}, load_probe=lambda: active):
            for key, probe in probes.items():
                packet = original.parse_probe(root / f'probe_{key}.txt', plan[key])
                exact(probe, **packet)
            replay = original.cells_table(root)
            require(original.cells_text(replay).encode() == raw_ledger, 'M2 slot reduction mismatch')
            results = index(replay, 'cell_id', 'arm')
            starts = []
            for key in active:
                for rep in range(4):
                    path = root / f'time_{key}_rep{rep}.txt'
                    with path.open() as handle:
                        match = original.HDR.fullmatch(handle.readline().rstrip('\n'))
                    require(match is not None, 'missing timing header')
                    starts.append(datetime.fromisoformat(match[8]))
                    if results[key, 'uso1']['retained'] != 1:
                        continue
                    times = original.rep_times(original.parse_time(path, plan[key], rep, active[key]))
                    for arm in ARMS:
                        printed = results[key, arm][f't_rep{rep}'] / results[key, 'uso1'][f't_rep{rep}']
                        require(abs(printed - times[arm] / times['uso1']) < .00001, 'paired rounding > .001 pp')
            require(len(starts) == 44 and min(starts).isoformat() == FIRST_START and
                    sum(stamp < datetime.fromisoformat(EXTENSION_TIME) for stamp in starts) == 6,
                    'acquisition clock discrepancy')


def nonnegative(value):
    result = number(value, -1)
    require(result >= 0, 'negative floor or CV')
    return result


def ledger(raw):
    require(digest(raw) == PINS[CELLS], 'M2 ledger hash mismatch')
    shapes, probes = roster(SET), roster(PROBES)
    rows = index([dict(row, source=f'{CELLS}:{line}') for line, row in enumerate(parse(raw), 2)], 'cell_id', 'arm')
    expected = [(key, arm) for key, probe in probes.items() if probe['admitted'] == '1' for arm in ARMS]
    require(list(rows) == expected and len(rows) == 44, 'M2 ledger coverage')
    rejected = {}
    for (key, arm), row in rows.items():
        base = rows[key, 'uso1']
        exact(row, **{field: shapes[key][field] for field in ('M', 'N', 'K', 'l2_onset_g')},
              retained=base['retained'], why=base['why'])
        if row['retained'] != '1':
            exact(row, retained=0)
            require(row['why'] != '', 'unlabelled exclusion')
            rejected[key] = row['why']
            continue
        exact(row, why='', G=ARMS[arm], reps_used='0 1 2 3', prov=probes[key]['prov'],
              **{field: base[field] for field in ('null_med_pct', 't_base_us', 't_base_med_us', 'base_max_cv',
                                                  'null_max_cv')})
        deltas = [number(row[f'd_rep{rep}'], -100) for rep in range(4)]
        times = [number(row[f't_rep{rep}']) for rep in range(4)]
        for field in ('t_base_us', 't_base_med_us'):
            number(row[field])
        for field in ('base_max_cv', 'null_max_cv', 'max_cv'):
            nonnegative(row[field])
        middle = median(deltas)
        spread = median(abs(value - middle) for value in deltas)
        null, mad, floor = [nonnegative(row[field]) for field in ('null_med_pct', 'mad_pct', 'floor_pct')]
        require(integer(row['noisy_slots']) <= 8 and null <= 3 and floor == max(mad, null) and
                abs(number(row['delta_pct'], -100) - middle) < .000101 and abs(mad - spread) < .000151 and
                abs(sum(times) / 4 - number(row['t_arm_us'])) < .000101, 'invalid repeat series or floor')
    return rows, rejected


def panels(rows, direct):
    groups = defaultdict(list)
    for row in rows:
        observed = row['paired_pct'] if direct else row['meas_pct']
        item = dict(key=row['key'], kernel=row['kernel'], problem=row['shape'],
                    losses={key: loss(value, observed) for key, value in row['predictions'].items()})
        groups['all'].append(item)
        groups[row['regime']['stratum']].append(item)
        if row['grid'] < 32:
            groups['below32'].append(item)
        elif row['grid'] < 64:
            groups['32to63'].append(item)
    return {name: summarize(group, MODELS, ['zero', 'fill_wgp', 'off', 'wgp_cut']) for name, group in groups.items()}


def combine(ours, peer, pairs, rows, rejected):
    routes = ours['routes']
    cases = index(peer['cells'], 'cell_id')
    results = []
    for record in ours['predictions']:
        key, arm = record['cell'], record['arm']
        if key in rejected:
            continue
        match = pairs[record['key']]
        base, edit = rows[key, 'uso1'], rows[key, arm]
        require(base['retained'] == edit['retained'] == '1' and match['pin'] == record['kernel'] and
                match['predictions']['ours'] == record['pred_pct'] and record['measured_pct'] is None and
                record['paths'] == routes['split']['edge_ids'], 'not the frozen contrast')
        value = rate(float(edit['delta_pct']), float(base['delta_pct']))
        paired = [100 * (float(edit[f't_rep{rep}']) / float(base[f't_rep{rep}']) - 1) for rep in range(4)]
        require(all(isfinite(item) and item > -100 for item in [value] + paired), 'invalid paired contrast')
        unit = cases[key]
        cover = min(1., unit['wg_waves'] / 4)
        fc = min(1., min(match['grid'], unit['resident']) * cover / 32)
        if match['peer_log_fill'] == 0:
            match = dict(match, predictions=dict(match['predictions'], wgp_cut=match['predictions']['fill_wgp']),
                         peer_fill_pp=0.)
        margin = max(float(base['floor_pct']), float(edit['floor_pct']))
        bound = split_bounds(dict(record, measured_pct=value), margin)
        results.append(dict(**match, cell=key, arm=arm, edit=record['edit'], base_edit=record['base_edit'],
                            kernel=record['kernel'], tile=record['tile'], identity=record['identity'],
                            mid=record['key'], regime=record['regime'], shape=record['problem'],
                            N=record['tile']['cols'], dtype='f16', pred_anchored_pct=record['pred_pct'],
                            pred_structure_pct=record['pred_pct'], terms_pp=record['terms_pp'],
                            meas_pct=value, paired_pct=median(paired), paired_repeats_pct=paired,
                            noise_pct=margin, noise_is_floor=True, consistency=bound,
                            fc_wgp=fc, meas_vs_base_pct=float(edit['delta_pct']), floor_vs_base_pct=float(edit['floor_pct']),
                            evidence=record['evidence'] + [base['source'], edit['source']]))
    require(len(index(results, 'key')) == 3 * (len(cases) - len(rejected)), 'incomplete common support')
    return results


def order_witness(ours, results):
    """Post hoc falsification: cancel the equal fill ratio, bound the remaining post traffic for every u."""
    design = index(ours['predictions'], 'key')
    pair = sorted((row for row in results if row['kernel'] == '10591' and row['N'] == 128 and row['arm'] == 's2'),
                  key=lambda row: row['tile']['depth'])
    small, large = pair
    require(small['identity'] == large['identity'] and small['regime'] == large['regime'] and
            small['tile'] == dict(large['tile'], depth=small['tile']['depth']), 'not a same-pin K contrast')
    denominator, post = [], []
    for row in pair:
        state = design[row['key']]['details']
        base, edited = state['base'], state['edit']
        require(base['service'] == edited['service'] == base['serial'] and base['shortfall'] == 3
                and edited['shortfall'] == 1 and row['grid'] == 8, 'different main service or geometry')
        denominator.append(base['serial'])
        post.append(edited['post'])
    require(post[0] == post[1] > 0 and 0 < denominator[0] < denominator[1], 'order lemma not applicable')
    scale = 100 * post[0] * (1 / denominator[0] - 1 / denominator[1])
    observed = small['meas_pct'] - large['meas_pct']
    return dict(status='post hoc model check; margins not CIs', mids=[row['mid'] for row in pair],
                formula='short K minus long K = 100*post*(1/B_short - 1/B_long)/(1+3*u_R)',
                B_bytes=denominator, post_bytes=post[0], predicted_pp_range=[scale / 4, scale],
                fixed_pp=small['pred_structure_pct'] - large['pred_structure_pct'], observed_pp=observed,
                plus_two_floors_pp=observed + sum(row['noise_pct'] for row in pair),
                paired_pp=small['paired_pct'] - large['paired_pct'],
                implication='A shared exposure cannot reverse the order. No general latency or enablement rule.')


def peer_claims(peer, results):
    """Separate check of M2 C1/C2/C3 against shipped, not the paired recovery endpoint."""
    cells = index(peer['cells'], 'cell_id')
    quarter = defaultdict(list)
    losses = []
    middle = []
    for row in results:
        value = row['meas_vs_base_pct']
        prices = cells[row['cell']]['arms'][row['arm']]
        scores = {name: loss(estimate, value) for name, estimate in dict(prices, zero=0.).items()}
        losses.append(scores)
        if row['fc_wgp'] <= .25:
            quarter[row['cell']].append(value < -row['floor_vs_base_pct'])
        if 32 <= row['grid'] < 64:
            middle.append(scores)

    def pooled(group):
        if not group:
            return None
        return dict(actions=len(group), scores={key: median(case[key] for case in group) for key in group[0]})

    return dict(basis='peer vs base, pooled split rows, no selection; not the paired test vs clamp',
                C1=pooled(losses), C2={key: dict(arms_faster_beyond_floor=sum(flags), eligible=len(flags))
                                       for key, flags in quarter.items()}, C3=pooled(middle))


def dependence(rows, panel):
    """Post hoc: first collapse the three actions to a problem, then give each kernel one vote."""
    binding = {}
    for row in rows:
        require(binding.setdefault(row['shape'], row['kernel']) == row['kernel'], 'mixed pins in one problem')
    votes = [dict(key=key, kernel=binding[key], problem=binding[key], losses=errors)
             for key, errors in panel['problem_errors'].items()]
    weighted = summarize(votes, ['ours', 'fill_wgp', 'zero'], ['zero'])

    def omit(field):
        result = {}
        for left_out in sorted({vote[field] for vote in votes}):
            retained = [vote['losses'] for vote in votes if vote[field] != left_out]
            if retained:
                result[left_out] = (median(losses['ours'] for losses in retained)
                                    - median(losses['zero'] for losses in retained))
        return result

    return dict(equal_kernel=weighted['scores'], paired_vs_zero=weighted['against']['zero']['ours'],
                gap_omit_kernel=omit('kernel'), gap_omit_problem=omit('key'))


def run(raw):
    pinned('tools/codex_mech_peer_split.py', COMPARE)
    ours, peer = frozen()
    report = json.loads(pinned('graph/codex-mech/peer-split-design.json', COMPARE))
    require(contrast() == report, 'design comparison drift')
    pairs = index(report['contrasts'], 'key')
    table = read(CELLS)
    read(MANIFEST)
    if raw:
        audit(peer, table)
    rows, rejected = ledger(table)
    results = combine(ours, peer, pairs, rows, rejected)
    split, clamp = [ours['routes'][name] for name in ('split', 'clamp')]
    edits = []
    for arm in ('s2', 's4', 's8'):
        selected = [row for row in results if row['arm'] == arm]
        action = peer['edit']['measured_edits'][arm]
        require(all(row['edit'] == action and row['base_edit'] == peer['edit']['measured_edits']['uso1']
                    for row in selected), 'mixed edit or reference')
        edits.append(dict(edit_id=arm, edit=action, base_edit=selected[0]['base_edit'], **split,
                          base_node_ids=clamp['node_ids'], base_edge_ids=clamp['edge_ids'],
                          n=len(selected), predictions=selected))
    evidence = dict(schema=SCHEMA, id='codex-mech-cross-fill', session='codex-mech', model_commit=MODEL,
                    base=BASE, status='retrodiction', forecast_commit=OURS, forecast_sha256=digest(TARGET.read_bytes()),
                    peer_forecast=DESIGN, peer_sha256=PEER_SHA, peer_timing=TIMING, input_sha256=PINS,
                    overlay='graph/edits/codex-mech-frozen.json:overlay', constants=ours['constants'],
                    fold='external M2 on matched pins, not E', units='latency % vs USO1 unless explicitly vs base; '
                    'noise is max reported leg floor, not a confidence interval', edits=edits,
                    rejected=rejected, order_witness=order_witness(ours, results),
                    decision='comparison only; no retuning or enablement')
    summary = dict(our_projection=OURS, peer_freeze=DESIGN, peer_timing=TIMING, seed=SEED, draws=DRAWS,
                   raw_check=dict(first_start=FIRST_START, explicit_projection=EXTENSION_TIME, earlier_starts=6,
                                  note='external replay of earlier rule; no pre-acquisition claim for the projection'),
                   metric='median over problems of within-problem median absolute natural log ratio error',
                   comparison='ratio of per-arm reported ratios vs base, for forecasts and observations',
                   paired='sensitivity: median ratio of matched print-precision repeat times vs clamp',
                   panels=panels(results, False), directly_paired=panels(results, True),
                   peer_vs_base=peer_claims(peer, results))
    summary['post_hoc_dependence'] = {name: dependence(results, summary['panels'][name]) for name in ('all', 'under')}
    return evidence, summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--raw', action='store_true', help='require private raw archives also for --check')
    args = parser.parse_args()
    edits, report = run(not args.check or args.raw)
    publish(EDITS / 'codex-mech-cross-fill.json', edits, args.check)
    publish(OUT / 'peer-split-score.json', report, args.check)
    for name, frame in report['panels'].items():
        print(name, frame['problems'], {method: round(value, 5) for method, value in frame['scores'].items()})
