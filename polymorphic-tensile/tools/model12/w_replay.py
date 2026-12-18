"""Usage: tools/model12/cpu.sh w_replay W (separate gfx1201 analytical binding)."""

import sys

from cpu11 import heldout, registration, wire
from eval11 import shadow_forecast
from graph_origami.evidence import parse, require, sha
from model12.replay import artifact, history
from perfwave9.panel import compact


def check():
    plan, receipt, documents, proof = history('W')
    jobs = artifact('W', 'jobs.json')
    projection = artifact('W', 'forecast.json')
    require(sha(jobs) == receipt['jobs_sha256'] and sha(projection) == receipt['forecast_sha256'], 'changed W')
    cases = plan['rows']
    proofs, _ = registration.bind(cases, sha(jobs))
    rows = heldout.prices(cases, parse(jobs), proofs)
    require(rows == documents['codex-cpu11']['rows'], 'W endpoint mismatch')
    actual = {case['id']: shadow_forecast.projection(case, job, rows[case['id']], wire)
              for case, job in zip(cases, parse(jobs), strict=True)}
    require(actual == parse(projection)['rows'], 'W contrast drift')
    return dict(proof, matched=heldout.METHODS, contrasts=list(wire.PAIRS), projection_sha256=sha(compact(actual)))


if __name__ == '__main__':
    sys.stdout.buffer.write(compact(check()))
