"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_venue. D25d approval is not a price input."""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import venue
from cpu11.test_witness import binding
from graph_origami.evidence import encode, sha


class VenueTest(unittest.TestCase):
    def test_pin_device_not_observations(self):
        physical = binding()
        source = dict(binding=physical, adapter={'pin': 'reader'})
        result = dict(decision={'numerical_gate': True}, summary={'label': 'unpublished'})
        with patch.object(venue, 'trial', return_value=(source, {'receipt': 'unpublished'}, result, {})):
            bound = venue.authority()
            self.assertNotIn(b'unpublished', encode(bound))
            self.assertEqual(bound['binding_sha256'], sha(encode(physical)))
            self.assertEqual(bound['bus_sha256'], physical['devices']['0']['bus_sha256'])
            self.assertEqual(bound['ordinal'], '0')
            result['decision']['numerical_gate'] = False
            with self.assertRaisesRegex(ValueError, 'clearance'):
                venue.authority()
