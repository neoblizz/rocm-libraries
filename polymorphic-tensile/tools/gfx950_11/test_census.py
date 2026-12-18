"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest gfx950_11.test_census"""

from copy import deepcopy
import unittest

from gfx950_11 import census, ga4, receipt
from graph_origami.evidence import parse


class Source(unittest.TestCase):
    def test_ga4_is_not_gsu(self):
        result = parse(ga4.OUTPUT.read_bytes())
        directories = result['by_directory'].values()
        for flag in ('GlobalSplitU=0', 'SupportUserGSU=False', 'StreamKAtomic=0'):
            self.assertEqual(sum(item['source_features'][flag] for item in directories), 85003)
        self.assertEqual(sum(item['solutions'].get('StreamK/Hybrid', 0) for item in directories), 72716)
        point = result['point_files'][ga4.FILE]
        self.assertIsNone(point['abi'])
        self.assertEqual(point['point_keys'], {'StreamK/Hybrid': 343})
        reserved = ga4.reserve()
        self.assertEqual(reserved, parse(ga4.RESERVED.read_bytes()))
        cases = [row for row in reserved['identities'] if row['control']]
        self.assertEqual([row['logic_index'] for row in cases], [37, 49])

    def test_regions_are_not_assignment_or_admission(self):
        state = dict(MacroTile0=64, MacroTile1=64, DepthU=128)
        self.assertEqual(ga4.geometry([512, 512, 1, 8192], state), 'parallel_region')
        self.assertEqual(ga4.geometry([513, 512, 1, 8192], state), 'tree_region')
        self.assertEqual(ga4.geometry([64, 64, 1, 1920], state), 'outside_small_grid')
        self.assertEqual(ga4.geometry([64, 64, 2, 8192], state), 'batch_or_degenerate')

    def test_directory_margins(self):
        result = parse(census.OUTPUT.read_bytes())
        self.assertEqual(len(result['files']), 763)
        self.assertEqual(sum(item['keys'] for item in result['files'].values()), 22945)
        self.assertEqual(result['all']['solution_modes']['GA4'], 85003)
        self.assertNotIn('GA3', result['all']['solution_modes'])
        self.assertNotIn('-1', result['all']['stored_gsu'])
        self.assertEqual(len(result['candidates']), 3)
        for name, item in result['by_directory'].items():
            self.assertEqual(item['supply']['compatible']['GA2/add'], 3 if name == 'gfx950/GridBased' else 0)
            self.assertEqual(sum(item['cuts'].values()), item['exact_keys'])

    def test_no_matching_by_basename(self):
        result = parse(census.OUTPUT.read_bytes())
        sample = result['candidates'][0]
        name, record, rows = census.inspect(census.BASE / sample['path'])
        self.assertEqual(record['abi'], 'x2g')
        self.assertEqual(len(rows), 3)
        self.assertEqual(record['cuts']['fixed_split_not_in_L'], 2)
        self.assertEqual(record['cuts']['batch_or_degenerate'], 1)
        self.assertEqual(name, sample['path'])
        self.assertEqual(len({row['uid'] for row in rows}), 3)

    def test_unknown_and_changed_splits(self):
        entry = b'\n- SolutionIndex: 0\n  MacroTile0: 32\n  MacroTile1: 64\n  _GlobalAccumulation: MultipleBuffer\n'
        _, modes, settings, states = census.index_solutions(entry, {'GlobalSplitU': 1})
        self.assertEqual((modes['GA2'], settings['1'], states[0][2]), (1, 1, 1))
        with self.assertRaisesRegex(ValueError, 'auto GSU'):
            census.index_solutions(entry, {'GlobalSplitU': -1})
        self.assertEqual(census.index_solutions(entry + entry, {'GlobalSplitU': 1})[3][0][0], 'ambiguous-index')

    def test_ocp_fp8_is_not_fnuz(self):
        problem = dict(DataType=15, DestDataType=7, TransposeA=True, TransposeB=False,
                       StridedBatched=True, UseBias=1, BiasSrc='D', Activation=True, ActivationType='hipblaslt_all',
                       UseScaleAB='Scalar', UseScaleAlphaVec=1, ComputeDataType=0)
        self.assertEqual(census.interface(problem, 'GridBased'), (None, 'input_or_output_type'))
        self.assertEqual(census.interface(dict(problem, DataType=11), 'GridBased')[0], 'x1')

    def test_allocation_binding(self):
        audit = parse(receipt.OUTPUT.read_bytes())
        fixed = audit['binding']
        self.assertTrue(audit['sku_unavailable'])
        self.assertFalse(audit['timing_admitted'])
        record = dict(fixed, agents=[dict(arch='gfx950', product=fixed['hip']['product'], cu=256, max_mhz=2400)],
                      cards={'0': dict(fixed, sku='N/A', sclk_mhz=99, mclk_mhz=2000)}, pci_id='0x75a3',
                      agent_chip='30115', idle=True, pci_match=True)
        self.assertEqual(receipt.identity(record), fixed)
        for change in ({'pci_match': False}, {'idle': False}, {'agent_chip': '30120'}, {'node_sha256': 'lost'}):
            with self.assertRaises(ValueError):
                receipt.identity(dict(record, **change))
        changed = deepcopy(record)
        changed['cards']['0']['compute_mode'] = 'CPX'
        with self.assertRaises(ValueError):
            receipt.identity(changed)
