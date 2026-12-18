#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx950_11.sk_packets ga4-NN [--write --ledger]"""

import argparse
from math import prod
import re
import struct

from gfx950_11 import census, ga4, pack, release
from graph_origami.evidence import ROOT, parse, require, sha, unique
from graph_origami.panel import reduced_mapping, uid_string
from perfwave9.panel import compact, save
from usotail.registry import object_table


PLAN = census.OUT / 'ga4-packets.json'
BUILD = census.OUT / 'ga4-build.json'
EXPOSURE = census.OUT / 'ga4-exposed.json'
PREDICTION = ROOT / 'graph/edits/codex-gfx950-11-ga4.json'
ARMS = ('ample', 'zero', 'queue')
MODE_BIT = 1 << 30
USO_BIT = 1 << 29


def crosswalk(directory, reservation):
    prefix, = pack.read(directory / 'TensileLiteLibrary_lazy_gfx950_Mapping.dat.zlib').values()
    inverse = pack.read(directory / 'TensileLiteLibrary_lazy_gfx950_UidMapping.dat.zlib')
    data = pack.read(directory / (prefix + '.dat.zlib'))
    records = unique((entry['index'], entry) for entry in data['solutions'])
    matcher, = data['library']['rows']
    require(matcher['predicate']['type'] == 'GridBasedMatching', 'not GridBased')
    picks = unique((tuple(row['key']), row['index']) for row in matcher['library']['table'])
    doc = census.load((census.BASE / reservation['source']).read_bytes())
    states = unique((entry['SolutionIndex'], census.normalize(entry, doc['DefaultSolution']))
                    for entry in doc['Solutions'])
    expected = {}
    for row in reservation['identities']:
        rows, cols, batch, depth, *strides = row['key']
        require(strides == [rows, rows, rows, cols] and batch == 1, 'not canonical NT')
        key = (rows, cols, batch, depth)
        require(key not in expected, 'nonunique source problem')
        expected[key] = inverse[pack.numeric(row['uid'])]
        require(records[expected[key]]['libraryLogicIndex'] == row['logic_index'], 'UID to solution mismatch')
    require(expected == picks and len(picks) == 343 and set(picks.values()) == records.keys(), 'key drift')
    image = directory / (prefix + '.co')
    digest = sha(image.read_bytes())
    bodies = object_table(image, 'gfx950')
    require({entry['kernelName'] for entry in records.values()} == bodies.keys(), 'different ELF')
    controls, identities = {}, []
    for index, entry in sorted(records.items()):
        logic, number = entry['libraryLogicIndex'], entry['solutionUid']
        uid = uid_string(number)
        size, state = entry['sizeMapping'], states[logic]
        problem, internal = entry['problemType'], entry['internalArgsSupport']
        require(inverse[number] == index and uid == state['SolutionUID'] and
                size['macroTile'] == [state['MacroTile0'], state['MacroTile1'], 1] and
                size['depthU'] == state['DepthU'] and size['globalSplitU'] == state['GlobalSplitU'] == 0 and
                size['workGroupMapping'] == state['WorkGroupMapping'] and size['globalAccumulation'] == 4 and
                size['tileProcessingStrategy'] == state['TileProcessingStrategy'] == 'StreamK' and
                size['workAssignment'] == state['WorkAssignment'] == 'Hybrid' and not internal['gsu'], 'not fixed GA4')
        symbol = sha(entry['kernelName'].encode())
        abi = bodies[entry['kernelName']]
        cases = sorted(row['problem'] for row in reservation['identities'] if row['uid'] == uid)
        identity = dict(uid=uid, numeric_uid=str(number), index=index, logic_index=logic, body=abi['body'],
                        symbol=symbol, problems=cases, code_object=digest)
        identities.append(identity)
        if logic not in ga4.WITNESSES.values():
            continue
        require(not problem['transA'] and problem['transB'] and not problem['useScaleAlphaVec'] and
                not problem['useBias'] and not problem['useScaleAB'] and not problem['useScaleCD'] and
                not problem['useGradient'] and not problem['useE'] and problem['activationType'] == 'None' and
                problem['aType'] == problem['bType'] == problem['computeInputTypeA'] == 'Int8' and
                problem['cType'] == problem['dType'] == problem['computeType'] == 'Int32', 'unexpected GA4 ABI')
        types = {key: problem[key + 'Type'] for key in 'abcd'}
        recipe = dict(arch='gfx950', uid=uid, index=index, symbol_sha256=symbol, types=dict(types, mi='Int8'),
                      transA='N', transB='T', swizzleA=problem['swizzleTensorA'], swizzleB=problem['swizzleTensorB'],
                      size=reduced_mapping(size), source='release-sizeMapping')
        witness, = [row for row in reservation['identities'] if row['uid'] == uid and row['control']]
        controls[logic] = dict(uid=uid, problem=witness['problem'], key=witness['key'], recipe=recipe,
                               threads=prod(size['workGroup']), internal=internal, abi=abi, code_object=digest)
    require(len(identities) == len(states) == 50 and len(controls) == 2, 'wrong file')
    return identities, controls


def check_words(raw, arm, kernel, grid, workspace):
    size = kernel['recipe']['size']
    support = kernel['internal']
    rows, cols, batch, depth = kernel['key'][:4]
    tiles = -(-rows // size['macroTile'][0]) * -(-cols // size['macroTile'][1])
    iters = -(-depth // size['depthU'])
    require(arm in ARMS and support['version'] == 3 and support['perTileExtraIters'] and
            size['workGroupMappingXCCGroup'] == -1 and size['workspaceSizePerElemC'] == 4 and
            not size['globalSplitUCoalesced'] and not size['globalSplitUWorkGroupMappingRoundRobin'] and
            4 * len(raw) == kernel['abi']['packed'] == 176, 'unexpected wire capability')
    traversal = 256 << 22 | size['workGroupMappingXCC'] << 16 | size['workGroupMapping']
    require(raw[:18] == [1, 0, traversal, grid, rows, cols, batch, depth, 1, 0, 2, 0,
                         rows, rows * depth, cols, cols * depth, 6, 0], 'main header/GSU/flag drift')
    slots = raw[18:24]
    require(slots[0] == iters and raw[24:] == [1, 0, 0 if arm == 'zero' else 4, 0, 3, 0, 3, 0,
                                              rows, rows * cols, rows, rows * cols] + [0] * 8, 'argument tail')
    if arm == 'queue':
        _, items, tagged, split, work, physical = slots
        region = tagged & (USO_BIT - 1)
        require(tagged == MODE_BIT | region and physical == grid and region in (0, tiles) and
                (split >= 2 if region else split == min(2, iters)) and
                items == tiles - region + region * split and 0 < grid <= items and
                (not region or support['arrivalFixup']), 'not whole or arrival')
        parts = split if region else 1
    else:
        _, magic, shift, work, physical, region = slots
        require(physical == grid and region == tiles and grid >= tiles and not grid % tiles and
                shift & USO_BIT and not shift & MODE_BIT and (magic, shift) ==
                {1: (0, 0xa0000000), 32: (0x08000000, 0x20000000)}[iters], 'static slots')
        parts = grid // tiles
    require(parts > 0 and parts * work == iters and
            workspace == (tiles * parts * prod(size['macroTile'][:2]) * 4 if parts > 1 else 0), 'workspace or work')
    return dict(parts=parts, slots=slots, region=region, iters=iters, grid=grid, workspace=workspace,
                budget=0 if arm == 'zero' else 256 << 20, assignment='queue' if arm == 'queue' else 'static')


def decode(text, controls):
    result = {kernel['uid']: {} for kernel in controls.values()}
    for line in text.splitlines():
        index, arm, outcome, *fields = line.split()
        kernel = controls[int(index)]
        arms = result[kernel['uid']]
        require(outcome == 'OK' and arm not in arms and len(fields) == 13, 'refused, repeated or additional call')
        number, natural, workspace, grid, queue, reduction, calls, groups, height, batch, width, symbol, image = fields
        require(uid_string(int(number)) == kernel['uid'] and symbol == kernel['recipe']['symbol_sha256']
                and int(width) == kernel['threads'] and groups == grid and height == batch == calls == '1'
                and natural == '0' and reduction == 'tree' and int(queue) == (arm == 'queue'), 'launch identity')
        packet = bytes.fromhex(image)
        raw = list(struct.unpack('<44I', packet))
        arms[arm] = dict(check_words(raw, arm, kernel, int(grid), int(workspace)), natural=0, reduction=reduction,
                         calls=1, raw=raw, packet_sha256=sha(packet), symbol=symbol, width=int(width))
    predictions = parse(PREDICTION.read_bytes())['witnesses']
    for prediction in predictions:
        arms = result[prediction['uid']]
        require(set(arms) == set(ARMS), 'missing solve')
        for observed, prior in [('grid', 'grid'), ('parts', 'parts'), ('workspace', 'bytes'), ('calls', 'launches')]:
            require([arms[arm][observed] for arm in ('ample', 'zero')] == prediction[prior], 'closure mismatch')
    return result


def artifacts(output):
    reservation = ga4.reserve()
    require(reservation == parse(ga4.RESERVED.read_bytes()), 'reservation drift')
    build = release.verify_build(output, reservation)
    require('probe' not in build['objects'] and build['objects']['libtensilelite-host.so'] ==
            parse(release.BUILD.read_bytes())['objects']['libtensilelite-host.so'], 'different host build')
    directory = output / 'tables'
    expected = ''.join(' '.join(map(str, row)) + '\n' for row in pack.lines(directory, reservation))
    require(expected == (output / 'inputs.txt').read_text(), 'unexpected probe input')
    identities, controls = crosswalk(directory, reservation)
    shape = dict(schema='gfx950-11/ga4-packets/1', kernels={item['uid']: item for item in controls.values()},
                 packets=decode((output / 'packets.txt').read_text(), controls), prediction_sha256=sha(PREDICTION.read_bytes()))
    exposure = dict(schema='gfx950-11/exposed/1', source=reservation['source'], identities=identities,
                    exclude='whole file; union UID, symbol, body aliases to fixed point and all problem keys',
                    packets=sha(compact(shape)), build=sha(compact(build)))
    return build, exposure, shape


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    require(re.fullmatch('ga4-[0-9]{2}', args.job), 'not a GA4 job')
    products = artifacts(census.DATA / 'jobs' / args.job / 'out')
    for path, value in zip((BUILD, EXPOSURE, PLAN), products):
        save(path, compact(value), args.write)
        print(path.relative_to(ROOT), sha(path.read_bytes()))
    if args.ledger:
        census.ledger('ga4-packets', PLAN, 'Two independent CPU witnesses; native 1→1 and 4→1, no dispatch')


if __name__ == '__main__':
    main()
