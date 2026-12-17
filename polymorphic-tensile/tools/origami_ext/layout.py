#!/usr/bin/env python3
"""Usage: PYTHONPATH=.../model/py python3 -B layout.py [--capture ARCHIVES] [--write]"""

import argparse
from pathlib import Path
import zlib

import acquire
import dispatch
import identity
from acquire import require, sha

LAYOUT = dispatch.OUT / 'counter-layout.json'
EDIT = dispatch.ROOT / 'graph/edits/codex-origami-ext-layout.json'
REFUSED = {'gfx942:22:clamp', 'gfx942:22:inc', 'gfx942:22:slab', 'gfx942:3:sk4', 'gfx942:3:sk4_ws'}


def capture(base, plan, pins, devices):
    import msgpack
    layout = {}
    for key, row in plan['dispatches'].items():
        arch = key.split(':')[0]
        record = pins['records'][key.rsplit(':', 1)[0]]
        pin = record['pins'][row['pin']]
        name = Path(devices[arch]['cases'][key]['main']['object']).with_suffix('.dat.zlib').name
        path = base / f'obj{arch[3:]}' / arch / name
        require(sha(path) == devices[arch]['objects'][name], 'library changed')
        library = msgpack.unpackb(zlib.decompress(path.read_bytes()), strict_map_key=False)
        solution, = [item for item in library['solutions'] if item['index'] == int(pin['index'])]
        value = 0
        for char in pin['uid'][2:]:
            value = value * 62 + acquire.xcc.BASE62.index(char)
        require(solution['solutionUid'] == value and solution['kernelName'] == pin['symbol'] and
                solution['name'] in (pin['name'], pin['name'].replace('_IA0_LDSSI', '_IA0_K1_LDSSI')),
                'missing scoped solution')
        size = solution['sizeMapping']
        layout[key] = dict(library=name, uid=pin['uid'], index=solution['index'],
                           **{field: size[field] for field in ('workGroupMapping', 'workGroupMappingXCC',
                              'workGroupMappingXCCGroup', 'globalSplitU', 'globalSplitUPGR',
                              'globalSplitUCoalesced', 'globalSplitUWorkGroupMappingRoundRobin', 'CUOccupancy')})
    return layout


def build(base):
    plan, pins, devices = acquire.manifests()
    layout = capture(base, plan, pins, devices) if base else acquire.read(LAYOUT)['metadata']
    projection = dispatch.forecast(pins, layout)
    changes = {}
    for key, before in plan['dispatches'].items():
        after = projection['dispatches'][key]
        if before == after:
            continue
        record = pins['records'][key.rsplit(':', 1)[0]]
        pin = record['pins'][after['pin']]
        require(layout[key]['workGroupMappingXCCGroup'] == -1 and after['packed']['xcc'] == 8 and
                before['packed'] == dict(after['packed'], xcc=1), 'unexpected remap')
        header = identity.header(key, after, pin, record['args'].split())
        changes[key] = dict(projection=after, header=header, delta_cycles=after['cycles'] - before['cycles'],
                            delta_fabric_bytes=after['predicted']['fabric_read_bytes'] - before['predicted']['fabric_read_bytes'])
    require(changes.keys() == REFUSED, 'wrong refusal set')
    comparisons = {key: value for key, value in dispatch.comparisons(projection)['predicted_delta']['comparisons'].items()
                   if key in changes}
    result = dict(metadata=layout, changes=changes, collector='e55fea68500', identity_sha256=acquire.IDENTITY_SHA,
                  plan_sha256=acquire.PLAN_SHA, status='post-acquisition metadata projection only; primary frame refused')
    edit = dict(schema='origami-ext-layout/1', nodes=['WorkGroupMappingXCC', 'CacheReuse', 'L2Domain'],
                edit_ops=['rewire(WorkGroupMappingXCC, name token -> serialized sizeMapping confirmed by packet)'],
                edges=['WorkGroupMappingXCC -> worker permutation -> L2Domain -> CacheReuse -> service cycles'],
                regime='Only the five archived gfx942 XCC mismatches. Offline sensitivity, not prospective validation.',
                predicted_delta=dict(path='Extended Origami at the serialized XCC count, same incumbent and clocks',
                                     comparisons=comparisons, projection_sha256=dispatch.sha(dispatch.encode(result))),
                measured_delta=None, evidence=['graph/origami/counter-layout.json:metadata,changes',
                                              'graph/origami/counter-identity.json:devices.gfx942.objects',
                                              'tools/origami_ext/layout.py:capture,build'])
    return result, edit


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--capture', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result, edit = build(args.capture)
    if args.write:
        require(args.capture and not LAYOUT.exists() and not EDIT.exists(), 'capture once')
        LAYOUT.write_bytes(dispatch.encode(result))
        EDIT.write_bytes(dispatch.encode(edit))
    else:
        require(LAYOUT.read_bytes() == dispatch.encode(result) and
                acquire.read(EDIT)['predicted_delta'] == edit['predicted_delta'], 'projection changed')
    print(sha(LAYOUT))
    for key, row in result['changes'].items():
        print(key, row['delta_cycles'], row['delta_fabric_bytes'])
