#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12b.aux_rates [--write]. Audit B5 ledger and export rates."""

import argparse
from collections import Counter
from datetime import datetime
from pathlib import Path
import subprocess

from cov12b import aux_probe as probe, charge
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import save
from perfwave9.trace import metadata


PIN = '6806f237f6a2e854d58d11fd6ac3cf305aef93ef'
LEDGER = ROOT / 'orchestration/ledger/cov12b-ewriter.jsonl'
RATES = ROOT / 'graph/codex-cov12b/ewriter-rates.json'
CLOCK = RATES.with_name('ewriter-clock.json')
EDIT = ROOT / 'graph/edits/codex-cov12b-aux-service.json'


def publication():
    reflog = git('reflog', 'show', '--date=unix', '--format=%H %gD %gs', probe.BRANCH)
    entry, = [line for line in reflog.splitlines() if line.startswith(PIN + ' ') and line.endswith(' update by push')]
    pushed = int(entry.split('@{')[1].split('}')[0])
    logs = {name: int(subprocess.check_output(['stat', '-c', '%W', probe.DATA / name]))
            for name in ('aux-run.log', 'aux-run.err', 'ewriter.jsonl')}
    brackets = [list(map(float, line.split())) for line in (probe.DATA / 'b5.clock').read_text().splitlines()]
    return dict(commit=PIN, pushed=pushed, workstation_file_creation=logs, subsequent_ssh_brackets=brackets,
                bound='D13 guard in auxpool.sh precedes remote execution. Workstation stdout/stderr were opened '
                      'before dispatch. Subsequent workstation/pool/workstation samples are diagnostic only.')


def audit(raw, clock):
    frozen = verified(probe.EDIT, PIN)
    contract = parse(frozen)
    registry = parse(git('show', f'{PIN}:polymorphic-tensile/orchestration/ledger/frozen.json'))
    require(registry[probe.EDIT.relative_to(ROOT.parent).as_posix()]['sha256'] == sha(frozen)
            and all(sha(verified(path, PIN)) == digest for path, digest in contract['staged'].items()),
            'different B5 freeze')
    records = list(map(parse, raw.splitlines()))
    counts = Counter(record['kind'] for record in records)
    require(counts.pop('pool-sample', 0) >= 2 and counts == {'busyrate9-pool': 1, 'timed-start': 1, 'timed-exit': 1,
            'busyrate9-shard': 1, 'busyrate9-pool-end': 1, 'busyrate9-capture': 3}, 'incomplete calibration')
    first, last = records[0], records[-1]
    samples = [record for record in records if record['kind'] == 'pool-sample']
    gpu, = probe.DEVICES
    start, *captures, shard, stop = [record for record in records if record.get('gpu') == gpu]
    require(first['kind'] == 'busyrate9-pool' and first['commit'] == start['commit'] == PIN
            and first['sha256'] == start['sha256'] == sha(frozen) and first['started'] < start['started']
            and last['kind'] == 'busyrate9-pool-end' and last['codes'] == [0] and stop['returncode'] == 0
            and start['kind'] == 'timed-start' and stop['kind'] == 'timed-exit' and shard['kind'] == 'busyrate9-shard'
            and all(stop[key] == value for key, value in start.items() if key not in ('kind', 'time'))
            and samples[0]['time'] <= start['time'] <= stop['time'] <= samples[-1]['time']
            and all(record['tranche'] == 'ewriter' for record in [start, *samples])
            and gpu in first['free'] and gpu in last['free'] and shard['rocm'] == '7.2.0'
            and first['before'][int(gpu)] == shard['before_use'] == shard['after_use'] == last['after'][int(gpu)] == 0,
            'not the isolated primary calibration')
    metadata([start['meta'], shard['after_meta']])
    begin, end = (datetime.fromisoformat(value).timestamp() for value in (first['started'], last['ended']))
    opened = clock['workstation_file_creation']
    require(clock['commit'] == PIN and 0 < end - begin < 260 and int(git('show', '-s', '--format=%ct', PIN))
            <= clock['pushed'] < begin and 60 <= opened['aux-run.log'] - clock['pushed'] - 1
            and opened['aux-run.log'] == opened['aux-run.err'] < opened['ewriter.jsonl'], 'D13 or chunk budget')
    brackets = clock['subsequent_ssh_brackets']
    require(len(brackets) == 3 and all(opened['ewriter.jsonl'] < before < after < before + 1 and pool > end
            for before, pool, after in brackets), 'invalid clock samples')
    previous = start['started']
    cells = []
    for actual, expected in zip(captures, contract['shards'][gpu], strict=True):
        require(actual['kind'] == 'busyrate9-capture' and actual['id'] == expected['id'] and actual['rc'] == 0
                and previous < actual['started'] < actual['ended'] < stop['time']
                and actual['argv_sha256'] == sha(encode(expected['argv'])) and actual['stderr_sha256'] == sha(b'')
                and actual['stdout_sha256'] == sha(('\n'.join(actual['stdout']) + '\n').encode()), 'changed capture')
        previous = actual['ended']
        cells.extend(charge.summarize(actual['stdout'], *map(int, expected['argv'])))
    require(len(cells) == 15 and all(cell['elements_per_us'] for cell in cells), 'missing writer support')
    evidence = dict(pin=PIN, ledger=sha(raw), clock=sha(encode(clock)), freeze=sha(frozen), sources=contract['staged'],
                    seconds=end - begin, device=gpu, rocm=shard['rocm'], before=start['meta'], after=shard['after_meta'])
    rates = dict(schema='cov12b/E-rates/1', design=contract['design'], cells=cells, evidence=evidence)
    record = {key: contract[key] for key in ('nodes', 'edges', 'structural_changes', 'ops', 'regime', 'predicted_delta')}
    record.update(schema='cov12b/calibration-result/1', id=EDIT.stem, measured_delta=cells,
                  evidence=dict(evidence, table=sha(encode(rates)), audit=sha(Path(__file__).read_bytes())),
                  scope='Synthetic marginal service only; no prediction pass, F0 replacement, or deployment claim.')
    return rates, record


def run(write):
    raw = (probe.DATA / 'ewriter.jsonl' if write else LEDGER).read_bytes()
    clock = publication() if write else parse(CLOCK.read_bytes())
    rates, result = audit(raw, clock)
    for path, data in ((LEDGER, raw), (CLOCK, encode(clock)), (RATES, encode(rates)), (EDIT, encode(result))):
        save(path, data, write)
        print(path.name, sha(data))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write', action='store_true')
    run(cli.parse_args().write)
