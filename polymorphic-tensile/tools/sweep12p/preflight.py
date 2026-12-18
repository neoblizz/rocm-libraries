#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m sweep12p.preflight x2i|x2v [--write]."""

import argparse
from pathlib import Path
from unittest.mock import patch

from eval12 import history, preflight
from graph_origami.evidence import ROOT, parse, require, sha
from perfwave9.panel import compact, save


DATA = Path.home() / 'pt-data/codex-sweep12p'
OUT = ROOT / 'graph/codex-sweep12p'


def load(extension):
    report = parse((OUT / (extension + '-d27.json')).read_bytes())
    raw = (DATA / (extension + '-eligible.json')).read_bytes()
    require(sha(raw) == report['eligible_sha256'], 'different X2 screen')
    return report, parse(raw)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('extension', choices=['x2v', 'x2i'])
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    name = args.extension
    source, rows = preflight.load(name, 'census')
    with patch.object(preflight, 'DATA', DATA), patch.dict(preflight.WIRES, {name: preflight.typed}):
        report = preflight.screen(name, source, rows, history.history()[2][name])
    save(OUT / (name + '-d27.json'), compact(report), args.write)
    print(name, report['endpoints'], report['accepted'])
