"""Usage: tools/cover11/cpu.sh python3 -B -m sign12.sweeps [--write]. Revealed P1 sign counts only."""

import argparse
from collections import Counter, defaultdict
import subprocess

from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, unique
from perfwave9 import protocol


PINS = dict(p='bc5622cb8a5d87187fe02c65284247d15649da7c', s='2d1d74580235e55f444f201484510ceedcdfcab3')


def read(panel):
    tag = panel[0].lower()
    pin = PINS[tag]
    base = f'{pin}:polymorphic-tensile/graph/codex-sweep12{tag}/{panel.lower()}-'
    forecast = 'release.json' if tag == 'p' else 'prices.json'
    blobs = {name: subprocess.check_output(['git', 'show', base + name], cwd=ROOT.parent)
             for name in ('plan.json', 'commitment.json', 'packets.tsv', 'labels.jsonl', forecast)}
    hashes = {name: sha(blob) for name, blob in blobs.items()}
    plan, commitment, release = [parse(blobs[name]) for name in ('plan.json', 'commitment.json', forecast)]
    require(plan['cohort'] == commitment['panel'] == release['panel'] == panel and
            hashes['labels.jsonl'] == commitment['labels_sha256'] and hashes['plan.json'] == release['plan_sha256']
            and hashes['packets.tsv'] == plan['packets_sha256'], 'changed revealed input ' + panel)
    labels = unique((row['case'], row) for row in map(parse, blobs['labels.jsonl'].splitlines()))
    require(list(labels) == [row['id'] for row in plan['rows']] and release['rows'].keys() == labels.keys(), 'roster')
    launches = protocol.packets(blobs['packets.tsv'].decode('ascii'))
    outputs = []
    for row in plan['rows']:
        case = row['id']
        label = labels[case]
        require(all(label[field] == row[field] for field in ('natural', 'parts', 'ga', 'body', 'symbol', 'uid', 'problem')),
                'label identity')
        for arm, split in [('S', row['natural']), ('T', row['parts'])]:
            launch = launches[case, arm, 0]
            require(launch['raw'][1] & 0x3fff == launch['gsu'] == split and launch['symbol'] == row['symbol']
                    and launch['groups'] == row['tiles'] * split, 'unbound split direction')
        if row['ga'] != 3 or row['natural'] == 1:
            continue
        require(row['parts'] == 1, 'not a removal')
        predicted = release['rows'][case]['P1' if tag == 'p' else 'predicted_delta']
        gain = label['resolved'] and label['observed'] < 0
        call = predicted < 0
        outputs.append((row['natural'], row['wire'], Counter(n=1, calls=call, wins=call and gain,
                        losses=call and label['resolved'] and not gain, unresolved=call and not label['resolved'],
                        gains=gain, misses=not call and gain)))
    return outputs, dict(n=len(labels), **hashes)


def summarize():
    result, sources = {}, {}
    for tag, count in [('P', 15), ('S', 4)]:
        cells = defaultdict(Counter)
        for number in range(1, count + 1):
            panel = f'{tag}{number:02d}'
            rows, sources[panel] = read(panel)
            for split, wire, cell in rows:
                for key in ('all', str(split), f'{wire}/{split}'):
                    cells[key].update(cell)
        result[tag] = cells
    require(sum(item['n'] for item in sources.values()) == 20257, 'incomplete sweeps')
    return dict(schema='sign12/sweep-diagnosis/1', scope='P01–15, S01–04 separately, GA3 removals only',
                pins=PINS, sources=sources, cells=result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = summarize()
    publish(ROOT / 'graph/codex-sign12/sweeps.json', encode(result), args.write)
    for tag, rows in result['cells'].items():
        for split, counts in rows.items():
            if '/' not in split:
                print(tag, split, dict(counts))
