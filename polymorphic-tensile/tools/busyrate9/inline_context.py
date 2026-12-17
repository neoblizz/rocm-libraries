#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m busyrate9.inline_context [--sources] [--write]. No fitting or repricing."""

import argparse
from collections import Counter
import math
from statistics import median
import subprocess

from busyrate9 import inline, inline_replay
from busyrate9.predict import compact
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, unique, verified
from graph_origami.score import spearman


AB = '00776d4e9d53556146108ace5a0fe0a5e45dad0e'
AUDIT = '6440ea1e7bdc146f14f6d919bc8bfd76c9d2c65d'
CUT = inline.OUT / 'inline-gemm.jsonl'
REPORT = ROOT / 'graph/edits/codex-busyrate9-inline-context.json'
VARIANT = {2: 'fixed2', 4: 'elect4', 8: 'elect8'}
DIGEST = {'A': '1305416ce590bdb24b7d96919f87f0f8df06cbf1913c2827d7d0a6a4c31b5795',
          'B': '4fa283a34cbe72e4516a99b492c45860cc1a0251318f07240f77e3856e803f0b',
          'C': 'f7db132279c1f1ae95a13fbd60e65a08a8b007b34114fc112b4d65953557f563'}


def extract(panel):
    if panel == 'C':
        raw = verified(inline.OUT / 'c-pairs.jsonl', inline.FIRST)
    else:
        path = f'{AB}:polymorphic-tensile/graph/perfwave9/dp-{panel}-pairs.jsonl'
        raw = subprocess.check_output(['git', 'show', path], cwd=ROOT)
    require(sha(raw) == DIGEST[panel], 'wrong panel digest')
    for pair in map(parse, raw.splitlines()):
        if pair['ga'] != 3 or 'gsu_strict.edit' not in pair['labels']:
            continue
        require(pair['pair'] in ('ST', 'AG') and (panel == 'C' or pair['tranche'] == panel), 'strict alias')
        counts = [pair['natural'], pair['parts']] if panel == 'C' else pair['g']
        prices = ({key: pair['prices'][key] for key in ('ext', 'F0', 'F1', 'F2')} if panel == 'C'
                  else {'ext': pair['prices'][1]})
        yield compact(dict(panel=panel, counts=counts, prices=prices, **{key: pair[key] for key in
                           ('case', 'uid', 'pair', 'gpu', 'median_us', 'observed', 'floor', 'host_at_least_event')}))


def ratio(pct, split_arm):
    require(math.isfinite(pct) and pct > -100 and split_arm in ('S', 'T'), 'unusable oriented ratio')
    natural = 1. + pct / 100.
    return natural if split_arm == 'T' else 1. / natural


def orient(shape, pair):
    arm = shape['split_arm']
    split = int(arm == 'T')
    require(all(pair[key] == shape[key] for key in ('case', 'panel', 'uid')) and
            pair['counts'][split] == shape['split'] and pair['counts'][1 - split] == 1 and
            all(math.isfinite(value) and value > 0 for value in pair['median_us']), 'different packet or UID')
    unsplit = pair['median_us'][1 - split]
    observed = ratio(pair['observed'], arm)
    residuals = {method: unsplit * (observed - ratio(price, arm)) for method, price in pair['prices'].items()}
    return dict(panel=shape['panel'], parts=shape['split'], arm=arm, split_us=pair['median_us'][split],
                excess=unsplit * (observed - 1.), missing=residuals, host=pair['host_at_least_event'] > 0)


def describe(rows):
    residual = [row['proxy_gap'] for row in rows]
    measures = {}
    for method in sorted(rows[0]['missing']):
        implied = [row['missing'][method] for row in rows]
        joint = list(zip(residual, implied, strict=True))
        measures[method] = dict(missing_us=median(implied), positive=sum(value > 0 for value in implied),
                                rho_residual=spearman(residual, implied),
                                same_sign=sum(left * right > 0 for left, right in joint),
                                positive_within_factor_two=sum(0 < right / 2 <= left <= right * 2 for left, right in joint))
    event = [row['event'] for row in rows]
    extra = [row['excess'] for row in rows]
    return dict(n=len(rows), split_is_second=sum(row['arm'] == 'T' for row in rows),
                host_at_least_event=sum(row['host'] for row in rows), measured_split_us=median(row['split_us'] for row in rows),
                gemm_excess_us=median(extra), synthetic_fw_us=median(event), synthetic_gap_us=median(residual),
                rho_fw_vs_gemm_excess=spearman(event, extra),
                fw_above_total_split=sum(row['event'] > row['split_us'] for row in rows), methods=measures)


def compare(shapes, pairs, events):
    lookup = unique((pair['case'], pair) for pair in pairs)
    controls = unique(((row['case'], row['variant']), row) for row in events)
    require(len(shapes) == len(lookup) == 883 and len(controls) == 3532, 'source coverage')
    matched = []
    excluded = Counter()
    for shape in shapes:
        item = orient(shape, lookup.pop(shape['case']))
        if item['parts'] not in VARIANT:
            excluded[item['parts']] += 1
            continue
        event = controls[shape['case'], VARIANT[item['parts']]]
        require(event['index'] == shape['index'] and event['predicted_us'] ==
                shape['predicted_us'][event['variant']]['full_minus_writers'], 'wrong control assignment')
        measured = event['us']['FW']
        matched.append(dict(item, event=measured, proxy_gap=measured - event['predicted_us']))
    require(not lookup and len(matched) == 668 and excluded == {3: 73, 5: 64, 6: 39, 7: 39}, 'missing comparison')
    panels = {}
    for panel in DIGEST:
        sample = [row for row in matched if row['panel'] == panel]
        cells = {variant: describe([row for row in sample if row['parts'] == parts])
                 for parts, variant in VARIANT.items()}
        orientation = {arm: describe([row for row in sample if row['parts'] == 2 and row['arm'] == arm])
                       for arm in ('S', 'T')}
        panels[panel] = dict(matched=describe(sample), paths=cells, fixed2_by_split_arm=orientation,
                             no_host_flag=describe([row for row in sample if not row['host']]))
    return dict(panels=panels, matched=len(matched), excluded={str(key): value for key, value in excluded.items()})


def replay(write=False, sources=False):
    if write or sources:
        publish(CUT, b''.join(line for name in DIGEST for line in extract(name)), write)
    shapes = parse(verified(inline.OUT / 'inline.json', inline.FIRST))['design']['shapes']
    raw = verified(inline_replay.EVENTS, AUDIT)
    original = parse(verified(inline_replay.EDIT, AUDIT))
    require(sha(raw) == original['events_sha256'], 'unknown instrument result')
    cut = CUT.read_bytes()
    result = compare(shapes, map(parse, cut.splitlines()), map(parse, raw.splitlines()))
    report = {key: original[key] for key in ('regime', 'ops', 'nodes', 'edges', 'predicted_delta', 'enable', 'calibration_only')}
    report.update(schema='busyrate9/inline-plausibility/1', measured_delta=result, cut_sha256=sha(cut),
                  comparison='implied missing = measured unsplit us * (observed - predicted) split/unsplit ratios',
                  limits='A/B have ext only. No prices derived from GEMM labels. No held-out score or intervention.',
                  evidence=dict(peer_ab=AB, c=inline.FIRST, synthetic=AUDIT, panel_sha256=DIGEST,
                                sources=['graph/busyrate9/inline-gemm.jsonl', 'graph/busyrate9/inline-events.jsonl',
                                         'tools/busyrate9/inline_context.py:compare', 'notes/codex-busyrate9.md:R30']))
    publish(REPORT, encode(report), write)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--sources', action='store_true')
    args = parser.parse_args()
    result = replay(args.write, args.sources)
    for panel, sample in result['panels'].items():
        primary = sample['matched']
        print(panel, primary['n'], 'synthetic F-W > entire split time:', primary['fw_above_total_split'])
