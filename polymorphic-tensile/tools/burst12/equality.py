"""Usage: tools/gfx1201_10/cpu.sh -m burst12.equality [01 ... 09] (masked release check; no timing or draw)."""

from collections import Counter
from math import prod
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from burst12 import profile, stage95
from codex_review_library import unbundle
from gfx950_11 import pack
from graph_origami.evidence import encode, parse, require, sha, unique
from graph_origami.panel import reduced_mapping, uid_string
from perfwave9.panel import compact
from sk11.capture import metadata
from split8.screen import exact_keys


DATA = stage95.DATA
PUBLIC = stage95.ROOT / 'graph/burst12'
KIT = DATA / 'equality-kit'
IDENTITY = ('numeric_uid', 'symbol', 'body', 'code')
DTYPES = {'BFloat16': 'bf16', 'Half': 'f16', 'Float': 'f32'}
HARDWARE = dict(type='AMDGPU', value=dict(type='And', value=[dict(type='Processor', value='gfx950'),
                dict(type='Or', value=[dict(type='PciChipId', value=chip) for chip in (0x75a3, 0x75a2)])]))


def hashes(path):
    return unique((name, digest) for digest, name in map(str.split, path.read_text().splitlines()))


def images(directory, prefix):
    main = directory / (prefix + '.co')
    helper, = directory.glob('Kernels.so-*-gfx950.hsaco')
    with TemporaryDirectory() as temp:
        bodies = unbundle(main, 950, Path(temp))
        info = metadata(Path(temp) / 'bundle.hsaco')
    kernels = {name: dict(symbol=sha(name.encode()), body=sha(body), code=sha(body.rstrip(b'\0')),
                          **info[sha(name.encode())]) for name, body in bodies.items()}
    require(len(bodies) == len(info) and all(body.rstrip(b'\0') for body in bodies.values()), 'ELF text or metadata')
    return kernels, dict(main=profile.sha(main), helper=profile.sha(helper), helper_symbols=metadata(helper))


def query(row):
    rows, cols, batch, depth = row['shape']
    require(batch == 1, 'not single batch')
    return ' '.join(map(str, [row['id'], row['index'], row['numeric_uid'], row['symbol'], rows, cols, depth])) + '\n'


def collect(number, spec, frame):
    folder, receipt = profile.cpu('m12-build-' + number)
    files = hashes(folder / 'files.sha256')
    require(receipt['cpu_only'] and not receipt['returncode'] and receipt['node_sha256'] == profile.binding()['node_sha256']
            and (folder / 'filter').read_text().split() == [spec['path'], spec['sha256']]
            and all(profile.sha(folder / path) == digest for path, digest in files.items()), 'masked build or filter')
    host = hashes(folder / 'objects.sha256')
    require(host == hashes(DATA / 'jobs/m12-build-01/out/objects.sha256')
            and host['libamdhip64.so'] == profile.binding()['hip_sha256'], 'host changed')
    directory = folder / 'tables'
    mapping = pack.read(directory / 'TensileLiteLibrary_lazy_gfx950_Mapping.dat.zlib')
    inverse = pack.read(directory / 'TensileLiteLibrary_lazy_gfx950_UidMapping.dat.zlib')
    prefix, = mapping.values()
    outer = pack.read(directory / 'TensileLibrary_lazy_gfx950.dat.zlib')['library']
    table = pack.read(directory / (prefix + '.dat.zlib'))
    matcher, = table['library']['rows']
    require(outer['type'] == 'Hardware' and outer['rows'][0]['predicate'] == HARDWARE
            and prefix in str(outer['rows'][0]['library']) and matcher['predicate']['type'] == 'EqualityMatching'
            and 'ID75a3' in prefix, 'not the pinned Equality hardware dispatch')
    records = unique((item['index'], item) for item in table['solutions'])
    raw = (DATA / f'equality/{number}.yaml').read_bytes()
    require(sha(raw) == spec['sha256'], 'logic changed')
    states, picks = exact_keys(raw, records, matcher['library']['table'])
    text, objects = images(directory, prefix)
    require({item['kernelName'] for item in records.values()} == text.keys(), 'ELF mismatch')
    identities = []
    for index, item in records.items():
        size, logic, uid = item['sizeMapping'], item['libraryLogicIndex'], item['solutionUid']
        state = states[logic]
        require(uid_string(uid) == state['SolutionUID'] and inverse[uid] == index and min(mapping) <= index
                and size['macroTile'] == [state['MacroTile0'], state['MacroTile1'], 1]
                and size['depthU'] == state['DepthU'] and size['workGroupMapping'] == state['WorkGroupMapping']
                and size['globalSplitU'] == state['GlobalSplitU'], 'solution crosswalk')
        identities.append(dict(file=number, index=index, numeric_uid=str(uid), **text[item['kernelName']]))
    selected = []
    for row in frame:
        if row['logic_filter'] != spec['path']:
            continue
        index = picks[tuple(row['shape'])]
        item = records[index]
        size, problem = item['sizeMapping'], item['problemType']
        internal = item['internalArgsSupport']
        require(row['logic_index'] == item['libraryLogicIndex'] and row['uid'] == uid_string(item['solutionUid'])
                and int(row['numeric_uid']) == item['solutionUid'] and item['hardwarePredicate'] == HARDWARE
                and item['problemPredicate']['type'] == 'And' and item['problemPredicate']['value'], 'wrong predicate or UID')
        witness = text[item['kernelName']]
        types = {key: problem[key + 'Type'] for key in 'abcd'}
        recipe = dict(arch='gfx950', index=index, uid=row['uid'], symbol_sha256=witness['symbol'],
                      source='release-sizeMapping', types=dict(types, mi=problem['computeInputTypeA']),
                      transA='T' if problem['transA'] else 'N', transB='T' if problem['transB'] else 'N',
                      swizzleA=problem['swizzleTensorA'], swizzleB=problem['swizzleTensorB'], size=reduced_mapping(size))
        require(row['dtype'] == '/'.join(DTYPES[types[key]] for key in 'abd') and types['c'] == types['d']
                and types['a'] == types['b'] == problem['computeInputTypeA'] == problem['computeInputTypeB']
                and problem['computeType'] == 'Float' and problem['stridedBatched'] and problem['highPrecisionAccumulate']
                and row['layout'] == recipe['transA'] + recipe['transB'] and row['macro'] == size['macroTile'][:2] + [size['depthU']]
                and row['hints'] == [size['nonTemporalA'], size['nonTemporalB']]
                and row['original_su'] == size['staggerU'] and row['writable_su'] == internal['staggerU']
                and size['globalSplitU'] == size['streamKAtomic'] == 0 and size['globalAccumulation'] == 4
                and size['tileProcessingStrategy'] == 'StreamK' and size['workAssignment'] == row['assignment']
                and not internal['gsu'] and internal['version'] == 3 and internal['useUniversalArgs'], 'recipe drift')
        key = 'm12-' + sha(compact([row['numeric_uid'], row['problem']]))[:16]
        selected.append(dict(row, id=key, file=number, index=index, recipe=recipe, internal=internal,
                             predicates=sha(encode([item[name + 'Predicate'] for name in ('hardware', 'problem', 'task')])),
                             mapping=sha(encode(size)), threads=prod(size['workGroup']), **witness))
    require(Counter(row['reduction'] for row in selected) == spec['counts'], 'incomplete frame')
    report = dict(build_id=receipt['id'], inventory_sha256=profile.sha(folder / 'receipt.json'),
                  files=files, host=host, objects=objects, exact_keys=len(picks), records=len(records),
                  symbols=len(text), aliases=sha(compact(identities)), candidates=len(selected),
                  inputs=sha(''.join(query(row) for row in selected).encode()))
    return report, identities, selected


def inspect(numbers):
    source = parse((PUBLIC / 'equality-sources.json').read_bytes())
    require(source['frame'] == stage95.FRAME and source['source'] == stage95.PIN, 'unbound source')
    frame = stage95.frame()
    results = {}
    (KIT / 'queries').mkdir(exist_ok=True)
    for number in numbers or source['files']:
        report, identities, selected = collect(number, source['files'][number], frame)
        results[number] = report
        (KIT / 'queries' / (number + '.in')).write_text(''.join(query(row) for row in selected))
        (KIT / (number + '.identities')).write_bytes(compact(identities))
        (KIT / (number + '.candidates')).write_bytes(compact(selected))
    return results


if __name__ == '__main__':
    sys.stdout.buffer.write(encode(inspect(sys.argv[1:])))
