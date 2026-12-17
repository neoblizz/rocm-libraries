#!/usr/bin/env python3
"""Usage: python3 tools/test_handoff.py — offline receipt and evidence rejection checks."""

import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import graph_core
import handoff_columns as columns
from handoff_series import check, git, HINT_DIFF, HINT_FIX, RANGES, resolve


class ColumnChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with columns.RECEIPTS.open(newline='') as stream:
            cls.header, *cls.rows = csv.reader(stream, strict=True)

    def test_committed(self):
        record = columns.PROJECT / 'graph/edits/codex-handoff-qualification.json'
        delta = json.loads(record.read_text())['measured_delta']
        self.assertEqual(hashlib.sha256(columns.RECEIPTS.read_bytes()).hexdigest(), delta['sha256'])
        self.assertEqual(self.header, columns.HEADER)
        columns.verify(self.rows)

    def test_bad_or_missing_field(self):
        for pos, key in enumerate(self.header):
            for replacement in ('', '0' if self.rows[0][pos] != '0' else '1'):
                first = self.rows[0].copy()
                first[pos] = replacement
                with self.subTest(field=key, value=replacement), self.assertRaises(ValueError):
                    columns.verify([first, *self.rows[1:]])

    def test_incomplete_duplicate_and_malformed(self):
        for rows in ([], self.rows[:-1], self.rows + [self.rows[-1]], [self.rows[0], *self.rows[:-1]],
                     [self.rows[0][:-1], *self.rows[1:]], [self.rows[0] + [''], *self.rows[1:]]):
            with self.assertRaises(ValueError):
                columns.verify(rows)

    def test_object_binding(self):
        device = Path('device')
        lines = ['loaded code object device/Kernels.so-000-gfx1201.hsaco',
                 'loaded code object device/TensileLibrary_F8F8_SF8_HA_Bias_SAB_SCD_SAV_UA_Type_F8S_'
                 'HPA_Contraction_l_Alik_Bljk_Cijk_Dijk_gfx1201.co']
        columns.check_objects(lines, device, '9468')
        for loads, path, index in ((lines, Path('other'), '9468'), (lines, device, '1514'),
                                   (lines[:1], device, '9468'), (lines * 2, device, '9468')):
            with self.assertRaises(ValueError):
                columns.check_objects(loads, path, index)

    def test_packet_abi_with_and_without_esm(self):
        data = columns.PROJECT / 'data'
        transpose = json.loads((data / 'codex_col_transpose_gfx1201.json').read_text())
        band = json.loads((data / 'codex_col_band_host_cap.json').read_text())
        layouts = [('\n'.join(transpose['cells']['ff512']['gate']['probes']['E']['lines']),
                    '9468', '1024', '4096', 200),
                   (band['biggate512']['traces'][0], '10555', '28672', '8192', 196)]
        for text, index, rows, depth, tail in layouts:
            columns.check_layout(text.splitlines(), index, rows, depth)
            truncated = text.replace(f'[{tail}..{tail + 7}] batchOffsetB: 00 00 00 00 00 00 00 00',
                                     f'[{tail}..{tail}] batchOffsetB: 00')
            shifted = text.replace('[0..3] gemm_count: 01 00 00 00', '[0..2] gemm_count: 01 00 00')
            shifted = shifted.replace('[4..7] internalArgs:', '[3..7] internalArgs:')
            shifted = '\n'.join(line.replace(' (', ' 00 (') if line.startswith('[3..7]') else line
                                for line in shifted.splitlines())
            for malformed in (truncated, shifted):
                self.assertNotEqual(text.splitlines(), malformed.splitlines())
                with self.subTest(pin=index), self.assertRaisesRegex(ValueError, 'wrong ABI extent'):
                    columns.check_layout(malformed.splitlines(), index, rows, depth)


class RefreshChecks(unittest.TestCase):
    edit = 'graph/edits/codex-handoff9-refresh.json'

    @classmethod
    def setUpClass(cls):
        cls.record = json.loads((columns.PROJECT / cls.edit).read_text())
        cls.delta = cls.record['measured_delta']

    def test_registered_predictions_and_graph_links(self):
        grouped = self.delta['grouped_gfx942']
        frozen = [self.delta['protocol_commit'], self.delta['swizzle_gfx942']['duplicate_axis_protocol_commit'],
                  grouped['protocol_commit'], grouped['repair_protocol_commit']]
        for revision in frozen:
            snapshot = json.loads(git('show', f'{revision}:polymorphic-tensile/{self.edit}'))
            for key in ('edit_ops', 'nodes', 'edges', 'regime'):
                self.assertEqual(snapshot[key], self.record[key])
            for key, value in snapshot['predicted_delta'].items():
                self.assertEqual(value, self.record['predicted_delta'][key])
        self.assertIsNone(self.delta['latency'])
        graph = columns.PROJECT / 'graph'
        base = json.loads((graph / 'param-graph.json').read_text())
        overlay = json.loads((graph / 'graph-v2.json').read_text())
        self.assertLessEqual(set(self.record['nodes']), set(base['nodes']) | {node['id'] for node in overlay['nodes']})
        self.assertLessEqual(set(self.record['edges']), {edge['id'] for edge in overlay['edges']})

    def test_grouped_failure_is_not_discrimination(self):
        failure = columns.PROJECT / 'data/codex_handoff9_grouped_failure.txt'
        result = self.delta['grouped_gfx942']
        self.assertEqual(hashlib.sha256(failure.read_bytes()).hexdigest(), result['failure_transcript_sha256'])
        transcript = failure.read_text()
        self.assertEqual(transcript.count('Which is: 3\n'), 8)
        self.assertEqual(transcript.count('Value of: after == reference\n  Actual: false'), 8)
        self.assertIn('[ USO cache ] 8/8 transitions discriminate', transcript)
        self.assertEqual(result['valid_fresh_comparisons'], 0)
        self.assertIsNone(result['discriminating_transitions'])
        repair = result['reference_repair']
        self.assertEqual(repair['parent']['successful_grouped_packets'], 16)
        self.assertEqual(repair['common']['successful_grouped_packets'], 24)
        self.assertEqual(repair['common']['valid_fresh_comparisons'], 8)
        self.assertEqual(repair['common']['discriminating_transitions'], 0)

    def test_shared_hint_fix_is_the_only_product_diff(self):
        self.assertEqual(self.delta['grouped_gfx942']['reference_repair']['diff_tree_sha256'], HINT_DIFF)
        self.assertEqual(self.delta['r9']['common_test_fix'], HINT_FIX)
        for name, record in self.delta['r9']['series'].items():
            self.assertEqual(record['old_tip'], RANGES[name][2])
            self.assertEqual(record['branch'], f'pt/handoff-{name}-r9')
            self.assertEqual(resolve(check(name + '-r9', staged=True)).decode(), record['tip'])

    def test_refreshed_gates_bind_to_original_evidence(self):
        series = self.delta['r9']['series']
        start = series['uso2-start-count']['repeat']
        self.assertEqual(start['gfx942_stdout_sha256'], self.delta['e1g_gfx942']['stdout_sha256'])
        self.assertEqual(start['gfx1201_sha256'], hashlib.sha256(columns.RECEIPTS.read_bytes()).hexdigest())
        self.assertEqual(series['col-transpose']['repeat']['images'], self.delta['transpose_gfx1201']['images'])
        self.assertEqual(series['col-band-cap']['repeat']['matched_calls'], 18)
        for record in series.values():
            grouped = record['grouped_gfx942']
            self.assertEqual(grouped['successful_grouped_packets'], 24)
            self.assertEqual(grouped['valid_fresh_comparisons'], 8)
            self.assertEqual(grouped['discriminating_transitions'], 0)

    def test_native_patterns_point_to_replayed_releases(self):
        patterns = {pattern['id']: pattern['handoff'] for pattern in graph_core.load_patterns()
                    if pattern['id'].startswith('graph-core-') and 'handoff' in pattern}
        hosts = {'uso2-start-count': 'uso2-keep-start-count', 'col-band-cap': 'col-band-cap',
                 'col-transpose': 'col-transpose-issue-lag'}
        series = self.delta['r9']['series']
        self.assertEqual(series.keys(), hosts.keys())
        for name, pattern in hosts.items():
            handoff = patterns['graph-core-' + pattern]
            self.assertEqual(handoff['patch_series'], [series[name]['branch']])
            self.assertEqual(resolve(handoff['commits'][-1]).decode(), series[name]['tip'])
        for name in ('uso1-col-rewire', 'uso-preference-reset'):
            self.assertCountEqual(patterns['graph-core-' + name]['patch_series'],
                                  [record['branch'] for record in series.values()])
        self.assertEqual(patterns['graph-core-cell38-dtv-swizzle']['commits'][-1], self.delta['swizzle_gfx942']['tip'])

    def test_swizzle_receipts(self):
        receipt = columns.PROJECT / 'data/codex_handoff9_cell38_gfx942.csv'
        panel = self.delta['swizzle_gfx942']
        self.assertEqual(hashlib.sha256(receipt.read_bytes()).hexdigest(), panel['receipt_sha256'])
        with receipt.open(newline='') as stream:
            rows = list(csv.DictReader(stream, strict=True))
        arms = ('inc', 'sk3', 'sk4', 'sk4_ws')
        self.assertEqual([(int(row['K']), row['arm']) for row in rows],
                         [(depth, arm) for depth in panel['K'] for arm in arms])
        self.assertEqual(len({(row['K'], row['uid']) for row in rows}), 16)
        self.assertEqual(len({row['body_sha256'] for row in rows}), 4)
        for position, row in enumerate(rows):
            self.assertEqual(int(row['index']), position % 4)
            self.assertEqual(row['groups'], '232' if row['K'] == '65536' else '116')
            self.assertEqual(float(row['hpl_norm']), panel['norm_errors_each_arm_in_K_order'][position // 4])
            self.assertEqual((row['row_bad_cols'], row['column_bad_rows'], row['matched_relaunches']), ('0', '0', '6'))
            if row['arm'] == 'sk4_ws':
                queue = rows[position - 1]
                self.assertEqual(row['normalized_packet_sha256'], queue['normalized_packet_sha256'])
                self.assertNotEqual(row['body_sha256'], queue['body_sha256'])
                self.assertNotEqual(row['uid'], queue['uid'])
        self.assertEqual(sum(int(row['matched_relaunches']) for row in rows),
                         panel['matching_untimed_relaunches_hpl'] + panel['matching_untimed_relaunches_norm_dist'])

    def test_native_handoff_metadata_only(self):
        patterns = {pattern['id']: pattern for pattern in graph_core.load_patterns()}
        for name in ('uso1-col-rewire', 'uso-preference-reset', 'uso2-keep-start-count',
                     'col-band-cap', 'col-transpose-issue-lag', 'cell38-dtv-swizzle'):
            current = patterns['graph-core-' + name]
            previous = json.loads(git('show', '17645748406:polymorphic-tensile/' + current['_path']))
            self.assertIn(self.edit + ':measured_delta', current['verification']['source'])
            for key, value in previous.get('verification', {}).items():
                self.assertIn(value, current['verification'][key])
            for key, value in previous.items():
                if key not in ('verification', 'handoff'):
                    self.assertEqual(current[key], value, (name, key))


class PatternChecks(unittest.TestCase):
    baseline = 'db6dd744142'
    split_source = '933285fba1d9ff8589d8e19d92d61ea83718e35e'
    split_publication = '0269608726730a063502f24d3ba6e48fde007c5c'
    pattern_dir = columns.PROJECT / 'graph/patterns'

    @classmethod
    def setUpClass(cls):
        cls.current = {path.stem: json.loads(path.read_text()) for path in cls.pattern_dir.glob('*.json')}

    def test_generation_and_prior_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            subprocess.run([sys.executable, '-B', 'tools/graph_core_patterns.py', '--out', directory],
                           cwd=columns.PROJECT, check=True, stdout=subprocess.DEVNULL)
            for path in Path(directory).glob('*.json'):
                self.assertEqual(path.read_bytes(), (self.pattern_dir / path.name).read_bytes(), path.name)
        prior = git('ls-tree', '--name-only', self.baseline + ':polymorphic-tensile/graph/patterns').decode()
        for filename in prior.splitlines():
            old = json.loads(git('show', self.baseline + ':polymorphic-tensile/graph/patterns/' + filename))
            new = self.current[Path(filename).stem]
            self.assertEqual((old['schema'], old['id']), (new['schema'], new['id']))
            if not filename.startswith('graph-core-'):
                self.assertIn('qualification', self.current[new['native_pattern']])
                continue
            for field in ('measured_recovery', 'requirement', 'needs', 'applicability', 'admissible', 'unpriced'):
                self.assertEqual(old.get(field), new.get(field), (filename, field))
            for role in ('trigger', 'compensation', 'handoff_guard'):
                for field in ('edit', 'params', 'replaces_trigger', 'predicates'):
                    self.assertEqual(old.get(role, {}).get(field), new.get(role, {}).get(field), (filename, field))
        for name in ('graph-core-cell38-dtv-swizzle', 'graph-core-col-transpose-issue-lag'):
            record = self.current[name]
            self.assertTrue(record['unpriced'])
            self.assertTrue(record.get('kind') == 'correctness' or record['trigger']['edit'] is None)
            self.assertEqual(record['measured_recovery'], [])

    def test_evidence_pins_and_product_links(self):
        pairs = {(code, tests) for _, code, tests, _ in RANGES.values()}
        for name, record in self.current.items():
            if not name.startswith('graph-core-') or record.get('admissible') is False:
                continue
            handoff = record['handoff']
            for note in handoff['note']:
                self.assertTrue((columns.PROJECT / note).is_file(), note)
            if handoff['patch_series']:
                self.assertIn(tuple(handoff['commits']), pairs)
                for branch in handoff['patch_series']:
                    tip = RANGES[branch.removeprefix('pt/handoff-')][2]
                    git('merge-base', '--is-ancestor', handoff['commits'][-1], tip)
            panel = record['qualification']
            pin = {'graph-core-uso1-preserved-axis': '618a3e10325b2c81ce0e07b307d490f616ad31fe',
                   'graph-core-uso1-split': self.split_source}.get(name, self.baseline)
            self.assertEqual(panel['source_commit'], pin)
            self.assertTrue(panel['measurements'] and panel['sources'] and panel['result'])
            for source in panel['sources']:
                path, _, anchor = source.partition(':')
                data = git('show', pin + ':polymorphic-tensile/' + path)
                if anchor and anchor[0].isdigit():
                    first, _, last = anchor.partition('-')
                    self.assertTrue(1 <= int(first) <= int(last or first) <= len(data.splitlines()), source)
                elif anchor == 'C17-C19' and path == 'notes/codex-splitcost.md':
                    sections = [line.split()[1] for line in data.decode().splitlines() if line.startswith('## C')]
                    self.assertEqual([section for section in sections if section in ('C17.', 'C18.', 'C19.')],
                                     ['C17.', 'C18.', 'C19.'])
                elif anchor:
                    value = json.loads(data)
                    for key in anchor.split('.'):
                        self.assertIsInstance(value, dict, source)
                        self.assertIn(key, value.keys(), source)
                        value = value[key]

    def test_struct_amendments_and_paired_cap(self):
        archive = json.loads(git('show', self.baseline + ':polymorphic-tensile/graph/edits/codex-struct-recovery.json'))
        for name, update in archive['pattern_updates'].items():
            pattern = self.current[name]
            if name == 'graph-core-uso1-split':
                path = f':polymorphic-tensile/graph/patterns/{name}.json'
                self.assertEqual(pattern, json.loads(git('show', self.split_publication + path)))
                pattern = json.loads(git('show', self.split_source + path))
            for edit in update['patch']:
                if edit['op'] == 'test':
                    continue
                if edit['path'] == '/expected_recovery/sign':
                    self.assertEqual(pattern['expected_recovery']['sign'], edit['value'])
                elif edit['path'] == '/limits':
                    self.assertEqual(pattern['limits'], edit['value'])
                else:
                    self.assertIn(edit['value'], pattern['limits'])
        rows = columns.source('data/graph_mag2_m4_cells_gfx1201.csv')
        cap = self.current['graph-core-col-band-cap']['qualification']['measurements']
        self.assertEqual(len(rows), 3)
        for row, (rows_m, depth) in zip(rows, cap['cases_M_K'], strict=True):
            self.assertEqual(row['problem'], f'gfx1201|{rows_m}|512|{depth}|1')
            self.assertEqual((row['solution'], row['uid'], row['reps_complete'], row['scored']),
                             ('10555', '0uR2wNK3i2jU', '4', '1'))
        for key, field in [('host_F_A_pct', 'FA_pct'), ('host_F_C_pct', 'FC_pct'), ('host_floor_pp', 'floor_pct')]:
            self.assertEqual(cap[key], [float(row[field]) for row in rows])

    def test_changed_e1_points_are_not_equivalences(self):
        summary = columns.source('data/uso_col_parity_inproc_summary_gfx1201.csv')
        intervals = columns.source('data/uso_col_parity_inproc_intervals_gfx1201.csv')
        changed = []
        for row, interval in zip(summary, intervals, strict=True):
            self.assertEqual(row['cell'], interval['cell'])
            if row['word_col'] == row['word_e1']:
                continue
            floor, point = float(row['tol_pct']), float(row['e1_vs_off_pct'])
            low, high = float(interval['e1_vs_off_lo']), float(interval['e1_vs_off_hi'])
            changed.append((point <= floor, high <= floor, abs(point) <= floor, -floor <= low <= high <= floor))
        result = self.current['graph-core-uso2-keep-start-count']['qualification']['measurements']
        self.assertEqual(len(changed), result['changed_cells'])
        fields = ['no_slower_points', 'no_slower_intervals', 'inside_points', 'inside_intervals']
        self.assertEqual([sum(col) for col in zip(*changed)], [result[field] for field in fields])


if __name__ == '__main__':
    unittest.main()
