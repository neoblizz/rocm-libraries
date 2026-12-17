#!/usr/bin/env python3
"""Usage: python3 -B edits.py [--write]; then COL_PANEL=square python3 -B edits.py [--write]. CPU only."""

import argparse
import json
import math

from evidence import load
from layout import CELLS, SQUARE
from panel import TOOLS, ensure
from report import PARTS, contrast, read_record, validate, verdict


ROOT = TOOLS.parents[1]
EDITS = ROOT / 'graph/edits'
NOTE = 'notes/codex-col-parity.md'
STUDY = 'codex-col-parity'
QUALIFIED = ('gate512', 'bigq512', 'biggate512')
DTYPES = {'bb': 'bf8/bf8/f32', 'fb': 'f8/bf8/f32', 'ff': 'f8/f8/f32', 'hh': 'f16/f16/f16'}
MAP = dict(op='rewire_edge', dst='KStartDriver', cut='WorkGroup1', connect='WorkGroup0',
           guard='StaggerUMapping=1; mapping 0 is already column safe')
DESIGNS = {
    'ring': dict(
        baseline='C: incumbent uso=2, mapping 0', candidate='R: C with binary K address ring',
        ops=[dict(op='add_node', node='KAddressRing'),
             dict(op='rewire_edge', dst='NextSRD', cut='WrapSelectAndLimit', connect='KAddressRing')],
        guards=['P=K*input_bytes is binary', '2P-aligned A and B', 'even full tile widths', 'no K tail'],
        edges=[['KAddressRing', 'NextSRD', 'codegen', 'advance by DU*input_bytes, clear bit P; fixed limit'],
               ['NextSRD', 'K_START_SPREAD', 'constraint', 'preserve every C address; not a new spread source'],
               ['KAddressRing', 'K_ADDRESS_ISSUE', 'derivation', '-14 address instructions per step'],
               ['K_ADDRESS_ISSUE', 'Latency', 'performance', 'negative; exposure assumed 1/CUOccupancy']],
        prediction=dict(commit='7bbfe913e27', source=NOTE + ':65-132',
                        path=['KAddressRing', 'K_ADDRESS_ISSUE', 'Latency'],
                        ratio='R/C=1-14/I*(1-PGR/steps)/CUOccupancy; R/A=(R/C)*prior_C_over_A',
                        anchor='Earlier C/A measurements, exact identity at gate128. Not a prediction of C/A.',
                        confidence='Exposure assumption refuted; use as negative evidence, not a speedup rule.'),
        implementation='tools/col_ring/generate.py:stage,check_math,check'),
    'band': dict(
        baseline='A: incumbent uso=0, mapping 1', candidate='F: uso=2, mapping 0, local band cap',
        ops=[MAP, dict(op='rewire_edge', dst='StaggerU', cut='SolutionDefault', connect='WGMBandWidth')],
        guards=['b=min(8,Y) in {2,8}', 'b divides X,Y', 'b <= effective U'],
        edges=[['USO', 'StaggerUMapping', 'constraint', 'column mode: 0'],
               ['WorkGroupMapping', 'WGMBandWidth', 'derivation', 'b=min(8,Y)'],
               ['WGMBandWidth', 'StaggerU', 'derivation', 'U=b'],
               ['StaggerU', 'M_PHASE_BITS', 'derivation', 'log2(D) -> log2(b), D=min(X,effective U before cap)'],
               ['M_PHASE_BITS', 'Latency', 'performance', 'retain log2(b)/log2(D) of prior log cost, same sign']],
        prediction=dict(commit='69643e459ce', source=NOTE + ':314-374',
                        path=['WorkGroupMapping', 'WGMBandWidth', 'StaggerU', 'M_PHASE_BITS', 'Latency'],
                        ratio='F/A=prior_C_over_A**(log2(b)/log2(D))',
                        anchor='Contemporary C/A within the earlier ring panel (86d25580d3a), not F/C.',
                        confidence='Matched-order control; equal log cost per displaced bit refuted at bigq512.'),
        implementation='tools/col_ring/run.py:invoke; tools/col_ring/layout.py:SquareCell'),
    'square': dict(
        baseline='F: uso=2, mapping 0, local band cap', candidate='T: F with low tile bits exchanged',
        ops=[dict(op='add_node', node='WGMExchange'),
             dict(op='rewire_edge', dst='TileCoordinates', cut='DefaultWGM', connect='WGMExchange')],
        guards=['F guards', 'complete b*b squares only', 'no gate128: mapping 0 bypasses edit'],
        edges=[['DefaultWGM', 'WGMExchange', 'codegen', 'swap low log2(b) bits of mapped x,y'],
               ['WGMExchange', 'TileCoordinates', 'derivation', 'bijective involution'],
               ['TileCoordinates', 'ColumnEquivalent', 'constraint', 'click=destination x mod b, identical to F'],
               ['WGMExchange', 'LOCAL_K_PHASE_SEQUENCE', 'substitution',
                'supply mapping-1 issue order up to band translation; not absolute addresses or panel reuse'],
               ['LOCAL_K_PHASE_SEQUENCE', 'Latency', 'performance', 'cancel F/A log cost, ignore setup and reuse']],
        prediction=dict(commit='69643e459ce', source=NOTE + ':314-374',
                        path=['WGMExchange', 'LOCAL_K_PHASE_SEQUENCE', 'Latency'],
                        ratio='T/F=1/predicted_F_over_A; T/A=1', anchor='Same frozen model as band, not measured F/A.',
                        confidence='Sequence sufficiency refuted at kv8192; biggate512 sensitive to null arm.'),
        implementation='tools/col_ring/square.py:stage,check_map,check'),
}


def location(name, cell):
    path, = [path for path, names in PARTS.items() if name in names]
    lines = path.read_text().splitlines()
    start = lines.index(f'  "{name}": {{')
    stop = next(index for index in range(start + 1, len(lines)) if lines[index] in ('  },', '  }'))
    fragment = '\n'.join(lines[start:stop + 1]).removesuffix(',')
    ensure(load('{' + fragment + '}') == {name: cell}, 'bad evidence span')
    return f'{path.relative_to(ROOT)}:{start + 1}-{stop + 1}'


def estimates(info, null):
    return dict(measured_delta_pct=round(info['value'], 8), ci95_pct=[round(value, 6) for value in info['limits']],
                paired_sd_pp=round(info['sd'], 6), verdict=verdict(info, null))


def forecast(edit, case, prior, phases):
    if edit == 'ring':
        return case.predict()
    fraction = math.log2(case.band) / math.log2(phases)
    ratio = (1 + prior / 100) ** fraction
    if edit == 'band':
        return 100 * (ratio - 1), None
    return 100 * (1 / ratio - 1), 0


def check_freeze(edit, rows):
    header = '|cell|prior C/A %|' if SQUARE else '|cell|M,N,K|pin|'
    lines = (ROOT / NOTE).read_text().splitlines()
    start, = [index + 2 for index, line in enumerate(lines) if line.startswith(header)]
    for offset, row in enumerate(rows):
        fields = lines[start + offset].replace('−', '-').strip('|').split('|')
        ensure(fields[0].split()[0] == row['cell'], 'changed forecast row')
        if edit == 'ring':
            expected = [float(fields[3].split()[0]), float(fields[4]), float(fields[5])]
        else:
            expected = [float(fields[1]), float(fields[3 if edit == 'band' else 4])]
            if edit == 'square':
                expected.append(float(fields[5]))
        actual = [row['prior_C_over_A_pct'], row['predicted_delta_pct']]
        if edit != 'band':
            actual.append(row['vs_SU_on']['predicted_delta_pct'])
        ensure([round(value, 3) for value in actual] == expected, 'forecast drift: ' + row['cell'])


def measurement(edit, name, gates, samples, priors, evidence):
    case = CELLS[name]
    pin = case.pin
    across, bands = case.rows // pin.height, case.columns // pin.width
    effective = min(32, case.period // 256)
    phases = min(across, effective)
    prior = priors[name] if SQUARE else case.prior
    predicted, combined = forecast(edit, case, prior, phases)
    test, reference = ('C', 'A') if edit == 'band' else ('R', 'C')
    null = contrast(samples, 'N', 'A')
    effect = contrast(samples, test, reference)
    row = dict(cell=name, index=case.index, uid=str(pin.uid), dtype=DTYPES[pin.dtype],
               M=case.rows, N=case.columns, K=case.depth, tokens=case.columns,
               MT=[pin.height, pin.width], DU=pin.depth, steps=case.depth // pin.depth,
               PGR=1 if case.index == 10555 else 2, I=pin.instructions, X=across, Y=bands,
               U_before_cap=effective, D=phases, b=min(8, bands), incumbent_mapping=int(case.index != 10475),
               prior_C_over_A_pct=prior, predicted_delta_pct=round(predicted, 6), **estimates(effect, null),
               blocks=len(samples) // 8, noise_floor_pp=round(null['sd'], 6), null_pct=round(null['value'], 6),
               incumbent_column_errors=int(gates['columns']['A'][0]),
               edited_column_errors=int(gates['columns'][test][0]), evidence=evidence)
    if combined is not None:
        row['vs_SU_on'] = dict(predicted_delta_pct=round(combined, 6), **estimates(contrast(samples, 'R', 'A'), null))
    if edit == 'ring':
        row['control_C_vs_A'] = estimates(contrast(samples, 'C', 'A'), null)
    return row


def record(edit, archive, panel, priors):
    rows = [measurement(edit, name, gates, samples, priors, location(name, archive['cells'][name]))
            for name, (gates, samples) in panel.items()]
    check_freeze(edit, rows)
    return dict(edit_id=f'{STUDY}-{edit}', session=STUDY, **DESIGNS[edit],
                edge_fields=['src', 'dst', 'kind', 'effect'],
                regime=dict(arch='gfx1201', HIP_multiprocessors=32, CUOccupancy=2, batch=1, layout='dense TN',
                            GSU_resolved=1, WorkGroupMapping=8, DirectToVgprB=True, full_tiles=True,
                            scope='Listed pins and shapes only. CUOccupancy is metadata, not live residency.'),
                arms='A=SU-on, N=A; ' + ('physical C=F, R=T' if SQUARE else 'C=current column mode, R=ring'),
                metric='100*(candidate/reference-1), median of mirrored block latency ratios; positive slower',
                noise='SD of N/A block deltas in pp; above 1 pp cannot qualify. CI: two-sided sign interval.',
                sampling='Paired module replay. Contrasts sharing an evidence span are NOT independent samples.',
                build=archive['build'], measurements=rows)


def recovery_pattern(band, ring):
    controls = {row['cell']: row for row in ring['measurements']}
    rows = []
    for row in band['measurements']:
        name = row['cell']
        anchor = controls[name]
        prior = anchor['control_C_vs_A']['measured_delta_pct']
        ensure(row['prior_C_over_A_pct'] == prior and row['uid'] == anchor['uid'], 'wrong baseline')
        if name in QUALIFIED:
            ensure(row['index'] == 10555 and row['verdict'] in ('tie', 'gain'), 'unqualified transfer')
        rows.append(dict(cell=name, handoff=name in QUALIFIED, C_A_pct=prior, C_A_null_sd_pp=anchor['noise_floor_pp'],
                         predicted_recovery_pp=round(prior - row['predicted_delta_pct'], 6),
                         historical_recovery_pp=round(prior - row['measured_delta_pct'], 6),
                         F_A_pct=row['measured_delta_pct'], F_A_ci95_pct=row['ci95_pct'],
                         F_A_null_sd_pp=row['noise_floor_pp'], F_A_verdict=row['verdict'],
                         evidence=[anchor['evidence'], row['evidence']]))
    return dict(schema='recovery-pattern/1', id='col-band-cap', session=STUDY, arch='gfx1201',
                native_pattern='graph-core-col-band-cap', source_commit='db6dd744142',
                status='Guarded checks only. Original panels separate. Later host F/C paired on 10555 only.',
                trigger=dict(op='rewire_edge', edge='StaggerUMapping -> KStartDriver', cut='WorkGroup1',
                             connect='WorkGroup0', cause='Column equivalence under USO=2'),
                side_effect='More distinct B addresses per output column: 1->D=min(X,U_eff).',
                compensation=band['ops'][1:],
                substitution='Remove excess x-phase bits; WGMBandWidth supplies the StaggerU mask width.',
                regime=dict(**band['regime'], dtype='f16/f16/f16', solution_uid='366143595390346780',
                            MT=[128, 256], DU=32, Y=2, D=32, b=2, tokens=512,
                            measured_handoff_M_K=[[row['M'], row['K']] for row in band['measurements']
                                                  if row['cell'] in QUALIFIED]),
                expected_recovery='69643e459ce: r=C/A; 100*(r-r**(log2(b)/log2(D))) pp. Sign follows r-1.',
                measured_recovery=rows,
                interpretation='Positive recovery is faster. C/A minus F/A is descriptive across panels, not F/C. '
                               'Only F/A is paired in this forced panel. See the native pattern for M4 host F/C.',
                costs=dict(device_instructions_added=0, packing_bytes=0, workspace_bytes_added=0,
                           extra_launches=0, host='guard and one field change; API cost not measured',
                           numerics='Different summation order from uncapped C; column equality only.'),
                invalid_transfer=['The tested defaults are not enforced for GSUC, GSUWGMRR, C or first strides.',
                                  'No new phases when X<b or D=b; 10132 retains a loss at kv8192.',
                                  'Do not infer a win for a different UID, input type, K, or tail.',
                                  'Do not compose with another launch mask cap or add its gain twice.'],
                edits=['graph/edits/codex-col-parity-band.json', 'graph/edits/codex-col-parity-ring.json'],
                handoff=dict(branch='pt/handoff-col-band-cap', tip='9640a3857e1',
                             note='polymorphic-tensile/handoff/col-band-cap.md'))


def publish(path, result, write):
    text = json.dumps(result, indent=1, allow_nan=False) + '\n'
    if write:
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
    ensure(path.read_text() == text, 'stale graph record: ' + path.name)
    print(path.name, 'verified')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    archive = read_record()
    panel = validate(archive)
    priors = {}
    if SQUARE:
        ring = load((EDITS / f'{STUDY}-ring.json').read_text())
        priors = {row['cell']: row['control_C_vs_A']['measured_delta_pct'] for row in ring['measurements']}
        ensure(priors.keys() == CELLS.keys() | {'gate128'}, 'missing C/A prior')
    for edit in ('band', 'square') if SQUARE else ('ring',):
        result = record(edit, archive, panel, priors)
        publish(EDITS / (result['edit_id'] + '.json'), result, args.write)
        if edit == 'band':
            publish(ROOT / 'graph/patterns/col-band-cap.json', recovery_pattern(result, ring), args.write)


if __name__ == '__main__':
    main()
