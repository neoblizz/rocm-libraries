#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m tcov11.audit (shared source and ledger paths)."""

from pathlib import Path
import subprocess

from cover11.census import OUTPUT, ROOT, axes, prior, sections, summarize, totals
from graph_origami.evidence import sha
from perfwave9.panel import compact


DATA = Path.home() / 'pt-data/codex-tcov11'
OUT = ROOT / 'graph/codex-tcov11'
RESIDUAL = OUT / 'residual-census.json'
__all__ = ['DATA', 'OUT', 'OUTPUT', 'RESIDUAL', 'ROOT', 'axes', 'ledger', 'prior', 'sections', 'summarize', 'totals']


def ledger(kind, path, summary, **details):
    record = dict(kind='tcov11-' + kind, artifact=str(path.relative_to(ROOT)), sha256=sha(path.read_bytes()),
                  summary=summary, **details)
    subprocess.run([ROOT / 'orchestration/bin/ptq', 'ledger-add', compact(record).decode()], check=True)
