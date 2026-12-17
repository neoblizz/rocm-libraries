#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_score.py [--check]  # strict post-freeze paired scores."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from math import isfinite, log1p
from statistics import median

import numpy as np

from codex_mech import require
from codex_mech_forecast import FROZEN, document
from codex_mech_graph import BASE, EDITS, MODEL, OUT, ROOT, SCHEMA, publish
from codex_mech_panel import build
from codex_mech_replay import pinned


FREEZE = 'a1f964b879e941d8c1b4221920122cc7aaf63938'
SEED = 20261216
DRAWS = 10000
MODELS = ['pred_pct', 'prior_pct', 'off_pct', 'pred_structure_pct', 'zero']


def bind():
    for name in ('panel', 'forecast'):
        pinned(f'tools/codex_mech_{name}.py', FREEZE)
    raw = pinned(FROZEN.relative_to(ROOT).as_posix(), FREEZE)
    panel = build()
    publish(FROZEN, document(panel), True)
    frozen = json.loads(raw)
    require([row['key'] for row in frozen['predictions']] == list(panel.outcomes), 'forecast/label order')
    return frozen, panel.outcomes, sha256(raw).hexdigest()


def loss(forecast, value):
    require(all(type(item) in (float, int) and isfinite(item) and item > -100 for item in (forecast, value)),
            'not a latency change')
    return abs(log1p(forecast / 100) - log1p(value / 100))


def paired(values, reference):
    require(values.ndim == 1 and values.shape == reference.shape and values.size > 0
            and np.isfinite(values).all() and np.isfinite(reference).all(), 'unpaired or invalid scores')
    sample = np.random.default_rng(SEED).integers(values.size, size=(DRAWS, values.size))
    draws = np.median(values[sample], axis=1) - np.median(reference[sample], axis=1)
    lower, upper = (float(value) for value in np.percentile(draws, [2.5, 97.5], method='linear'))
    verdict = ('one problem' if values.size == 1 else 'win' if upper < 0 else 'loss' if lower > 0 else 'unresolved')
    return dict(delta=float(np.median(values) - np.median(reference)), ci95=[lower, upper], verdict=verdict)


def summarize(rows, methods, references):
    require(rows and len(methods) == len(set(methods)) and set(references) <= set(methods), 'invalid frame')
    grouped = defaultdict(list)
    keys = set()
    for row in rows:
        require(row['key'] not in keys and row['problem'] and set(row['losses']) >= set(methods), 'bad row')
        grouped[row['problem']].append(row)
        keys.add(row['key'])
    problems = sorted(grouped)
    vectors = {name: np.asarray([median(row['losses'][name] for row in grouped[problem])
                                 for problem in problems], dtype=float) for name in methods}
    stats = {name: float(np.median(vector)) for name, vector in vectors.items()}
    paired_scores = {reference: {name: paired(vector, vectors[reference]) for name, vector in vectors.items()
                                 if name != reference} for reference in references}
    return dict(contrasts=len(keys), problems=len(problems), kernels=len({row['kernel'] for row in rows}),
                scores=stats, against=paired_scores,
                problem_errors={key: {name: float(values[pos]) for name, values in vectors.items()}
                                for pos, key in enumerate(problems)}, keys=[row['key'] for row in rows])


def joined(frozen, outcomes):
    rows = []
    for row in frozen['predictions']:
        label = outcomes[row['key']]
        admitted = row['admitted']
        require(row['measured_pct'] is None and admitted is (row['cohort'] != 'label')
                and bool(row['identity']) is admitted, 'unbound evidence')
        if row['cohort'] in ('label', 'split'):
            noise_kind = 'max of reported arm and clamp floors; not paired recovery uncertainty'
        else:
            noise_kind = 'reported reference-arm floor; not a confidence interval'
        record = dict(row, noise_pct=label['noise'], noise_kind=noise_kind, noise_is_floor=True,
                      losses={name: loss(0.0 if name == 'zero' else row[name], label['value']) for name in MODELS})
        if admitted:
            record['measured_pct'] = label['value']
        else:
            record['catalogue_label_pct'] = label['value']
        rows.append(record)
    return rows


def panels(rows):
    by_name = defaultdict(list)
    for row in rows:
        cohort = row['cohort']
        stratum = row['regime']['stratum']
        if cohort == 'split':
            names = ['split', 'split-' + stratum]
        elif cohort == 'stream':
            names = ['SP', stratum] if stratum in ('S', 'P') else ['WC']
        elif cohort == 'p3':
            names = ['transfer-p3']
        else:
            require(cohort == 'label' and row['measured_pct'] is None, 'not a legacy label')
            names = ['label-only-' + row['reference']]
        for name in names:
            by_name[name].append(row)
    result = {}
    for name, group in by_name.items():
        require(all(row['admitted'] is not name.startswith('label-only') for row in group), 'mixed admission')
        result[name] = summarize(group, MODELS, ['zero', 'off_pct'])
    return result


def measured(rows, frozen, digest):
    by_edit = defaultdict(list)
    for row in rows:
        if row['admitted']:
            by_edit[row['arm'], row['base_edit'], row['edit']].append(row)
    edits = []
    for (arm, base, edit), group in by_edit.items():
        route = frozen['routes'][group[0]['route']]
        reference = frozen['routes']['clamp'] if base else dict(node_ids=[], edge_ids=[])
        predictions = []
        for row in group:
            require(row['paths'] == route['edge_ids'], 'mixed mechanism paths')
            predictions.append(dict(**row, mid=row['key'], meas_pct=row['measured_pct'],
                                    pred_anchored_pct=row['pred_pct'], shape=row['problem'], N=row['tile']['cols'],
                                    dtype=row['regime']['dtype']))
        edits.append(dict(edit_id=arm, base_edit=base, edit=edit, **route, base_node_ids=reference['node_ids'],
                          base_edge_ids=reference['edge_ids'], n=len(group), predictions=predictions))
    return dict(schema=SCHEMA, id='codex-mech-heldout', session='codex-mech', status='retrodiction',
                model_commit=MODEL, base=BASE, forecast_commit=FREEZE, forecast_sha256=digest,
                frozen_at=frozen['frozen_at'], fold='kernel-disjoint ID vs historical tests; not blind',
                constants=frozen['constants'], overlay='graph/edits/codex-mech-frozen.json:overlay',
                units=frozen['units'], edits=edits, decision='evidence only; no enablement',
                evidence='graph/codex-mech/scores.json:panels')


def run(check):
    frozen, outcomes, digest = bind()
    rows = joined(frozen, outcomes)
    metrics = panels(rows)
    summary = dict(forecast_commit=FREEZE, forecast_sha256=digest, seed=SEED, draws=DRAWS,
                   metric='median_over_problems(median_within_problem(abs(log(predicted/observed))))',
                   paired='difference of scores on the same sampled problem keys, 95% linear percentiles',
                   primary=['split', 'SP'], panels=metrics,
                   excluded_catalogue=[row for row in rows if not row['admitted']])
    publish(OUT / 'scores.json', summary, check)
    publish(EDITS / 'codex-mech-heldout.json', measured(rows, frozen, digest), check)
    for name, frame in metrics.items():
        scores = ' '.join(f'{frame["scores"][method]:.5f}' for method in MODELS)
        interval = frame['against']['zero']['pred_pct']
        print(f'{name:18} {frame["problems"]:2} {scores}  {interval["verdict"]:12} '
              f'{interval["delta"]:+.5f} [{interval["ci95"][0]:+.5f}, {interval["ci95"][1]:+.5f}]')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    run(parser.parse_args().check)
