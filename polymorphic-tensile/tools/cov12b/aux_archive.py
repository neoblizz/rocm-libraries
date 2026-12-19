#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12b.aux_archive. Replay the two B6a controls only."""

import subprocess
import sys

from cov12b import aux_control as control, aux_price
from eval12 import forecast
from graph_origami.evidence import ROOT, parse, require, sha, verified
from perfwave9.panel import compact


PIN = 'a8956aa50d411a523eadfdf176d53e39ffbc7de6'
ADDED = ['tools/cov12b/' + name for name in ('side.py', 'charge.py', 'aux_price.py')]
ADDED.append(aux_price.RATES.relative_to(ROOT).as_posix())


def overlay(root):
    evidence = control.seal(control.EDIT, PIN)
    expected = {**evidence['inputs']['modules'], 'aux_price.py': evidence['price'],
                aux_price.RATES.name: evidence['inputs']['rates']}
    for name in ADDED:
        target = root / name
        raw = verified(name, PIN)
        require(not target.exists() and sha(raw) == expected[target.name], 'P1 overwrite or changed extension')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)


def replay():
    builder = control.seal(ROOT.parent / forecast.EDIT, forecast.P1)
    frame = parse(verified(control.PLAN, PIN))
    planned = parse(verified(control.EDIT, PIN))['predicted_delta']
    require({row['id'] for row in frame['rows']} == set(control.CONTROLS) == set(planned), 'not the exposed roster')
    kernels = compact(frame.pop('kernels'))
    payload = [compact(dict(frame, kernels_sha256=sha(kernels))), kernels, verified(control.PACKETS, PIN)]
    with forecast.archive(forecast.P1, forecast.ARCHIVE) as (root, env):
        require(all(sha((root / name).read_bytes()) == digest for name, digest in builder['builder_sha256'].items()),
                'different P1 builder')
        overlay(root)
        paths = [root.parent / name for name in ('plan.json', 'kernels.json', 'packets.tsv')]
        for path, data in zip(paths, payload, strict=True):
            path.write_bytes(data)
        command = [sys.executable, '-B', '-m', 'cov12b.aux_price', *paths, '--power-cap-w', '750', '--cus', '304']
        raw = subprocess.check_output(command, cwd=root, env=env)
        expected = dict(schema='model12/prices/1', deployment=False, policy_sha256=sha((root / forecast.POLICY).read_bytes()),
                        plan_sha256=sha(payload[0]), packets_sha256=sha(payload[2]), rows=planned)
        require(raw == compact(expected), 'different archive forecast')
        return dict(inputs=list(map(sha, payload)), output_sha256=sha(raw), overlay=ADDED, pin=PIN, model=forecast.P1)


if __name__ == '__main__':
    print(replay())
