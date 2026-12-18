"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.cache --write|--check. W2b public counter disposition."""

import argparse

from cpu11 import exposure, qualification, w2_graph, w2_replay
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified


B11 = '283a4c40868c21e4f3a8f10c604d09107cf5f4b4'
PRIVATE_AUDIT = '74567cadd9de5ba5f6016f1a65875ded8f4c0a6f603da4e04978b0cf368fda02'
EDIT = w2_graph.EDIT.with_name('codex-cpu11-w-cache.json')


def report():
    git('merge-base', '--is-ancestor', w2_replay.B10, B11)
    git('merge-base', '--is-ancestor', B11, qualification.BURST)
    _, plans = w2_replay.gate()
    plan, prior, _ = qualification.sealed(w2_replay.B10, 'graph/burst11/w-counter-r48.json')
    require(plan == plans['counter-r48'] and plan['groups']['cache'] == ['GL2C_HIT', 'GL2C_MISS'], 'wrong group')
    binding = plan['binding']
    job = exposure.ledger(B11, 'w-cache', prior, binding, 'counter')
    require(job['job'] == '68905288', 'not the B11 counter job')
    original = verified(w2_graph.EDIT, w2_replay.LINUX)
    require(sha(original) == plan['counter_forecast_sha256'], 'wrong W2b prediction')
    edit = parse(original)
    edit['evidence'][str(w2_graph.EDIT.relative_to(ROOT))] = sha(original)
    edit['regime'].update(binding=binding, forecast=w2_replay.LINUX, job=job)
    edit['measured_delta'] = dict(
        status='refused', counter_delta=None, event_latency=None, priced=False,
        events=plan['groups']['cache'], reason='Both raw events were silent on every GEMM. Not a measured null.',
        reported_by=B11, report='notes/codex-burst11.md:B11', private_audit_sha256=PRIVATE_AUDIT,
        evidence_scope='Checked public command, binding and ledger. Dispatch joins and silence reported by runner.',
        processes=8, dispatches_per_process=1523, gemms_per_process=760, gemms=6080,
        dispatch_join='HIP API correlation then GEMM ordinals 1..760 at dispatch IDs 5,7,...,1523; not by name',
        deferred_groups={key: metrics for key, metrics in plan['groups'].items() if key != 'cache'},
        consequence='No independent GL2 direction, byte conversion or coefficient. No evidence for or against H/G.')
    return edit


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--check', action='store_true')
    publish(EDIT, encode(report()), parser.parse_args().write)
