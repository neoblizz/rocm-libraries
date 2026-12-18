#!/usr/bin/env python3
"""Usage: python3 -B tools/sweep12p/receipt.py P02 reveal 'Next batch' (from project root)."""

import argparse
import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import subprocess


OUT = Path('graph/codex-sweep12p')
SESSION = Path('sessions/codex-sweep12p')
NOTES = Path('notes/codex-sweep12p.md')


def read(file):
    return json.loads(file.read_bytes())


def digest(file):
    return sha256(file.read_bytes()).hexdigest()[:12]


def checkpoint(panel, step, queue):
    def file(suffix):
        return OUT / (panel.lower() + '-' + suffix + '.json')

    now = datetime.now().astimezone().replace(microsecond=0)
    ledger = read(OUT / 'coverage.json')
    published = sorted(name for name in ledger['panels'] if name.startswith('P'))
    latest = published[-1]
    report = read(OUT / (latest.lower() + '-score.json'))
    window = report['windows']
    start = window['first_batch_bracket'][0][11:19]
    end = max(item['end'] for item in window['per_gpu'].values())[11:19]
    utilization = (f"{latest} {start}–{end} PST: idle {window['idle_pct']:.2f}%, "
                   f"mean busy {window['mean_busy_pct']:.2f}% (active window, {window['samples']} samples).")
    from sweep12p.exposed import shares
    share = shares()
    low, high = [value[11:19] for value in share['pool_utc']]
    utilization += (f" {low}–{high} pool UTC: timing {share['timing']:.2f}%, F1 {share['F1']:.2f}% wall.")
    cumulative = ledger['cumulative']
    coverage = (f"{len(published)} revealed batches, {ledger['sweep']['n']:,} fresh kernels; "
                f"union {cumulative['n']:,} in {cumulative['files']}/859 files.")
    if step == 'register':
        plan = read(file('plan'))
        screen = read(file('screen'))
        msg = (f"D18 plan {digest(file('plan'))}, seed {plan['primary']['seed']}, "
               f"{len(plan['rows'])} in {len(screen['file_counts'])} files. "
               f"Screen {digest(file('screen'))}: {screen['joint']['components']} components, no collisions.")
        msg += ' Remaining component upper bounds: ' + ', '.join(
            f"{key} {value['components']} ({value['stage']})" for key, value in plan['history']['remaining'].items()) + '.'
    elif step == 'gate':
        gate = read(file('gate'))
        msg = (f"Gate {digest(file('gate'))}: {len(gate['rows'])} pairs admitted in "
               f"{len(gate['batches'])} batches; {len(gate['pci'])} PCI witnesses. No timed slots.")
    elif step == 'freeze':
        release = read(file('release'))
        msg = (f"P1 freeze {digest(file('release'))}, prices {digest(file('prices'))}; "
               f"{sum(row['P1'] < 0 for row in release['rows'].values())} gain calls, "
               f"{len(release['D19_s_f0_cycles'])} GA3 addition bills. Not yet timed.")
    elif step == 'seal':
        seal = read(file('commitment'))
        msg = f"Timing {seal['timing_revision'][:12]}, canonical label SHA-256 {seal['labels_sha256']}. No disclosure."
    elif panel == 'P16':
        assert latest == panel and report['primary']['passed'] is None and report['draws'] == 0
        msg = (f"Score {digest(file('score'))}, 1 first pass, 1 repeat. P1 = F0; difference vs zero "
               f"{report['primary']['difference']:.5f} (descriptive point only). Sign, independent floor, "
               f"rank, interval and pass unavailable. {coverage} {utilization}")
    else:
        assert panel == latest
        primary = report['primary']
        signs = report['overall']['methods']['P1']['signs']
        lower, upper = primary['interval95']
        msg = (f"Score {digest(file('score'))}, {report['bodies']} first passes, {report['repeats']} repeats. "
               f"P1 − zero {primary['difference']:.5f} [{lower:.5f}, {upper:.5f}] ({primary['verdict']}); "
               f"F0 − zero {report['secondary']['difference']:.5f}. Strict hits {signs['strict_hits']}, "
               f"precision {signs['wins']}/{signs['calls']}, recall {signs['wins']}/{signs['resolved_gains']}. "
               f"D19: {report['D19']}. {coverage} {utilization}")
    heading = f'## {panel} {step} · {now:%H:%M:%S} PST'
    status = SESSION / 'STATUS.md'
    status_lines = ['Phase: BENCH', 'Done: D18, D19, P0, no-filler, P15 and R95–116 ACK. ' + panel + ' ' + step + '.',
                    'Next: ' + queue, 'Blockers: Fresh supply and binding limits; no retuning.',
                    'Last-updated: ' + now.isoformat(), 'Summary:', coverage, utilization,
                    f'{now:%H:%M} PST: {panel} {step}; latest revealed {latest}.', queue]
    patch = ['*** Begin Patch', '*** Update File: ' + str(status), '@@',
             *('-' + line for line in status.read_text().splitlines()), *('+' + line for line in status_lines),
             '*** Update File: ' + str(NOTES), '@@', *(' ' + line for line in NOTES.read_text().splitlines()[-2:]),
             '+', '+' + heading, '+', '+' + msg, '+Next: ' + queue, '*** End Patch']
    subprocess.run(['apply_patch'], input='\n'.join(patch) + '\n', text=True, check=True)
    print(msg)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel')
    parser.add_argument('step', choices=['register', 'gate', 'freeze', 'seal', 'reveal'])
    parser.add_argument('queue')
    args = parser.parse_args()
    checkpoint(args.panel, args.step, args.queue)
