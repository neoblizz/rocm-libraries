"""Usage: python3 tools/codex_graph_model.py [--check] generates the linked graph.

Stable identifiers for the independent projection. This module describes the
model; no metadata, historical recovery or candidate timing feeds predictions.
"""

from statistics import median

from codex_graph_evidence import check, percent


NODES = {
    'parameter': ['StaggerU', 'StaggerUMapping', 'DepthU', 'MacroTile0', 'MacroTile1',
                  'GlobalSplitU', 'GlobalSplitUCoalesced', 'StreamK', 'WorkQueueStealing'],
    'runtime': ['strideShift', 'WorkAssignment', 'Grid'],
    'feature': ['USO', 'PanelPitchA', 'StripA', 'PitchB', 'Pack', 'DynamicWorkQueue'],
    'regime': ['Extent', 'K', 'Dtype', 'CU', 'WorkspaceBytes'],
    'mechanism': ['K_START_SPREAD', 'Coincidence', 'Reuse', 'Locality', 'Traffic',
                  'Critical', 'Tickets', 'Latency', 'TileGrid', 'OperandBytes'],
}
LABELS = {'K_START_SPREAD': 'K-loop start spread', 'Grid': 'Proposed grid', 'Extent': 'M, N, batch',
          'TileGrid': 'Output tile counts', 'OperandBytes': 'A, B and D volumes',
          'WorkspaceBytes': 'Partial-result bytes per element',
          'CU': 'Compute units', 'Coincidence': 'Aligned same-class pairs', 'Reuse': 'Panel reuse loss',
          'Locality': 'Strip locality and padding', 'Traffic': 'Extra conversion or reduction bytes',
          'Critical': 'Critical-path work', 'Tickets': 'Serialized queue requests', 'Latency': 'Latency ratio'}


def edge(name, source, target, kind, symbol, condition, formula, sign=None):
    result = dict(id=name, source=source, target=target, type=kind, regime=condition,
                  provenance='tools/codex_graph_model.py:' + symbol, magnitude=formula)
    if sign:
        result.update(sign=sign, confidence='hypothesis')
    return result


EDGES = [
    *[edge('tiles.' + name, name, 'TileGrid', 'derivation', 'trace', 'whole GEMM',
           'X=ceil(M/MT0), Y=ceil(N/MT1); tiles=X*Y*batch') for name in ('Extent', 'MacroTile0', 'MacroTile1')],
    *[edge('volume.' + name, name, 'OperandBytes', 'derivation', 'rdna_service', 'RDNA TN, batch 1',
           'A=M*K*a, B=N*K*b, D=M*N*d; a,b,d are element widths') for name in ('Extent', 'K', 'Dtype')],
    edge('starts', 'TileGrid', 'K_START_SPREAD', 'derivation', 'span', 'RDNA', 'driver tiles=X or Y'),
    edge('loop_split', 'GlobalSplitU', 'K_START_SPREAD', 'derivation', 'effective', 'RDNA incumbent',
         'loops=floor(K/DepthU/GSU)'),
    edge('cohort', 'CU', 'Coincidence', 'derivation', 'rdna_service', 'RDNA', 'min(driver tiles,CU) origins'),
    edge('waves', 'CU', 'Reuse', 'derivation', 'rdna_service', 'RDNA', 'ceil(tiles/CU) waves'),
    edge('weight', 'OperandBytes', 'Coincidence', 'derivation', 'rdna_service', 'RDNA',
         'operand fraction of A+B+D; stride alignment also enters pressure'),
    edge('shared', 'OperandBytes', 'Reuse', 'derivation', 'rdna_service', 'RDNA', 'shared=A for map1, B for map0'),
    edge('volume.locality', 'OperandBytes', 'Locality', 'derivation', 'rdna_service', 'RDNA remap',
         'net locality bytes relative to A+B+D'),
    edge('volume.traffic', 'OperandBytes', 'Traffic', 'derivation', 'rdna_service', 'RDNA pack or split',
         'extra bytes relative to A+B+D'),
    edge('workspace.split', 'WorkspaceBytes', 'Traffic', 'derivation', 'rdna_service', 'RDNA ordered split',
         'workspace_bytes_per_element'),
    edge('clamp', 'USO', 'StaggerU', 'constraint', 'rdna_service', 'both axes', 'set to 0'),
    edge('axis', 'USO', 'StaggerUMapping', 'constraint', 'rdna_service', 'one axis', 'set to 0 for column, 1 for row'),
    edge('extent', 'Extent', 'USO', 'constraint', 'trace', 'R2 policy only', 'clamp iff N>16'),
    edge('mask', 'StaggerU', 'K_START_SPREAD', 'derivation', 'effective', 'dense TN',
         'halve until stagger << shift fits floor(K/DepthU/GSU)'),
    edge('step', 'DepthU', 'K_START_SPREAD', 'derivation', 'rdna_service', 'dense TN', 'DepthU << shift'),
    edge('depth', 'K', 'K_START_SPREAD', 'derivation', 'effective', 'dense TN', 'floor(K/DepthU/GSU)'),
    edge('shift', 'strideShift', 'K_START_SPREAD', 'derivation', 'effective', 'dense TN', 'step scales by 2^shift'),
    edge('driver', 'StaggerUMapping', 'K_START_SPREAD', 'substitution', 'span', 'single axis; 0 column, 1 row',
         'starts=max(1,min(effective, driver tiles)); preserves order on required axis only', '+/-'),
    edge('pitchA', 'PanelPitchA', 'K_START_SPREAD', 'substitution', 'rdna_service', 'prepacked A; stagger off',
         'add 256 bytes per A panel index; may reinforce or cancel the tile stride', '+/-'),
    edge('strip', 'StripA', 'Locality', 'performance', 'rdna_service', 'prepacked A with PanelPitchA',
         '-A_bytes/K_iterations extra bytes', '-'),
    edge('pitchB', 'PitchB', 'K_START_SPREAD', 'substitution', 'rdna_service', 'pitch A+B layout',
         'add 256 bytes per B column index to physical origin', '+/-'),
    edge('gaps', 'PanelPitchA', 'Locality', 'performance', 'rdna_service', 'panel, pitch or strip',
         '4096*(M_tiles-ceil(M_tiles/16)) extra bytes', '+'),
    edge('padding', 'PitchB', 'Locality', 'performance', 'rdna_service', 'pitch A+B layout', '256*(N-1) bytes', '+'),
    edge('pack', 'Pack', 'Traffic', 'performance', 'rdna_service', 'only per-call conversions',
         '2*sum(bytes moved)', '+'),
    edge('split', 'GlobalSplitU', 'K_START_SPREAD', 'substitution', 'rdna_service', 'fixed-order GSU; stagger off',
         'g starts, separated by DepthU or a coalesced chunk', '+/-'),
    edge('coalesce', 'GlobalSplitUCoalesced', 'K_START_SPREAD', 'derivation', 'rdna_service', 'GSU>1',
         'multiply split step by ceil(K_iterations/g) iff coalesced'),
    edge('partial', 'GlobalSplitU', 'Traffic', 'performance', 'rdna_service', 'RDNA ordered workspace',
         '2*g*M*N*workspace_bytes_per_element', '+'),
    edge('pairs', 'K_START_SPREAD', 'Coincidence', 'performance', 'coincidence', 'joint tile origin and K offset',
         'sum_j c_j*(c_j-1)/(n*(n-1)), classes=floor((addr mod 4096)/256); n<2:0', '+/-'),
    edge('reuse', 'K_START_SPREAD', 'Reuse', 'performance', 'rdna_service', 'logical stagger active',
         'shared_fraction*min(1,(starts-1)*shared_bytes/64MiB)/waves', '+'),
    edge('bytes', 'Dtype', 'Coincidence', 'derivation', 'widths', 'dense TN', 'A/B/D bytes per element'),
    edge('pressure', 'Coincidence', 'Latency', 'performance', 'rdna_service', 'RDNA',
         'log cost=alpha*sum(operand_fraction*gcd(stride,4096)/4096*pairs/opposite_tiles)', '+'),
    edge('rtime', 'Reuse', 'Latency', 'performance', 'rdna_service', 'RDNA', 'log1p(reuse loss)', '+'),
    edge('ltime', 'Locality', 'Latency', 'performance', 'rdna_service', 'RDNA remap',
         'log1p(net locality bytes/total)', '+/-'),
    edge('ttime', 'Traffic', 'Latency', 'performance', 'rdna_service', 'RDNA packing or split',
         'log1p(extra bytes/total)', '+'),
    edge('static', 'StreamK', 'WorkAssignment', 'codegen', 'stream_service', 'generated static worker grid',
         'StaticGrid (includes inert hybrid requests)'),
    edge('dynamic', 'DynamicWorkQueue', 'WorkAssignment', 'codegen', 'stream_service', 'dynamic workers only',
         'queue with whole tiles or explicit parts'),
    edge('queue_mode', 'StreamK', 'DynamicWorkQueue', 'constraint', 'stream_service', 'dynamic workers only',
         'queue and stealing variants require the Stream-K kernel'),
    edge('tile_work', 'TileGrid', 'Critical', 'derivation', 'stream_service', 'CDNA', 'T=X*Y*batch'),
    edge('iterations', 'K', 'Critical', 'derivation', 'stream_service', 'CDNA', 'I=ceil(K/DepthU)'),
    edge('panel_step', 'DepthU', 'Critical', 'derivation', 'stream_service', 'CDNA',
         'I=ceil(K/DepthU), panel bytes=DepthU*(MT0*a+MT1*b)'),
    edge('panel_words', 'Dtype', 'Critical', 'derivation', 'stream_service', 'CDNA',
         'panel bytes=DepthU*(MT0*a+MT1*b); output bytes=MT0*MT1*d'),
    edge('workspace.sk', 'WorkspaceBytes', 'Critical', 'derivation', 'stream_service', 'CDNA splits',
         'partial bytes=MT0*MT1*workspace_bytes_per_element'),
    edge('queue_tiles', 'TileGrid', 'Tickets', 'derivation', 'stream_service', 'CDNA dynamic',
         'claims count includes ceil(tiles*parts/8)'),
    edge('queue_grid', 'Grid', 'Tickets', 'derivation', 'stream_service', 'CDNA dynamic',
         'worker requests include ceil(G/8)'),
    edge('workers', 'Grid', 'Critical', 'derivation', 'stream_service', 'CDNA', 'G=proposed workers'),
    edge('fill', 'CU', 'Critical', 'derivation', 'stream_service', 'CDNA', 'ceil(G/CU) worker waves'),
    edge('auto', 'GlobalSplitU', 'Critical', 'derivation', 'stream_service', 'CDNA incumbent',
         'G=tiles*effective_GSU, including auto'),
    edge('tail', 'WorkAssignment', 'Critical', 'substitution', 'stream_service', 'CDNA; same tile',
         'ceil(G/CU)*ceil(tiles*iters/G) steps or whole-tile waves; plus output and partial transfers', '+/-'),
    edge('claims', 'DynamicWorkQueue', 'Tickets', 'performance', 'stream_service', 'dynamic workers only',
         '128*(ceil(parts*tiles/8)+ceil(G/8)) bytes', '+'),
    edge('steal', 'WorkQueueStealing', 'Tickets', 'performance', 'stream_service', 'dynamic only; no skew',
         '128*ceil(G/8) extra probe bytes', '+'),
    edge('qtime', 'Tickets', 'Latency', 'performance', 'stream_service', 'CDNA dynamic',
         'log1p(ticket bytes/critical bytes)', '+'),
    edge('ctime', 'Critical', 'Latency', 'performance', 'trace', 'CDNA or historical control',
         'log(critical bytes) or log(padded work) for history', '+'),
    *[edge(name.lower(), name, 'Critical', 'derivation', 'historical_work', 'history only; never a proposal',
           'ceil(tiles/CU)*MT0*MT1*DepthU*iters') for name in ('MacroTile0', 'MacroTile1', 'DepthU')],
]


def links(edit):
    """Affected edges, not a serial list of independent costs to add."""
    grid = 'tiles.Extent tiles.MacroTile0 tiles.MacroTile1 '
    spread = (grid + 'volume.Extent volume.K volume.Dtype starts loop_split cohort waves weight shared '
              'mask step depth shift driver pairs bytes pressure reuse rtime')
    stream = grid + 'tile_work iterations panel_step panel_words workspace.sk workers fill auto tail ctime'
    if edit.startswith('su0_'):
        return 'macrotile0 macrotile1 depthu ctime clamp ' + spread
    if edit.startswith('shift'):
        return spread
    if edit in ('column', 'map0', 'map1'):
        return 'axis ' + spread
    if edit.startswith('b'):
        return 'clamp split coalesce partial volume.traffic workspace.split ttime ' + spread
    if edit in ('sk3', 'hybrid_static'):
        return 'static ' + stream
    if edit in ('steal', 'steal_increment', 'queue'):
        return ('steal ' if edit != 'queue' else '') + 'queue_mode dynamic queue_tiles queue_grid claims qtime ' + stream
    if edit in ('clamp', 'extent_rule'):
        return ('extent ' if edit == 'extent_rule' else '') + 'clamp ' + spread
    kind, _, packing = edit.partition('+')
    layout = {'strip': 'strip ', 'pitch': 'pitchB padding ', 'panel': ''}[kind]
    return layout + ('pack volume.traffic ttime ' if packing else '') + 'clamp pitchA gaps volume.locality ltime ' + spread


def pattern(record, frame, by_key, clamps, trace):
    """Use within-window fallback contrasts; never pair separate acquisitions."""
    family = frame[0].case
    if record['scope'] != 'test' or family in ('selection', 'removal') or record['edit'] == 'b8rt':
        return None
    ratios, paired = [], []
    for row in frame:
        predicted = by_key[row.key]['predicted_pct']
        if family == 'stream':
            ratios.append((predicted, row.delta_pct))
            continue
        fallback = clamps.get((row.study, row.cell))
        if fallback is None:
            continue
        check(fallback.regime == row.regime, 'unmatched recovery')
        baseline = trace(row.regime, 'clamp').delta(by_key[row.key]['exposure'])
        ratios.append((percent(100 + predicted, 100 + baseline), percent(100 + row.delta_pct, 100 + fallback.delta_pct)))
        if row.vs_clamp_pct is not None:
            paired.append(row.vs_clamp_pct)
    trigger = 'dynamic' if record['edit'] == 'steal_increment' else 'tail' if family == 'stream' else 'clamp'
    fallback = {'dynamic': 'queue', 'tail': 'incumbent', 'clamp': 'clamp'}[trigger]
    return dict(id='recover.' + record['id'], trigger_edge_id=trigger, baseline=fallback,
                compensation_edit_id=record['id'], node_ids=record['node_ids'], edge_ids=record['edge_ids'],
                regime_filter=record['regime_filter'], n=len(ratios),
                predicted_vs_fallback_pct=round(median(pair[0] for pair in ratios), 4),
                measured_vs_fallback_pct=round(median(pair[1] for pair in ratios), 4),
                paired_vs_clamp_n=len(paired), paired_vs_clamp_pct=round(median(paired), 4) if paired else None,
                costs='see compensation edge magnitudes and same-window edit record; packing is not free')


def projection(groups, records, rows, by_key, trace):
    nodes = [dict(id=name, kind=kind, label=LABELS.get(name, name)) for kind, names in NODES.items() for name in names]
    edges = {item['id']: item for item in EDGES}
    check(len(edges) == len(EDGES), 'duplicate edge IDs')
    clamps = {(row.study, row.cell): row for row in rows if row.edit == 'clamp'}
    patterns = []
    for record in records:
        edit, role = record['edit'], record['regime_filter']
        frame = groups[edit, role]
        check({row.scope for row in frame} == {record['scope']}, 'mixed evidence scopes')
        edge_ids = links('clamp' if record['scope'] == 'repeat' else edit).split()
        node_ids = sorted({edges[key][end] for key in edge_ids for end in ('source', 'target')})
        record.update(id='cx.' + edit + '.' + role.replace(' ', '-'), edge_ids=edge_ids, node_ids=node_ids,
                      row_keys=[row.key for row in frame], arch=sorted({row.regime.arch for row in frame}),
                      null_failed=sum('null CI fails' in row.detail for row in frame))
        recovery = pattern(record, frame, by_key, clamps, trace)
        if recovery:
            patterns.append(recovery)
    return dict(schema_version='codex.delta/1', definition_revision=2, schema='graph/codex/schema.md', nodes=nodes,
                edges=EDGES, patterns=patterns, edits=records)
