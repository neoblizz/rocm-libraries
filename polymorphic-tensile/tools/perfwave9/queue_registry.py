#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.queue_registry [--write|--inputs]"""

import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

from codex_review_library import unbundle
from graph_origami.evidence import encode, parse, require, sha, unique
from graph_origami.panel import uid_string
from perfwave9.inventory import DATA, OUT, RELEASES, object_table, read, tables
from perfwave9.panel import compact, save
from perfwave9.protocol import PANEL_DIGEST, plan, recovery, uid_number


BUILD = DATA / 'sk-final'
FOLDER = BUILD / 'Tensile/library/gfx942'
REGISTRY = OUT / 'sk-registry.json'
QUEUE_EDITS = {'streamk': 'AQL', 'streamk_ws': 'AWV', 'stealing': 'QWV'}
REPAIRS = {'L': 'Q', 'V': 'W'}


def text(file):
    with TemporaryDirectory() as work:
        return unbundle(file, 942, Path(work))


def padding(kernel, prefix, symbol, content):
    if sha(content) == kernel['abi']['body']:
        return 0
    original = text(RELEASES[kernel['release']] / (prefix + '.co'))[symbol]
    missing = len(original) - len(content)
    require(sha(original) == kernel['abi']['body'] and 0 < missing < 256 and len(original) % 256 == 0
            and content.endswith(bytes.fromhex('000081bf')) and original == content + bytes(missing),
            'control changed outside zero alignment after s_endpgm')
    return missing


def identity(frame):
    manifest = (BUILD / 'assembly.json').read_bytes()
    builds = parse(manifest)
    namespace = unique((item['uid'], (case, 'W' if arm == 'S' else arm, item))
                       for case, variants in builds.items() for arm, item in variants.items() if 'uid' in item)
    refused = {case: variants for case, variants in builds.items() if 'A' not in variants}
    sample = unique((row['id'], row) for row in frame['rows'])
    require(sample.keys() == builds.keys(), 'missing assembly witness')
    inverse = read(FOLDER / 'TensileLiteLibrary_lazy_gfx942_UidMapping.dat.zlib')
    rows, mapping, sources = {}, {}, {}
    for _, _, prefix in tables({'Queue': FOLDER}):
        table = read(FOLDER / (prefix + '.dat.zlib'))
        matcher, = table['library']['rows']
        choices = unique((tuple(item['key']), item['index']) for item in matcher['library']['table'])
        require(matcher['predicate']['type'] == 'GridBasedMatching', 'wrong scoped selection table')
        image = FOLDER / (prefix + '.co')
        bodies, segments = object_table(image, 'gfx942'), text(image)
        filename = frame['kernels'][sample[namespace[uid_string(table['solutions'][0]['solutionUid'])][0]]['uid']]['filename']
        generated = (BUILD / 'library/aquavanjaram/gfx942/GridBased' / filename).read_bytes()
        sources[filename] = sha(generated)
        states = yaml.load(generated, Loader=yaml.CSafeLoader)['Solutions']
        for item in table['solutions']:
            number = item['solutionUid']
            uid = uid_string(number)
            case, arm, witness = namespace.pop(uid)
            row = sample[case]
            cell = row['cell']
            kernel = frame['kernels'][row['uid']]
            index = item['index']
            local = item['libraryLogicIndex']
            symbol = item['kernelName']
            size = item['sizeMapping']
            support = item['internalArgsSupport']
            source = states[local]
            abi = bodies[symbol]
            require(prefix == kernel['table'] and filename == kernel['filename'] and index == inverse[number]
                    and local == witness['local'] == source['SolutionIndex'] and uid == source['SolutionUID']
                    and sha(symbol.encode()) == witness['symbol'] and abi['body'] == sha(segments[symbol])
                    and support['version'] == 3 and support['wgm'] and support['useUniversalArgs'], 'scoped binding')
            if arm == 'A':
                key = (cell['M'], cell['N'], 1, cell['K'])
                require(choices.pop(key) == index and row['uid'] == uid and row['symbol'] == witness['symbol']
                        and sha(encode(size)) == kernel['mapping_sha256'] and support == kernel['internal']
                        and abi['args_sha256'] == kernel['abi']['args_sha256'], 'incumbent mismatch')
                missing = padding(kernel, prefix, symbol, segments[symbol])
                rows[case] = dict(padding_bytes=missing, arms={})
                mapping[case] = size
            else:
                expected = dict(mapping[case], tileProcessingStrategy='StreamK', workAssignment='DynamicWorkQueue',
                                globalSplitU=0, globalAccumulation=4)
                require(source.get('WorkQueueStealing', 0) == int(arm == 'W') and expected == size
                        and size['CUOccupancy'] == witness['occupancy'] and kernel['threads'] == witness['threads']
                        and support['arrivalFixup'] and support['dynamicUnevenParts'] and not support['gsu']
                        and not support.get('dynamicParallel') and abi['packed'] == 212, 'unsupported queue schedule')
            rows[case]['arms'][arm] = dict(**witness, **abi, index=index, text_bytes=len(segments[symbol]),
                                           size_sha256=sha(encode(size)))
        require(not choices, 'extra scoped keys')
    require(not namespace and len(inverse) == sum(len(entry['arms']) for entry in rows.values())
            and set(sample) == rows.keys() | refused.keys(), 'queue coverage')
    for record in rows.values():
        require(record['arms'].keys() == {'A', 'Q', 'W'}
                and len({arm['body'] for arm in record['arms'].values()}) == 3, 'inert edited arm')
    return dict(schema='perfwave9/queue/1', plan_sha256=PANEL_DIGEST, emit_sha256=sha(manifest), sources=sources,
                images={path.name: sha(path.read_bytes()) for path in FOLDER.iterdir()}, refused=refused, rows=rows)


def variants(row, kernel):
    width = recovery(row, kernel, 1)
    return {'A': 0, 'Q': 0, 'W': 0, **({'L': width, 'V': width} if width else {})}


def inputs(frame, registry):
    for row in frame['rows']:
        case = row['id']
        if case not in registry['rows']:
            continue
        kernel = frame['kernels'][row['uid']]
        cell = row['cell']
        for arm, width in variants(row, kernel).items():
            item = registry['rows'][case]['arms'][REPAIRS.get(arm, arm)]
            fields = [case, 'Queue', kernel['table'], cell['M'], cell['N'], cell['K'], row['layout'], cell['dtype'],
                      row['out'], item['index'], uid_number(item['uid']), item['symbol'], row['tiles'],
                      kernel['threads'], arm, 0, 0, width]
            yield ' '.join(map(str, fields))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--inputs', action='store_true')
    args = parser.parse_args()
    frame = plan()
    if args.inputs:
        print(*inputs(frame, parse(REGISTRY.read_bytes())), sep='\n')
    else:
        registry = identity(frame)
        raw = compact(registry)
        save(REGISTRY, raw, args.write)
        print(sha(raw), len(registry['rows']), Counter(row['padding_bytes'] for row in registry['rows'].values()))
