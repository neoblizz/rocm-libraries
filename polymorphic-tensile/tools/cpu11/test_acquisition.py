"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_acquisition. Synthetic W schedules, no events."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import acquisition, heldout, venue, wire
from graph_origami.evidence import encode, sha


class AcquisitionTest(unittest.TestCase):
    def test_all_first_then_all_repeat_in_registered_order(self):
        ids = list(range(96))
        expected = [(phase, number) for phase in ('first', 'repeat') for number in ('01', '02', '03', '04')]
        batches = list(acquisition.chunks(ids, 'timed'))
        self.assertEqual([tuple(command[-2:]) for _, command, _ in batches], expected)
        self.assertEqual([key for _, _, batch in batches for key in batch], ids * 2)
        for wrong in (ids[:-1], ids[:-1] + ids[:1], ids + [96]):
            with self.assertRaisesRegex(ValueError, 'population'):
                list(acquisition.chunks(wrong, 'gate'))

    def test_no_alternate_venue_or_command(self):
        ids = list(range(96))
        plan = dict(replicate=ids, venue={'binding': 'only'})
        commands = {tag: argv for tag, argv, _ in acquisition.chunks(ids, 'gate')}
        packet = dict(commands=commands, cases=ids, qualification=plan['venue'], binding='only', ordinals=['0'],
                      kind='gate', registration=heldout.E88, jobs_sha256=heldout.JOBS, plan_sha256=heldout.PLAN,
                      deadline=venue.COMPLETION)
        acquisition.schedule(plan, packet, 'gate')
        for change in (dict(cases=ids[::-1]), dict(registration='preview'), dict(ordinals=['0', '1']),
                       dict(commands=dict(commands, retry=['gate'])), dict(jobs_sha256='changed'),
                       dict(binding='historical'), dict(deadline='tomorrow')):
            with self.assertRaises(ValueError):
                acquisition.schedule(plan, dict(packet, **change), 'gate')
        commands['wh-gate-01'] = commands['wh-gate-02']
        with self.assertRaisesRegex(ValueError, 'schedule'):
            acquisition.schedule(plan, packet, 'gate')

    def test_exact_owner_image_set(self):
        image = dict(native='original', sites=4, bytes=512)
        manifest = dict(images={'logic': dict(image, shadow='copy')})
        report = dict(images={'copy': image})
        jobs = [dict(image='copy')]
        self.assertEqual(acquisition.images(manifest, report, jobs), {'w-images/copy.hsaco': 'copy'})
        for changed in (dict(sites=3), dict(native='substitute'), dict(bytes=511)):
            with self.assertRaisesRegex(ValueError, 'images'):
                acquisition.images(manifest, dict(images={'copy': dict(image, **changed)}), jobs)
        with self.assertRaisesRegex(ValueError, 'images'):
            acquisition.images(manifest, report, [dict(image='original')])

    def test_evaluator_witness_not_a_release(self):
        case = dict(id='one', uid=1, index=7, code='body')
        plan = dict(rows=[case], replicate=['one'], venue='bound', primary='original')
        job = dict(id='one', image='copy')
        values = {pair: dict(total=0) for pair in wire.PAIRS}
        row = dict(case, image='copy', command_sha256=sha(encode(job)),
                   contrasts={pair: dict(log_ratio=number) for pair, number in values.items()})
        prediction = dict(ids=['one'], venue='bound', primary='original', rows={'one': row})
        observed = dict(methods=heldout.METHODS, timing_authorized=False, rows={'one': values})
        acquisition.match(plan, [job], prediction, observed)
        for change in (dict(rows={}), dict(timing_authorized=True), dict(methods=['total'])):
            with self.assertRaisesRegex(ValueError, 'witness'):
                acquisition.match(plan, [job], prediction, dict(observed, **change))
        with self.assertRaisesRegex(ValueError, 'unpaired'):
            acquisition.match(plan, [dict(job, argv=['different'])], prediction, observed)
