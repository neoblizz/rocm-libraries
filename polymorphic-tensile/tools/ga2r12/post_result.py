"""Usage: tools/cover11/cpu.sh python3 -B -m ga2r12.post_result [--write]. After a complete H1 only."""

import argparse
from datetime import datetime
import runpy

from eval11.release import chronology
from ga2r12 import capture, control
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified


EDIT = ROOT / 'graph/edits/codex-ga2r12-post.json'


def margin(publication, start):
    _, pushed, verified_at = chronology(publication)
    began = datetime.fromisoformat(start['started'])
    elapsed = (began - pushed).total_seconds()
    require(publication['branch'] == 'origin/pt/codex-ga2r12'
            and publication['revision'] == publication['observed_tip'] == start['commit']
            and elapsed >= 60 and verified_at <= began, 'late or mismatched freeze publication')
    return elapsed


def report():
    publication = verified(capture.OUT / 'h1-publication.json', 'HEAD')
    witness = parse(publication)
    pin = witness['revision']
    git('merge-base', '--is-ancestor', pin, witness['verified_tip'])
    git('merge-base', '--is-ancestor', witness['verified_tip'], 'HEAD')
    seal = verified(control.FREEZE, pin)
    plan = parse(seal)
    ledger = capture.LEDGER.read_bytes()
    entries = list(map(parse, ledger.splitlines()))
    start, = [entry for entry in entries if entry['kind'] == 'timed-start']
    standard = [entry for entry in entries if entry['kind'] in ('timed-start', 'pool-sample', 'timed-exit')]
    summary = runpy.run_path(str(control.PTQ))['tranche_summary'](standard)
    require('GPU idle' in summary and 'n/a' not in summary, 'missing pool use brackets')
    hashes, metadata = capture.receipts(ledger, pin, seal)
    raw = {name: (capture.OUT / 'capture' / name).read_bytes() for name in capture.FILES}
    require(hashes == {name: sha(content) for name, content in raw.items()}, 'capture drift')
    shapes = plan['predicted_delta']['shapes']
    pmc, trace, values, breakdown = capture.validate(shapes, raw)
    result = (capture.OUT / 'h1.json').read_bytes()
    measured = capture.compare(shapes, values, breakdown)
    evidence = dict(pin=pin, freeze_sha256=sha(seal), ledger_sha256=sha(ledger), pmc=pmc, trace=trace, **metadata)
    require(parse(result) == dict(schema='ga2r12/post-result/1', evidence=evidence, measured_delta=measured),
            'unreproducible result')
    return dict(schema='ga2r12/post-observed/1', **{key: plan[key] for key in (
                'regime', 'ops', 'nodes', 'edges', 'structural_changes', 'deployment', 'predicted_delta')},
                measured_delta=dict(by_id_us={str(row['id']): row['removal_delta_us'] for row in measured['shapes']},
                                    groups=measured['groups'], transfer=measured['transfer'],
                                    interpretation='Signed removal W-P, not a GEMM. Group errors use positive P-W.'),
                evidence=dict(freeze=str(control.FREEZE.relative_to(ROOT)), pin=pin, freeze_sha256=sha(seal),
                              result='graph/codex-ga2r12/h1.json', result_sha256=sha(result),
                              publication_sha256=sha(publication), ledger_sha256=sha(ledger),
                              raw_margin_s=margin(witness, start), ptq=summary))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    publish(EDIT, encode(report()), parser.parse_args().write)
