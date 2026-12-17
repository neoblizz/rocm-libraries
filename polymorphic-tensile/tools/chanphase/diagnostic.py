#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -BO -m chanphase.diagnostic SCORE_SHA (once, after replacement)."""

import importlib.util
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from chanphase import fenced, phase, quarantine, replacement, run, stop
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from guard import write
from usotail.pack import pack, unpack


PATH = run.FOLDER + 'p7-descriptive-only.json'


def restricted(pmc):
    """Run the original functions on a private 420-site schedule, never change the imported phase module."""
    verified('tools/chanphase/phase.py', run.FIRST)
    spec = importlib.util.spec_from_file_location('p7_only', ROOT / 'tools/chanphase/phase.py')
    subset = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(subset)
    schedule = phase.sites()[:420]
    subset.sites = lambda: schedule
    scored = subset.score(subset.decode(pmc))
    require(len(phase.sites()) == 5824 and scored['totals']['challenge'] + scored['totals']['anchor_recheck']
            == (420 - len(phase.ORIGINS)) * phase.XCDS, 'diagnostic support')
    return {key: scored[key] for key in ('totals', 'by_role', 'minima', 'first_errors')}


def once(score):
    run.revision(score)
    registered = verified(replacement.RESULT, score)
    evidence = parse(registered)['evidence']
    publication = evidence[fenced.RAW]['commit']
    git('merge-base', '--is-ancestor', publication, score)
    replay = replacement.report(evidence[fenced.PERMIT]['commit'], publication)
    require(encode(replay) == registered and encode(replacement.projection(replay)) == verified(replacement.EDIT, score),
            'no published, reproducible replacement score')
    require(not (ROOT / PATH).exists(), 'already reported')
    raw = verified(quarantine.RAW, stop.PUBLICATION)
    require(sha(raw) == parse(verified(run.FOLDER + 'reader-headers.json', fenced.DIAGNOSIS))['raw']['sha256'],
            'not the original unbound file')
    write(run.DATA / 'p7-diagnostic-opened.json', dict(score=score, sha256=sha(registered)))
    doc = parse(raw)
    lines = unpack(doc['orphaned_bytes']).splitlines(keepends=True)
    require(len(lines) == 1265 and lines[-3].startswith('DISPATCH 1261 ') and not lines[-1].endswith('\n'),
            'unexpected boundary')
    with TemporaryDirectory() as directory:
        path = Path(directory) / 'prefix'
        path.write_bytes(''.join(lines[:-3]).encode('ascii'))
        result = restricted(pack(path))
    diagnostic = dict(schema='chanphase/p7-descriptive-only/1', score=score, score_sha256=sha(registered),
                      source=stop.PUBLICATION, raw_sha256=sha(raw), complete_prefix=420, checked_outputs=422,
                      discarded='incomplete ordinal 421; no header for 422 or 423',
                      status='unbound and descriptive only; cannot affect replacement verdict or pricing',
                      eligible_for_pricing=False, subset=result)
    write(ROOT / PATH, diagnostic)
    print(diagnostic)


if __name__ == '__main__':
    require(len(sys.argv) == 2, __doc__)
    once(sys.argv[1])
