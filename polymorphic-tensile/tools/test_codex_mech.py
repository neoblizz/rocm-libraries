#!/usr/bin/env python3
"""Usage: python3 tools/test_codex_mech.py -v. No device, no optimizer."""

from copy import deepcopy
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

import numpy as np

from codex_mech import (LOCAL, PRIOR, SKINNY, WHOLE, Services, Tile, split_ratio, split_terms,
                        stream_ratio, stream_terms)
from codex_mech_graph import OUT, admitted_work, overlay, prior, validate
from codex_mech_local import read as local_read, sha
from codex_mech_id import contrast, estimate, exposure, gates
from codex_mech_remote import encode
from codex_mech_guard import read as remote_read
from codex_mech_receipts import receipts
from codex_mech_replay import index, number, parse, pinned
from codex_mech_panel import build, stream_panel
from codex_mech_forecast import FROZEN, document, forecast
from codex_mech_score import joined, loss, measured, paired, panels, summarize
from codex_mech_bounds import guard, limits, ratio_interval
from codex_mech_sensitivity import diagnose
import codex_mech_bridge as bridge
import codex_mech_peer_sk as peer_sk
import codex_mech_cross_score as cross_sk
import codex_mech_fanin as fanin
import codex_mech_peer_split as peer_split
import codex_mech_cross_split as cross_split
import codex_mech_fill_score as fill_score


class Admission(unittest.TestCase):
    def test_archive_shape(self):
        for broken in [b'', b'key\n', b'key,key\n1,1\n', b'key\nvalue', b'key\n1,1\n', b'key\n1\n1\n']:
            with self.assertRaises(ValueError):
                index(parse(broken), 'key')
        for broken in (' nan', 'NaN', 'Infinity', '-1', '0', '1 '):
            with self.assertRaises(ValueError):
                number(broken)
        with self.assertRaisesRegex(ValueError, 'differs'):
            pinned('notes/codex-mech.md', '76fd1895a6e')

    def test_gate_receipts(self):
        local, remote = gates()
        self.assertEqual(local, (OUT / 'gate.txt').read_bytes())
        self.assertEqual(remote, (OUT / 'sk-gate.jsonl').read_bytes())

    def test_contradictory_hash(self):
        raw = (OUT / 'gate.txt').read_bytes()
        digests = {row.split()[3]: row.split()[-1] for row in raw.splitlines() if row.startswith(b'GATE ')}
        for original, corrupt in [(digests[b'rows'], digests[b'exact']),
                                  (digests[b'cols'], sha(bytes(2 * LOCAL.rows * LOCAL.cols)).encode())]:
            self.assertEqual(raw.count(original), 2)
            with self.assertRaisesRegex(ValueError, 'digest contradicts'):
                local_read(raw.replace(original, corrupt))

    def test_local_faults(self):
        raw = (OUT / 'gate.txt').read_bytes()
        for original, broken in [(b'10424 ', b''), (b'10424 ', b'729 '), (b'366143595504560442 ', b''),
                                 (b'366143595504560442 ', b'1 '), (b'1 1 16 ', b'1 2 16 '),
                                 (b'2 2 32 ', b'2 2 16 '), (b'196608 0 ', b'196608 1 '),
                                 (b'PostGSU2', b'PostGSU4'), (b'IDLE dxg 0', b'IDLE dxg 1')]:
            self.assertIn(original, raw)
            with self.assertRaises(ValueError):
                local_read(raw.replace(original, broken, 1))

    def test_remote_faults(self):
        raw = (OUT / 'sk-gate.jsonl').read_bytes()
        for original, broken in [(b'Solution UID:', b'unknown:'), (b'0ubQaPmjDYJQ', b'0uR2vufj0wCw'),
                                 (b'Solution index:', b'unknown:'), (b'Solution index: 33', b'Solution index: 32'),
                                 (b'norm_error', b'bad_error'), (b'"rc":0', b'"rc":1'),
                                 (b'"rc":0', b'"rc":0,"rc":0'), (b'"rc":0', b'"rc":NaN'),
                                 (b'--verify_strict', b'--verify'), (b'"calls":2', b'"calls":1'),
                                 (b'"complete":true', b'"complete":1'), (b'StaticGrid', b'DynamicGrid')]:
            self.assertIn(original, raw)
            with self.assertRaises(ValueError):
                remote_read(raw.replace(original, broken, 1))
        lines = raw.splitlines(keepends=True)
        for position in range(15):
            item = json.loads(lines[-2])
            item['trace']['packet'][position] += 1
            with self.assertRaises(ValueError):
                remote_read(b''.join(lines[:-2]) + encode(item).encode() + b'\n' + lines[-1])
        for broken in [raw[:-1], b''.join(lines[:-2] + lines[-1:]), b''.join(lines[:2] + lines[1:])]:
            with self.assertRaises(ValueError):
                remote_read(broken)

    def test_identification_guards(self):
        blocks = [[[45, 55], [50, 50]]] * 7
        self.assertFalse(contrast(blocks)['null_ok'])
        self.assertEqual(estimate(dict.fromkeys('RWS', blocks))['parameters']['rdna_private'], PRIOR.rdna_private)
        for rejected in (blocks[:6], blocks[:6] + [[[1], [2, 3]]], [[[1, 2], [3, float('nan')]]] * 7):
            with self.assertRaises(ValueError):
                contrast(rejected)
        self.assertEqual(exposure([.4] * 7, True)['status'], 'identified')
        for values in [[None] * 7, [-1] * 7, [0] * 7, [.4] * 4 + [2.] * 3]:
            self.assertTrue(exposure(values, True)['status'].startswith('unidentified'))

    def test_timing_guards(self):
        result = receipts()
        self.assertFalse(result['identification']['peer_us']['identified'])
        self.assertEqual(result['parameters']['peer_us'], PRIOR.peer_us)
        for name, reader in [('', local_read), ('sk-', remote_read)]:
            suffix = 'jsonl' if name else 'txt'
            gate, timed = [(OUT / f'{name}{key}.{suffix}').read_bytes() for key in ('gate', 'measure')]
            lines = timed.splitlines(keepends=True)
            for damaged in [lines[:-3] + lines[-2:], lines[:-2] + lines[-3:], lines[:-1]]:
                with self.assertRaises(ValueError):
                    reader(b''.join(damaged), gate)
        for original, broken in [(b'"calls":544', b'"calls":543'), (b'"gate":"', b'"gate":"a'),
                                 (b'"W","inc",0,0', b'"W","inc",0,1'), (b'"driver":70226015', b'"driver":0')]:
            self.assertIn(original, timed)
            with self.assertRaises(ValueError):
                remote_read(timed.replace(original, broken, 1), gate)

    def test_supplemental_contract(self):
        gate, timed = [(OUT / f'sk-{key}.jsonl').read_bytes() for key in ('gate', 'measure')]
        for original, broken in [(b'"cu":304', b'"cu":304.0'), (b'gfx942:', b'gfx950:'),
                                 (b'Is supported 1', b'Is supported 0'), (b'count: 4', b'count: 1'),
                                 (b'GB/s,us', b'GB/s,us,norm_error')]:
            self.assertIn(original, timed)
            with self.assertRaises(ValueError):
                remote_read(timed.replace(original, broken, 1), gate)
        lines = timed.splitlines(keepends=True)
        for column in ('scaleA', 'scaleB', 'scaleC', 'scaleD', 'bias_vector', 'amaxD'):
            row = json.loads(lines[1])
            body = row['stdout'].splitlines()
            values = body[10].split(',')
            values[body[9][4:].split(',').index(column)] = '1'
            body[10] = ','.join(values)
            row['stdout'] = '\n'.join(body) + '\n'
            with self.assertRaisesRegex(ValueError, 'epilogue'):
                remote_read(lines[0] + encode(row).encode() + b'\n' + b''.join(lines[2:]), gate)


class Forecast(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = build()
        cls.plan = document(cls.panel)

    def test_reproduce_without_outcomes(self):
        self.assertEqual(json.loads(FROZEN.read_bytes()), self.plan)
        self.assertEqual(len(self.plan['predictions']), 67)
        self.assertEqual(sum(row['admitted'] for row in self.plan['predictions']), 43)
        params = Services(**self.plan['constants'])
        for row in self.plan['predictions']:
            self.assertIsNone(row['measured_pct'])
            self.assertEqual(forecast(self.panel.rows[row['key']], params), row)
            self.assertAlmostEqual(row['pred_pct'], sum(row['terms_pp'].values()))
            self.assertEqual(row['paths'], self.plan['routes'][row['route']]['edge_ids'])
            if row['regime']['stratum'] == 'full':
                self.assertEqual(row['pred_pct'], row['off_pct'])
            if not row['admitted']:
                self.assertIsNone(row['identity'])
                self.assertEqual(row['cohort'], 'label')

    def test_wrong_identity_or_packing(self):
        original = json.loads((OUT / 'replay.json').read_bytes())['stream']['cells']
        for field, value in [('inc_index', ''), ('sk3_index', '33'), ('inc_uid', ''), ('sk3_uid', '0u0'),
                             ('sk3_skTiles', '300'), ('sk3_reduction', 'queue'), ('admitted_slots', 23),
                             ('validated', False)]:
            damaged = deepcopy(original)
            damaged['101'][field] = value
            with self.assertRaises(ValueError):
                stream_panel(type(self.panel)(), damaged)

    def test_missing_source(self):
        with patch('codex_mech_panel.table', return_value=[]), self.assertRaises(ValueError):
            build()

    def test_geometry_counts(self):
        rows = self.plan['geometry']
        self.assertEqual(len(rows), 30)
        self.assertEqual(sum(row['admitted'] for row in rows), 21)
        self.assertEqual(sum(row['cuts'] for row in rows), 2994)
        self.assertEqual(sum(row['transfers'] for row in rows), 3146)
        self.assertEqual(sum(row['fix_bytes'] for row in rows), 667828224)

    def test_admission_split(self):
        rows = joined(self.plan, self.panel.outcomes)
        stats = panels(rows)
        for group, counts in [('SP', (12, 12, 4)), ('split', (15, 5, 4)), ('transfer-p3', (7, 7, 7)),
                              ('label-only-clamp', (12, 2, 1))]:
            self.assertEqual(tuple(stats[group][field] for field in ('contrasts', 'problems', 'kernels')), counts)
        result = measured(rows, self.plan, 'fixture')
        emitted = [row for group in result['edits'] for row in group['predictions']]
        self.assertEqual(len(emitted), 43)
        self.assertTrue(all(row['identity'] and row['admitted'] and 'catalogue_label_pct' not in row
                            for row in emitted))
        for group in result['edits']:
            for row in group['predictions']:
                for attr in ('edit', 'base_edit'):
                    self.assertEqual(row[attr], group[attr])
        broken = deepcopy(self.plan)
        broken['predictions'][0]['identity'] = None
        with self.assertRaises(ValueError):
            joined(broken, self.panel.outcomes)


class Statistics(unittest.TestCase):
    def test_vote_by_problem_and_paired_score(self):
        rows = [dict(key=str(pos), problem=key, kernel='A', losses=dict(model=value, zero=reference))
                for pos, (key, value, reference) in enumerate(
                    [('first', 0, 0)] * 4 + [('second', 0, 6), ('third', 4, 4)])]
        result = summarize(rows, ['model', 'zero'], ['zero'])
        self.assertEqual(result['scores'], dict(model=0, zero=4))
        self.assertEqual(result['against']['zero']['model']['delta'], -4)
        self.assertEqual(result['against']['zero']['model']['ci95'], [-6, 0])
        with self.assertRaises(ValueError):
            summarize(rows + rows[:1], ['model', 'zero'], ['zero'])
        sample = np.asarray([1., 5., 7.])
        self.assertEqual(paired(sample, sample)['ci95'], [0., 0.])
        self.assertEqual(paired(sample[:1], sample[1:2])['verdict'], 'one problem')

    def test_invalid_score(self):
        for value in (None, True, float('nan'), float('inf'), -100, -110):
            with self.assertRaises(ValueError):
                loss(value, 0)
        self.assertAlmostEqual(loss(100, 0), loss(-50, 0))


class Diagnostics(unittest.TestCase):
    def test_canonical_bridge(self):
        result = bridge.check()
        self.assertEqual(result['canonical_closures'], 43)
        self.assertEqual(len(result['p3_mid']), 7)
        self.assertEqual(len(result['changed_on_idle_cut']), 3)
        self.assertEqual(len(result['unpriced_after_partial_guard']), 17)

    def test_incomplete_path_or_relabelled_edit(self):
        graph = bridge.projection()
        row = bridge.scored()['stream/111/sk3/inc']
        with self.assertRaises(ValueError):
            bridge.closure(graph, dict(row, edit='add_node(StreamK,WA=queue)'))
        with self.assertRaises(ValueError):
            bridge.price(graph, dict(row, paths=[]), PRIOR)
        graph.v2['edges'] = [edge for edge in graph.v2['edges'] if edge['id'] != bridge.UNIT]
        with self.assertRaisesRegex(ValueError, 'invalid partial-service'):
            bridge.price(graph, row, PRIOR)

    def test_bridge_sealed_trials(self):
        graph = bridge.projection()
        rows = bridge.scored()
        params = Services(**json.loads(FROZEN.read_bytes())['constants'])
        for row in (rows['stream/111/sk3/inc'], rows['p3/11/sk3/inc'], next(iter(rows.values()))):
            self.assertEqual(bridge.price(graph, deepcopy(row), params), row['pred_pct'])
            for field in row['identity']:
                with self.assertRaisesRegex(ValueError, 'trial binding'):
                    damaged = deepcopy(row)
                    del damaged['identity'][field]
                    bridge.price(graph, damaged, params)
                with self.assertRaisesRegex(ValueError, 'trial binding'):
                    bridge.price(graph, dict(row, identity=dict(row['identity'], **{field: 'wrong'})), params)
            with self.assertRaisesRegex(ValueError, 'service parameters'):
                bridge.price(graph, row, PRIOR)

    def test_bridge_sealed_edges(self):
        view = bridge.projection()
        params = Services(**json.loads(FROZEN.read_bytes())['constants'])
        row = bridge.scored()['stream/111/sk3/inc']
        edge = next(item for item in view.v2['edges'] if item['id'] == bridge.UNIT)
        for field, damaged in [('magnitude', {'form': 'unpriced', 'params': []}), ('sign', '-'),
                               ('dst', 'TIME'), ('src', 'StreamK'), ('regime', {'arch': 'gfx950'}),
                               ('kind', 'derivation')]:
            with patch.dict(edge, {field: damaged}), self.assertRaisesRegex(ValueError, 'changed graph'):
                bridge.price(view, row, params)
        self.assertEqual(bridge.price(view, row, params), row['pred_pct'])
        self.assertIsNone(bridge.price(bridge.projection(guard=True, cut=True), row, params))

    def test_fixed_frames(self):
        report = diagnose()['panels']
        self.assertEqual(report['split']['contrasts'], report['split-direct']['contrasts'])
        for panel, excluded in [('SP', 'stream/130/sk3/inc'), ('WC', 'stream/121/sk3/inc')]:
            self.assertEqual(set(report[panel]['keys']) - set(report[panel + '-both']['keys']), {excluded})
        self.assertEqual(len(report['SP']['without_kernel']), 4)
        self.assertGreater(report['SP']['gap_range'][0], 0)

    def test_halfspaces(self):
        self.assertEqual(ratio_interval((1, 1), (1, 0), 1.25, 1.5), [.25, .5])
        self.assertEqual(ratio_interval((2, -1), (1, 0), 1.25, 1.5), [.5, .75])
        self.assertIsNone(ratio_interval((1, 2), (1, 2), 1.1, 2))
        with self.assertRaises(ValueError):
            ratio_interval((1, 1), (1, -1), 0, 1)

    def test_guard_witnesses(self):
        result = guard(limits())
        self.assertEqual([row['cell'] for row in result['predictions']], ['116', '117'])
        self.assertEqual([row['cell'] for row in result['zero_cut_controls']], ['104'])
        for row in result['predictions']:
            case = row['consistency']
            self.assertLess(case['observed_pct'] + case['margin_pp'], case['min_pct_without_sk_charges'])
            self.assertTrue(0 < case['necessary_partial_ratio_cap'] < .5)
            self.assertIsNone(case['exposure_interval'])
        for edge in result['overlay']['edges']:
            self.assertEqual(edge['magnitude']['form'], 'unpriced')
            self.assertEqual(edge['confidence'], 'unrated')


class PeerDesign(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        design, cls.peer, cls.params = peer_sk.frozen()
        cls.cases = index(design['predictions'] + design['excluded'], 'cell')

    def test_schedule_counters(self):
        report = peer_sk.contrasts()
        actual = index(report['geometric_comparison'], 'cell')
        for key, result in [('201', (35, 37, 20)), ('202', (160, 183, 144)), ('206', (213, 235, 200))]:
            row = actual[key]
            self.assertEqual((row['peer_inside'], row['if_global'], row['if_per_tile']), result)
            self.assertNotIn('exact_cuts', row)
        for key, result in [('204', (176, 192, 786432)), ('205', (91, 104, 851968))]:
            row = actual[key]
            self.assertEqual((row['exact_cuts'], row['transfer_pairs'], row['bytes']), result)
            self.assertEqual((row['serial_peers'], row['extra_dispatch']), (0, 1))
        for key in ('207', '208', '209'):
            row = actual[key]
            self.assertEqual((row['peer_segments'], row['max_segments'], row['serial_peers']), (3, 2, 1))
        self.assertEqual(actual['210']['abstain'], 'validation not passed')
        self.assertEqual((len(report['historical']), report['panels']['SP']['problems']), (21, 12))

    def test_cross_binding(self):
        case = self.cases['203']
        for field in ('inc_index', 'inc_uid', 'sk3_index', 'sk3_uid', 'sk3_final', 'sk3_reduction'):
            with self.assertRaises(ValueError):
                peer_sk.check_cell(dict(case, identity=dict(case['identity'], **{field: 'bad'})), self.peer[203])
        with self.assertRaises(ValueError):
            peer_sk.check_cell(case, self.peer[205])
        for cell in (201, 210):
            with self.assertRaises(ValueError):
                peer_sk.comparison(self.cases[str(cell)], self.peer[cell], self.params, 20., 1., 2.)
        with patch.object(peer_sk, 'source', return_value=b'{}'), self.assertRaisesRegex(ValueError, 'freeze'):
            peer_sk.frozen()

    def test_anchor_replay(self):
        row = deepcopy(self.peer[203])
        tile = Tile(**self.cases['203']['tile'])
        peer_sk.replay_controls(tile, row, self.params)
        row['anchored_pct_at']['A']['2x_t_est_plus_t_fixed'] += .1
        with self.assertRaisesRegex(ValueError, 'anchor rule drift'):
            peer_sk.replay_controls(tile, row, self.params)

    def test_peer_slot_gates(self):
        plan = parse(cross_sk.source(cross_sk.PROBES, cross_sk.DESIGN))
        results = parse(cross_sk.read(cross_sk.CELLS))
        case, probe, row = self.cases['203'], plan[2], results[2]
        self.assertEqual(cross_sk.admit(case, probe, row), [.0383, .5254])
        for field in ('inc_index', 'inc_uid', 'sk3_index', 'sk3_uid', 'inc_valid', 'sk3_valid',
                      'probe_reduction', 'probe_skTiles', 'probe_skSplit', 'GSU_inc'):
            with self.assertRaises(ValueError):
                cross_sk.admit(case, dict(probe, **{field: ''}), row)
        for field, bad in [('retained', '0'), ('n_timings', '23'), ('n_expected', '12'), ('meas_pct', 'NaN'),
                           ('base_us', '0'), ('min_pct', '-100'), ('sk_null_pct', '-.1'), ('prov', ''),
                           ('sk3_uid', 'bad'), ('why', 'failed'), ('run', 'time2')]:
            with self.assertRaises(ValueError):
                cross_sk.admit(case, probe, dict(row, **{field: bad}))
        with patch.object(cross_sk, 'source', return_value=b'incomplete'), self.assertRaisesRegex(ValueError, 'hash'):
            cross_sk.read(cross_sk.CELLS)

    def test_external_projection(self):
        report = cross_sk.run(False)
        self.assertEqual(report['peer_E']['E']['matched_p3'], [])
        self.assertEqual(report['peer_E']['E_minus_K12']['rows'], 301)
        self.assertEqual(set(report['excluded']), {'201', '202', '206', '210'})
        self.assertEqual(report['both_clean_panels'], 'identical')
        self.assertEqual(report['panels']['SP']['problems'], 6)
        for method in ('A', 'B', 'zero'):
            self.assertEqual(report['panels']['SP']['against'][method]['ours']['verdict'], 'unresolved')
            self.assertEqual(report['panels']['S']['against'][method]['ours']['verdict'], 'win')
        for row in report['edits'][0]['predictions']:
            self.assertAlmostEqual(row['pred_anchored_pct'], sum(row['terms_pp'].values()))
        params = Services(**report['constants'])
        with self.assertRaisesRegex(ValueError, 'unfrozen price'):
            cross_sk.price(dict(self.cases['203'], slope=.5), self.peer[203], self.params, params, 50., 0.)
        with self.assertRaisesRegex(ValueError, 'admitted'):
            cross_sk.price(self.cases['210'], self.peer[210], self.params, params, 50., 0.)

    def test_passpass_replacement_support(self):
        newer = '048df86e66420c808771f5db32f53c992c7b45af'
        raw = cross_sk.source('graph/eval/graph-mag2-sk-e-predictions-passpass.csv', newer)
        self.assertEqual(cross_sk.digest(raw), '157638f5ef3cca9dbad82fcff11484d6ac0910ce8e5e66f4b9c962df82f9544f')
        updated = index(parse(raw), 'mid')
        prior = index(parse(cross_sk.read(cross_sk.RANKS)), 'mid')
        self.assertEqual(list(updated), list(prior))
        for key in updated:
            for field in ('arch', 'case', 'family', 'kind', 'wqs', 'problem', 'solution', 'macro_key', 'base_us'):
                self.assertEqual(updated[key][field], prior[key][field])
        support = cross_sk.intersection()
        self.assertEqual(len(updated.keys() - set(support['K12'])), 48)
        self.assertFalse(updated.keys() & set(support['p3_mids']))


class PeerFill(unittest.TestCase):
    def test_uplift_and_reference(self):
        report = peer_split.contrast()
        rows = report['contrasts']
        self.assertEqual([report[key]['matches'] for key in ('M1', 'M2')], [0, 0])
        self.assertEqual((len(rows), sum(row['stratum'] == 'under' for row in rows)), (33, 18))
        self.assertEqual(sum(row['gap_pp'] != 0 and row['predictions']['ours'] * row['predictions']['fill_wgp'] < 0
                             for row in rows), 6)
        for row in rows:
            if row['stratum'] == 'full':
                for key in ('ours_fill_pp', 'peer_fill_pp'):
                    self.assertAlmostEqual(row[key], 0.)
        for values in report['historical_under'].values():
            self.assertNotEqual(values['through_reference_pp'], 0.)
            self.assertAlmostEqual(values['full_effect_pp'], values['held_denominator_pp'] +
                                   values['through_reference_pp'])

    def test_identity_and_path(self):
        ours, theirs = peer_split.frozen()
        record = ours['predictions'][0]
        cell = theirs['cells'][0]
        shape, probe = [cross_split.roster(path)[record['cell']] for path in (cross_split.SET, cross_split.PROBES)]
        for field, value in [('pin', '10424'), ('uid', ''), ('s2_post', ''), ('s4_triple', '0/1/0'),
                             ('s8_iarg', '4'), ('uso1_grid', '0'), ('s8_norm_error', 'NaN'), ('admitted', '0')]:
            with self.assertRaises(ValueError):
                cross_split.geometry_check(shape, dict(probe, **{field: value}))
        for field, value in [('pin', 0), ('resident', 1), ('base_grid', 3), ('wg_waves', 7)]:
            with self.assertRaises(ValueError):
                peer_split.compare(record, probe, dict(cell, **{field: value}))
        corrupt = deepcopy(cell)
        corrupt['paths']['s2'][0]['dlog'] += .0001
        with self.assertRaisesRegex(ValueError, 'unreconciled'):
            peer_split.compare(record, probe, corrupt)
        with self.assertRaisesRegex(ValueError, 'overlap'):
            peer_split.disjoint([dict(probe, MT0='96', MT1='128', DU='64')])
        with patch.object(cross_split, 'source', return_value=b'x'), self.assertRaisesRegex(ValueError, 'design'):
            cross_split.roster(cross_split.PROBES)

    def test_split_timing_ledger(self):
        raw = fill_score.read(fill_score.CELLS)
        lines = raw.splitlines(keepends=True)
        self.assertEqual(len(lines), 45)
        columns = lines[0].decode().strip().split(',')
        candidates, _ = fill_score.ledger(raw)
        pos = next(position for position, row in enumerate(candidates.values(), 1) if row['retained'] == '1')
        for broken in [raw[:-1], b''.join(lines[:-1]), b''.join(lines + lines[-1:])]:
            with self.assertRaisesRegex(ValueError, 'hash'):
                fill_score.ledger(broken)
            with patch.dict(fill_score.PINS, {fill_score.CELLS: fill_score.digest(broken)}), self.assertRaises(ValueError):
                fill_score.ledger(broken)
        for field, value in [('G', '0'), ('why', 'bad'), ('retained', '0'), ('M', '1'), ('cell_id', ''),
                             ('prov', ''), ('t_arm_us', '0'), ('t_rep0', '0'), ('d_rep2', 'NaN'),
                             ('reps_used', '0 1 2'), ('null_med_pct', '5'), ('mad_pct', '-1'), ('max_cv', 'nan')]:
            fields = lines[pos].rstrip(b'\n').split(b',')
            fields[columns.index(field)] = value.encode()
            broken = b''.join(lines[:pos] + [b','.join(fields) + b'\n'] + lines[pos+1:])
            with patch.dict(fill_score.PINS, {fill_score.CELLS: fill_score.digest(broken)}), self.assertRaises(ValueError):
                fill_score.ledger(broken)
        for name in (fill_score.CELLS, fill_score.MANIFEST):
            with patch.object(fill_score, 'source', return_value=b'bad'), self.assertRaisesRegex(ValueError, 'evidence'):
                fill_score.read(name)

    def test_split_comparison(self):
        evidence, report = fill_score.run(False)
        view = bridge.projection()
        routes = {edge['id'] for edge in view.v2['edges']}
        frame = report['panels']['all']
        self.assertEqual((frame['problems'], frame['kernels']), (8, 6))
        self.assertEqual(frame['problems'] + len(evidence['rejected']), 11)
        self.assertEqual(frame['contrasts'], 3 * frame['problems'])
        self.assertEqual(frame['keys'], report['directly_paired']['all']['keys'])
        self.assertEqual(report['panels']['under']['against']['off']['ours']['verdict'], 'win')
        self.assertEqual(frame['against']['fill_wgp']['ours']['verdict'], 'unresolved')
        robustness = report['post_hoc_dependence']
        self.assertLess(frame['against']['zero']['ours']['delta'], 0)
        self.assertGreater(robustness['all']['paired_vs_zero']['delta'], 0)
        self.assertEqual(set(robustness['under']['gap_omit_kernel']), {'10591', '10638'})
        self.assertLess(max(robustness['under']['gap_omit_problem'].values()), 0.)
        for edit in evidence['edits']:
            self.assertEqual(edit['n'], frame['problems'])
            self.assertTrue(set(edit['edge_ids'] + edit['base_edge_ids']) <= routes)
            self.assertIn(bridge.IDLE, edit['edge_ids'])
            for row in edit['predictions']:
                bridge.closure(view, dict(row, route='split', arch='gfx1201', reference='clamp'))
                self.assertEqual((row['edit'], row['base_edit']), (edit['edit'], edit['base_edit']))
                self.assertAlmostEqual(row['pred_structure_pct'], sum(row['terms_pp'].values()))
                self.assertEqual(len(row['paired_repeats_pct']), 4)
                if row['stratum'] == 'full':
                    for model, cut in [('fill_wgp', 'wgp_cut'), ('ours', 'off')]:
                        self.assertEqual(row['predictions'][model], row['predictions'][cut])

    def test_common_exposure_cannot_reverse_order(self):
        evidence, _ = fill_score.run(False)
        result = evidence['order_witness']
        low, high = result['predicted_pp_range']
        self.assertTrue(0 < low < result['fixed_pp'] < high)
        self.assertLess(max(result['paired_pp'], result['plus_two_floors_pp']), 0)
        self.assertAlmostEqual(result['fixed_pp'], high / (1 + 3 * evidence['constants']['rdna_private']))
        damaged = deepcopy(evidence['edits'][0]['predictions'])
        next(row for row in damaged if row['mid'] in result['mids'])['identity']['uid'] = ''
        with self.assertRaisesRegex(ValueError, 'same-pin'):
            fill_score.order_witness(cross_split.project(), damaged)


class StaticFanIn(unittest.TestCase):
    def test_schedule_to_price(self):
        report = fanin.proposal()
        edit, = report['edits']
        self.assertEqual(edit['n'], 14)
        self.assertEqual(len(set(edit['edge_ids'])), len(edit['edge_ids']))
        for row in edit['predictions']:
            self.assertEqual((row['edit'], row['base_edit']), (edit['edit'], edit['base_edit']))
            self.assertAlmostEqual(row['pred_anchored_pct'], 100 * sum(row['terms_us'].values()) /
                                   row['regime']['anchor_us'])
            for term in row['terms_us']:
                self.assertIn(f'perf:{term}->TIME', edit['edge_ids'])
        self.assertEqual(report['phase2_control']['S']['against']['phase2']['ours']['verdict'], 'unresolved')

    def test_closed_form_gate(self):
        view = fanin.graph()
        regime = dict(fanin.SCOPE, grid=304, packed=152, factor=1, reduction='tree', anchor_us=80.,
                      workspace_bytes=304 * SKINNY.partial)
        schedule, terms, _ = fanin.price(view, SKINNY, regime, PRIOR)
        self.assertEqual((schedule['rounds'], schedule['transfers']), (1, 152))
        self.assertEqual(terms['SERIAL_HANDOFF'], PRIOR.peer_us)
        parallel = dict(regime, reduction='parallel(DP)', factor=2, packed=2)
        schedule, terms, _ = fanin.price(view, SKINNY, parallel, PRIOR)
        self.assertEqual((schedule['rounds'], schedule['transfers']), (0, 304))
        self.assertEqual(terms['SERIAL_HANDOFF'], PRIOR.dispatch_us)
        uneven = replace(SKINNY, depth=SKINNY.depth + SKINNY.step)
        with self.assertRaisesRegex(ValueError, 'uneven'):
            fanin.price(view, uneven, regime, PRIOR)
        self.assertEqual(fanin.price(view, uneven, parallel, PRIOR)[0]['raw'], 137)
        for field, wrong in [('WA', 'queue'), ('batch', 2), ('USO', 1), ('SKFTR', 1), ('GSU_inc', 2),
                             ('grid', 303), ('grid', 456), ('factor', True), ('reduction', 'parallel(DP)'),
                             ('workspace_bytes', 0), ('granularity', 4), ('anchor_us', float('nan'))]:
            with self.assertRaises(ValueError):
                fanin.price(view, SKINNY, dict(regime, **{field: wrong}), PRIOR)
        edge = next(edge for edge in view.v2['edges'] if edge['id'] == 'perf:SERIAL_HANDOFF->TIME')
        edge['magnitude']['form'] = 'unpriced'
        with self.assertRaisesRegex(ValueError, 'unpriced'):
            fanin.price(view, SKINNY, parallel, PRIOR)
        view.v2['edges'].remove(edge)
        with self.assertRaisesRegex(ValueError, 'unpriced'):
            fanin.price(view, SKINNY, regime, PRIOR)


class Structure(unittest.TestCase):
    def test_zero_private_and_saturated(self):
        base, edit = (split_terms(LOCAL, 2, parts) for parts in (1, 2))
        self.assertEqual([base['pairs'], edit['pairs']], [1, 1])
        self.assertEqual([base['shortfall'], edit['shortfall']], [3, 1])
        inactive = Services(rdna_private=0)
        self.assertLess(split_ratio(base, edit), 1)
        self.assertGreater(split_ratio(base, edit, inactive), 1)
        for rows in (64 * 96, 65 * 96):
            full = replace(LOCAL, rows=rows)
            base, edit = (split_terms(full, 2, parts) for parts in (1, 2))
            self.assertEqual(split_ratio(base, edit), split_ratio(base, edit, inactive))

    def test_period(self):
        for depth, factor in [(64, 8), (192, 8), (256, 2)]:
            cell = replace(LOCAL, rows=64 * 96, depth=12288, step=depth)
            self.assertEqual(split_terms(cell, 2, factor // 2)['replay'], 0)
            self.assertGreater(split_terms(cell, 2, factor)['replay'], 0)
            self.assertEqual(split_terms(cell, 2, factor, True)['replay'], 0)

    def test_fragment_counts_by_iteration(self):
        for total, steps, grid, sk_tiles in [(416, 48, 277, 416), (714, 16, 286, 428),
                                            (5, 13, 12, 5), (304, 12, 304, 304), (6, 1, 3, 3)]:
            tile = Tile(total, 1, steps, 1, 1, 1, 1, 1)
            work = stream_terms(tile, grid, sk_tiles, 1, 'tree')
            groups, extras = divmod(sk_tiles * steps, grid)
            units = iter(range(sk_tiles * steps))
            workers = [{next(units) // steps for _ in range(groups + (worker < extras))}
                       for worker in range(grid)]
            self.assertEqual(work['segments'], total - sk_tiles + sum(map(len, workers)))
            self.assertEqual(work['peak_segments'], (total - sk_tiles) // grid + max(map(len, workers)))
            self.assertEqual(work['cuts'], sum(map(len, workers)) - sk_tiles)
            self.assertEqual(work['rounds'], max(sum(index in owned for owned in workers) - 1
                                                  for index in range(sk_tiles)))
            self.assertGreaterEqual(work['longest'], work['avg_sk'] - 1e-12)
            if total == 416:
                self.assertEqual(work['cuts'], 150)

    def test_owner_wait(self):
        cell = Tile(1, 1, 12, 1, 1, 1, 2, 2)
        work = stream_terms(cell, 4, 1, 1, 'tree')
        self.assertEqual(work['longest'], 3 + 1 + 3)
        self.assertEqual(work['fix_bytes'], 24)
        self.assertEqual(work['rounds'], 3)

    def test_parallel_transfer_not_cut(self):
        cell = Tile(19, 1, 236, 1, 1, 1, 2, 2)
        work = stream_terms(cell, 304, 16, 16, 'parallel(DP)')
        self.assertEqual(work['cuts'], 285)
        self.assertEqual(work['fix_bytes'], 304 * 8)
        self.assertEqual((work['raw'], work['rounds'], work['longest']), (15, 0, 32))

    def test_whole_and_skinny(self):
        work = stream_terms(WHOLE, 304, 304, 1, 'tree')
        self.assertEqual((work['cuts'], work['rounds']), (0, 0))
        self.assertEqual(stream_ratio(work, 60), 1)
        work = stream_terms(SKINNY, 304, 152, 1, 'tree')
        self.assertEqual(work['rounds'], 1)
        self.assertLess(stream_ratio(work, 60, Services(cdna_private=1)), stream_ratio(work, 60))
        self.assertGreater(stream_ratio(work, 60, Services(cdna_private=0)), 1)

    def test_invalid_path(self):
        for args in [(304, 152, 1, 'queue'), (304, 151, 1, 'tree'), (304, 1, 1, 'parallel(DP)'),
                     (304, 152, 2, 'tree'), (305, 152, 1, 'tree'), (False, 152, 1, 'tree')]:
            with self.assertRaises(ValueError):
                stream_terms(SKINNY, *args)
        for value in (0, PRIOR.dispatch_us, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                stream_ratio({}, value)

    def test_ambiguous_extra_iters(self):
        cell = Tile(2, 1, 5, 1, 1, 1, 1, 1)
        self.assertEqual(stream_terms(cell, 4, 2, 1, 'tree')['cuts'], 3)
        with self.assertRaisesRegex(ValueError, 'ambiguous'):
            admitted_work(cell, 4, 2, 1, 'tree')
        self.assertEqual(admitted_work(replace(cell, depth=6), 4, 2, 1, 'tree')['cuts'], 2)
        self.assertEqual(admitted_work(cell, 4, 2, 2, 'parallel(DP)')['transfers'], 4)

    def test_overlay_and_frozen_graph(self):
        graph = overlay()
        self.assertEqual(prior()['overlay'], graph)
        damaged = deepcopy(graph)
        damaged['edges'][0]['source'] = 'Unknown'
        with self.assertRaises(ValueError):
            validate(damaged)
        graph['edges'][1]['magnitude']['params'] = ['fitted_shape']
        with self.assertRaises(ValueError):
            validate(graph)


if __name__ == '__main__':
    unittest.main()
