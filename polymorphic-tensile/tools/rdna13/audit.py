"""Usage: tools/gfx1201_10/cpu.sh -m rdna13.audit [--write]  # masked, no predictions or draws."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from cpu11 import supply
from eval11 import local_history
from gfx1201_9 import panel, screen
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified
from uso_predictor import ALGO_RE, read_log


BASE = '53e50b616d0a41302879c57b2919d69c9ba50994'
OUT = ROOT / 'graph/codex-rdna13/inventory.json'


def labels(directory, records):
    archive = parse(verified(screen.ARCHIVE, BASE))['uso-fp8']
    lookup = screen.crosswalk(directory)
    files, indices, logs = [], set(), {}
    for path in sorted((Path.home() / 'pt-data/uso-fp8').rglob('*')):
        if not path.is_file() or path.suffix not in ('.txt', '.log', '.csv'):
            continue
        raw = path.read_bytes()
        found = screen.find_indices(path.name, raw, lookup, True)
        if not found:
            continue
        files.append(sha(raw))
        indices.update(found)
        if not path.match('thr_f16_f16_f16_wide_N*_uso?_TN_4096x4096.txt'):
            continue
        _, blocks = read_log(str(path), 1)
        matched = set()
        for line in raw.decode().splitlines():
            match = ALGO_RE.fullmatch(line)
            if match and int(match['index']) in records:
                index = int(match['index'])
                require(match['name'] == records[index]['kernelName'], 'wrong historical symbol')
                matched.add(index)
        require(matched == records.keys() and matched <= {index for index, _ in blocks}, 'missing prior label')
        require(path.name not in logs, 'duplicate label source')
        logs[path.name] = dict(sha256=sha(raw), successful=len(blocks), matched=len(matched))
    require(archive == dict(files=len(files), file_set=sha(encode(sorted(files))), indices=sorted(indices)),
            'historical archive changed')
    require(set(logs) == {f'thr_f16_f16_f16_wide_N{width}_uso{uso}_TN_4096x4096.txt'
                          for width in (16, 32, 64, 128) for uso in (0, 1)}, 'missing label cell')
    return dict(file_set=archive['file_set'], files=len(files), logs=logs)


def audit():
    inventory = parse(verified('graph/gfx1201-10/single/inventory.json', BASE))
    directory, bundles, _ = panel.release()
    require(sha(encode(directory)) == inventory['release_identity_sha256'], 'release changed')
    blocked = defaultdict(set)
    used = Counter()
    sources = {}
    for source, field in [('cpu11/w-pilot', 'cases'), ('eval11/w-plan', 'rows'), ('burst12/v-roster', 'rows')]:
        raw = verified(f'graph/{source}.json', BASE)
        rows = parse(raw)[field]
        sources[source] = dict(sha256=sha(raw), n=len(rows))
        used.update(row['file'] for row in rows)
        local_history.include(blocked, local_history.keys(rows, directory))
    panel.expand(blocked, directory)
    tables = inventory['tables']
    require(len(tables) == 12 and len(used) == 11 and used.keys() < tables.keys(), 'changed file coverage')
    name, = tables.keys() - used.keys()
    problem, _, records, exact, info = panel.read_table(panel.SOURCE / name)
    require('Alik_Bljk_HHS' in name and tables[name] == dict(info, co_sha256=bundles[info['release'][:-9]]),
            'different TN file or code object')
    for index, item in records.items():
        require(str(item['solutionUid']) == directory[index]['uid'] and
                sha(item['kernelName'].encode()) == directory[index]['symbol'] and
                item['sizeMapping']['workGroupMapping'] == 8, 'not the stored WGM-8 incumbent')
    historical = labels(directory, records)
    exposed = defaultdict(set, index=set(records))
    panel.expand(exposed, directory)
    counts, candidates = Counter(), []
    for entry in exact:
        index, shape = entry['index'], entry['key']
        kind = supply.classification(records[index], shape)
        counts[kind] += 1
        if kind == 'single' and supply.budget(shape, problem['DestDataType']) in ('short', 'original'):
            candidates.append(dict(directory[index], problem=supply.problem_key(shape)))
    before = [row for row in candidates if all(row[key] not in blocked[key] for key in local_history.AXES)]
    hits = {key: sum(row[key] in exposed[key] for row in before) for key in supply.AXES}
    require(before and all(count == len(before) for count in hits.values()), 'incomplete kernel veto')
    return dict(base=BASE, prior=sources, prior_files=used, table=name, release=tables[name],
                stored_wgm={'2': 0, '4': 0, '8': len(records)}, classification=counts, budget_keys=len(candidates),
                after_burst12=supply.capacity([(row['code'], row['problem']) for row in before]),
                identities=sha(encode([directory[index] for index in sorted(records)])),
                prior_output_labels=historical, vetoed_keys_by_axis=hits,
                fresh=0, disposition='no fresh supply', registered=0, measured=0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = audit()
    OUT.parent.mkdir(exist_ok=True)
    publish(OUT, encode(result), args.write)
    print(result['after_burst12'], result['disposition'])
