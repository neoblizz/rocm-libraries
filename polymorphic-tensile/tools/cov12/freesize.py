#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12.freesize [--write]. C4-W ranked obstruction."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
import subprocess

from cover11 import census as typed, releases
from eval10 import census as original, library, strata
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9 import inventory
from perfwave9.panel import compact, save
from tcov11 import preflight, releases as mixed

from cov12 import census, dense


PIN = '8c4c6884793'
RANKED = census.OUT / 'freesize-ranking.json'
OUT = census.OUT / 'supply-freesize-w.json'
EDIT = ROOT / 'graph/edits/codex-cov12-freesize-w.json'
DATA = Path.home() / 'pt-data/codex-cov12/ranked'
SIBLINGS = {'f16/f16/f16': 'GridBased-HHS', 'f16/f16/f32': 'GridBased2', 'f8n/f8n/f8n': 'TypeFFF',
            'f8n/f8n/bf16': 'TypeFFR', 'f8n/f8n/f16': 'TypeH', 'f16/f8n/f32': 'MixedGa3c29e326e',
            'f8n/f16/f16': 'MixedGd48a8f1a7d', 'f16/f8n/f16': 'MixedG423dc1e0a9'}


def selector():
    require(Path('/dev/dxg').samefile('/dev/null'), 'run under cover11/cpu.sh')
    source = subprocess.check_output([ROOT / 'tools/cov12/ranked.sh', '--source']).decode().strip()
    program, binary, host = (DATA / 'receipt').read_text().splitlines()
    require(source == (DATA / 'source').read_text().strip() and sha((DATA / 'pack').read_bytes()) == binary
            and program == sha((ROOT / 'tools/cov12/ranked.cpp').read_bytes()) and host == preflight.LOCAL_HOST
            == sha((releases.GENERATOR / 'tensilelite/libtensilelite-host.so').read_bytes()), 'changed offline selector')
    return dict(source=source, program=program, binary=binary, host=host)


def directory(name):
    if name in library.RELEASES:
        return library.RELEASES[name]
    return (releases if name.startswith('Type') else mixed).folder(name)


def query(path, item):
    raw = (original.BASE / path).read_bytes()
    problem = typed.sections(raw)[0]
    bias, scaled, cd = (problem[key] for key in ('UseBias', 'UseScaleAB', 'UseScaleCD'))
    require(sha(raw) == item['source'] and typed.axes(problem) == (item['dtype'], item['layout'])
            and problem['ComputeDataType'] == 0 and problem['HighPrecisionAccumulate']
            and problem['StridedBatched'] and not any(problem.get(field) for field in
                ('GroupedGemm', 'UseE', 'Gradient', 'OutputAmaxD', 'Sparse', 'SwizzleTensorA', 'SwizzleTensorB'))
            and problem.get('MacDataTypeA') is None and problem.get('MacDataTypeB') is None
            and bias in (0, 1) and (not bias or 0 in problem['BiasDataTypeList'])
            and scaled in ('', 'Scalar') and cd in (False, True), 'changed C4-W signature')
    for index, shape in enumerate(item['problems']):
        rows, cols, batch, depth = shape
        require(batch == 1 and min(shape) >= 1, 'not dense')
        yield [f"{item['ordinal']}-{index}", *item['dtype'].split('/'), item['layout'], int(bias),
               int(bool(scaled)), int(cd), rows, cols, depth]


def probe(name, queries):
    folder = directory(name)
    master = folder / 'TensileLibrary_lazy_gfx942.dat'
    inverse = inventory.read(folder / 'TensileLiteLibrary_lazy_gfx942_UidMapping.dat.zlib')
    sources = {path.name: sha(path.read_bytes()) for path in sorted(folder.glob('*.dat.zlib'))}
    inputs = ''.join(' '.join(map(str, args)) + '\n' for args in queries).encode('ascii')
    build = releases.GENERATOR
    env = dict(HIP_VISIBLE_DEVICES='-1', ROCR_VISIBLE_DEVICES='',
               LD_LIBRARY_PATH=f'{build}/tensilelite:{build}/origami:/opt/rocm/lib:/opt/rocm/llvm/lib')
    output = subprocess.check_output([DATA / 'pack', master], env=env, input=inputs)
    lines = output.decode('ascii').splitlines()
    result = {}
    for args, line in zip(queries, lines, strict=True):
        identity, outcome, *tail = line.split()
        require(identity == args[0] and identity not in result, 'missing or duplicate query')
        if outcome == 'EMPTY':
            require(not tail, 'bad empty response')
            result[identity] = None
            continue
        index, uid, natural, workspace, calls, packet = tail
        require(outcome == 'RANKED' and inverse[int(uid)] == int(index) and int(calls) > 0
                and len(bytes.fromhex(packet)) == 32 and 0 <= int(workspace) <= strata.PREFERENCE,
                'not a serialized ranked dispatch')
        result[identity] = dict(index=int(index), uid=uid, natural=int(natural), required=int(workspace),
                                calls=int(calls), launch=packet)
    return result, dict(tables=sources, inputs=sha(inputs), outputs=sha(output), queries=len(result),
                        ranked=sum(bool(value) for value in result.values()))


def ranked():
    rule = verified(dense.RULE, PIN)
    require(rule == encode(dense.extended()), 'changed workspace rule')
    frame = verified(census.OUT / 'supply-freesize.json', PIN)
    files = parse(frame)['files']
    inputs = dict(default=sha(frame), pin=git('rev-parse', PIN), rule=sha(rule), selector=selector())
    groups = defaultdict(list)
    for path, item in files.items():
        groups[SIBLINGS[item['dtype']]].extend(query(path, item))
    require(sum(map(len, groups.values())) == 624 and set(groups) == set(SIBLINGS.values()), 'lost a C4-W query')
    observations, releases_used = {}, {}
    for name, queries in sorted(groups.items()):
        values, proof = probe(name, queries)
        require(not observations.keys() & values.keys(), 'repeated argument')
        observations.update(values)
        releases_used[name] = proof
        print(name, proof['ranked'], '/', proof['queries'], flush=True)
    results, counts = {}, Counter()
    for path, item in files.items():
        witnesses = [observations.pop(f"{item['ordinal']}-{index}") for index in range(len(item['problems']))]
        results[path] = dict(ordinal=item['ordinal'], sibling=SIBLINGS[item['dtype']], ranked=witnesses)
        counts['all_ranked' if all(witnesses) else 'needs_other_guard'] += 1
    require(not observations, 'unconsumed query')
    return dict(schema='cov12/ranked/1', inputs=inputs, files=results, counts=counts, releases=releases_used,
                scope='A supported ranked witness with all enclosing predicates precludes top-up. '
                      'Not a whole-library winner or a selection for evaluation. Empty is inconclusive.')


def provenance(rank):
    indices = {}
    inputs = {}
    for path in ('graph/eval10/l-plan.json', 'graph/cover11/x1-exclusions.json', 'graph/codex-tcov11/mixed-dense.json'):
        raw = verified(path, census.EVAL)
        inputs[path] = sha(raw)
        source = parse(raw)
        for name, release in source.get('releases', {}).items():
            for entry in release['tables'].values():
                indices[name, entry['table']] = ('gfx942/GridBased/' + entry['file'], entry['source'])
        for file, entry in source.get('files', {}).items():
            indices[entry['release'], entry['table']] = (file, entry['source'])
    tables = {}
    for name, release in rank['releases'].items():
        folder = directory(name)
        expected = {item['index']: item['uid'] for row in rank['files'].values()
                    if row['sibling'] == name for item in row['ranked']}
        for _, _, prefix in inventory.tables({name: folder}):
            table = prefix + '.dat.zlib'
            digest = release['tables'][table]
            path, source = indices[name, digest]
            require(path.startswith('gfx942/GridBased/') and sha((original.BASE / path).read_bytes()) == source
                    and sha((folder / table).read_bytes()) == digest, 'unknown sibling or table')
            document = inventory.read(folder / table)
            leaf, = document['library']['rows']
            require(leaf['predicate']['type'] == 'GridBasedMatching' and leaf['library']['distance'] == 'GridBased',
                    'not a ranked witness')
            picked = []
            for solution in document['solutions']:
                index = solution['index']
                if index not in expected:
                    continue
                problem = solution['problemType']
                require(str(solution['solutionUid']) == expected.pop(index) and problem['stridedBatched']
                        and not any(problem[field] for field in ('mxBlockA', 'mxBlockB', 'groupedGemm', 'outputPeerD')),
                        'invalid host witness')
                picked.append(index)
            if picked:
                tables[path] = dict(source=source, table=digest, release=name, indices=sorted(picked))
        require(not expected, 'missing ranked UID')
    return inputs, tables


def decision(rank):
    require(rank['counts'] == {'all_ranked': 156} and all(all(row['ranked']) for row in rank['files'].values()),
            'empty ranking needs production top-up, not refusal')
    indices, tables = provenance(rank)
    sources = dense.inputs()[0]
    files = {}
    for path, row in rank['files'].items():
        item = sources[path]
        require(item['ordinal'] == row['ordinal'] and len(row['ranked']) == len(item['problems']) == 4,
                'changed C4-W problem roster')
        files[path] = dict(**item, bindable_now=False, selected_uid=None, witness=row['ordinal'],
                           refusal='supported ranked sibling fills requested=1 before any FreeSize top-up')
    guards = dense.witnesses([dense.PREFERENCE + 'rocblaslt_auxiliary.cpp', dense.PREFERENCE + 'tensile_host.cpp',
                              *(dense.TENSILE + 'include/Tensile/' + name + '.hpp' for name in
                                ('ExactLogicLibrary', 'FreeSizeLibrary', 'MasterSolutionLibrary', 'MatchingLibrary'))])
    counts = dict(files=len(files), queries=sum(len(item['problems']) for item in files.values()),
                  ranked=sum(item['ranked'] for item in rank['releases'].values()),
                  bindable_files=0, owners=Counter(item['owner'] for item in files.values()))
    inputs = dict(**rank['inputs'], ranking=sha(compact(rank)), indices=indices,
                  guards={key: sha(data) for key, data in guards.items()},
                  builder=sha(Path(__file__).read_bytes()))
    return dict(schema='cov12/free-workspace/1', files=files, rows=[], counts=counts, registration=False,
                tables=tables, inputs=inputs, scope=rank['scope'], rule=dense.extended()['regime'])


def edit(result):
    rule = dense.extended()
    return dict(rule, schema='cov12/guard/1', id='codex-cov12-freesize-w',
                evidence=dict(supply=str(OUT.relative_to(ROOT)), sha256=sha(compact(result)),
                              inputs=result['inputs'], counts=result['counts']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = ranked()
    receipt = decision(result)
    save(RANKED, compact(result), args.write and not RANKED.exists())
    save(OUT, compact(receipt), args.write)
    save(EDIT, encode(edit(receipt)), args.write)
    print(sha(compact(receipt)), receipt['counts'])
