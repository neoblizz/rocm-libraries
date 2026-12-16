#!/usr/bin/env python3
"""Usage: codex_review_skback3.py MAG_REV — replay 113 historical stream forecasts and all matched controls, CPU only."""

import argparse
from collections import Counter, defaultdict
import json
import math
from statistics import median

from codex_review_archive2 import keyed
from codex_review_corefolds import cell_of, load
from codex_review_corev3 import prepare
from codex_review_graphrows import Snapshot, exact
from codex_review_mag import digest, pair
from codex_review_mag_id import binding, close
from codex_review_mag_score import PRICE_HASH
from codex_review_pub3 import before, introduced
from codex_review_queue import require
from codex_review_skbounds3 import FIT, setup
from codex_review_skfaults3 import EDIT, LEDGER, PHASE1, PRED, PRICES, PRIOR, REPORT
from codex_review_skprobe3 import TOOLS
from codex_review_tier3 import CORE
from codex_review_tierscore import errors


RECEIPT = '230e3ae3ab5cda48eba2b424fe77913e9256994d46ebc094a2571810bb4d76d7'
PANELS = dict(eval_gfx942=36, eval_gfx950=25, p3_heldout_gfx942=52)
ARMS = ('sk_anchored', 'sk_structure', 'sk_anchored_ws0', 'sk_structure_ws0', 'p1cal_anchored')


def freeze(snapshot):
    fitted, _, _, _, settings = setup(snapshot)
    forecast, published = introduced(snapshot, EDIT), introduced(snapshot, REPORT)
    before(fitted, forecast)
    before(forecast, published)
    require(introduced(snapshot, PRED).rev == introduced(snapshot, PRED + '.sha256').rev == forecast.rev,
            'price publication')
    require(digest(forecast, EDIT) == RECEIPT and digest(forecast, PRICES) == PRICE_HASH and
            digest(forecast, PHASE1) == '820e795e63e9418370731c165516122b06ea1b2f0b48099921583d363b9d560c', 'input drift')
    record, report = json.loads(forecast.text(EDIT)), json.loads(published.text(REPORT))
    bindings = dict(measurements=LEDGER, constants_v2=PRIOR, graph_core=CORE,
                    graph_core_eval='tools/graph_core_eval.py', this_tool=TOOLS)
    require(record['inputs'] == {label: binding(forecast, path) for label, path in bindings.items()}, 'price dependencies')
    require(record['constants'] == binding(forecast, FIT) | {'values': json.loads(fitted.text(FIT))['constants']}, 'vector')
    require(record['predictions'] == binding(forecast, PRED) | dict(rows=113, panels=PANELS) and
            forecast.text(PRED + '.sha256') == f"{digest(forecast, PRED)}  graph-mag-sk-predictions.csv\n", 'binding')
    for label, path in [('pred', PRED), ('graph_mag_pred', PRICES), ('phase1_pred', PHASE1)]:
        require(report[label] == binding(forecast, path) == binding(published, path), 'score input')
    require(record['ws_probe_us']['primary'] == settings['primary']['ws_probe_us'] and
            record['ws_probe_us']['sensitivity_ws0'] == settings['priors']['ws_probe_us'] == 0, 'ws reference')
    print('fit -> freeze -> score', fitted.rev[:11], forecast.rev[:11], published.rev[:11])
    return forecast, report, settings


def prices(source, settings):
    stored = {key: value for (key,), value in keyed(source.csv(PRED).values(), 'mid').items()}
    previous = {key: value for (key,), value in keyed(source.csv(PRICES).values(), 'mid').items()}
    panels, shifts = defaultdict(list), Counter()
    with load(source) as graph:
        records = prepare(source, graph)
        for mid, row in records.items():
            if row['family'] != 'streamk+ws':
                continue
            if row['trainable']:
                label = 'eval_' + row['arch']
            elif row['valid'] == 'yes' and row['exclude'].startswith('held-out only') and row['arch'] == 'gfx942':
                label = 'p3_heldout_gfx942'
            else:
                continue
            (base, _), (target, _) = pair(graph, cell_of(row, False), row['base_edit'], row['edit'])
            require(target['TPS'] == 'SK', mid)
            increment = base.get('TPS') == 'SK'
            pure = not increment and not target.get('WQS')
            observed = stored.pop(mid)
            exact(observed, arch=row['arch'], family=row['family'], kind='ws' if increment else 'sk',
                  panel=label, pure_sk=int(pure), problem='|'.join(row['problem']),
                  meas_pct=row['meas_pct'], noise_pct=row['noise_pct'])
            for name in ARMS:
                vector = settings['phase1_calibrated'] if name.startswith('p1cal') else settings['primary']
                if name.endswith('ws0'):
                    vector = vector | {'ws_probe_us': 0.}
                arm = 'anchored' if 'anchored' in name else 'structure'
                prediction = 100 * math.expm1(row['price'](vector, arm))
                close(float(observed[name + '_pct']), prediction, (name, mid), 5.001e-7)
            for mode in ('anchored', 'structure'):
                with_probe = float(observed['sk_' + mode + '_pct'])
                no_probe = float(observed['sk_' + mode + '_ws0_pct'])
                if pure:
                    require(with_probe == no_probe, 'probe changed pure SK')
                if increment:
                    require(no_probe == 0., 'nonzero ws0 increment')
                require(no_probe <= with_probe, 'queue sign')
                shifts[label, mode] += int(with_probe != no_probe)
            observed['prior'] = row['forecast']['loco_anchored_pct']
            require((mid in previous) == row['trainable'], 'historical join mask')
            if mid in previous:
                exact(previous[mid], family=row['family'], problem=observed['problem'], meas_pct=row['meas_pct'])
                observed['mag'] = previous[mid]['id_anchored_pct']
                require(float(observed['mag']) == float(observed['prior']), 'old LOCO disagreement')
            panels[label].append(observed)
    require(not stored and {label: len(group) for label, group in panels.items()} == PANELS, 'panel support')
    print('565 forecasts, queue-sensitive counts', dict(shifts))
    panels['eval_pooled_gfx942_gfx950'] = panels['eval_gfx942'] + panels['eval_gfx950']
    for label, group in list(panels.items()):
        panels[label + '__pure_sk'] = [row for row in group if row['pure_sk'] == '1']
    return panels


def scoreboard(rows, fields):
    predictions, ranks, grouped = {}, {}, defaultdict(dict)
    for label, field in {'zero': '', **fields}.items():
        values = defaultdict(list)
        for row in rows:
            values[row['problem']].append((float(row[field]) if field else 0., float(row['meas_pct'])))
        stats = errors([pairing for items in values.values() for pairing in items])
        predictions[label] = stats['med_abs_log']
        if field:
            ranks[label] = stats['spearman']
        for problem, cases in values.items():
            grouped[problem][label] = errors(cases)['med_abs_log']
    votes = {key: median(item[key] for item in grouped.values()) for key in predictions}
    return dict(n=len(rows), problems=len(grouped), rows=predictions, problems_vote=votes, rho=ranks)


def audit(snapshot):
    source, report, settings = freeze(snapshot)
    panels = prices(source, settings)
    expected = {}
    for label, group in panels.items():
        table = scoreboard(group, {field: field + '_pct' for field in ARMS})
        expected[label] = {'all': table}
        for name, reference in [('vs_graph_mag_frozen', 'mag'), ('vs_phase1_loco', 'prior')]:
            matched = [item for item in group if reference in item]
            if matched:
                expected[label][name] = scoreboard(matched, dict(sk_anchored='sk_anchored_pct',
                                                    sk_anchored_ws0='sk_anchored_ws0_pct', other=reference))
        print(label, table['n'], table['problems'], 'anchored/ws0/zero rows then problems',
              *(round(table[unit][field], 6) for unit in ['rows', 'problems_vote']
                for field in ('sk_anchored', 'sk_anchored_ws0', 'zero')))
    close(report['panels'], expected, 'published score')
    print('verified', sum(map(len, expected.values())), 'matched panels')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    audit(Snapshot(parser.parse_args().mag))
