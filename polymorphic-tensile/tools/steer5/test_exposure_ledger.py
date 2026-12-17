#!/usr/bin/env python3
"""Usage: python3 tools/steer5/test_exposure_ledger.py  (run from polymorphic-tensile/; needs graph/steer5/exposure-ledger.json)"""
import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'exposure_ledger.py')
LEDGER = os.path.join(HERE, '..', '..', 'graph', 'steer5', 'exposure-ledger.json')


def run(cands):
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
        json.dump(cands, f)
    r = subprocess.run([sys.executable, TOOL, 'check', f.name, '--ledger', LEDGER], capture_output=True, text=True)
    os.unlink(f.name)
    return r.returncode, r.stdout + r.stderr


class Ledger(unittest.TestCase):
    def test_known_exposed_keys_are_hard_violations(self):
        fresh = json.load(open(os.path.join(HERE, '..', '..', 'graph', 'origami', 'fresh.json')))
        struct = json.load(open(os.path.join(HERE, '..', '..', 'graph', 'codex-struct', 'panel.json')))
        uid = next(iter(fresh['kernels']))
        for cand in ({'arch': 'gfx1201', 'uid': uid},
                     {'arch': 'gfx1201', 'uid': struct['pins'][0]['uid']},   # decimal form
                     {'arch': 'gfx1201', 'index': struct['pins'][1]['index']},
                     {'problem': 'gfx1201|8192|2048|8192|1'},                # an E problem
                     {'arch': 'gfx942', 'uid': '0uR2vufj0wCw'}):             # ext counter incumbent
            code, out = run([cand])
            self.assertEqual(code, 1, out)
            self.assertIn('VIOLATION', out)

    def test_unseen_candidate_passes(self):
        code, out = run([{'arch': 'gfx942', 'uid': '0uZZZZZZZZZ1', 'problem': 'gfx942|12345|678|9101|1'}])
        self.assertEqual(code, 0, out)

    def test_fails_closed(self):
        self.assertEqual(run([{'id': 'no-identity'}])[0], 1)
        self.assertEqual(run([{'uid': 'not-a-uid'}])[0], 1)
        self.assertEqual(run([])[0], 1)


if __name__ == '__main__':
    unittest.main()
