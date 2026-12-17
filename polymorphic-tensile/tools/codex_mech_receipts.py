#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_receipts.py [--check]  # offline identification record."""

import argparse

from codex_mech import Services, require, split_ratio, stream_ratio
from codex_mech_graph import EDITS, OUT, ROOT, prior, publish, source
from codex_mech_guard import read as guarded
from codex_mech_id import identify
from graph_core import parse_edit


ESTIMATOR = '5a9b7b014ebecbf00839555e41c583839c968d14'


def receipts():
    for file in ('id.py', 'remote.py', 'trace.cpp', 'local.py', 'incumbent.patch'):
        path = 'tools/codex_mech_' + file
        require((ROOT / path).read_bytes() == source(path, ESTIMATOR), 'changed acquisition: ' + path)
    guarded((OUT / 'sk-measure.jsonl').read_bytes(), (OUT / 'sk-gate.jsonl').read_bytes())
    result = identify()
    publish(OUT / 'id.json', result, True)
    return result


def record():
    result = receipts()
    params = Services(**result['parameters'])
    frozen = prior()
    predictions = frozen.pop('predictions')
    for row in predictions:
        parse_edit(row['edit'])
        label = row['cell']
        contrast = result['contrasts'][label]
        row.update(measured_pct=contrast['delta_pct'], sd_pct=contrast['sd_pct'], noise_pct=contrast['null_pct'],
                   evidence='graph/codex-mech/id.json:contrasts.' + label,
                   source='graph/codex-mech/' + ('measure.txt:27-54' if label == 'R' else 'sk-measure.jsonl:2-57'))
        if label == 'R':
            fit = split_ratio(row['base'], row['edit_terms'], params)
            regime = dict(arch='gfx1201', USO=1, dtype='f16', layout='TN', occupancy=2, GA=2, mapping=0)
        else:
            regime = dict(arch='gfx942', grid=304, GSU_inc=1, dtype='f8_fnuz/f16', layout='NT', SKFTR=0)
            anchor = contrast['base_edit_us'][0]
            fit = stream_ratio(row['work'], anchor, params)
            row['prior_at_observed_anchor_pct'] = 100 * (stream_ratio(row['work'], anchor) - 1)
        row.update(regime=regime, in_sample_pct=100 * (fit - 1))
    frozen.pop('overlay')
    frozen.update(id='codex-mech-identification', estimator_commit=ESTIMATOR,
                  role='prospective priors, identification only; in-sample estimates not test results',
                  prior='graph/edits/codex-mech-prior.json', evidence='graph/codex-mech/id.json:1',
                  identified=result['parameters'], predictions=predictions)
    return frozen


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    publish(EDITS / 'codex-mech-identification.json', record(), parser.parse_args().check)
