#!/usr/bin/env python3
"""Usage: tools/sk11/pool.sh packets. Emit CPU evidence only, never transfer a device library."""

import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import yaml

from codex_review_library import LLVM, read, unbundle
from codex_review_sk4 import uid


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, separators=(',', ':'), allow_nan=False, sort_keys=True) + '\n').encode()


def metadata(file):
    output = subprocess.check_output([LLVM / 'llvm-readelf', '--notes', file], text=True)
    results = {}
    for section in output.split('AMDGPU Metadata:\n')[1:]:
        data = yaml.load(section.lstrip().split('\n...')[0], Loader=yaml.CSafeLoader)
        for item in data['amdhsa.kernels']:
            symbol = sha(item['.name'].encode())
            require(symbol not in results, 'duplicate ELF symbol')
            args = item['.args']
            explicit = [field for field in args if not field.get('.value_kind', '').startswith('hidden_')]
            results[symbol] = dict(packed=explicit[-1]['.offset'] + explicit[-1]['.size'],
                                   segment=item['.kernarg_segment_size'], args=sha(encode(args)))
    require(results, 'empty object metadata')
    return results


def bodies(file):
    with TemporaryDirectory() as scratch:
        code = unbundle(file, 942, Path(scratch))
        symbols = metadata(Path(scratch) / 'bundle.hsaco')
    require({sha(name.encode()) for name in code} == symbols.keys(), 'ELF extent not in metadata')
    for name, content in code.items():
        symbols[sha(name.encode())].update(body=sha(content), code=sha(content.rstrip(b'\0')))
    return symbols


def release(root, name, layout):
    folder = root / layout / 'Tensile/library/gfx942'
    subprocess.run(['sha256sum', '--status', '-c', root / layout / 'device.sha256'], cwd=folder, check=True)
    prefix, = read(folder / 'TensileLiteLibrary_lazy_gfx942_Mapping.dat.zlib').values()
    inverse = read(folder / 'TensileLiteLibrary_lazy_gfx942_UidMapping.dat.zlib')
    table_path = folder / (prefix + '.dat.zlib')
    table = read(table_path)
    matcher, = table['library']['rows']
    require(matcher['predicate']['type'] == 'GridBasedMatching', 'not GridBased')
    symbols = bodies(folder / (prefix + '.co'))
    helpers = metadata(folder / 'Kernels.so-000-gfx942.hsaco')
    directory, indices = {}, {}
    for solution in table['solutions']:
        index = solution['index']
        number = solution['solutionUid']
        symbol = sha(solution['kernelName'].encode())
        require(inverse[number] == index and index not in directory and symbol in symbols, 'UID or body binding')
        fields = ('libraryLogicIndex', 'solutionUid', 'sizeMapping', 'problemType', 'internalArgsSupport',
                  'problemPredicate', 'hardwarePredicate')
        directory[index] = dict({field: solution[field] for field in fields}, symbol=symbol, abi=symbols[symbol])
    require(len(inverse) == len(directory) and {entry['symbol'] for entry in directory.values()} == symbols.keys(),
            'incomplete solution directory')
    cases = []
    for choice in matcher['library']['table']:
        shape, index = tuple(choice['key']), choice['index']
        require(len(shape) == 4 and shape not in indices, 'duplicate or noncanonical key')
        indices[shape] = index
        rows, cols, batch, depth = shape
        record = directory[index]
        mapping = record['sizeMapping']
        if batch != 1 or min(shape[0], shape[1], shape[3]) < 2 or mapping['globalAccumulation'] != 4:
            continue
        if mapping['tileProcessingStrategy'] != 'StreamK' or mapping['workAssignment'] != 'StaticGrid':
            continue
        case = identity(name, shape, record['solutionUid'])
        cases.append(f"{case} {index} {record['solutionUid']} {record['symbol']} {rows} {cols} {depth}\n")
    feed = ''.join(cases).encode()
    require(cases, 'no endpoint inputs')
    outputs = []
    for repeat in (0, 1):
        process = subprocess.run([root / 'pack', table_path], input=feed, capture_output=True)
        (root / layout / f'pack{repeat}.err').write_bytes(process.stderr)
        require(process.returncode == 0, f'{layout} packer exit {process.returncode}: {process.stderr[-500:]!r}')
        outputs.append(process.stdout)
    require(outputs[0] == outputs[1] and len(outputs[0].splitlines()) == 2 * len(cases), 'non-reproducible CPU packet')
    (root / layout / 'pack.in').write_bytes(feed)
    (root / layout / 'pack.tsv').write_bytes(outputs[0])
    files = {file.name: sha(file.read_bytes()) for file in folder.iterdir() if file.is_file()}
    return dict(prefix=prefix, files=files, directory=directory, helpers=helpers, source=name,
                choices=sorted(indices.items()), input_sha256=sha(feed), packets_sha256=sha(outputs[0]),
                packets=outputs[0].decode())


def identity(name, shape, number):
    return 'sk11-' + sha(encode([name, shape, number]))[:16]


def controls(root, result):
    for label, prefix, digest, original, token, shape in (
        ('bf16', 'BB_BB', '678c3184baad7bd627ad4e2f4691d087f0d54a5d95ab6bebed67421abcb66afc',
         1082, '0uR2vswmckEh', [4096, 32, 1, 10240]),
        ('f32', 'SS_SS', 'dfc3f2bace2a5fc214572364a3c4bdfcfa743be0e83d29874f5311b0c2ec8b30',
         6557, '0uR2w0hKqWmc', [512, 96, 1, 1024]),
    ):
        file, = root.glob(f'TensileLibrary_{prefix}_*.dat.zlib')
        require(sha(file.read_bytes()) == digest, 'control table changed')
        release = read(file)
        matcher, = release['library']['rows']
        match, = [row for row in matcher['library']['table'] if row['key'] == shape]
        item, = [entry for entry in release['solutions'] if entry['solutionUid'] == uid(token)]
        symbol = sha(item['kernelName'].encode())
        index = item['index']
        require(match['index'] == index and item['libraryLogicIndex'] == original, 'not incumbent')
        feed = f'{label} {index} {uid(token)} {symbol} {shape[0]} {shape[1]} {shape[3]}\n'.encode()
        outputs = [subprocess.check_output([root / 'pack', file], input=feed) for _ in range(2)]
        require(outputs[0] == outputs[1] and len(outputs[0].splitlines()) == 2, 'control drift')
        result['releases'][label] = dict(uid=token, shape=shape, logic=original, index=index, symbol=symbol,
                                         table=digest, mapping=item['sizeMapping'], abi=item['internalArgsSupport'],
                                         predicate=item['problemPredicate'], packets=outputs[0].decode())
        print(label, sha(outputs[0]), flush=True)
    (root / 'controls.json').write_bytes(encode(result))


def main():
    root = Path.cwd()
    require(os.environ.get('HIP_VISIBLE_DEVICES') == '-1' and os.environ.get('ROCR_VISIBLE_DEVICES') == '', 'not masked')
    result = dict(schema='sk11/host/1', binary=sha((root / 'pack').read_bytes()),
                  source=sha((root / 'pack.cpp').read_bytes()), releases={})
    if sys.argv[1:] == ['controls']:
        return controls(root, result)
    census = json.loads((root / 'polymorphic-tensile/graph/sk11/census.json').read_bytes())
    for name, info in census['files'].items():
        if info['dtype'] != 'f64/f64/f64':
            continue
        layout = info['layout']
        if (Path.home() / 'pt-locks/pool/HOLD').exists():
            raise SystemExit(75)
        path = root / layout / 'library/aquavanjaram' / name
        require(sha(path.read_bytes()) == info['sha256'] and layout not in result['releases'], 'different source')
        item = release(root, name, layout)
        result['releases'][layout] = item
        print(layout, len(item['directory']), len(item['choices']), item['packets_sha256'], flush=True)
    require(set(result['releases']) == {'NN', 'NT', 'TN', 'TT'}, 'missing layout')
    payload = encode(result)
    (root / 'host.json.gz').write_bytes(gzip.compress(payload, compresslevel=3, mtime=0))
    print(sha(payload))


if __name__ == '__main__':
    main()
