"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_registration. Exposed fixtures only."""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import forecast, heldout, pilot_score, registration, supply, w2, w2_replay, wire
from graph_origami.evidence import parse, sha, verified
from perfwave9.panel import compact


class RegistrationTest(unittest.TestCase):
    def setUp(self):
        plan, cases, proofs = w2.inputs()
        self.selected = [dict(case, index=case['solution_index'],
                              problem=supply.problem_key((case['M'], case['N'], 1, case['K'])))
                         for case in cases.values()]
        self.roster = {case['id']: case for case in self.selected}
        self.proofs = {case['index']: proofs[case['id']] for case in self.selected}
        self.jobs = plan['jobs']
        self.digest = sha(compact(plan['jobs']))

    def check(self, rows):
        return registration.commands(rows, self.roster, self.proofs, self.digest)

    def test_rebuild_commands_only_in_registration_order(self):
        self.assertEqual(sha(compact(self.check(self.selected))), self.digest)
        with self.assertRaisesRegex(ValueError, 'order'):
            self.check(self.selected[::-1])
        with self.assertRaisesRegex(ValueError, '96'):
            registration.bind(self.selected, self.digest)

    def test_linux_gate_only_device_and_diagnostic_change(self):
        row = parse(verified(pilot_score.FILES['gate'], w2_replay.LOCAL_GATE))['records'][0]
        device = dict(arch='gfx1201', gpu='AMD Radeon RX 9070 XT', wgp=32,
                      runtime=70125424, driver=70125424, clock_khz=2400000)
        case = self.roster[row['id']]
        proof = self.proofs[case['index']]
        stdout, transcript = w2_replay.transcript(case, proof, row, device)
        self.assertEqual(stdout, '7e1017f4efb99e699485874b790a0c439f750c7dbc040516120caa89e292bd7a')
        self.assertEqual(transcript, '9e0f52d97887a0626f82d53a8ca1826576ea018ef7d23477561d19c6f60f7334')
        with self.assertRaises(ValueError):
            w2_replay.transcript(case, proof, dict(row, identity='changed'), device)

    def test_different_image_or_noncommand_field(self):
        case = self.selected[0]
        for changed in (dict(case, starts=True), dict(case, logic_index=-1), dict(case, id='unknown')):
            with self.assertRaisesRegex(ValueError, 'incumbent'):
                self.check([changed, *self.selected[1:]])
        index = case['index']
        self.proofs[index] = dict(self.proofs[index], image='0' * 64)
        with self.assertRaisesRegex(ValueError, 'job list'):
            self.check(self.selected)

    def test_marker_and_saved_pair_are_not_positive_scratch(self):
        decoded = {352: ('sample', 's[2:3], s[14:20]', b''), 716: ('sample', 's[22:23], s11', b'')}
        registration.check_saves(decoded)
        for operands in ('s[20:23]', 's11', 's22', 's23'):
            with self.assertRaisesRegex(ValueError, 'SGPRs'):
                registration.check_saves({**decoded, 704: ('sample', operands, b'')})

    def test_duplicates_on_every_axis(self):
        first, second, *others = self.selected
        for key in ('id', *supply.AXES, 'problem'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'duplicate W ' + key):
                self.check([first, dict(second, **{key: first[key]}), *others])

    def test_precommitted_order_skips_conflicting_problems(self):
        order = [self.roster[key] for key in ('s000', 's003', 's001', 's002')]
        registration.replay_draw(order, self.roster)
        with self.assertRaisesRegex(ValueError, 'E46'):
            registration.replay_draw(self.selected, self.roster)
        order[1]['problem'] = order[0]['problem']
        registration.replay_draw([order[0], *order[2:]], self.roster)
        with self.assertRaisesRegex(ValueError, 'E46'):
            registration.replay_draw(order, self.roster)

    def test_e46_seeds_and_cross_file_hashes(self):
        rows = [dict(id=index) for index in range(96)]
        jobs = [dict(id=index, image='proof') for index in range(96)]
        frame = dict(rows=rows, seed=1201120, primary=dict(forecast.PRIMARY, seed=11020), cohort='W',
                     schema='eval11/W/1', wire_seed=11008, contrasts=list(wire.PAIRS),
                     forecasts={'codex-cpu11': 'all'}, replicate=list(range(96)),
                     jobs_sha256=sha(compact(jobs)), cases_sha256=sha(compact(rows)))
        heldout.check_plan(frame, jobs)
        for change in (dict(seed=11008), dict(primary=forecast.PRIMARY), dict(cohort='GF'), dict(rows=rows[::-1]),
                       dict(jobs_sha256='other'), dict(rows=rows[:-1]), dict(primary=dict(frame['primary'], draws=1)),
                       dict(replicate=list(range(95))), dict(contrasts=['B/N']), dict(wire_seed=11020)):
            with self.assertRaises(ValueError):
                heldout.check_plan(dict(frame, **change), jobs)
        with self.assertRaisesRegex(ValueError, 'commands'):
            heldout.check_plan(dict(frame, jobs_sha256=sha(compact(jobs[::-1]))), jobs[::-1])
        with patch.object(heldout, 'git', return_value=''), self.assertRaisesRegex(ValueError, 'not disclosed'):
            heldout.clearance()

    def test_forecast_id_map_and_all_comparators(self):
        rows = list(map(parse, verified(forecast.PRICES, w2.FREEZE).splitlines()))
        with patch.object(forecast, 'forecasts', return_value=rows):
            result = heldout.prices(self.selected, self.jobs, self.proofs)
            self.assertEqual(list(result), list(self.roster))
            with self.assertRaisesRegex(ValueError, 'binding'):
                heldout.prices(self.selected, self.jobs[::-1], self.proofs)
            del rows[0]['contrasts']['B/N']['log_ratio']['issue']
            with self.assertRaisesRegex(ValueError, 'comparator'):
                heldout.prices(self.selected, self.jobs, self.proofs)
