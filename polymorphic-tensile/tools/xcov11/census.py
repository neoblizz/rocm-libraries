#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m xcov11.releases --write (source audit)."""

from pathlib import Path

from cover11 import census as base
from graph_origami.evidence import ROOT


DATA = Path.home() / 'pt-data/codex-xcov11'
OUT = ROOT / 'graph/xcov11'
OUTPUT = base.OUTPUT
prior = base.prior
summarize = base.summarize
totals = base.totals
