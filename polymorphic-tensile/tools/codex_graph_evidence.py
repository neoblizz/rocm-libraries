#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_evidence.py [--check] (stdlib, CPU only).

Reduce the historical experiments to edit/reference cells. Inputs are the
committed CSVs, not fitted bands, library weights or a peer's measurements.
See notes/codex-graph.md for frame rules and evidence limitations.
"""

import argparse
import csv
import hashlib
import io
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, replace
from itertools import groupby
from pathlib import Path
from statistics import geometric_mean, mean, median, stdev


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'graph/codex'
BENCH = 'bench/gfx1201/results'
R2 = 'data/uso_r2_predictions_gfx1201.csv'
TYPES = {'HHS': 'f16', 'BBS': 'bf16', 'f16_r': 'f16'}
HISTORICAL_SHA256 = {
    'bench/gfx1201/results/codex_review_abba_gfx1201.csv': '47e34fad4d4fbc6512877dc99b8035b663c1ff7a07813a182b3cfdf98be4db8e',
    'bench/gfx1201/results/e2_shapes_gfx1201.csv': '5e11f65697bb01411180489b7e6d1ce3004a767c546035920f487565e7730bfb',
    'bench/gfx1201/results/e3_summary_gfx1201.csv': 'eacae2805d2cbeec0aed0878e83cc4e5ae7cf250dbec7d17a8494222df672de2',
    'bench/gfx1201/results/fairpair_benchset_selection_gfx1201.csv': '4058a9d34f3bc8fa900c0f572614287cc524c6c2090e575826b5908eeb78e2cd',
    'bench/gfx1201/results/fairpair_llm_envctl_gfx1201.csv': '7871f9eff5050e5c01c2cb82eeb38da6e78ad10b8766cbe1bb0eab7f331fee9c',
    'bench/gfx1201/results/fairpair_llm_gfx1201.csv': '7c8f9b5b299d1c8497e0661b5f6fb36e47ed413d6d125f60199a3d8c0af97d52',
    'bench/gfx1201/results/graph_delta_ab_summary_gfx1201.csv': 'c6862578143218fa76a704a4e91bf305c552d47474175a85196b02f7b02c962b',
    'bench/gfx1201/results/graph_delta_optionb_gfx1201.csv': 'b05b8a0395990152fb8d3222f11caa6b019aac39a0c2884aab50adf7c9b0bcd5',
    'bench/gfx1201/results/graph_delta_pin_summary_gfx1201.csv': '3387bec3df25731bfad0b9d867e6a251726d397191e0551b941116ab7bba4ec5',
    'bench/gfx1201/results/graph_edit_v1_gfx1201.csv': 'b1dd5d6f1c44451d17e4dd1cb8f2f5ee988daf843a9356575cc790d9cdd06e9a',
    'bench/gfx1201/results/graph_edit_v1b_gfx1201.csv': 'c806a1bb873d8c4a7370d5e878294d43747ff5fa5a3daabd954042336ab5c4e9',
    'bench/gfx1201/results/graph_edit_v2_raw_gfx1201.csv': 'ebb6b209e8c17d933909043edda0618a668373f25cb9b73aadd93695d690190f',
    'bench/gfx1201/results/noise_floor_gfx1201.csv': 'febb21b3f82b27aa7458f1c40a93fca18e37adf47411981b3112278db2bc1aea',
    'bench/gfx1201/results/solution_sigs_k4096_n4096.csv': '0ee8e1cf2c505729c82691885919d09bc15361c7798672c21765c42c12547bbc',
    'bench/gfx1201/results/task3_validate_gfx1201.csv': 'b329a58f5e91cea3d5d922a7ea176105b7b3ed394798a69bd87b388291c2c786',
    'bench/gfx1201/results/uso_col_ab_heur_kv_retest_summary_gfx1201.csv': '44dc106935d34221de0d155ad2f9f3032dcf08e4347775415bdcb6c22f6c49d1',
    'bench/gfx1201/results/uso_col_ab_heur_summary_gfx1201.csv': 'e41b4506017d86272cde57cd1285f0a63c6d4329259c916a274c7c297e0e7feb',
    'bench/gfx1201/results/uso_col_ab_pin_summary_gfx1201.csv': '04070e7bcae865ca2c8f4e63dad7766ae5d7ef7d626ad7b737c054882f2e3d47',
    'bench/gfx1201/results/uso_col_args_heur_gfx1201.csv': 'bfb4ba4e6441e9eb7fe9efe4b2e21676ba4a72fc595bd135152b91827b022c78',
    'bench/gfx1201/results/uso_col_args_pin_gfx1201.csv': '859252d63aa61bab37c3cfb4ab8e0d3bb7ee1be3d89a2827dd148849ac4bd35d',
    'bench/gfx1201/results/uso_col_optb4c_ab_summary_gfx1201.csv': 'e28a342c93ba8b3576196df2c70ef1430018a461cb66d2d0ec5defa9f8aa5ff6',
    'bench/gfx1201/results/uso_col_optb_ab_summary_gfx1201.csv': '4114f70e6b11021898f1db1a27ce90ec5425f809084fb4ed98618bdb1df379ed',
    'bench/gfx1201/results/uso_perf_cells.csv': 'b4d96487251dfd078cac83e427f0b6df2b676c7def4941bca95fa0d30b20006f',
    'bench/gfx1201/results/uso_perf_raw.csv': '3b58fc8430f3c7e0bd85b160291a31cf82f36f0bce1d00ef005813c5e3f00b4a',
    'bench/gfx1201/solution_summary_gfx1201.csv': '651ee338f6813b208b0f2d0c58aadc4622b9579ed9bb81566f947a6b11f66665',
    'data/benchset_gfx1201.csv': '421ec0134806c3d220c7ee5da27c4e042e00d2205a25cdf634d2f8165c5a1ed0',
    'data/codex_remap_gfx1201.csv': '37fea4cc781f8dd7b45af327fdfe3cd5d5f80b6aee4c74ac1f1d9b4f2c5b9390',
    'data/codex_remap_r2_gfx1201.csv': '8abc51f9c9c6455ed7e03b92c6a78772b6b4801a0c870377ff499de6fdcc52c7',
    'data/codex_remap_r2_gfx1201_gates.json': '67d3380f14048ac04f0f5c9e3a0260b29907ea16bb744af51e0dc82c2be56b07',
    'data/codex_remap_strip_gfx1201.csv': '30e7736058f6ca122176eea364a7a141dade95d71509b15f12e05fe106b13aba',
    'data/codex_remap_strip_gfx1201_gates.json': '369becc24dd60be8132af60bc9da42d2b8bd451c871912ebdd8393e989ea4926',
    'data/codex_ws_measured.csv': 'ec693555f9ca8d42ce7644065422af4bff84752c21d80a949b49c236d0591143',
    'data/codex_ws_plan.json': '6cf10654b7e4cb19cb1e05269f85ea89f9c1525d14dd133b7eeeddd1ebbbf605',
    'data/feature_enable_p2_frozen_gfx942.csv': '2c0ea77e3ac11b58d6e3a96cc744b5c35d407698b97d99e76984ba6c2297b478',
    'data/feature_enable_p2_frozen_gfx950.csv': '8860d470b4cb0d2eefdcc69705a1105ab4efbe02153b5f175a960b4e8d5d79fa',
    'data/feature_enable_p2_measured_gfx942.csv': '7b30059351d298f884b6d2a06c148a16e7271fda9c2f7f6ce16a5fddbd32c971',
    'data/feature_enable_p2_measured_gfx950.csv': '5a413c0fb13a78c7f7097f3ddffbd53eed9e3c415572f8cc5dbbd50ac95512d0',
    'data/graph_delta_samekernel_gfx1201.csv': 'a523005f6a2c57b2f616ac1fbec82e364bec2cddda345f7ca60f34a3ecf9770d',
    'data/uso_policy_cells_gfx1201.csv': '6dd61f1ffeecaa2cf76dd700f33267a84392549471420e39f388b2b7c1c946ac',
    'data/uso_r2_cells_gfx1201.csv': '2a943d854a717c5e670bae244f717b54ac84b567bd8737a2e49430d841cb759a',
    'data/uso_r2_colmode_cells_gfx1201.csv': 'ebf66a8d6c3ec8a0c0ac6fa7e698e1613dc4f21f87b9c3ef5a28780cd5d90def',
    'data/uso_r2_predictions_gfx1201.csv': '534defa0f193a4ae06600ffcaa78fa27d37ba5524449afa99b4f190d296b9ae6',
}
P3_PLAN_SHA256 = {
    'data/feature_enable_p3_frozen_gfx942.csv': '1b196af47b2c7886d39a9fbf9272b2e2a40937d3f4d1064fd166395ddeb40026',
    'data/feature_enable_p3_frozen_gfx950.csv': '8ac957414a88f084bb64d50b1ef9480145f488ff829d8dc29648a4b0c5499a16',
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def snapshot_bytes(path):
    """Verify the bytes we parse: historical panel 4c9fb1784e3, later plans 8f4c2e40182."""
    expected = HISTORICAL_SHA256.get(path) or P3_PLAN_SHA256.get(path)
    check(expected, f'no snapshot for {path}')
    payload = (ROOT / path).read_bytes()
    check(hashlib.sha256(payload).hexdigest() == expected, f'changed evidence: {path}')
    return payload


def csv_rows(path, payload):
    with io.StringIO(payload.decode('utf-8'), newline='') as stream:
        reader = csv.DictReader(stream)
        for row in reader:
            check(None not in row and None not in row.values(), f'{path}:{reader.line_num}')
            yield dict(row, _path=path, _line=reader.line_num)


def read(path):
    return csv_rows(path, snapshot_bytes(path))


def bench(stem):
    return read(f'{BENCH}/{stem}_gfx1201.csv')


def cite(*rows):
    """One-based physical line numbers, including header, grouped by file."""
    lines = defaultdict(set)
    for row in rows:
        lines[row['_path']].add(row['_line'])
    refs = []
    for path, numbers in lines.items():
        spans = []
        for _, run in groupby(enumerate(sorted(numbers)), lambda pair: pair[1] - pair[0]):
            values = [number for _, number in run]
            spans.append(str(values[0]) if len(values) == 1 else f'{values[0]}-{values[-1]}')
        refs.append(path + ':' + ','.join(spans))
    return ';'.join(refs)


def groups(rows, *columns):
    result = defaultdict(list)
    for row in rows:
        result[tuple(row[key] for key in columns)].append(row)
    return result


def unique(rows, *columns):
    result = groups(rows, *columns)
    check(all(len(items) == 1 for items in result.values()), f'duplicate key {columns}')
    return {key: items[0] for key, items in result.items()}


def percent(edit, base):
    return 100 * (edit / base - 1)


def geo(values):
    return 100 * (geometric_mean(1 + float(value) / 100 for value in values) - 1)


def abs_median(rows, key):
    return median(abs(float(row[key])) for row in rows if row[key] != '')


def tile_of(name):
    found = re.search(r'MT(\d+x\d+x\d+)', name)
    return found[1] if found else ''


@dataclass(frozen=True)
class Regime:
    """The only input to the cost model. No evidence IDs, timings or verdicts."""

    rows: int
    cols: int
    depth: int
    dtype: str
    mt: str
    layout: str = 'TN'
    arch: str = 'gfx1201'
    cu: int = 64
    batch: int = 1
    stagger: int = 32
    mapping: int = 0
    shift: int = 1
    gsu: int = 1
    auto_gsu: bool = False
    grid: int = 0
    ws_bytes: int = 4
    alternative_mt: str = ''

    @property
    def tile(self):
        return tuple(map(int, self.mt.split('x')))

    @property
    def problem(self):
        return self.arch, self.rows, self.cols, self.depth, self.batch

    @property
    def tiles(self):
        height, width, _ = self.tile
        return math.ceil(self.rows / height) * math.ceil(self.cols / width) * self.batch

    @property
    def iters(self):
        return math.ceil(self.depth / self.tile[2])


@dataclass(frozen=True)
class Observation:
    case: str
    study: str
    cell: str
    edit: str
    regime: Regime
    delta_pct: float
    noise_pct: float | None
    noise_kind: str
    count: int
    source: str
    geometry: str
    pin: str = ''
    scope: str = 'test'
    detail: str = ''
    reference: str = 'incumbent'
    realized_grid: str = ''
    pack_us: float | None = None
    vs_clamp_pct: float | None = None

    @property
    def key(self):
        return '/'.join((self.study, self.cell, self.edit))

    def record(self):
        record = asdict(self)
        regime = record.pop('regime')
        record.update(regime)
        return record


def r2_panel():
    probes = unique(read(R2), 'stratum', 'shape', 'tokens')
    for study, panel in [('r2', 'cells'), ('r2-col', 'colmode_cells')]:
        frames = unique(read(f'data/uso_r2_{panel}_gfx1201.csv'), 'stratum', 'shape', 'tokens')
        check(len(frames) == (168 if study == 'r2' else 23), f'{study}: coverage')
        for key, row in frames.items():
            probe = probes[key]
            check(all(row[col] == probe[col] for col in ('K', 'N_out', 'pin', 'map_OFF', 's_now')),
                  f'{study}: configuration mismatch {key}')
            check(probe['args_only_stagger_differs'] == probe['heur_same'] == '1'
                  and probe['su_ON'] == '0', f'nonisolated clamp {key}')
            regime = Regime(int(row['N_out']), int(row['tokens']), int(row['K']), row['stratum'],
                            probe['mt'], stagger=int(probe['su_OFF']), mapping=int(probe['map_OFF']),
                            shift=int(probe['shift_OFF']), gsu=int(probe['gsu']))
            common = dict(study=study, cell=':'.join(key), pin=row['pin'], regime=regime,
                          noise_pct=float(row['floor']), noise_kind='median_abs_null',
                          count=1, source=cite(row), geometry=cite(probe))
            yield Observation('removal', edit='clamp', delta_pct=float(row['delta_on']), **common)
            if study == 'r2':
                check(int(row['pol']) == int(regime.cols > 16), f'policy mismatch {key}')
                yield Observation('policy', edit='extent_rule', delta_pct=float(row['delta_pol']),
                                  vs_clamp_pct=float(row['pol_vs_match']) if row['pol'] == '1' else None,
                                  detail='repeated clamp or identity', **common)
            else:
                check(row['pol'] == '1', 'column vs clamp reference changed')
                yield Observation('column', edit='column', delta_pct=float(row['delta_pol']),
                                  vs_clamp_pct=float(row['pol_vs_match']), **common)


def rdna_geometry():
    """Recover truncated names only from joined kernel geometry, never from a time."""
    by_pin = {}
    for row in read(f'{BENCH}/solution_sigs_k4096_n4096.csv'):
        mt = 'x'.join(row[key] for key in ('mt0', 'mt1', 'depthu'))
        if row['family'] == 'Cijk' and all(row[key] for key in ('mt0', 'mt1', 'depthu')):
            by_pin[row['index']] = mt, cite(row), int(row['sum']), int(row['su']), int(row['sus'])
    for row in bench('graph_edit_v2_raw'):
        pin, mt = row['solution_index_used'], tile_of(row['solution_name'])
        if pin in by_pin:
            check(by_pin[pin][0] == mt, f'inconsistent tile for {pin}')
        else:
            by_pin[pin] = mt, cite(row), 0, 32, 256
    return by_pin


def from_pin(row, pin, by_pin):
    mt, source, mapping, stagger, stride = by_pin.get(pin, ('', '', 0, 32, 256))
    dtype = TYPES.get(row['dtype'], row['dtype'])
    shift = max(0, math.ceil(math.log2(max(1, stride) / (int(mt.split('x')[2]) * 2)))) if mt else 0
    return Regime(int(row['M']), int(row['N']), int(row['K']), dtype, mt,
                  mapping=mapping, stagger=stagger, shift=shift), source


def earlier_clamps(by_pin):
    """Q4 and the first policy experiment predate the launch-pinned panel."""
    probes = unique(read(R2), 'stratum', 'shape', 'tokens')
    dimensions = {row['shape']: row for row in read(f'{BENCH}/uso_perf_raw.csv')}
    for study, path in [('q4', f'{BENCH}/uso_perf_cells.csv'),
                        ('policy-r1', 'data/uso_policy_cells_gfx1201.csv')]:
        columns = ('shape', 'tokens') if study == 'q4' else ('shape', 'tokens', 'types')
        for key, items in groups(read(path), *columns).items():
            shape, tokens = key[:2]
            dtype = items[0].get('types', 'f16/f16->f16').replace('_r', '')
            dims = dimensions[shape]
            probe = probes.get((dtype, shape, tokens))
            if probe:
                check((dims['N_out'], dims['K']) == (probe['N_out'], probe['K']), 'bad proxy')
            regime = Regime(int(dims['N_out']), int(tokens), int(dims['K']), dtype,
                            probe['mt'] if probe else '', mapping=int(probe['map_OFF']) if probe else 0,
                            shift=int(probe['shift_OFF']) if probe else 0)
            common = dict(study=study, cell=':'.join(key), regime=regime, count=len(items),
                          source=cite(*items), geometry=cite(dims, *([probe] if probe else [])),
                          scope='proxy', detail='no timed pin; shape match only',
                          noise_pct=abs_median(items, 'noise_pct' if study == 'q4' else 'noise'),
                          noise_kind='median_abs_null')
            field = 'delta_pct' if study == 'q4' else 'delta_on'
            yield Observation('removal', edit='clamp', delta_pct=geo(row[field] for row in items), **common)
            if study != 'q4':
                yield Observation('policy', edit='extent_rule',
                                  delta_pct=geo(row['delta_pol'] for row in items), **common)

    logic = list(read('data/benchset_gfx1201.csv'))
    configs = list(read('data/graph_delta_samekernel_gfx1201.csv'))
    for row in bench('e2_shapes'):
        index = int(row['group'][1:])
        entry, config = logic[index], configs[index]
        check(all(row[key] == entry[key] == config[key] for key in ('M', 'N', 'K', 'MT', 'dtype'))
              and entry['transpose'] == row['transpose'],
              f"E2 shape mismatch: {row['group']}")
        regime = Regime(int(row['M']), int(row['N']), int(row['K']), row['dtype'], row['MT'],
                        row['transpose'], batch=int(entry['batch']), stagger=int(entry['shipped_SU']),
                        mapping=int(entry['shipped_SUM']), shift=int(config['stride_shift']))
        yield Observation('removal', 'e2', row['group'], 'clamp', regime, float(row['delta_pct']),
                          None, 'unknown', min(int(row['n_base']), int(row['n_su0'])), cite(row),
                          cite(entry, config), scope='proxy', detail='logic MT, not a launch probe')

    for row in bench('fairpair_benchset_selection'):
        if row['group'].startswith('llm_'):
            continue
        check(row['same_solution'] == '1', 'selection changed')
        pin = row['sol_base']
        regime, source = from_pin(row, pin, by_pin)
        yield Observation('removal', 'selection-check', row['group'], 'clamp',
                          replace(regime, layout=row['transpose']),
                          percent(float(row['su0lib_us']), float(row['base_us'])), None, 'unknown',
                          1, cite(row), source, pin, 'proxy', 'one-shot selection check only')


def stagger_trials(by_pin):
    nulls = list(bench('noise_floor'))
    floor = max(abs(float(row['delta_pct_vs_noise_a'])) for row in nulls)
    for (cell,), rows in groups(bench('e3_summary'), 'group').items():
        arms = {row['arm']: row for row in rows}
        for arm, row in arms.items():
            if arm in ('su0', 'shift1'):
                continue
            pin = row['solution_index_used']
            regime, geometry = from_pin(row, pin, by_pin)
            if arm.startswith('su'):
                base, changed, edit = row, arms['su0'], 'clamp'
                regime = replace(regime, stagger=int(arm[2:]))
            else:
                base, changed, edit = arms['shift1'], row, arm
            yield Observation('removal', 'e3', cell + ':' + arm, edit, regime,
                              percent(float(changed['median_mean_us']), float(base['median_mean_us'])),
                              floor, 'legacy_null_max', min(int(base['n']), int(changed['n'])),
                              cite(base, changed), geometry, pin, reference=base['arm'])

    for stem, ref in [('fairpair_llm', 'base'), ('fairpair_llm_envctl', 'base'),
                      ('graph_edit_v1', 'stagger'), ('graph_edit_v1b', 'stagger'),
                      ('task3_validate', 'shipped'), ('graph_edit_v2_raw', 'shipped')]:
        for (cell,), rows in groups(bench(stem), 'group').items():
            arms = {key[0]: items for key, items in groups(rows, 'arm').items()}
            base = arms[ref]
            pin = base[0]['solution_index_used']
            regime, geometry = from_pin(base[0], pin, by_pin)
            for arm, edited in arms.items():
                if arm == ref:
                    continue
                alt = edited[0]['solution_index_used']
                selection = arm.startswith(('su0_pick', 'su0_replace'))
                check(selection or alt == pin, f'pin changed {cell} {arm}')
                check(all(item['solution_index_used'] == expected for frame, expected in
                          [(base, pin), (edited, alt)] for item in frame), f'pin drift {cell}')
                good = [[item for item in frame if float(item['cv']) <= 0.20] for frame in [base, edited]]
                use = 'history' if selection else 'test'
                detail = 'other solution' if selection else ''
                if not all(good):
                    good = [base, edited]
                    use, detail = 'filtered', 'no CV-qualified pair; unfiltered diagnostic'
                elif not regime.mt or stem.startswith('fairpair'):
                    use, detail = 'proxy', 'no stagger probe; truncated kernel names'
                elif selection and not any(float(item['cv']) <= 0.20 for item in arms['su0_incumbent']):
                    use, detail = 'filtered', 'no CV-qualified clamp in common frame'
                if selection and pin == alt:
                    check(len({item['solution_name'] for item in base + edited}) == 1
                          and all(item['env'] == 'TENSILE_DISABLE_STAGGERU=1' for item in edited),
                          'ambiguous repeat clamp')
                    if use == 'history':
                        use, detail = 'repeat', 'repeat clamp'
                    else:
                        detail += '; repeat clamp'
                if stem.startswith('graph_edit_v1'):
                    detail = 'intact' if all(len(frame) == 4 for frame in good) else 'CV incomplete'
                    minimum = percent(*(median(float(item['min_us']) for item in frame)
                                        for frame in reversed(good)))
                delta = percent(*(median(float(item['mean_us']) for item in frame) for frame in reversed(good)))
                if stem.startswith('graph_edit_v1') and minimum * delta < 0:
                    detail += '; mean/min sign conflict'
                changed_mt, alt_source = by_pin.get(alt, ('', ''))[:2] if selection else ('', '')
                yield Observation('selection' if selection else 'removal', stem, cell,
                                  arm if selection else 'clamp', replace(regime, alternative_mt=changed_mt),
                                  delta, floor, 'legacy_null_max', min(map(len, good)),
                                  cite(*good[0], *good[1]), ';'.join(filter(None, [geometry, alt_source])),
                                  pin + ('>' + alt if selection else ''), use, detail, ref)


def mapping_trials():
    sources = {}
    for kind in ('heur', 'pin'):
        sources[kind] = unique((row for row in bench(f'uso_col_args_{kind}') if row['arm'] == 'base'),
                               'shape', 'tokens')
    tests = [('graph_delta_ab', 'heur'), ('graph_delta_pin', 'pin'), ('uso_col_ab_heur', 'heur'),
             ('uso_col_ab_heur_kv_retest', 'heur'), ('uso_col_ab_pin', 'pin'),
             ('uso_col_optb_ab', 'split'), ('uso_col_optb4c_ab', 'split')]
    for study, kind in tests:
        for key, rows in groups(bench(study + '_summary'), 'shape', 'tokens').items():
            fields = [field for field in rows[0] if field.endswith('_mean_pct')]
            probe = sources['heur' if kind == 'split' else kind][key]
            pin = rows[0].get('solution_index', probe['solution_index'])
            if kind == 'split':
                check(pin == '729' and tile_of(probe['kernel_mt']) == '64x64x64', 'split identity')
            else:
                check(pin == probe['solution_index'], 'mapping identity')
            regime = Regime(int(probe['N_out']), int(key[1]), int(probe['K']), 'f16',
                            tile_of(probe['kernel_mt']), mapping=int(probe['StaggerUMapping']),
                            stagger=int(probe['StaggerU']), shift=int(probe['strideShift']))
            if kind == 'split':
                rows = [row for row in rows if row['strict'] == '1']
            check(rows, f'empty frame: {study}/{key}')
            noise_key = 'noise_pct' if study.startswith('graph') else 'null_pct'
            noise = abs_median(rows, noise_key) if any(row[noise_key] for row in rows) else None
            for field in fields:
                arm = field.removesuffix('_mean_pct')
                edit = {'su0': 'clamp', 'uso1': 'clamp', 'col': 'column'}.get(arm, arm)
                case = 'removal' if edit == 'clamp' else 'split' if edit.startswith('b') else 'column'
                delta = geo(row[field] for row in rows)
                clamp = 'su0_mean_pct' if study.startswith('graph') else 'uso1_mean_pct'
                recovery = geo(percent(100 + float(row[field]), 100 + float(row[clamp])) for row in rows)
                frame = 'strict' if kind == 'split' or study.startswith('graph') else 'slot'
                yield Observation(case, study, ':'.join(key), edit, regime, delta, noise,
                                  'median_abs_null' if noise is not None else 'unknown', len(rows),
                                  cite(*rows), cite(probe), pin, detail=frame, vs_clamp_pct=recovery)

    for key, rows in groups(bench('codex_review_abba'), 'M', 'N', 'K', 'index').items():
        probe = next(row for row in sources['pin'].values() if
                     tuple(row[col] for col in ('N_out', 'tokens', 'K', 'solution_index')) == key)
        regime = Regime(*map(int, key[:3]), 'f16', tile_of(probe['kernel_mt']), mapping=1,
                        shift=int(probe['strideShift']))
        contrasts, nulls = [], []
        for frame in groups(rows, 'rep').values():
            times = {slot: median(float(row['mean_us']) for row in items)
                     for (slot,), items in groups(frame, 'slot').items()}
            contrasts.append(percent(times['map0'], times['base']))
            nulls.append(abs(percent(times['nB'], times['nA'])))
        yield Observation('column', 'review-abba', ':'.join(key), 'map0', regime, geo(contrasts),
                          median(nulls), 'median_abs_null', len(contrasts), cite(*rows), cite(probe),
                          key[-1], 'proxy', 'reviewer retest; unfiltered')

    for (name,), rows in groups(bench('graph_delta_optionb'), 'shape').items():
        kept = groups([row for row in rows if float(row['cv']) <= 0.20], 'arm')
        base = kept['base',]
        probe = base[0]
        regime = Regime(int(probe['N_out']), int(probe['tokens']), int(probe['K']), 'f16', probe['MT'])
        for arm in ('su0', 'gsuB'):
            target = kept[arm,]
            delta = percent(median(float(row['mean_us']) for row in target),
                            median(float(row['mean_us']) for row in base))
            yield Observation('removal' if arm == 'su0' else 'selection', 'optionb-attempt', name,
                              'clamp' if arm == 'su0' else 'false_split', regime, delta, None, 'unknown',
                              min(len(target), len(base)), cite(*base, *target), cite(probe),
                              probe['solution_index'] + '>' + target[0]['solution_index'], 'proxy',
                              'unprobed base' if arm == 'su0' else 'different kernel; effective GSU=1')


def interval(values):
    """Exact distribution-free median interval used by codex_remap/paired_stats.py."""
    ordered = sorted(values)
    count = len(ordered)
    tail, index = 0, 0
    while 40 * (tail + math.comb(count, index)) <= 2**count:
        tail += math.comb(count, index)
        index += 1
    check(index > 0, 'too few paired blocks')
    return ordered[index - 1], ordered[-index]


def remap_regimes():
    names = {'q128': ('llama3-8b-q', '128'), 'gate128': ('llama3-8b-gateup', '128'),
             'down128': ('llama3-8b-down', '128'), 'gate512': ('llama3-8b-gateup', '512')}
    args = unique((row for row in bench('uso_col_args_heur') if row['arm'] == 'base'), 'shape', 'tokens')
    pins = unique((row for row in read('bench/gfx1201/solution_summary_gfx1201.csv')
                   if row['dtype'] == 'f16_r'), 'shape', 'M')
    for name, key in names.items():
        row, pin = args[key], pins[key]
        regime = Regime(int(row['N_out']), int(row['tokens']), int(row['K']), 'f16',
                        tile_of(row['kernel_mt']), shift=int(row['strideShift']))
        yield name, dict(regime=regime, geometry=cite(row, pin), pin=pin['solution_index'], cell=name)


def remap_trials():
    regimes = dict(remap_regimes())
    for (name, launches), rows in groups(read('data/codex_remap_gfx1201.csv'), 'case', 'launches').items():
        blocks, nulls = [], []
        for row in rows:
            slots = defaultdict(list)
            for pos, arm in enumerate(row['order'].split('/'), 1):
                slots[arm].append(float(row[f'slot{pos}_us']))
            check(all(len(times) == 2 for times in slots.values()), 'missing duplicate')
            blocks.append({arm: mean(values) for arm, values in slots.items()})
            nulls.append(percent(*slots['on']))
        for arm, edit in [('off', 'clamp'), ('panel', 'panel')]:
            if arm not in blocks[0]:
                continue
            yield Observation('remap' if arm == 'panel' else 'removal', 'panel-' + launches,
                              edit=edit, delta_pct=mean(percent(block[arm], block['on']) for block in blocks),
                              noise_pct=stdev(nulls), noise_kind='duplicate_sd', count=len(rows),
                              source=cite(*rows), detail='mean paired; separate allocations',
                              vs_clamp_pct=mean(percent(block[arm], block['off']) for block in blocks)
                              if 'off' in blocks[0] else None, **regimes[name])

    for stem, variant in [('r2', 'pitch'), ('strip', 'strip')]:
        name_base = f'data/codex_remap_{stem}_gfx1201'
        gates = json.loads(snapshot_bytes(f'{name_base}_gates.json'))
        frames = groups(read(f'{name_base}.csv'), 'case', 'stage')
        check(set(frames) == {(name, stage) for name in regimes for stage in ('bench', 'cost')},
              'missing remap cell')
        for (name, stage), rows in frames.items():
            digest = hashlib.sha256(json.dumps(gates[name], sort_keys=True).encode()).hexdigest()[:20]
            check(all(row['gate'] == digest for row in rows), 'gate mismatch')
            blocks = []
            for items in groups(rows, 'repeat').values():
                slots = defaultdict(list)
                for row in items:
                    if row['task'] == 'host':
                        continue
                    arm = row['arm'] if row['task'] == 'gemm' else row['task']
                    slots[arm].append(median(float(row[f'us{pos}']) for pos in range(1, 8)))
                check(all(len(values) == 2 for values in slots.values()), f'{name}: missing mirror')
                blocks.append({arm: mean(values) for arm, values in slots.items()})
            check(all(block.keys() == blocks[0].keys() for block in blocks), 'incomplete remap frame')
            nulls = [percent(block['null'], block['on']) for block in blocks if 'null' in block]
            failed = bool(nulls and max(map(abs, interval(nulls))) > 1)
            for arm in sorted(blocks[0].keys() - {'on', 'null', 'packA', 'packB'}):
                edit = 'clamp' if arm == 'off' else variant + '+' + arm if arm.startswith('with') else arm
                values = [percent(block[arm], block['on']) for block in blocks]
                recovery = [percent(block[arm], block['off']) for block in blocks]
                packs = [median(block[key] for block in blocks) for key in ('packA', 'packB')
                         if arm.startswith('with') and key[-1] in arm]
                scope = 'test'
                if stage == 'cost' and not arm.startswith('with'):
                    scope = 'control'
                yield Observation('removal' if edit == 'clamp' else 'remap', f'{variant}-{stage}',
                                  edit=edit, delta_pct=median(values), count=len(blocks), source=cite(*rows),
                                  noise_pct=median(map(abs, nulls)) if nulls else None,
                                  noise_kind='median_abs_null' if nulls else 'unknown', scope=scope,
                                  detail='null CI fails 1pp' if failed else 'paired median',
                                  pack_us=sum(packs) if packs else None, vs_clamp_pct=median(recovery),
                                  **regimes[name])


def stream_regime(row, arch):
    """Decode the frozen, not the post-timing, grid and problem type."""
    names = {0: 'f32', 1: 'f64', 2: 'c32', 3: 'c64', 4: 'f16', 6: 'i32',
             7: 'bf16', 8: 'i8', 11: 'f8n', 12: 'bf8n', 15: 'f8', 16: 'bf8'}
    mixed = {13: (11, 12), 14: (12, 11), 17: (15, 16), 18: (16, 15)}
    left, right = (int(row['pt_DataType' + side] or row['pt_DataType']) for side in 'AB')
    left, right = mixed.get(left, (left, right))
    dtype = f"{names[left]}/{names[right]}->{names[int(row['pt_DestDataType'])]}"
    layout = ''.join('T' if row['pt_Transpose' + side] == 'True' else 'N' for side in 'AB')
    mt = 'x'.join(row[key] for key in ('mt0', 'mt1', 'depthu'))
    regime = Regime(int(row['M']), int(row['N']), int(row['K']), dtype, mt, layout, arch,
                    int(row['cu']), int(row['B']), stagger=0, shift=0, gsu=int(row['gsu_eff']),
                    auto_gsu=row['gsu_auto'] == 'True', grid=int(row['sk_grid']), ws_bytes=int(row['ws_bpe']))
    check((regime.tiles, regime.iters) == (int(row['tiles']), int(row['iters'])), 'bad SK geometry')
    return regime


def stream_trials():
    frozen = {}
    for arch in ('gfx942', 'gfx950'):
        frozen[arch] = unique(read(f'data/feature_enable_p2_frozen_{arch}.csv'), 'cell')
        for row in read(f'data/feature_enable_p2_measured_{arch}.csv'):
            if not row['arm']:
                check(not row['meas_delta_mean'], 'orphan measurement')
                continue
            probe = frozen[arch][row['cell'],]
            check(all(probe[key] == row[key] for key in ('M', 'N', 'B', 'K', 'file', 'solution',
                                                         'gsu_eff', 'tiles', 'iters', 'sk_grid')),
                  f"bad frozen join {arch}:{row['cell']}")
            check(row['edit_effective'] == 'StaticGrid', 'new effective mode')
            regime = stream_regime(probe, arch)
            edit = 'sk3' if row['arm'] == 'sk3' else 'hybrid_static'
            ok = row['inc_valid'] == row['edit_valid'] == 'pass' and row['edit_launched_ok'] == '1'
            detail = row['inc_valid'] + '/' + row['edit_valid'] + '; ' + row['edit_effective']
            scope = 'test' if ok else 'invalid'
            if row['edit_final'] != row['sk_grid']:
                detail += '; grid mismatch'
                if ok:
                    scope = 'intent'
            value = 100 * float(row['meas_delta_mean'])
            check(abs(value - percent(float(row['edit_mean_us']), float(row['inc_mean_us']))) < 0.05,
                  f"time mismatch {arch}:{row['cell']}")
            yield Observation('stream', 'p2-' + arch, row['cell'], edit, regime, value,
                              100 * float(row['floor_used']), 'source_guard', int(row['blocks']),
                              cite(row), cite(probe), row['solution'], scope,
                              detail, realized_grid=row['edit_final'])

    plan = json.loads(snapshot_bytes('data/codex_ws_plan.json'))
    for row in read('data/codex_ws_measured.csv'):
        cell, pair = row['cell'], row['pair']
        probe = frozen['gfx942'][cell,]
        arms = plan[cell]['arms']
        regime = replace(stream_regime(probe, 'gfx942'), grid=arms['Q']['grid'])
        check(arms['Q']['grid'] == arms['S']['grid'] and arms['A']['tiles'] == regime.tiles
              and regime.iters == arms['S']['iters'] and regime.gsu == 1, 'WS shape mismatch')
        edit = {'QA': 'queue', 'SA': 'steal', 'SQ': 'steal_increment'}[pair]
        check(abs(float(row['mean_pct']) - percent(float(row['edit_us']), float(row['base_us']))) < 0.001,
              'WS reference mismatch')
        yield Observation('stream', 'ws', cell, edit, regime, float(row['mean_pct']),
                          float(row['floor_pct']), 'source_guard', 6, cite(row),
                          cite(probe) + ';data/codex_ws_plan.json#' + cell, probe['solution'],
                          reference='queue' if pair == 'SQ' else 'incumbent', detail=pair)


def collect():
    pins = rdna_geometry()
    result = [*r2_panel(), *earlier_clamps(pins), *stagger_trials(pins), *mapping_trials(),
              *remap_trials(), *stream_trials()]
    check(len(result) == len({item.key for item in result}), 'nonunique experiment key')
    for item in result:
        check(item.count > 0 and item.source and math.isfinite(item.delta_pct) and item.delta_pct > -100,
              'invalid measurement ' + item.key)
        check(item.noise_pct is None or item.noise_pct >= 0, 'negative noise')
        if item.scope == 'test':
            check(item.geometry and item.regime.mt and item.regime.tiles > 0, 'missing input ' + item.key)
    return sorted(result, key=lambda item: item.key)


def table(rows):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator='\n')
    writer.writeheader()
    for row in rows:
        writer.writerow({key: round(value, 8) if isinstance(value, float) else value
                         for key, value in row.items()})
    return stream.getvalue()


def publish(path, data, verify):
    if verify:
        check(path.read_bytes() == data.encode(), f'regenerate {path.name}')
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='verify the committed table without writing')
    args = parser.parse_args()
    result = collect()
    publish(OUT / 'measurements.csv', table([item.record() for item in result]), args.check)
    print(len(result), 'cells:', dict(Counter(item.scope for item in result)))


if __name__ == '__main__':
    main()
