"""Usage: tools/cover11/cpu.sh python3 -B -m model12.work_rates PIN [--write]."""

import argparse
from collections import Counter
from datetime import datetime
from itertools import product
from math import isfinite
from statistics import mean, median, stdev

from busyrate9 import meter
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from model12 import probe, work_probe


LEDGER = ROOT / 'orchestration/ledger/model12-work.jsonl'
RATES = probe.OUT / 'work-service.json'
RESULT = ROOT / 'graph/edits/codex-model12-work-calibration.json'
ROLES = ('nonterminal', 'terminal')


def visit(line, parts, threads, tiles, words, block):
    fields = line.split()
    require(fields[:4] == ['VISIT', str(tiles), str(words), str(block)] and len(fields) == 24,
            'wrong cell, order or visit count')
    waves = threads // 64
    baseline, nonterminal, terminal, polls = [], [], [], []
    events = [[], []]
    for index, arm in enumerate((0, 1, 1, 0)):
        role = arm ^ (block % 2)
        marker, elapsed, first, last, spins = fields[4 + index * 5:9 + index * 5]
        other, winning, attempts = int(first), int(last), int(spins)
        require(int(marker) == role and isfinite(float(elapsed)) and float(elapsed) > 0 and other > 0
                and (winning > 0 if role else winning == 0) and 0 <= attempts < 32768
                and (not attempts or (role and parts == 2)), 'invalid event, poll or wave span')
        events[role].append(float(elapsed))
        polls.append(attempts)
        if role:
            nonterminal.append(other)
            terminal.append(winning)
        else:
            baseline.append(other)
    control = mean(baseline) / (tiles * parts * waves)
    producer = mean(nonterminal) / (tiles * (parts - 1) * waves)
    winner = mean(terminal) / (tiles * waves)
    return dict(nonterminal=(producer - control) / waves, terminal=(winner - control) / waves,
                work_pct=100 * ((mean(nonterminal) + mean(terminal)) / mean(baseline) - 1),
                event_pct=100 * (mean(events[1]) / mean(events[0]) - 1), polls=max(polls))


def summarize(lines, parts, threads, width):
    require(lines[0] == meter.DEVICE and lines[-1] == 'END', 'device or completeness guard')
    order = work_probe.counts(parts)
    stream = iter(lines[1:-1])
    rows = []
    for tiles, words in product(order, work_probe.WORDS):
        values = [visit(next(stream, ''), parts, threads, tiles, words, block) for block in range(work_probe.VISITS)]
        result = dict(tiles=tiles, words=words, parts=parts, threads=threads, output_bytes=width)
        for key in (*ROLES, 'work_pct', 'event_pct'):
            sample = [value[key] for value in values]
            center = median(sample)
            result[key] = dict(median=center, sd=stdev(sample), mad=median(abs(value - center) for value in sample))
        rows.append(dict(result, max_polls=max(value['polls'] for value in values)))
    require(next(stream, None) is None, 'extra visits')
    return rows


def estimate(captures):
    commands = work_probe.commands()
    require(set(captures) == set(probe.DEVICES) and all(list(lane) == [case['id'] for case in commands]
            for lane in captures.values()), 'incorrect device or capture order')
    rates, evidence = [], []
    for case in commands:
        inputs = list(map(int, case['argv']))
        profiles = {device: summarize(captures[device][case['id']], *inputs) for device in probe.DEVICES}
        for items in zip(*profiles.values(), strict=True):
            address = {key: items[0][key] for key in ('parts', 'threads', 'output_bytes', 'tiles', 'words')}
            require(all(all(item[key] == value for key, value in address.items()) for item in items), 'unpaired cells')
            centers = {name: median(item[name]['median'] for item in items) for name in (*ROLES, 'work_pct', 'event_pct')}
            require(all(isfinite(value) for value in centers.values()), 'non-finite center')
            rates.append(dict(address, **{role: centers[role] for role in ROLES}))
            lanes = {device: {key: value for key, value in item.items() if key not in address}
                     for device, item in zip(probe.DEVICES, items, strict=True)}
            evidence.append(dict(address, lanes=lanes, work_pct=centers['work_pct'], event_pct=centers['event_pct']))
    require(len(rates) == 324, 'incomplete support')
    return rates, evidence


def archive(pin):
    frozen = verified(work_probe.PLAN, pin)
    contract = parse(frozen)
    registry = parse(git('show', f'{pin}:polymorphic-tensile/orchestration/ledger/frozen.json'))
    require(registry[work_probe.PLAN.relative_to(ROOT.parent).as_posix()]['sha256'] == sha(frozen)
            and all(sha(verified(name, pin)) == digest for name, digest in contract['staged'].items()),
            'changed acquisition or freeze')
    raw = LEDGER.read_bytes()
    records = [parse(line) for line in raw.splitlines()]
    samples = [row for row in records if row['kind'] == 'pool-sample']
    require(Counter(row['kind'] for row in records) == {'busyrate9-pool': 1, 'timed-start': 2,
            'busyrate9-capture': 36, 'busyrate9-shard': 2, 'timed-exit': 2, 'busyrate9-pool-end': 1,
            'pool-sample': len(samples)} and len(samples) >= 2, 'incomplete work tranche')
    first, last = records[0], records[-1]
    start = datetime.fromisoformat(first['started'])
    seconds = (datetime.fromisoformat(last['ended']) - start).total_seconds()
    require(first['kind'] == 'busyrate9-pool' and first['commit'] == pin and first['sha256'] == sha(frozen)
            and start.timestamp() > int(git('show', '-s', '--format=%ct', pin)) and last['kind'] == 'busyrate9-pool-end'
            and last['codes'] == [0, 0] and 0 < seconds < 560, 'wrong work freeze, clock order or budget')
    captures, hardware = {}, {}
    for gpu in probe.DEVICES:
        entries = [row for row in records if row.get('gpu') == gpu]
        require([row['kind'] for row in entries] == ['timed-start'] + ['busyrate9-capture'] * 18
                + ['busyrate9-shard', 'timed-exit'], 'unlocked or missing capture')
        begin, shard, end = entries[0], entries[-2], entries[-1]
        require(begin['tranche'] == 'work1' and begin['commit'] == pin and begin['sha256'] == sha(frozen)
                and end['returncode'] == 0 and all(end[key] == value for key, value in begin.items()
                                                if key not in ('kind', 'time'))
                and samples[0]['time'] <= begin['time'] <= end['time'] <= samples[-1]['time']
                and all(row['tranche'] == 'work1' for row in samples) and gpu in first['free'] and gpu in last['free']
                and first['before'][int(gpu)] == shard['before_use'] == shard['after_use'] == last['after'][int(gpu)] == 0,
                'failure in lane ownership or order')
        for meta in (begin['meta'], shard['after_meta']):
            require(meta['power_cap_w'] == [750.] * 8 and meta['skus'] == ['M3000100'] * 8
                    and len(meta['clocks'].split(';')) == 16 and shard['rocm'] == '7.2.0', 'hardware mismatch')
        hardware[gpu] = dict(before=begin['meta'], after=shard['after_meta'], rocm=shard['rocm'])
        captures[gpu] = {}
        previous = first['started']
        for item, expected in zip(entries[1:-2], contract['shards'][gpu], strict=True):
            require(previous < item['started'] < item['ended'] < last['ended'] and item['rc'] == 0
                    and item['id'] == expected['id'] and item['argv_sha256'] == sha(encode(expected['argv']))
                    and item['stderr_sha256'] == sha(b'') and item['stdout_sha256'] == sha(
                        ('\n'.join(item['stdout']) + '\n').encode()), 'wrong capture or failed work sentinel')
            captures[gpu][item['id']] = item['stdout']
            previous = item['ended']
    return captures, dict(freeze=pin, plan_sha256=sha(frozen), ledger_sha256=sha(raw), seconds=seconds,
                          hardware=hardware, before_free=first['free'], after_free=last['free'], samples=len(samples))


def replay(pin, write):
    captures, receipt = archive(pin)
    rates, evidence = estimate(captures)
    table = dict(schema='model12/work-service/1', freeze=pin, ledger_sha256=receipt['ledger_sha256'], rates=rates,
                 units='incremental WG-equivalent cycles per wave, net of all-plane control')
    proof = parse(verified(work_probe.PROOF, pin))
    proof.update(schema='model12/work-calibration/1', receipt=receipt, measured_delta=evidence,
                 rates_sha256=sha(encode(table)), limits='Wave span proxy, not GEMM counters or a latency lower bound.')
    publish(RATES, encode(table), write)
    publish(RESULT, encode(proof), write)
    for parts in work_probe.SPLITS:
        subset = [item for item in evidence if item['parts'] == parts]
        print('g', parts, 'cells', len(subset), 'median work/event %',
              *(round(median(item[key] for item in subset), 3) for key in ('work_pct', 'event_pct')),
              'max polls', max(entry['max_polls'] for item in subset for entry in item['lanes'].values()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pin')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    replay(args.pin, args.write)
