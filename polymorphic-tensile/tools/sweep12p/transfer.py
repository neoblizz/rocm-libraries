"""Usage: masked python3 -B -m sweep12p.register P18 [--write]. Only the revoked S07, no redraw."""

from eval10.timed import blob
from graph_origami.evidence import git, parse, require, sha


PIN = '636c5b23592'
ROOT = 'polymorphic-tensile/graph/codex-sweep12s/s07-'


def intake(tip):
    git('merge-base', '--is-ancestor', PIN, tip)
    raw = blob(PIN, ROOT + 'revocation.json')
    require(blob(tip, ROOT + 'revocation.json') == raw, 'changed revocation')
    record = parse(raw)
    after = record['after']
    require(record['status'] == 'revoked' and record['panel'] == 'S07' and record['transfer_only'] == 'codex-sweep12p/P18'
            and record['before']['state'] == 'PENDING' and record['before']['start'] is None
            and after['state'] == 'CANCELLED' and after['start'] is None and after['accounting_rows'] == 1
            and not after['queued'] and not after['worker_markers'] and record['retain_historical_exclusions']
            and after['elapsed_s'] == record['slurm_admissions'] == record['slurm_timings'] == 0, 'S07 not transferable')
    for name in ('jobs.json', 'packets.tsv', 'kernels.json', 'plan.json'):
        source = blob(tip, ROOT + name)
        require(sha(source) == record[name.split('.')[0] + '_sha256'], 'changed S07 inputs')
    frame = parse(source)
    require(frame['cohort'] == 'S07' and len(frame['rows']) == 160 and len(frame['replicate']) == 16
            and all((row['wire'], row['ga'], row['natural'], row['parts']) == ('x3f', 2, 1, 2)
                    for row in frame['rows']), 'different D30 population')
    return frame, dict(record, revocation_sha256=sha(raw), pin=git('rev-parse', PIN))
