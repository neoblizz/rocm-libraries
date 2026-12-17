"""Usage: tools/origami_eval.py score. Outcome join, downstream of the committed forecasts."""

import math
import subprocess
import sys

from graph_origami.evidence import (
    BASE, MEASUREMENTS, ROOT, csv_rows, git, parse, require, sha, unique, verified,
)
from graph_origami.panel import SHAPE, uid_string


MODEL = '05f09ec9d01635b49d4bc961a86fc3747fd21df1'
FROZEN = '11dcdbbaeb18ff87fdd3b652edc9e335405f7705'
STOCK = 'graph/origami/stock.json'
PANEL = 'graph/origami/panel.json'
PREVIOUS = 'graph/eval/graph-mag2-p3-e-predictions.csv'
STRUCT_FROZEN = 'graph/edits/codex-struct-frozen.json'
STRUCT_HELD = 'graph/edits/codex-struct-heldout.json'
M4_FROZEN = 'graph/edits/graph-mag2-m4-frozen.json'
M4_CELLS = 'data/graph_mag2_m4_cells_gfx1201.csv'
HISTORICAL = (MEASUREMENTS, PREVIOUS, STRUCT_FROZEN, STRUCT_HELD, M4_FROZEN, M4_CELLS)
P3_NAMES = ('p3_structure', 'p3_anchored', 'p3_gated_structure', 'p3_gated_anchored')


def number(raw, *, floor=False):
    require(type(raw) in (str, float, int), 'invalid number')
    value = float(raw)
    require(math.isfinite(value) and abs(value) < sys.float_info.max and
            (value >= 0 if floor else value > -100), 'invalid floor or nonpositive time ratio')
    return value


def forecast_join(panel, predictions):
    """Reject a different support, duplicate, reordered or mislabeled prediction."""
    ids = unique((row['id'], row) for row in panel)
    require(list(ids) == [row['id'] for row in predictions], 'forecast support changed')
    for case, result in zip(panel, predictions, strict=True):
        require(all(case[field] == result[field] for field in ('cohort', 'family', 'uid', 'floor_source')),
                'forecast identity changed')
        if case['refusal']:
            require(result['refusal'] == case['refusal'] and 'before' not in result, 'priced refusal')
        if result['refusal']:
            require(result['delta_pct'] is None and result['delta_cycles'] is None, 'refusal used as zero')
        else:
            prediction = number(result['delta_pct'])
            before, after = (number(result[side]['cycles']) for side in ('before', 'after'))
            require(min(before, after) > 0 and result['delta_cycles'] == after - before
                    and prediction == 100 * (after - before) / before, 'changed cycle delta')


def stock_archive():
    require(git('rev-parse', FROZEN + '^') == MODEL and git('merge-base', FROZEN, 'HEAD') == FROZEN,
            'missing committed stock freeze')
    frozen, panel = verified(STOCK, FROZEN), verified(PANEL, FROZEN)
    archive, frame = parse(frozen), parse(panel)
    receipt = archive['receipt']
    require(receipt['model_commit'] == MODEL and receipt['model_sha256'][PANEL] == sha(panel)
            and receipt['calibration'] == frame['calibration'] == [], 'wrong stock receipt')
    forecast_join(frame['rows'], archive['rows'])
    return frame, archive['rows'], {STOCK: sha(frozen), PANEL: sha(panel)}


def problem(case):
    cell = case['cell']
    return '|'.join(str(cell[field]) for field in ('arch', *SHAPE))


def historical_e(cases, sources):
    ledger = unique((row['mid'], (line, row)) for line, row in enumerate(csv_rows(sources[MEASUREMENTS]), 2))
    previous = unique((row['mid'], row) for row in csv_rows(sources[PREVIOUS]))
    require(list(previous) == [case['id'] for case in cases], 'P3 support mismatch')
    for case in cases:
        key = case['id']
        line, label = ledger[key]
        prior = previous[key]
        require(label['edit'] == case['edit'] and label['base_edit'] == case['base']
                and prior['family'] == case['family'] and prior['problem'] == problem(case)
                and prior['solution'] == label['solution'], 'E join mismatch')
        costs = {name: number(prior[name + '_pct']) for name in P3_NAMES}
        floor = None
        category = case['floor_source']
        if category and label['noise_pct']:
            floor = number(label['noise_pct'], floor=True)
            if 'null and paired SD' in label['noise_kind']:
                category = 'repeat_composite'
        else:
            category = 'unknown'
        yield key, dict(observed=number(label['meas_pct']), floor=floor, noise=category,
                        evidence=f'{MEASUREMENTS}:{line}', prices=costs,
                        gated_abstained=bool(int(prior['p3_gated_abstain'])))


def historical_struct(cases, sources):
    """Run the existing CPU verifier (including raw gates, 7 mirrored blocks and chronology)."""
    verified('tools/codex_struct/score.py')
    subprocess.run([sys.executable, 'tools/codex_struct/score.py'], cwd=ROOT, check=True,
                   stdout=subprocess.DEVNULL)
    prior = parse(sources[STRUCT_FROZEN])['predictions']
    held = parse(sources[STRUCT_HELD])
    require(list(prior) == list(held['edits']) == [case['id'] for case in cases]
            and sha(sources[STRUCT_FROZEN]) == held['forecast_sha256'], 'STRUCT frame mismatch')
    for case in cases:
        key = case['id']
        label = held['edits'][key]
        require(prior[key]['role'] == 'test' and label['retained'] and len(label['ratios']) == 7
                and len(label['null_pct']) == 2 and uid_string(int(label['uid'])) == case['uid']
                and label['problem'] == [case['cell'][field] for field in SHAPE]
                and label['trigger'] == case['base'] and label['edit'] == case['edit'], 'STRUCT join mismatch')
        floor = max(number(value, floor=True) for value in label['null_pct'])
        prediction = prior[key]['prediction']
        costs = dict(p3_structure=number(prediction['controls_pct']['p3']),
                     struct=number(prediction['delta_pct']))
        yield key, dict(observed=number(label['measured_delta']), floor=floor, noise='repeat',
                        evidence=label['evidence'], prices=costs)


def historical_m4(cases, sources):
    """Re-derive F/C and its registered floor from all four repeats and verify the manifest."""
    verified('tools/graph_mag2_cap.py')
    import graph_mag2_cap as cap

    cap.load_reduced()
    previous = parse(sources[M4_FROZEN])['predictions']
    labels = unique((row['cell'], (line, row)) for line, row in enumerate(csv_rows(sources[M4_CELLS]), 2))
    require(set(labels) == set(previous) == {case['id'] for case in cases}, 'M4 support mismatch')
    for case in cases:
        key = case['id']
        line, label = labels[key]
        prior = previous[key]
        require(label['uid'] == case['uid'] and label['scored'] == '1' and label['reps_complete'] == '4'
                and not label['reps_dropped'] and problem(case) == label['problem'] == prior['problem'],
                'M4 join mismatch')
        costs = {'p3_anchored': number(prior['F/C']['p3_anchored_pct'])}
        for name in ('p3_structure', 'p3_gated'):
            numerator, denominator = (100 + number(prior[arm][name + '_pct']) for arm in ('F/A', 'C/A'))
            costs[name] = 100 * (numerator / denominator - 1)
        yield key, dict(observed=number(label['FC_pct']), floor=number(label['floor_pct'], floor=True),
                        noise='repeat', evidence=f'{M4_CELLS}:{line}', prices=costs)


def rows_and_receipt():
    panel, predictions, digests = stock_archive()
    sources = {name: verified(name) for name in HISTORICAL}
    digests.update({key: sha(raw) for key, raw in sources.items()})
    labels = unique(pair for cohort, reader in (('E', historical_e), ('STRUCT', historical_struct),
                                               ('M4', historical_m4))
                    for pair in reader([case for case in panel['rows'] if case['cohort'] == cohort], sources))
    rows = []
    for case, prediction in zip(panel['rows'], predictions, strict=True):
        row = labels[case['id']]
        row.update({key: case[key] for key in ('id', 'cohort', 'family', 'uid', 'edit_id')})
        row.update(problem=problem(case), arch=case['cell']['arch'], pinned=case['evidence'] == 'pinned',
                   refusal=prediction['refusal'], grid_match=prediction.get('grid_compatible', False),
                   strict_match=prediction['compatible'])
        row['prices'].update(stock=prediction['delta_pct'], zero=0.)
        rows.append(row)
    return rows, dict(freeze=FROZEN, source=BASE, sha256=digests)
