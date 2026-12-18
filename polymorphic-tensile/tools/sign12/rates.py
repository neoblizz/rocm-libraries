"""Usage: tools/cover11/cpu.sh python3 -B -m sign12.rates [--write]. All-or-none synthetic audit."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
from math import fsum, isfinite
import re
from statistics import median
import subprocess

from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from sign12 import join


LEDGER = ROOT / 'orchestration/ledger/sign12-join.jsonl'
RATES = join.OUT / 'join-rates.json'


def archive(raw):
    records = list(map(parse, raw.splitlines()))
    first, last = records[0], records[-1]
    pin = first['commit']
    require(re.fullmatch('[a-f0-9]{40}', pin), 'missing synthetic pin')
    frozen = verified(join.PLAN, pin)
    spec = parse(frozen)
    registry = parse(git('show', f'{pin}:polymorphic-tensile/orchestration/ledger/frozen.json'))
    require(registry[str(join.PLAN.relative_to(ROOT.parent))]['sha256'] == sha(frozen)
            and all(sha(subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/{path}'], cwd=ROOT)) == value
                    for path, value in spec['staged'].items()) and spec['shards'] == {gpu: join.commands() for gpu in join.DEVICES},
            'not the frozen binary contract')
    samples = [record for record in records if record['kind'] == 'pool-sample']
    counts = Counter(record['kind'] for record in records)
    require(counts == {'busyrate9-pool': 1, 'timed-start': 2, 'busyrate9-capture': 48, 'busyrate9-shard': 2,
                       'timed-exit': 2, 'busyrate9-pool-end': 1, 'pool-sample': len(samples)} and len(samples) >= 2
            and all(sample['tranche'] == join.TAG for sample in samples), 'missing or extra pool record')
    begin = datetime.fromisoformat(first['started'])
    seconds = (datetime.fromisoformat(last['ended']) - begin).total_seconds()
    publication = first['publication']
    age = (begin - datetime.fromisoformat(publication['pushed'])).total_seconds()
    require(first['kind'] == 'busyrate9-pool' and last['kind'] == 'busyrate9-pool-end' and last['codes'] == [0, 0]
            and first['sha256'] == sha(frozen) and 0 < seconds < 240 and age >= 62
            and publication['revision'] == pin == publication['verified_tip']
            and publication['branch'] == 'origin/pt/codex-sign12', 'D13, error, or time budget')
    captures, hardware = {}, {}
    for gpu in join.DEVICES:
        entries = [record for record in records if record.get('gpu') == gpu]
        require([item['kind'] for item in entries] == ['timed-start'] + ['busyrate9-capture'] * 24
                + ['busyrate9-shard', 'timed-exit'], 'unlocked or incomplete shard')
        start, shard, exit_record = entries[0], entries[-2], entries[-1]
        require(start['tranche'] == join.TAG and start['commit'] == pin and start['sha256'] == sha(frozen)
                and exit_record['returncode'] == 0 and all(exit_record[key] == value for key, value in start.items()
                                                         if key not in ('kind', 'time'))
                and samples[0]['time'] <= start['time'] <= exit_record['time'] <= samples[-1]['time']
                and gpu in first['free'] and gpu in last['free'] and first['before'][int(gpu)] == shard['before_use']
                == shard['after_use'] == last['after'][int(gpu)] == 0, 'lane ownership or idleness')
        for meta in (start['meta'], shard['after_meta']):
            require(meta['power_cap_w'] == [750.] * 8 and meta['skus'] == ['M3000100'] * 8 and meta['sku'] == 'M3000100'
                    and all(meta['clocks'].count(f'GPU[{index}]') == 2 for index in range(8))
                    and shard['rocm'] == '7.2.0', 'hardware contract')
        hardware[gpu] = dict(before=start['meta'], after=shard['after_meta'], rocm=shard['rocm'])
        captures[gpu] = {}
        previous = first['started']
        for item, expected in zip(entries[1:-2], spec['shards'][gpu], strict=True):
            require(previous < item['started'] < item['ended'] < last['ended'] and item['rc'] == 0
                    and item['id'] == expected['id'] and item['argv_sha256'] == sha(encode(expected['argv']))
                    and item['stderr_sha256'] == sha(b'') and item['stdout_sha256'] ==
                    sha(('\n'.join(item['stdout']) + '\n').encode('ascii')), 'wrong synthetic capture')
            captures[gpu][item['id']] = item['stdout']
            previous = item['ended']
    return captures, dict(freeze=pin, plan_sha256=sha(frozen), ledger_sha256=sha(raw), seconds=seconds,
                          push_margin_seconds=age, hardware=hardware, samples=len(samples))


def visits(gpu, command, lines):
    parts, width, tiles = map(int, command['argv'])
    require(re.fullmatch(r'DEVICE gfx942 304 [1-9]\d* [1-9]\d* [1-9]\d*', lines[0]) and lines[-1] == 'PASS'
            and len(lines) == 2 + join.VISITS * len(join.WORDS) * 4, 'missing sentinel or slot')
    blocks = iter(lines[1:-1])
    for visit in range(join.VISITS):
        for step in range(len(join.WORDS)):
            words = join.WORDS[(step + visit) % len(join.WORDS)]
            times = {0: [], 1: []}
            for position in range(4):
                mode = int(position in (1, 2)) ^ ((visit + int(gpu)) % 2)
                tag, *values = next(blocks).split()
                require(tag == 'BLOCK' and list(map(int, values[:7])) ==
                        [parts, width, tiles, words, visit, position, mode], 'mixed command or mirror order')
                samples = [1000 * float(value) for value in values[7:]]
                require(len(samples) == join.HOT and all(isfinite(value) and value > 0 for value in samples), 'bad event')
                times[mode].extend(samples)
            plain, joined = [fsum(times[mode]) / (2 * join.HOT) for mode in (0, 1)]
            yield (parts, width, tiles, words), (plain, joined, joined - plain)


def contrasts(cells):
    require(len(cells) == 120 and all(isfinite(value) for value in cells.values()), 'incomplete synthetic service')
    result = {}
    for split, expected in [(4, 40), (8, 30)]:
        differences = [value - (split - 1) * cells[2, width, tiles, words]
                       for (parts, width, tiles, words), value in cells.items() if parts == split]
        require(len(differences) == expected, 'unmatched single-round cells')
        result[str(split)] = dict(n=expected, negative=sum(value < 0 for value in differences),
                                  median_us=median(differences))
    low = min(cells.values())
    return dict(min_us=low, nonpositive=sum(value <= 0 for value in cells.values()), contrasts=result,
                passed=low > 0 and all(item['median_us'] < 0 for item in result.values()))


def estimate(captures):
    require(set(captures) == set(join.DEVICES), 'missing lane')
    paired, gates, details = {}, {}, []
    for gpu, jobs in captures.items():
        require(list(jobs) == [command['id'] for command in join.commands()], 'different order or job count')
        samples = defaultdict(list)
        for command in join.commands():
            for key, sample in visits(gpu, command, jobs[command['id']]):
                samples[key].append(sample)
        require(all(len(values) == join.VISITS for values in samples.values()), 'incomplete cell')
        paired[gpu] = samples
        gates[gpu] = contrasts({key: median(value[2] for value in values) for key, values in samples.items()})
    admitted = all(gate['passed'] for gate in gates.values())
    for key in sorted(paired['0']):
        parts, width, tiles, words = key
        pooled = [sample[2] for lane in paired.values() for sample in lane[key]]
        lanes = {gpu: dict(zip(('W_us', 'J_us', 'H_us'), map(median, zip(*samples[key])), strict=True))
                 for gpu, samples in paired.items()}
        details.append(dict(parts=parts, bytes=width, tiles=tiles, words=words, lanes=lanes,
                            H_us=median(pooled) if admitted else None))
    return dict(admitted=admitted, gates=gates, cells=details)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    data = ((join.DATA / 'join1.jsonl') if args.write else LEDGER).read_bytes()
    captures, receipt = archive(data)
    result = estimate(captures)
    record = dict(schema='sign12/whole-join/1', **result, evidence=receipt, units='us per dispatch')
    publish(LEDGER, data, args.write)
    publish(RATES, encode(record), args.write)
    print('seconds', receipt['seconds'], result['gates'])


if __name__ == '__main__':
    main()
