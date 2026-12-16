#!/usr/bin/env python3
"""Usage: python3 tools/test_codex_graph2.py (CPU-only graph, archive and evidence checks)."""

import json
import math
import subprocess
import unittest
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from statistics import mean
from unittest import mock

from codex_graph2 import (IDENTIFY, PRIOR, Services, identify_rdna, predict, queue_path,
                          schedule, split_terms, stream_terms)
from codex_graph2_archive import bind, joined, verify_ws
from codex_graph2_common import CATALOG, CATALOG_SHA, recoveries, recovery_errors, roster, verify_pair, verify_split
from codex_graph2_compare import (CELLS, DESIGN, PRICES, comparisons, peer_files, peer_revision,
                                  statistics, verify_design, verify_price)
from codex_graph2_dispatch import diagnostic, endpoints, launch_counts, price, report
from codex_graph2_exposure import certificate, diagnose, split_floor
from codex_graph2_freeze import OUT, ROOT, check_disjoint, digest, records, snapshot, table
from codex_graph2_identify import ARTIFACTS, admitted, bound, elasticity, estimate
from codex_graph2_probe import read_local, read_service
from codex_graph2_score import audit, paired, scores, split_content


class Probes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gate, cls.measure, cls.remote = [(OUT / name).read_bytes()
                                             for name in ('gate.txt', 'measure.txt', 'service.txt')]

    def reject(self, reader, raw, changes):
        for before, after in changes:
            with self.subTest(before=before, after=after):
                self.assertIn(before, raw)
                with self.assertRaises(ValueError):
                    reader(raw.replace(before, after, 1))
        for bad in (raw[:-1], raw + b'junk\n', raw + raw):
            with self.assertRaises(ValueError):
                reader(bad)

    def test_identity_and_validation(self):
        self.reject(read_local, self.gate, [
            (b'gfx1201 32', b'gfx1201 64'), (b' 729 ', b' 10613 '), (b' 729 ', b'  '),
            (b'366143595342083825', b'366143595342083826'), (b'366143595342083825', b''),
            (b'18874369 136', b'1 136'), (b'8 8 992', b'8 16392 992'), (b' 992 ', b' 124 '),
            (b' 16252928 ', b' 0 '), (b'PostGSU8_VW4', b'PostGSU4_VW4'), (b'72f43b31', b'72f43b32'),
            (b'1 rows 1 507904 0', b'1 rows 1 507904 1'), (b'1 cols 0 557056 0', b'1 cols 0 557056 1'),
            (b'exact 0 557056 0', b'exact 0 557056 1'), (b' 7a81fe', b' 7a81ff'),
            (b'END replay 6 0 6 6', b'END replay 6 0 6 5')])

    def test_gated_clock_and_order(self):
        self.reject(lambda raw: read_local(raw, self.gate), self.measure, [
            (b'BINARY 6', b'BINARY b'), (b'HOST 0', b'HOST 1'), (b'IDLE dxg 0', b'IDLE dxg 1'),
            (b'0 0 0 48 58 0', b'0 1 0 48 58 0'), (b'0 0 0 48 58 0', b'0 0 0 47 58 0'),
            (b'500.329454740', b'NaN'), (b'500.329454740', b'0.000000000'),
            (b'500.329454740', b'500.329454741'), (b'942 0 942 942', b'942 0 942 941')])
        with self.assertRaises(ValueError):
            bound('graph/codex-2/gate.txt', '0' * 64)

    def test_consistent_but_impossible_gate_pairs(self):
        for before, after in [(b'7a81fec906', b'ba81fec906'), (b'557056 6464', b'557056 557055'),
                              (b'507904 4224', b'507904 507777'), (b'557056 0 cf5a', b'1 0 cf5a'),
                              (b'557056 0 c309', b'1 0 c309'), (b'507904 0 ba1c', b'1 0 ba1c'),
                              (b'507904 0 5351', b'1 0 5351')]:
            with self.subTest(before=before):
                self.assertGreaterEqual(self.gate.count(before), 2)
                with self.assertRaises(ValueError):
                    read_local(self.measure.replace(before, after), self.gate.replace(before, after))

    def test_freeze_chain(self):
        def git(*args):
            return subprocess.check_output(['git', *args], cwd=ROOT)

        def added(name):
            revision, = git('log', '--format=%H', '--diff-filter=A', '--', f'graph/codex-2/{name}').splitlines()
            return revision.decode('ascii')

        chain = [added(name) for name in ('prior.csv', 'gate.txt', 'measure.txt', 'identified.csv', 'scores.csv')]
        for earlier, later in zip(chain[:-1], chain[1:], strict=True):
            self.assertNotEqual(earlier, later)
            git('merge-base', '--is-ancestor', earlier, later)
        for path, expected in ARTIFACTS.items():
            blob = git('cat-file', 'blob', f'{chain[-2]}:polymorphic-tensile/{path}')
            self.assertEqual(digest(blob), expected)
        for path in ('tools/codex_graph2.py', 'tools/codex_graph2_freeze.py', 'graph/codex-2/prior.csv'):
            self.assertEqual(digest(git('cat-file', 'blob', f'{chain[0]}:polymorphic-tensile/{path}')), ARTIFACTS[path])
        for name in ('identified.csv', 'identified.json', 'identification.json'):
            self.assertEqual(git('cat-file', 'blob', f'{chain[-2]}:polymorphic-tensile/graph/codex-2/{name}'),
                             (OUT / name).read_bytes())

    def test_device_signature(self):
        self.reject(read_service, self.remote, [
            (b'0x74a9', b'0x74aa'), (b'gfx942 304', b'gfx950 256'), (b'CAPACITY 64', b'CAPACITY 32'),
            (b'IDLE 0x74a9 0 0', b'IDLE 0x74a9 0 3'), (b'chain64 1 64 6721', b'chain64 1 64 6720'),
            (b'pop128 304 128 94614528', b'pop128 304 128 94614529'), (b'0 0 empty', b'0 0 pop64'),
            (b' 64 1 4.771531094', b' 63 1 4.771531094'), (b'4.771531094', b'inf'), (b'END 90', b'END 89')])

    def test_no_recovery_from_malformed_or_null(self):
        local, remote = admitted()
        with self.assertRaises(ValueError):
            estimate(local, remote[:-1])
        with self.assertRaises(ValueError):
            identify_rdna(dict(collision=1, replay=2))
        for blocks in local.values():
            for block in blocks:
                block[1] = block[0]
        for block in remote:
            block['pop128'] = block['pop64']
        self.assertEqual(estimate(local, remote)[0], PRIOR)

    def test_inverse_and_derivatives(self):
        local, other = admitted()
        services, report = estimate(local, other)
        matrix = elasticity(services)['matrix']
        for row, (key, point) in enumerate(IDENTIFY.items()):
            self.assertAlmostEqual(predict(*point, services).pct, report['contrasts'][key]['measured_pct'])
            for column, name in enumerate(IDENTIFY):
                def price(shift):
                    changed = replace(services, **{name: getattr(services, name) * math.exp(shift)})
                    return math.log1p(predict(*point, changed).pct / 100)

                self.assertAlmostEqual((price(1e-5) - price(-1e-5)) / 2e-5, matrix[row][column], places=8)
        self.assertGreater(math.fabs(report['slope_checks']['chain']['gap_to_zero_step_us']), 3)
        self.assertEqual(len(local['collision']), 9)
        self.assertTrue(all(mean(block['pop128']) > mean(block['pop64']) for block in other))


class Graph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = list(joined())
        cls.fitted = estimate(*admitted())[0]

    def test_incumbent_and_threshold(self):
        cell, _ = IDENTIFY['replay']
        self.assertEqual(split_terms(cell, 'b4')[1], 0)
        self.assertEqual(split_terms(cell, 'b4c')[1], 0)
        self.assertNotEqual(split_terms(cell, 'b4c')[0], split_terms(cell, 'b4')[0])
        self.assertGreater(split_terms(cell, 'b8')[1], 0)
        self.assertEqual(predict(cell, 'b8'), predict(cell, 'b8rt'))
        self.assertGreater(predict(cell, 'b8').pct, predict(cell, 'b4').pct)
        self.assertEqual(predict(cell, 'keep').pct, 0)
        self.assertEqual(predict(replace(cell, stagger=0), 'clamp').pct, 0)
        for invalid in (replace(cell, mt='128x64x64'), replace(cell, batch=2), replace(cell, gsu=2),
                        replace(cell, depth=cell.depth - 1), replace(cell, ws_bytes=2)):
            with self.assertRaises(ValueError):
                predict(invalid, 'b8')
        for action in ('substitute', 'sk3'):
            with self.assertRaises(ValueError):
                predict(cell, action)
        with self.assertRaises(ValueError):
            check_disjoint({(cell.rows, cell.cols, cell.depth)})
        with self.assertRaises(ValueError):
            Services(dispatch_us=float('nan'))

    def test_drain_and_steal_denominator(self):
        self.assertEqual(queue_path(304, 304, False), (1, 76))
        self.assertEqual(queue_path(304, 304, True), (1, 114))
        self.assertEqual(queue_path(17, 8, True), (3, 5))
        with self.assertRaises(ValueError):
            queue_path(8, 4, False)
        increments = 0
        for point, _, _, prices in self.panel:
            if point.action != 'steal_increment':
                continue
            increments += 1
            def ratio(edit):
                return 1 + predict(point.geometry, edit, self.fitted, point.parts).pct / 100
            self.assertAlmostEqual(ratio('steal'), ratio('queue') * (1 + prices['identified'] / 100), places=8)
            self.assertGreater(ratio('steal_increment'), 1)
        self.assertEqual(increments, 26)

    def test_lane_and_fabric_are_competing(self):
        for point, _, _, _ in self.panel:
            if point.family != 'stream' or point.action == 'steal_increment':
                continue
            data = stream_terms(point.geometry, point.action, self.fitted, point.parts)
            self.assertAlmostEqual(data['time'], data['dispatch'] + max(data['lane'], data['fabric'])
                                   + data['book'] + data['reduction'] + data['tickets'])
            if point.action == 'hybrid_static':
                self.assertEqual(schedule(point.geometry, point.action), schedule(point.geometry, 'sk3'))
                self.assertEqual(data['tickets'], 0)

    def test_conditional_dispatch(self):
        cell = next(point.geometry for point, *_ in self.panel if point.key == 'p2-gfx942/43/sk3')
        fused = '_AGGSUA0_GSUAMBSK_'
        separate = '_AGGSUA0_GSUAMB_'
        self.assertEqual(launch_counts(cell, 'sk3', fused, 'tree'), ('MBSK', (1, 1)))
        self.assertEqual(launch_counts(cell, 'sk3', separate, 'tree'), ('MB', (2, 1)))
        self.assertEqual(launch_counts(cell, 'sk3', fused, 'parallel'), ('MBSK', (1, 2)))
        self.assertEqual(launch_counts(cell, 'steal_increment', separate, 'parallel'), ('queue', (1, 1)))
        self.assertEqual(launch_counts(replace(cell, grid=cell.tiles), 'sk3', fused, 'parallel')[1], (1, 1))
        for invalid in ('', '_AGGSUA1_GSUAMB_', '_AGGSUA0_GSUASB_', fused + separate):
            with self.assertRaises(ValueError):
                launch_counts(cell, 'sk3', invalid, 'tree')
        with self.assertRaises(ValueError):
            endpoints(0, 3, (1, 1))
        rows = list(diagnostic())
        self.assertEqual(table(rows), (OUT / 'dispatch.csv').read_text())
        self.assertEqual(table(list(report(rows))), (OUT / 'dispatch-summary.csv').read_text())
        for row in rows:
            for model in ('frozen', 'conditional'):
                counts = row[model + '_ref'], row[model + '_edit']
                actual = price(row['base_nonlaunch_us'], row['edit_nonlaunch_us'], counts, PRIOR.dispatch_us)
                self.assertLessEqual(row[model + '_lower_pct'] - 1e-9, actual)
                self.assertLessEqual(actual, row[model + '_upper_pct'] + 1e-9)

    def test_row_binding(self):
        point, item, forecast, _ = next(row for row in self.panel if row[0].action == 'steal_increment')
        for patch in [dict(pin='-1'), dict(path='steal'), dict(key=''), dict(parts='0'), dict(line='42'),
                      dict(predicted_pct='NaN'), dict(lower_pct='-100')]:
            with self.assertRaises(ValueError):
                bind(point, item, dict(forecast, **patch))
        for patch in [dict(reference='incumbent'), dict(count=5), dict(scope='intent'), dict(source='')]:
            with self.assertRaises(ValueError):
                bind(point, replace(item, **patch), forecast)

    def test_ws_schedule_and_binding(self):
        slots = [row for _, row in records(snapshot('data/codex_ws_slots.csv'))]
        plan = json.loads(snapshot('data/codex_ws_plan.json'))
        pins = json.loads((ROOT / 'data/codex_ws_pins.json').read_bytes())['pins']
        for index, patch in [(0, dict(uid='')), (0, dict(index='1')), (3, dict(stolen_by_victim='')),
                             (1, dict(workspace='100')), (0, dict(norm='nan')), (16, dict(position='1')),
                             (16, dict(us='-1.3')), (24, dict(hot_iters='1')), (33, dict(arm='F'))]:
            changed = deepcopy(slots)
            changed[index].update(patch)
            with self.assertRaises(ValueError):
                verify_ws(changed, pins, plan)
        with self.assertRaises(ValueError):
            verify_ws(slots[:-1], pins, plan)

    def test_graph_and_evidence(self):
        base = json.loads((ROOT / 'graph/graph-v2.json').read_bytes())
        graph, report = [json.loads((ROOT / f'graph/edits/codex-graph-2-{key}.json').read_bytes())
                         for key in ('service', 'identification')]
        nodes = {node['id'] for entry in (base, graph, report) for node in entry['nodes']}
        edges = graph['edges'] + report['edges']
        names = {edge['id'] for edge in edges}
        self.assertEqual(len(names), len(edges))
        for edge in edges:
            self.assertIn(edge['src'], nodes)
            self.assertIn(edge['dst'], nodes)
            self.assertTrue(edge['sign'] and edge['magnitude'] and edge['regime'])
        paths = graph['graph_path']
        for _, _, row, _ in self.panel:
            self.assertIn(row['path'], paths)
        for path in paths.values():
            self.assertTrue(set(path) <= names | paths.keys() | {'divide_by:queue'})
        audit_data = json.loads((OUT / 'identification.json').read_bytes())
        for key, details in audit_data['contrasts'].items():
            self.assertAlmostEqual(details['measured_pct'], report['measured_delta'][key])
            prior = audit_data['pre_measurement']['rdna_pct' if key in IDENTIFY else 'cdna_pct']
            self.assertAlmostEqual(prior[key], report['predicted_delta'][key])

    def test_scores_and_no_enable(self):
        summary = list(scores(self.panel))
        self.assertEqual((OUT / 'scores.csv').read_text(), table(summary))
        observations = list(audit(self.panel))
        self.assertEqual((OUT / 'scored.csv').read_text(), table(observations))
        self.assertFalse(any(item['release_eligible'] for item in observations))
        self.assertEqual(sum(item['proof'] == 'legacy-heuristic' for item in observations), 81)
        split = [row for row in summary if row['label'] == 'split' and row['model'] == 'identified']
        self.assertEqual((split[0]['n'], split[0]['groups'], split[0]['better']), (12, 2, 12))
        first = self.panel[0][1]
        control = paired([first], [0])
        self.assertIsNone(control['rho'])
        self.assertIsNone(control['drop_one_min_gap'])
        self.assertEqual(control['log_gap'], 0)

    def test_recovery_is_not_the_same_contrast(self):
        record = split_content(self.panel)
        self.assertEqual(record, (ROOT / 'graph/edits/codex-graph-2-split.json').read_text())
        options = json.loads(record)['contrasts']
        self.assertEqual(len(options), 12)
        for option in options:
            self.assertGreater(option['measured_delta'], 0)
            if option['gsu'] == 4:
                self.assertLess(option['measured_vs_clamp'], 0)
                self.assertGreater(option['predicted_vs_clamp'], 0)

    def test_structurally_zero_clamp(self):
        counts, proofs = diagnose(self.panel)
        self.assertEqual(table(counts), (OUT / 'exposure.csv').read_text())
        self.assertEqual(table(proofs), (OUT / 'split-bounds.csv').read_text())
        self.assertEqual(len(proofs), 3)
        for proof in proofs:
            cell = self.panel[proof['scored_line'] - 2][0].geometry
            self.assertEqual(certificate(cell, 'clamp'), 'always-overlap')
            self.assertGreaterEqual(proof['min_pct'], 10)
            self.assertLess(proof['measured_vs_clamp_pct'], -32)
            self.assertAlmostEqual(proof['min_pct'], 100 * proof['extra'])
        with self.assertRaises(ValueError):
            split_floor(IDENTIFY['collision'][0], 'b4')

    def test_comparison_frame(self):
        pairs = roster()
        self.assertEqual((OUT / 'common-roster.csv').read_text(), table([row for row, _, _ in pairs]))
        self.assertEqual(sum(row['scope'] == 'legacy-heuristic' for row, _, _ in pairs), 3)
        self.assertEqual(sum(row['family'] == 'split' for row, _, _ in pairs), 12)
        canonical = dict(records(snapshot('graph/measurements.csv')))
        row, item, _ = next(triple for triple in pairs if triple[1].edit == 'b8rt')
        actual = canonical[row['canonical_line']]
        for patch in [dict(n='1'), dict(edit='add_node(USO,mode=1)'), dict(tags='strict'), dict(meas_pct='0')]:
            with self.assertRaises(ValueError):
                verify_split(dict(actual, **patch), item)
        row, item, _ = next(triple for triple in pairs if triple[1].edit == 'steal_increment')
        point = self.panel[row['scored_line'] - 2][0]
        actual = canonical[row['canonical_line']]
        for patch in [dict(base_edit=''), dict(valid='no'), dict(source=''), dict(solution='1'),
                      dict(exclude='retired'), dict(arch='gfx950'), dict(edit='add_node(StreamK)')]:
            with self.assertRaises(ValueError):
                verify_pair(dict(actual, **patch), item, point)

    def test_peer_publication(self):
        revision = peer_revision()
        encoded = (revision + '\n').encode()
        with mock.patch('codex_graph2_compare.PEER', '0' * 40), mock.patch('subprocess.check_output') as history:
            for commits in (b'', encoded * 2):
                history.return_value = commits
                with self.assertRaises(ValueError):
                    peer_revision()
            history.return_value = encoded
            self.assertEqual(peer_revision(), revision)
        data = peer_files(revision)
        data[PRICES] = data[PRICES].replace(b',memory,', b',compute,', 1)
        with mock.patch('codex_graph2_compare.git_blob', side_effect=lambda ref, name: data[name]):
            with self.assertRaisesRegex(ValueError, 'unpublished peer bytes'):
                peer_files(revision)

    def test_catalog_recovery(self):
        pairs = roster()
        catalog = json.loads(bound(CATALOG, CATALOG_SHA))
        recovery = recoveries(pairs, catalog)
        self.assertEqual((OUT / 'recovery.csv').read_text(), table(recovery))
        graph = json.loads((ROOT / 'graph/edits/codex-graph-2-transfer.json').read_bytes())
        self.assertEqual(recovery_errors(recovery), graph['recovery_pattern']['median_abs_log'])
        self.assertTrue(all(row['identified_pct'] > max(row['canonical_pct'], row['within_repeat_pct'])
                            for row in recovery))
        original = catalog['measured_recovery'][0]['pairs']
        for change in [dict(trigger_mid=original[1]['trigger_mid']), dict(compensation_mid=''),
                       dict(compensation_mid=original[1]['compensation_mid']), dict(solution='729'),
                       dict(paired_vs_trigger_pct=0), dict(recovery_vs_trigger_pct=1)]:
            damaged = deepcopy(catalog)
            damaged['measured_recovery'][0]['pairs'][0].update(change)
            with self.assertRaises(ValueError):
                recoveries(pairs, damaged)
        damaged = deepcopy(catalog)
        damaged['measured_recovery'][0]['compensation'] = 'optb_b2'
        with self.assertRaises(ValueError):
            recoveries(pairs, damaged)
        with self.assertRaises(ValueError):
            recoveries(pairs, dict(catalog, measured_recovery=catalog['measured_recovery'][:-1]))

    def test_peer_admission(self):
        data = peer_files(peer_revision())
        base = {row['mid']: row for _, row in records(snapshot('graph/measurements.csv'))}
        _, row = next(records(data[PRICES]))
        original = base[row['mid']]
        for patch in [dict(problem=''), dict(mid='other'), dict(family='other'), dict(kind='ws'),
                      dict(meas_pct='0'), dict(id_gated_anchored_abstain='1'), dict(noise_is_floor='0'),
                      dict(id_structure_pct='-100'), dict(id_anchored_pct='inf'), dict(id_gated_structure_pct='0')]:
            with self.assertRaises(ValueError):
                verify_price(dict(row, **patch), original)
        for before, after in [(b',8960,16,1536,', b',4352,16,16384,'), (b',15,15,PROV', b',14,15,PROV')]:
            self.assertIn(before, data[CELLS])
            with self.assertRaises(ValueError):
                verify_design(data[DESIGN], data[CELLS].replace(before, after, 1))

    def test_common_support(self):
        samples = list(comparisons(peer_revision()))
        summary = list(statistics(samples))
        self.assertEqual(table([row for row, *_ in samples]), (OUT / 'peer-rows.csv').read_text())
        self.assertEqual(table(summary), (OUT / 'peer-scores.csv').read_text())
        priced = [row for row, *_ in samples if row['panel'] == 'historical' and row['scope'] == 'indexed'
                  and not row['peer_abstain']]
        self.assertEqual(Counter(row['band'] for row in priced), dict(memory=177, compute=16, transition=13))
        self.assertEqual(sum(row['peer_gated_structure'] == 0 for row in priced), 66)
        self.assertEqual(sum(row['local_prediction'] == 0 for row in priced), 94)
        for section, family, expected in [('indexed', 'all', 330), ('historical', 'all', 333),
                                          ('option-B', 'split', 12), ('indexed-stream', 'g=1', 40)]:
            group = [row for row in summary if row['panel'] == section and row['family'] == family]
            self.assertEqual(len(group), 7)
            self.assertEqual({row['n'] for row in group}, {expected})
            self.assertEqual(len({row['zero'] for row in group}), 1)
            for row in group:
                self.assertEqual(row['local_better'] + row['local_tied'] + row['local_worse'], expected)
                if row['abstained']:
                    self.assertIsNone(row['rho'])


if __name__ == '__main__':
    unittest.main()
