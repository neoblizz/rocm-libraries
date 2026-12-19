#!/usr/bin/env python3
"""Usage: python3 -B tools/sweep12p/receipt.py P02 reveal 'Next batch' (from project root)."""

import argparse
from collections import Counter
import json
from datetime import datetime
from math import isclose
from hashlib import sha256
from pathlib import Path
import subprocess


OUT = Path('graph/codex-sweep12p')
SESSION = Path('sessions/codex-sweep12p')
NOTES = Path('notes/codex-sweep12p.md')
DATA = Path.home() / 'pt-data/codex-sweep12p'


def handoff(lines):
    if len(lines) < 3:
        raise ValueError('missing D32 exit clocks')
    code, local = lines[0].split(' local=')
    pool = lines[2].removeprefix('pool=')
    if not code.startswith('exit=') or not code[5:].isdigit() or not lines[2].startswith('pool='):
        raise ValueError('invalid D32 receipt')
    end = datetime.fromisoformat(local)
    if end.utcoffset() is None or datetime.fromisoformat(pool).utcoffset() is None:
        raise ValueError('missing D32 clock zone')
    return f'E1b {code} local={local} pool={pool}. H1 first.', end


def check_priority(lines, published, now):
    message, end = handoff(lines)
    if message not in published or (now - end).total_seconds() < 361:
        raise ValueError('publish D32 exit clocks and reserve six minutes for H1 before HOLD')


def read(file):
    return json.loads(file.read_bytes())


def digest(file):
    return sha256(file.read_bytes()).hexdigest()[:12]


def active(report):
    from perfwave9.trace import stamp, workstation
    panel = report['panel'].lower()
    trace_file = OUT / f'{panel}-trace.json'
    assert sha256(trace_file.read_bytes()).hexdigest() == report['source']['trace_sha256']
    trace = read(trace_file)
    window = report['windows']
    assert window == trace['windows']
    source, = [file for file in DATA.glob(f'{panel}-timed[0-9]*/use.jsonl')
               if sha256(file.read_bytes()).hexdigest() == window['use_sha256']]
    start = stamp(read(source.parent / 'release.json')['started'])
    end = stamp(trace['end']['ended'])
    assert isclose(end - start, window['suite_s'])
    values = [value for row in map(json.loads, source.read_bytes().splitlines())
              if start <= stamp(row[0]) <= end for value in row[1:]]
    assert isclose(sum(values) / len(values), window['mean_busy_pct'])
    assert isclose(100 * values.count(0) / len(values), window['idle_pct'])
    return dict(dispatch=window['dispatch'], end=workstation(end + window['offset_s']),
                lanes=len(trace['start']['gpus']), observations=len(values), zeros=values.count(0),
                busy_sum=sum(values), use_sha256=window['use_sha256'], score=digest(OUT / f'{panel}-score.json'))


def summarize():
    panels, signs = {}, Counter()
    for file in sorted(OUT.glob('p*-score.json')):
        report = read(file)
        panel = report['panel']
        panels[panel] = active(report)
        if report['primary']['passed'] is None:
            assert panel in ('P16', 'P19', 'P20') and report['overall']['resolved'] is None
            continue
        calls = report['overall']['methods']['P1']['signs']
        signs.update({key: calls[key] for key in ('strict_hits', 'always_slower_hits', 'wins', 'losses',
                                                   'unresolved', 'calls', 'resolved_gains')})
        signs.update(firsts=report['bodies'], passes=int(report['primary']['passed']), batches=1)
    total = sum(item['observations'] for item in panels.values())
    return dict(scope='Assigned lanes only, dispatch through controller end; excludes gaps. Signs exclude singletons.',
                panels=panels, signs=signs, observations=total,
                idle_pct=100 * sum(item['zeros'] for item in panels.values()) / total,
                mean_busy_pct=sum(item['busy_sum'] for item in panels.values()) / total)


def checkpoint(panel, step, queue):
    def file(suffix):
        return OUT / (panel.lower() + '-' + suffix + '.json')

    now = datetime.now().astimezone().replace(microsecond=0)
    ledger = read(OUT / 'coverage.json')
    published = sorted((name for name in ledger['panels'] if name.startswith('P') or name == 'SG2'),
                       key=lambda name: ledger['panels'][name]['pool']['close'])
    latest = published[-1]
    report = read(OUT / (latest.lower() + '-score.json'))
    window = report['windows']
    samples = active(report)
    start, end = (samples[key][11:23] for key in ('dispatch', 'end'))
    utilization = (f"{latest} {start}–{end} PST, {samples['lanes']} assigned lanes: idle {window['idle_pct']:.2f}%, "
                   f"mean busy {window['mean_busy_pct']:.2f}% ({samples['observations']} active lane samples).")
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
        if panel == 'SG2':
            msg += ' Exact reserved order; R134/D29c ACK. D19 ineligible.'
        elif plan['history'].get('remaining'):
            msg += ' Remaining component upper bounds: ' + ', '.join(
                f"{key} {value['components']} ({value['stage']})" for key, value in plan['history']['remaining'].items()) + '.'
    elif step == 'gate':
        gate = read(file('gate'))
        msg = (f"Gate {digest(file('gate'))}: {len(gate['rows'])} pairs admitted in "
               f"{len(gate['batches'])} batches; {len(gate['pci'])} PCI witnesses. No timed slots.")
    elif step == 'freeze':
        release = read(file('release'))
        if panel == 'SG2':
            msg = (f"G2 freeze {digest(file('release'))}, prices {digest(file('prices'))}; "
                   f"{len(release['rows'])} P1, P1+S, F0 and zero vectors, no filtering. Not yet timed.")
        else:
            msg = (f"P1 freeze {digest(file('release'))}, prices {digest(file('prices'))}; "
                   f"{sum(row['P1'] < 0 for row in release['rows'].values())} gain calls, "
                   f"{len(release['D19_s_f0_cycles'])} GA3 addition bills. Not yet timed.")
    elif step == 'seal':
        seal = read(file('commitment'))
        msg = f"Timing {seal['timing_revision'][:12]}, canonical label SHA-256 {seal['labels_sha256']}. No disclosure."
    elif panel == 'SG2':
        assert latest == panel
        primary, paired, secondary = (report[key] for key in ('primary', 'paired', 'secondary'))
        signs = primary['calls']
        msg = (f"Score {digest(file('score'))}, {report['bodies']} firsts, {report['repeats']} repeats. "
               f"P1+S net {signs['net']}, mean {primary['difference']} {primary['interval95']}; "
               f"precision {signs['wins']}/{signs['calls']}, recall {signs['wins']}/{signs['resolved_gains']}, "
               f"pass={primary['passed']}. Paired vs P1: {paired['net_hits']} hits, mean {paired['difference']} "
               f"{paired['interval95']}. Magnitude vs P1 {secondary['difference']:.6f} {secondary['interval95']}. "
               f"{coverage} {utilization}")
    elif panel in ('P16', 'P19', 'P20'):
        assert latest == panel and report['primary']['passed'] is None and report['draws'] == 0
        msg = (f"Score {digest(file('score'))}, 1 first pass, 1 repeat. P1 minus zero "
               f"{report['primary']['difference']:.5f}, F0 minus zero {report['secondary']['difference']:.5f} "
               f"(descriptive points only). Sign, independent floor, "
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
    receipt = DATA / 'e1b-d32/exit'
    message = handoff(receipt.read_text().splitlines())[0] if receipt.exists() else 'D32 pending; no HOLD. H1 first.'
    status_lines = ['Phase: BENCH', f'Done: D18/D19, G3/D29/c, D31/D32 ACK. {panel} {step}.',
                    'Next: ' + queue, 'Blockers: Fresh supply and binding limits; no retuning.',
                    'Last-updated: ' + now.isoformat(), 'Summary:', coverage, utilization,
                    message, queue]
    patch = ['*** Begin Patch', '*** Update File: ' + str(status), '@@',
             *('-' + line for line in status.read_text().splitlines()), *('+' + line for line in status_lines),
             '*** Update File: ' + str(NOTES), '@@', *(' ' + line for line in NOTES.read_text().splitlines()[-2:]),
             '+', '+' + heading, '+', '+' + msg, '+Next: ' + queue, '*** End Patch']
    subprocess.run(['apply_patch'], input='\n'.join(patch) + '\n', text=True, check=True)
    print(msg)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel', help='panel, summary, handoff or check-priority')
    parser.add_argument('step', nargs='?', choices=['register', 'gate', 'freeze', 'seal', 'reveal'])
    parser.add_argument('queue', nargs='?')
    args = parser.parse_args()
    if args.panel == 'summary':
        print(json.dumps(summarize(), indent=2, sort_keys=True))
    elif args.panel in ('handoff', 'check-priority'):
        receipt = DATA / 'e1b-d32/exit'
        if not receipt.is_file():
            parser.error('D32 exit not yet recorded; no HOLD')
        lines = receipt.read_text().splitlines()
        if args.panel == 'check-priority':
            published = subprocess.check_output(['git', 'show', f'origin/pt/codex-sweep12p:polymorphic-tensile/{SESSION}/STATUS.md'], text=True)
            check_priority(lines, published, datetime.now().astimezone())
        print(handoff(lines)[0])
    elif args.step and args.queue:
        checkpoint(args.panel, args.step, args.queue)
    else:
        parser.error('expected summary or panel step queue')
