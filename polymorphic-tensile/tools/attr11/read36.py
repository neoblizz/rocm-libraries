#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.read36 [--write] [--ledger]. Private T36 audit."""

import argparse
import runpy
from types import SimpleNamespace

from attr11 import drift36, plan36, read, run36
from eval10 import audit, gate
from graph_origami.evidence import parse, publish, require, sha
from perfwave9 import trace
from perfwave9.panel import compact
from perfwave9.worker import PTQ


def collect(config):
    runs = run36.DATA / 'runs'
    root = runs / run36.NAME
    folder = root / 'result'
    require(list(runs.iterdir()) == [root] and (root / 'status').read_text().strip() == '0', 'T36 attempt count')
    start, end = [gate.read(folder / name) for name in ('start.json', 'end.json')]
    entries = trace.ledger(folder, start, run36.FROZEN, run36.TAG + '-' + run36.MODE)
    proof, counts = gate.transcripts(folder, config['jobs'], config['replicate'], timed=True)
    windows = trace.windows(folder, start, end, counts)
    windows['after_barrier_s'] = audit.barriers(folder, proof['batches'], entries)
    windows['ptq'] = runpy.run_path(str(PTQ))['tranche_summary'](entries)
    return dict(schema='attr11/t36/trace/1', start=start, end=end, ledger=entries, windows=windows,
                ledger_sha256=sha((folder / 'ledger.jsonl').read_bytes()), gate_fingerprint_changes=[], **proof)


def main(args):
    plan, jobs, labels, original, blind = plan36.forecast()
    require(jobs == run36.JOBS.read_bytes(), 'private jobs drift')
    evidence = collect(parse(jobs))
    drift36.validate(evidence, plan, original)
    plan36.changes(labels, original, evidence, blind)
    if args.ledger:
        read.ingest(SimpleNamespace(runs=run36.DATA / 'runs', tag=run36.TAG), [run36.NAME])
    drift36.reconcile(evidence)
    if args.write:
        run36.OUT.mkdir(exist_ok=True)
    publish(drift36.TRACE, compact(evidence), args.write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    main(parser.parse_args())
