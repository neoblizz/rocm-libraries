"""Usage: tools/cover11/cpu.sh python3 -B -m cov12b.odd_scan. No timings or forecasts."""

from pathlib import Path
import os
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch

import yaml

from busyrate9 import predict
from cov12b import aux_control, checks, directory, odd, outputs, route
from eval10 import panel, strata
from eval12 import preflight
from graph_origami import backend
from graph_origami.evidence import GRAPH, encode, parse, require, sha, verified
from model12 import pricing
from perfwave9 import schedule
from perfwave9.forecast import graph_input
from perfwave9.panel import compact, regime
from steer8.regime import ceil_div, structural
from steer8.wave2_sample import size_class
from tcov11 import preflight as selector, releases


def binary(stage):
    require(stage in ('selector', 'pack') and Path('/dev/null').samefile('/dev/dxg'), 'CPU mask required')
    folder = directory.DATA / ('odd-' + stage)
    source, code, host = (folder / 'receipt').read_text().splitlines()
    expected = subprocess.check_output([checks.TOOLS / 'odd.sh', stage, '--source']).decode().strip()
    require(source == expected and code == sha((folder / 'pack').read_bytes()) and host == selector.LOCAL_HOST
            == sha((releases.GENERATOR / 'tensilelite/libtensilelite-host.so').read_bytes()), 'different odd host or builder')
    return folder / 'pack', dict(source=source, binary=code, host=host)


def candidate(table, shape, index, blocked):
    """Keep strata.candidate's physical bounds; charge the bias workspace as well. No rounded K."""
    rows, cols, batch, depth = shape
    item, path = table.items[index], table.header['path']
    recipe, info = item['recipe'], regime(item)
    layout = recipe['transA'] + recipe['transB']
    problem = f'gfx942|{rows}|{cols}|{depth}|{batch}'
    tiles = ceil_div(rows, info['mt0']) * ceil_div(cols, info['mt1']) * batch
    natural = structural(info, rows, cols, depth, batch)
    require(batch == 1 and min(shape) > 0 and 2 * info['du'] <= depth <= 65536 and depth % 2 == 1
            and natural['gsu'] == 1 and 8 * (rows * cols + cols) <= strata.SPACE
            and 8 * (tiles * info['mt0'] * info['mt1'] + cols) <= strata.PREFERENCE
            and max(rows, cols) * depth <= strata.ELEMENTS, 'unprotected odd shape')
    fields = dict(extension=odd.EXT, gradient='B', bias_type='f16')
    keys = [list(key) for key, pick, issue in table.choices if pick == index and not issue]
    kernel = dict(item, **fields, family=table.header['family'], exact=keys)
    cell = dict(arch='gfx942', M=rows, N=cols, K=depth, batch=batch, dtype=item['dtype'], dtypeB=item['dtypeB'],
                transA=layout[0], transB=layout[1], MT0=info['mt0'], MT1=info['mt1'], DU=info['du'],
                GSU=natural['gsu'], layoutA='natural')
    row = dict(id='cov12b-' + sha(compact([path, recipe['uid'], problem]))[:16], arch='gfx942', logic_file=path,
               uid=recipe['uid'], index=index, symbol=recipe['symbol_sha256'], body=item['abi']['body'],
               code=item['abi']['code'], cell=cell, layout=layout, tiles=tiles, natural=natural['gsu'], parts=2,
               ga=info['ga'], starts=natural['starts'], problem=problem, stratum='B9', wire=odd.EXT, **fields,
               bias_bytes=2 * cols, bias_workspace=8 * cols, novel_macro=item['macro'] not in blocked['macro'],
               size_class=size_class(rows, cols, depth), band='/'.join((item['dtype'], item['out'], layout)),
               **{key: item[key] for key in ('out', 'macro', 'release', 'bias', 'scale_ab', 'scale_cd')})
    row['noise_cell'] = panel.category(row)
    odd.identity(row, kernel)
    return row, kernel


def scan(blocked):
    original = aux_control.screen()['files']
    files = {path: entry for path, entry in directory.population().items()
             if entry['tranche'] == 'gradient_B' and original[path]['header']['release'] == odd.RELEASE}
    images = route.images(odd.RELEASE)
    rows, kernels, tables = [], {}, {}
    for path, table in sorted(directory.read(files).items()):
        outputs.check_contract(table)
        problem = table.problem
        require(table.header == original[path]['header'] and problem['useGradient'] and problem['stridedBatched']
                and not any(problem[key] for key in ('useE', 'outputAmaxD', 'groupedGemm', 'sparse', 'outputPeerD'))
                and problem['biasSrcWhiteList'] == [1] and problem['biasDataTypeWhiteList'] == ['Float', 'Half']
                and problem['highPrecisionAccumulate'] and problem['computeType'] == 'Float'
                and problem['activationType'] == 'None' and problem['useScaleAlphaVec'] == 1, 'wrong gradient release')
        for shape, index, issue in table.choices:
            if not shape[-1] % 2 or table.items[index]['recipe']['size']['matrixInstruction'] != [32, 32, 8, 1]:
                continue
            audit, previous = checks.inspect(table, shape, index, issue, blocked)
            require(not issue and previous is None and audit['physical'] == 'exact_pattern_or_split_depth',
                    'different B4 refusal')
            row, kernel = candidate(table, shape, index, blocked)
            prefix = kernel['table']
            require(images[prefix + '.dat.zlib'] == table.header['table'] and images[prefix + '.co'] == table.header['image'],
                    'different original gradient table or image')
            tables[prefix] = table.header
            rows.append(row)
            kernels[row['uid']] = kernel
    require(len(files) == len(rows) == len(kernels) == len(tables) == len(odd.ROSTER), 'incomplete odd cut')
    return dict(extension=odd.EXT, abi=odd.ABI, rows=rows, kernels=kernels,
                releases={odd.RELEASE: dict(images=images, tables=tables)})


def subset(frame, *uids):
    rows = [row for row in frame['rows'] if row['uid'] in uids]
    require(len(rows) == len(set(uids)), 'wrong odd roster')
    kernels = {uid: frame['kernels'][uid] for uid in uids}
    release = frame['releases'][odd.RELEASE]
    tables = {item['table']: release['tables'][item['table']] for item in kernels.values()}
    return dict(extension=odd.EXT, abi=odd.ABI, rows=rows, kernels=kernels,
                releases={odd.RELEASE: dict(release, tables=tables)})


def helper_schema(packet):
    image = odd.folder(odd.RELEASE) / 'Kernels.so-000-gfx942.hsaco'
    notes = subprocess.check_output([schedule.LLVM / 'llvm-readelf', '--notes', image], text=True)
    matches = []
    for note in notes.split('AMDGPU Metadata:\n')[1:]:
        document = yaml.load(note.lstrip().split('\n...')[0], Loader=yaml.CSafeLoader)
        matches.extend(entry for entry in document['amdhsa.kernels'] if sha(entry['.name'].encode()) == packet['symbol'])
    require(len(matches) == 1, 'not one gradient helper')
    entry, = matches
    fields = entry['.args']
    expected = [(0, 92), (92, 4), (96, 4), (104, 8), (112, 8)]
    require(fields[:5] == [{'.offset': offset, '.size': size, '.value_kind': 'by_value'} for offset, size in expected]
            and all(field['.value_kind'].startswith('hidden_') for field in fields[5:])
            and fields[5]['.offset'] == 4 * len(packet['raw']) == 120 and entry['.wavefront_size'] == 64
            and packet['width'] == 256 <= entry['.max_flat_workgroup_size'], 'wrong gradient helper argument or workgroup')
    return dict(args_sha256=sha(encode(fields)), segment=entry['.kernarg_segment_size'], explicit_bytes=120)


def packets(frame):
    """Native selection, receipt and both serialized constructors; no Origami cost calls."""
    executable, verifier = binary('selector')
    packer, builder = binary('pack')
    folders = {odd.RELEASE: odd.folder(odd.RELEASE)}
    require(route.images(odd.RELEASE) == frame['releases'][odd.RELEASE]['images'], 'different release')
    with TemporaryDirectory() as root, patch.dict(preflight.WIRES, {odd.EXT: odd}):
        (Path(root) / odd.RELEASE).symlink_to(folders[odd.RELEASE], target_is_directory=True)
        accepted, receipt = preflight.eligible(frame, odd.EXT, executable, root)
        require(accepted == frame['rows'] and receipt['flags'] == {'11111': len(accepted) * 2}, 'changed odd D27')
        env = dict(os.environ, LD_LIBRARY_PATH=f'{releases.GENERATOR}/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib')
        raw = subprocess.check_output([packer, root], input=odd.pack_input(frame), env=env)
    text = raw.decode('ascii')
    bound = odd.bind(frame, text)
    helpers = schedule.helpers(frame, text, releases=folders)
    require(helpers == {odd.RELEASE: [odd.HELPER]}, 'different gradient helper')
    graph = parse(verified(GRAPH, pricing.BASE))
    interfaces, constructors = [], {}
    for row in frame['rows']:
        kernel, arms = frame['kernels'][row['uid']], bound[row['id']]
        helper = helper_schema(arms['T']['launches'][1])
        interfaces.append(dict(helper=helper, main={key: kernel['abi'][key] for key in ('args_sha256', 'packed', 'segment')}))
        constructors[row['id']] = {}
        for arm, endpoint in arms.items():
            cell, _ = graph_input(row, kernel['recipe'], endpoint, graph, predict.NATIVE)
            spec = backend.arguments(kernel['recipe'], cell)
            require(cell['K'] == row['cell']['K'] and cell['uso'] == 1 and cell['GA'] == 2 and cell['ws_bpe'] == 4,
                    'wrong P1 odd graph')
            constructors[row['id']][arm] = sha(compact(spec))
    require(all(item == interfaces[0] for item in interfaces), 'different gradient argument schemas')
    return raw, dict(selector=verifier, pack=builder, d27=receipt, packets=sha(raw), helpers=helpers,
                     interface=interfaces[0], constructors=constructors,
                     packet_hashes={case: sha(compact(arms)) for case, arms in bound.items()})


def main():
    frame = scan(dict(macro=set(), uid=set(), symbol=set(), body=set(), code=set(), problem=set()))
    _, receipt = packets(frame)
    print(receipt['d27']['flags'], receipt['interface'])
    for row in frame['rows']:
        print(row['layout'], row['problem'], row['id'], receipt['packet_hashes'][row['id']])


if __name__ == '__main__':
    main()
