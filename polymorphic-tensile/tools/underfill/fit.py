#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:$BUILD/py python3 -B -m underfill.fit [--write]. Local probe only."""

import argparse
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

from graph_origami.evidence import encode, publish, require, sha, verified
from underfill.cap import LOCAL, curves, fit, probe_points
from underfill.design import EDITS, OUT, UNCAPPED
from underfill.observations import F3, evidence, predictions, probe_measurements
from underfill.prepare import blob, published
from underfill.protocol import BOUNDS, PRIOR


T9 = '08c2b88392cec847ccfa9d8f9acf4f85e367ff56'


def replay(points, ratios):
    published(T9, F3)
    verified('tools/underfill/cap.py', T9)
    for name in ('audit.py', 'protocol.py', 'trace.py'):
        verified('tools/underfill/' + name, F3)
    result = fit(points, ratios)
    with TemporaryDirectory() as directory:
        original = Path(directory) / 'original.py'
        original.write_bytes(blob(F3, 'tools/underfill/cap.py'))
        previous = runpy.run_path(str(original))['fit'](points, ratios)
    count = result.get('inverse_counts', {}).get('at-plateau', 0)
    require(count or encode(previous) == encode(result), 'T9 changed a no-contact fit')
    return result, dict(at_plateau=count, original_pin=F3, contact_correction_pin=T9,
                        original_sha256=sha(encode(previous)), corrected_sha256=sha(encode(result)))


def document(write=False):
    frame, summary, metadata = evidence('probe', LOCAL)
    record = predictions(frame, LOCAL)
    observations = probe_measurements(frame, summary, LOCAL)
    points = probe_points(frame, curves(frame, {(LOCAL, 'probe')}), LOCAL)
    ratios = {key: observations[key]['observed_ratio'] for key in points if 'refused' not in observations[key]}
    result, contact = replay(points, ratios)
    report = dict(schema='underfill/fit/1', arch=LOCAL, data='probe only', timing=metadata,
                  prior_sha256=PRIOR, bounds_sha256=BOUNDS, contact_replay=contact, **result)
    record.update(id='codex-underfill-local', regime='gfx1201 BF16 TT; service-or-clock only; descriptive',
                  primary='none; local calibration and body-held-out stop only',
                  stop=result['stop'], cap_service=result['service'], support=result['support'],
                  fit='lower median inverse, stop on censoring interval touching either boundary or no strict shrinkage',
                  timing=metadata)
    record['evidence'].update({'graph/edits/codex-underfill-probe-freeze.json': PRIOR,
                               'graph/underfill/constants.json': sha(encode(report)), 'graph/underfill/bounds.json': BOUNDS})
    for item in record['rows']:
        key = item['id']
        item.update(observations[key])
        if key not in result.get('rows', {}):
            continue
        fold = result['rows'][key]
        ratio = fold['observed_ratio']
        require(abs(item['predicted_delta_pct'][UNCAPPED] - 100 * (fold['uncapped_q'] * ratio - 1)) < 1.e-9,
                'uncapped price drift')
        item.update(held_out_delta_pct=100 * (fold['held_out_q'] * ratio - 1),
                    held_out_service=result['folds'][item['body']]['service'],
                    uncapped_q=fold['uncapped_q'], held_out_q=fold['held_out_q'])
    publish(OUT / 'constants.json', encode(report), write)
    publish(EDITS / 'codex-underfill-local.json', encode(record), write)
    print({key: value for key, value in result.items() if key not in ('rows', 'folds')})
    print(contact)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    document(parser.parse_args().write)
