#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_graph.py [--check] [--asm BUNDLE]. CPU only."""

import argparse
from dataclasses import asdict
import difflib
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile

from codex_mech import PRIOR, positive, probes, require, stream_terms


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'graph/codex-mech'
EDITS = ROOT / 'graph/edits'
BASE = '9b1cc2fa33aaa933d486601d5818a1750bf3ccbc'
MODEL = '76fd1895a6eb58269d5808aa473aef0280cfafc1'
SCHEMA = 'polymorphic-tensile/graph-v2-edit-record/1'
USO = 'add_node(USO,mode=1)'
STREAM = 'add_node(StreamK)'
SYMBOLS = ['24920db4eb6e2c75614bc2a78d2ccd63b20b4936ab07dcbf22a7037e964a875b',
           'b2a936afe907b76e6f6624f0ee13d77a017217262877674e1688752f4085939c']
LOCAL_PATH = ['sub:SummationSplit~StaggerU', 'gd:3:GlobalSplitU->K_START_SPREAD',
              'perf:SummationSplit->REDUCTION_TRAFFIC', 'perf:REDUCTION_TRAFFIC->TIME',
              'perf:SummationSplit->IDLE_SERVICE', 'perf:IDLE_SERVICE->TIME',
              'perf:GlobalSplitU->STRIDE_REPLAY', 'perf:STRIDE_REPLAY->TIME']
REMOTE_PATH = ['perf:StreamK->TAIL_WAVE_FILL', 'perf:StreamK->PARTIAL_TILE_FIXUP',
               'perf:StreamK->SK_SETUP_COST', 'perf:TAIL_WAVE_FILL->EXPOSED_SPAN',
               'perf:PARTIAL_TILE_FIXUP->EXPOSED_SPAN', 'perf:EXPOSED_SPAN->TIME',
               'perf:PARTIAL_TILE_FIXUP->SERIAL_HANDOFF', 'perf:SERIAL_HANDOFF->TIME']


def split_op(parts, coalesced=False):
    return f'{USO};add_node(SummationSplit,g={parts},GSUC={int(coalesced)},GA=2)'


def admitted_work(tile, grid, packed, split, reduction):
    """Reject when a per-tile-extra capability could change first-extra accounting."""
    positive(grid, packed, split)
    factor, remainder = divmod(grid, tile.tiles)
    require(not (reduction == 'tree' and tile.tiles > 1 and not remainder and 1 < factor <= tile.iters
                 and tile.iters % factor), 'ambiguous per-tile extra iterations')
    return stream_terms(tile, grid, packed, split, reduction)


def source(relative, rev=BASE):
    return subprocess.check_output(['git', 'show', f'{rev}:polymorphic-tensile/{relative}'], cwd=ROOT)


def publish(path, value, verify):
    raw = (json.dumps(value, indent=2, allow_nan=False) + '\n').encode()
    if verify:
        require(raw == path.read_bytes(), 'reproduction mismatch: ' + path.name)
    else:
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(raw)
    print(path.name, sha256(raw).hexdigest()[:16])


def overlay():
    nodes, edges = [], []
    for name, label, arch, formula, params, symbol, incoming in [
        ('IDLE_SERVICE', 'Unhidden service on idle issue slots', 'gfx1201',
         'private * max(0, min(64,32*occupancy)/(g*T)-1) * main_bytes',
         ['rdna_private'], 'split_terms', [('SummationSplit', '-', 'g*T workers')]),
        ('STRIDE_REPLAY', 'Recurring phases in a mapping run', 'gfx1201',
         'A*max(0,1-period/WGM) if T>=slots and g>1 else 0', [], 'split_terms',
         [('GlobalSplitU', '+/-', 'period = 4096/gcd(4096,2*DU*interleave)')]),
        ('EXPOSED_SPAN', 'Work plus exposed span excess', 'gfx942',
         '(anchor-dispatch_us)*(Q_SK/Q_DP-1)', ['cdna_private', 'dispatch_us'], 'stream_ratio',
         [('TAIL_WAVE_FILL', '+/-', 'Q=average+private*(span-average)'),
          ('PARTIAL_TILE_FIXUP', '+', 'exact bytes in average; dependency path in span')]),
        ('SERIAL_HANDOFF', 'Owner critical chain and post dispatch', 'gfx942',
         'peer_us*max_serial_peers+parallel*dispatch_us', ['peer_us', 'dispatch_us'], 'static_work',
         [('PARTIAL_TILE_FIXUP', '+', 'leader fan-in minus one; separate conversion for parallel')]),
    ]:
        nodes.append(dict(id=name, kind='mechanism', in_v1=False, label=label, expr=formula, hypothesis=True))
        regime = dict(arch=arch, batch=1)
        if arch == 'gfx1201':
            regime.update(layout='TN', dtype='f16', GA=2, mapping=0)
        else:
            regime.update(GSU_inc=1, WA='static', SKFTR=0, grid_max=304, granularity=1)
        for src, sign, form in incoming + [(name, '+/-' if name == 'EXPOSED_SPAN' else '+', formula)]:
            target = 'TIME' if src == name else name
            edges.append(dict(id=f'perf:{src}->{target}', source=src, target=target, type='perf',
                              magnitude=dict(form=form, params=params if src == name else []),
                              sign=sign, regime=regime,
                              provenance=[dict(type='derivation', at=f'tools/codex_mech.py:{symbol}')]))
    for src, target in [('tiles0', 'IDLE_SERVICE'), ('tiles1', 'IDLE_SERVICE'),
                        ('occupancy', 'IDLE_SERVICE'), ('cu_count', 'EXPOSED_SPAN'),
                        ('WorkGroupMapping', 'STRIDE_REPLAY'), ('DepthU', 'STRIDE_REPLAY')]:
        edges.append(dict(id=f'der:{src}->{target}', source=src, target=target, type='derivation',
                          provenance=[dict(type='derivation', at='notes/codex-mech.md:Protocol')]))
    return dict(nodes=nodes, edges=edges,
                replaces=['perf:SummationSplit->SPLIT_OVERHEAD', 'perf:TAIL_WAVE_FILL->TIME',
                          'perf:PARTIAL_TILE_FIXUP->TIME'],
                execution='Alternative model, not an additive correction to existing prices. See tools/codex_mech.py.')


def validate(graph):
    core = json.loads(source('graph/graph-v2.json'))
    params = json.loads(source('graph/param-graph.json'))
    node_ids = {node['id'] for node in core['nodes']} | set(params['nodes'])
    edge_ids = {edge['id'] for edge in core['edges']}
    require(set(graph['replaces']) <= edge_ids, 'unknown replaced term')
    for node in graph['nodes']:
        require(node['id'] not in node_ids and node['kind'] == 'mechanism' and node['expr'], 'node')
        node_ids.add(node['id'])
    for edge in graph['edges']:
        require({edge['source'], edge['target']} <= node_ids and edge['id'] not in edge_ids,
                'dangling or duplicate edge: ' + edge['id'])
        require(edge['type'] in ('perf', 'derivation') and edge['provenance'], 'edge type or origin')
        if edge['type'] == 'perf':
            require(edge['sign'] in ('+', '-', '+/-', '0') and edge['magnitude']['form']
                    and set(edge['magnitude']['params']) <= set(asdict(PRIOR)) and edge['regime'], 'bad price')
        edge_ids.add(edge['id'])
    require(set(LOCAL_PATH + REMOTE_PATH) <= edge_ids, 'unknown edit path')


def prior():
    graph = overlay()
    validate(graph)
    require(source('tools/codex_mech.py', MODEL) == (ROOT / 'tools/codex_mech.py').read_bytes(),
            'structural freeze changed')
    rows = []
    for probe in probes():
        local = probe['cell'] == 'R'
        if local:
            probe['edit_terms'] = probe.pop('edit')
        rows.append(dict(**probe, edit=split_op(2) if local else STREAM, base_edit=USO if local else '',
                         paths=LOCAL_PATH if local else REMOTE_PATH, measured_pct=None,
                         incumbent='10424' if local else 'P3 K12',
                         evidence='tools/codex_mech.py:probes'))
    return dict(schema=SCHEMA, id='codex-mech-prior', session='codex-mech', model_commit=MODEL,
                status='frozen before measurement', frozen_at='2026-12-16T16:03:02-08:00',
                base=BASE, edit=[split_op(2), STREAM], constants=asdict(PRIOR),
                units='latency percent vs base_edit; negative faster',
                nodes=[node['id'] for node in graph['nodes']], edges=LOCAL_PATH + REMOTE_PATH,
                overlay=graph, predictions=rows, evidence='notes/codex-mech.md:Identification reservations')


def assembly(bundle):
    """Compare instruction streams, not just names or hashes; ignore addresses, retain operands."""
    digest = sha256(bundle.read_bytes()).hexdigest()
    require(digest == '680981e2addfbe01135470a87c1b7ad4a87d3ffb094a9674921a7a78eab644e0', 'wrong K12 code')
    llvm = Path('/opt/rocm/llvm/bin')
    with tempfile.TemporaryDirectory() as tmp:
        elf = Path(tmp) / 'image'
        subprocess.run([llvm / 'clang-offload-bundler', '--unbundle', '--type=o', '--input=' + str(bundle),
                        '--targets=hipv4-amdgcn-amd-amdhsa--gfx942', '--output=' + str(elf)], check=True)
        symbols, asm = [subprocess.check_output([llvm / 'llvm-objdump', option, elf], text=True)
                        for option in ('-t', '-d')]
    functions = sorted((int(line.split()[0], 16), sha256(line.split()[-1].encode()).hexdigest())
                       for line in symbols.splitlines() if ' F .text' in line)
    instructions = {name: [] for name in SYMBOLS}
    for line in asm.splitlines():
        match = re.match(r'^\s+(.+?)\s+// ([0-9A-F]+):', line)
        if match:
            address = int(match[2], 16)
            owner = max(pair for pair in functions if pair[0] <= address)[1]
            if owner in instructions:
                instructions[owner].append(match[1].strip())
    before, after = instructions.values()
    require(before and after and before != after, 'no assembly difference')
    delta = list(difflib.unified_diff(before, after, 'inc', 'sk3', n=1, lineterm=''))
    return dict(bundle_sha256=digest, symbol_sha256=SYMBOLS, instructions=list(map(len, [before, after])),
                compared=1, different=1, diff_head=delta[:18], diff_lines=len(delta))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--asm', type=Path)
    args = parser.parse_args()
    publish(EDITS / 'codex-mech-prior.json', prior(), args.check)
    if args.asm:
        publish(OUT / 'assembly.json', assembly(args.asm), args.check)
