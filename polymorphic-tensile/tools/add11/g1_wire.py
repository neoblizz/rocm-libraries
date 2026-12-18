"""Usage: from add11.g1_wire import plan, pack, bind, jobs (G1 and independent GF, masked CPU)."""

from collections import Counter
from functools import lru_cache
from math import prod
import re
import struct
import subprocess

from add11 import g1
from codex_review_library import LLVM, read
from gfx1201_axis.worker import ENV
from graph_core import ceil_div
from graph_origami.evidence import parse, require, sha, unique, verified
from graph_origami.panel import DEFAULT_RELEASE as LIB, DTYPES, TOKENS, local_kernel
from perfwave9 import panel, protocol, schedule
from steer8.regime import structural


CENSUS = '007d9fce8540d2c0d3aa90f1aa78c8a3714dc75c'
PACK = g1.DATA / 'g1-pack-v1/pack'
PROBE = g1.DATA / 'g1-probe-v3/probe'
HELPERS = LIB / 'Kernels.so-000-gfx1201.hsaco'


@lru_cache(maxsize=1)
def census():
    return parse(verified(g1.OUT / 'g1-census.json', CENSUS))


@lru_cache(maxsize=12)
def table(name):
    info = census()['tables'][name]
    path = LIB / info['release']
    prefix = path.name.removesuffix('.dat.zlib')
    require(sha(path.read_bytes()) == info['release_sha256'] and sha((LIB / (prefix + '.co')).read_bytes()) ==
            info['co_sha256'], 'different release')
    release = read(path)
    row, = release['library']['rows']
    keys = unique((tuple(entry['key']), entry['index']) for entry in row['library']['table'])
    kernels = unique((item['index'], item) for item in release['solutions'])
    return prefix, keys, kernels


def plan(samples):
    rows, kernels = [], {}
    for sample in samples:
        prefix, keys, records = table(sample['file'])
        shape = tuple(sample['shape'])
        index = keys[shape]
        item = records[index]
        size = item['sizeMapping']
        recipe = local_kernel(item)
        uid = recipe['uid']
        natural, forced, tiles, band = g1.describe(size, shape)
        require(sample['index'] == index and sample['uid'] == str(item['solutionUid']) and
                sample['symbol'] == recipe['symbol_sha256'] and sample['ga'] == size['globalAccumulation'] == 2 and
                sample['stored'] == size['globalSplitU'] == -1 and sample['band'] == band and
                sample['natural'] == natural and sample['parts'] == forced and sample['tiles'] == tiles,
                'not the registered GA2 automatic incumbent')
        require(size['WavefrontSize'] == 32 and size['matrixInstruction'][:3] == [16, 16, 16] and
                size['CUOccupancy'] > 0 and not item['internalArgsSupport']['useSFC'] and
                size['workGroupMappingXCCGroup'] == -1 and size['workGroupMappingXCC'] == 1 and
                size['workGroupMapping'] == 8 and not size['globalSplitUCoalesced'] and
                not size['globalSplitUWorkGroupMappingRoundRobin'] and not recipe['swizzleA'] and
                not recipe['swizzleB'] and size['ExpertSchedulingMode'] in (0, 2), 'unexpected G1 ordering')
        dtype, dest = [DTYPES.index(recipe['types'][key]) for key in 'ad']
        require(dtype in (4, 7) and dest in (0, dtype) and
                g1.eligibility(item, shape, max(natural, forced), tiles, dest) == 'candidate', 'outside G1 domain')
        esm = bool(size['ExpertSchedulingMode'])
        problem = item['problemType']
        scales = bool(problem['useScaleCD'])
        require(bool(problem['useScaleAB']) == scales and problem['useScaleAlphaVec'] == 1, 'unknown scale layout')
        packed = 172 + 4 * esm + 32 * scales
        kernel = dict(table=prefix, recipe=recipe, threads=prod(size['workGroup']), esm=esm, scales=scales,
                      sync_per_wg=size['synchronizerSizePerWG'], abi=dict(packed=packed, body=sample['body']))
        require(kernels.setdefault(uid, kernel) == kernel, 'inconsistent UID')
        height, width, batch, depth = shape
        cell = dict(arch='gfx1201', M=height, N=width, K=depth, batch=batch, transA=recipe['transA'],
                    transB=recipe['transB'], dtype=TOKENS[dtype], dtypeB=TOKENS[dtype], GSU=natural,
                    MT0=size['macroTile'][0], MT1=size['macroTile'][1], DU=size['depthU'])
        rows.append(dict(sample, uid=uid, cell=cell, arch='gfx1201', release='gfx1201', out=TOKENS[dest],
                         layout=recipe['transA'] + recipe['transB'], problem=f'gfx1201|{height}|{width}|{depth}|1'))
    require(rows and len({row['id'] for row in rows}) == len(rows), 'missing/duplicate registration')
    return dict(rows=rows, kernels=kernels)


def strict(row, kernel):
    height, width, batch, depth = row['shape']
    info = dict(panel.regime(kernel), su=0, mapping=0, shift=0)
    endpoints = {}
    for arm, force in [('S', 0), ('T', row['parts'])]:
        actual = structural(dict(info, gsu=force or -1), height, width, depth, batch, g1.HOST_UNITS)
        parts = force or row['natural']
        require(actual['gsu'] == parts and actual['starts'] == 1 and not actual['at_risk'] and
                not actual['su_eff'] and 0 < parts < 16384, 'not protected')
        ops = (f'set(GlobalSplitU={parts}); ' if force else '') + 'add_node(USO,mode=1)'
        endpoints[arm] = dict(mode=1, force=force, wgm=0, gsu=parts, control=parts, mask=3, starts=1,
                              traversal=census()['host']['traversal'], effective=0, ops=ops)
    return endpoints


def pack(frame, packer=PACK):
    """Serialize with the release host. Account for the HIP-only zero ESM argument in this 7.2 build."""
    inputs = ''.join(line + '\n' for line in protocol.inputs(frame, resolve=strict))
    output = subprocess.check_output([packer, LIB.parent], text=True, input=inputs,
                                     env=dict(ENV, HIP_VISIBLE_DEVICES='-1'))
    esm = {row['id'] for row in frame['rows'] if frame['kernels'][row['uid']]['esm']}
    lines = []
    for line in output.splitlines():
        fields = line.split()
        require(len(fields) == 10, 'invalid CPU launch')
        if fields[0] in esm and fields[4] == '0':
            fields[-1] = fields[-1][:208] + '00000000' + fields[-1][208:]
        lines.append(' '.join(fields) + '\n')
    return ''.join(lines)


@lru_cache(maxsize=1)
def helper_symbols():
    notes = subprocess.check_output([LLVM / 'llvm-readelf', '--notes', HELPERS], text=True)
    return Counter(re.findall(r'^\s*\.name:\s+(\S+_PostGSU\S+)\s*$', notes, re.M))


def validate(row, kernel, arm, item, main, post):
    """Check the extra fields before projecting to the shared GA2 argument checker."""
    scale = 8 * kernel['scales']
    gap = scale + int(kernel['esm'])
    words = main['raw']
    require(len(words) * 4 == kernel['abi']['packed'] and words[26:26 + gap] == [0] * gap, 'nonzero ESM/scale')
    short_main = dict(main, raw=words[:26] + words[26 + gap:])
    short_kernel = dict(kernel, abi=dict(kernel['abi'], packed=172))
    short_post = None
    if post:
        words = post['raw']
        require(words[10:10 + scale] == [0] * scale, 'nonzero post scale')
        short_post = dict(post, raw=words[:10] + words[10 + scale:])
    protocol.validate(row, short_kernel, arm, item, short_main, short_post)
    for launch in item['launches']:
        require(sha(struct.pack(f"<{len(launch['raw'])}I", *launch['raw'])) == launch['sha'], 'packet digest')


def bind(frame, text):
    images = protocol.packets(text)
    result = {}
    for row in frame['rows']:
        case = row['id']
        kernel = frame['kernels'][row['uid']]
        result[case] = ends = strict(row, kernel)
        for arm, item in ends.items():
            main = images[case, arm, 0]
            post = images.get((case, arm, 1))
            item['launches'] = [main, post] if post else [main]
            validate(row, kernel, arm, item, main, post)
    expected = [(case, arm, index) for case, ends in result.items() for arm, item in ends.items()
                for index in range(len(item['launches']))]
    require(list(images) == expected, 'unexpected launch or order')
    for key, line in zip(expected, text.splitlines(), strict=True):
        if key[2]:
            symbol = line.split()[8]
            width = re.search(r'_VW(\d+)$', symbol)
            helper = images[key]
            height, cols = helper['raw'][-10:-8]
            require(helper_symbols()[symbol] == 1 and width and helper['width'] == 256 and
                    helper['groups'] == ceil_div(height * cols, 256 * int(width[1])), 'unbound helper ' + symbol)
    return result


def jobs(frame, bound):
    return {row['id']: dict(command=schedule.command(row, bound[row['id']], ['ST'])) for row in frame['rows']}
