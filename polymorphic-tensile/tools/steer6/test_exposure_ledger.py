#!/usr/bin/env python3
"""Usage: python3 tools/steer6/test_exposure_ledger.py  (from polymorphic-tensile/; uses the committed ledger 6)"""
import hashlib, json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PT = os.path.join(HERE, '..', '..')
TOOL = os.path.join(HERE, 'exposure_ledger.py')
LEDGER = os.path.join(PT, 'graph', 'steer6', 'exposure-ledger.json')
DIGEST = hashlib.sha256(open(LEDGER, 'rb').read()).hexdigest()
RELEASE = 'ab' * 32
SPLIT = '5ecb01fd1f70909cb81dbd74ced6631c74df19a6'


def split_plan():
    raw = subprocess.run(['git', 'show', f'{SPLIT}:polymorphic-tensile/graph/splitx/plan.json'],
                         capture_output=True, check=True).stdout
    return json.loads(raw)


def tmp(text):
    f = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False)
    f.write(text)
    f.close()
    return f.name


def run(cands, mode='lookup', ledger=LEDGER, digest=DIGEST, raw=None, release=RELEASE):
    path = tmp(raw if raw is not None else json.dumps(cands))
    cmd = [sys.executable, TOOL, mode, path, '--ledger', ledger, '--ledger-sha256', digest]
    if mode == 'admit':
        cmd += ['--release', release]
    r = subprocess.run(cmd, capture_output=True, text=True)
    os.unlink(path)
    return r.returncode, r.stdout + r.stderr


def complete(**kw):
    c = {'id': 'c0', 'arch': 'gfx942', 'uid': '0uZZZZZZZZZ1', 'index': 1, 'symbol': 'f' * 64, 'body': '0b' * 32,
         'macro': 'gfx942|f16|160|224|64', 'problem': 'gfx942|12345|678|9101|1', 'build': RELEASE}
    c.update(kw)
    return c


class Ledger(unittest.TestCase):
    def test_known_exposed_keys_are_hard_violations(self):
        fresh = json.loads(open(os.path.join(PT, "graph", "origami", "fresh.json")).read())
        struct = json.load(open(os.path.join(PT, 'graph', 'codex-struct', 'panel.json')))
        for cand in ({'arch': 'gfx1201', 'uid': next(iter(fresh['kernels']))},
                     {'arch': 'gfx1201', 'uid': struct['pins'][0]['uid']},      # decimal form
                     {'arch': 'gfx1201', 'index': struct['pins'][1]['index']},
                     {'problem': 'gfx1201|8192|2048|8192|1'},                   # an E problem
                     {'arch': 'gfx942', 'uid': '0uR2vufj0wCw'},                 # ext counter incumbent
                     {'arch': 'gfx942', 'problem': 'gfx942|2560|4864|1088|1'},   # graph-mag2 phase-2 Stream-K
                     {'arch': 'gfx942', 'uid': '0uR2w6NE65Fh'}):                 # timed P2 incumbent, cell 21
            code, out = run([cand])
            self.assertEqual(code, 1, (cand, out))
            self.assertIn('VIOLATION', out)

    def test_phase5_registrations_are_hard_including_aliases_and_bodies(self):
        a = json.load(open(os.path.join(PT, 'graph', 'origami', 'demand', 'panel.json')))
        rows = {r['uid'] for r in a['rows']}
        alias = next(al for k in a['kernels'].values() for al in k['aliases'] if al['uid'] not in rows)
        b = split_plan()
        b942 = next(r for r in b['rows'] if r['arch'] == 'gfx942')
        b1201 = next(r for r in b['rows'] if r['arch'] == 'gfx1201')
        body_a = next(iter(a['kernels'].values()))['abi']['text_sha256']
        body_b = b['panels']['gfx942']['kernels'][b942['uid']]['abi']['text_sha256']
        unpriced = '0uR2vpka0mDN'                                                # stock-refused, never timed
        self.assertIn(unpriced, rows)
        for cand in ({'arch': 'gfx942', 'uid': a['rows'][0]['uid']},
                     {'arch': 'gfx942', 'uid': unpriced},
                     {'arch': 'gfx942', 'uid': alias['uid']},                     # declared alias, not a row
                     {'arch': 'gfx942', 'symbol': alias['symbol']},
                     {'arch': 'gfx942', 'problem': a['rows'][1]['problem']},
                     {'arch': 'gfx942', 'uid': b942['uid']},
                     {'arch': 'gfx942', 'problem': b942['problem']},
                     {'arch': 'gfx1201', 'index': b1201['index']},
                     {'arch': 'gfx1201', 'symbol': b1201['symbol']}):
            code, out = run([cand])
            self.assertEqual(code, 1, (cand, out))
            self.assertIn('VIOLATION', out)
        for body in (body_a, body_b):                                            # alias under a new identity
            code, out = run([complete(body=body)], mode='admit')
            self.assertEqual(code, 1, out)
            self.assertIn('body:', out)

    def test_phase5_followups_are_hard_including_unacquired_rows_aliases_and_crosswalk(self):
        probe = json.load(open(os.path.join(PT, 'graph', 'origami', 'kstart', 'probe.json')))
        panel = json.load(open(os.path.join(PT, 'graph', 'origami', 'kstart', 'panel.json')))
        cross = json.load(open(os.path.join(PT, 'graph', 'splitx', 'aliases.json')))
        sched = [r for r in panel['rows'] if r['lane'] == 'scheduled']          # the 9 never acquired
        self.assertEqual(len(sched), 9)
        rows = {r['uid'] for r in panel['rows']}
        alias = next(al for k in panel['kernels'].values() for al in k['aliases'] if al['uid'] not in rows)
        g1201 = next(g for g in cross['panels']['gfx1201']['groups'].values() if len(g['aliases']) > 1)
        g942 = next(iter(cross['panels']['gfx942']['groups'].items()))
        coll = cross['panels']['gfx1201']['collisions'][0]
        for cand in ({'arch': 'gfx942', 'uid': probe['rows'][0]['uid']},
                     {'arch': 'gfx942', 'problem': probe['rows'][1]['problem']},
                     {'arch': 'gfx942', 'uid': sched[0]['uid']},
                     {'arch': 'gfx942', 'symbol': sched[1]['symbol']},
                     {'arch': 'gfx942', 'problem': sched[2]['problem']},
                     {'arch': 'gfx942', 'uid': alias['uid']},                     # release alias, not a row
                     {'arch': 'gfx942', 'symbol': alias['symbol']},
                     {'arch': 'gfx1201', 'index': g1201['aliases'][-1]['index']},  # B20 crosswalk alias
                     {'arch': 'gfx1201', 'uid': g1201['aliases'][-1]['uid']},
                     {'arch': 'gfx942', 'uid': g942[1]['aliases'][-1]['uid']},
                     {'arch': 'gfx1201', 'index': coll['index']},                  # B19 historical collision
                     {'arch': 'gfx1201', 'uid': coll['uid']}):
            code, out = run([cand])
            self.assertEqual(code, 1, (cand, out))
            self.assertIn('VIOLATION', out)
        for body in (sched[0]['body'], probe['rows'][0]['body'], g942[0]):       # body under a new identity
            code, out = run([complete(body=body)], mode='admit')
            self.assertEqual(code, 1, out)
            self.assertIn('body:', out)

    def test_ledger6_contains_ledger5(self):
        old = json.load(open(os.path.join(PT, 'graph', 'steer5', 'exposure-ledger.json')))
        new = json.load(open(LEDGER))
        for kind, vals in old['keys']['hard'].items():
            self.assertFalse(set(vals) - set(new['keys']['hard'][kind]), kind)
        for kind, vals in old['keys']['soft'].items():
            self.assertFalse(set(vals) - set(new['keys']['soft'][kind]) - set(new['keys']['hard'][kind]), kind)

    def test_unseen_candidate_passes_lookup_and_admit(self):
        self.assertEqual(run([{'arch': 'gfx942', 'uid': '0uZZZZZZZZZ1', 'problem': 'gfx942|12345|678|9101|1'}])[0], 0)
        code, out = run([complete()], mode='admit')
        self.assertEqual(code, 0, out)

    def test_fails_closed_on_malformed_candidates(self):
        dup = '[{"arch": "gfx942", "uid": "0uR2vufj0wCw", "uid": "0uZZZZZZZZZ1"}]'
        self.assertEqual(run(None, raw=dup)[0], 1)                       # duplicate key cannot hide a hit
        for bad in ([], [{'id': 'no-identity'}], [{'uid': 'not-a-uid'}], [{'uid': str(2 ** 64)}],
                    [{'uid': '0uzzzzzzzzzzz'}], [{'arch': 'gfx999', 'uid': '0uZZZZZZZZZ1'}],
                    [{'problem': 'gfx942|1|2|3'}], [{'macro': 'gfx942|f16|0|1|1'}],
                    [{'uid': '0uZZZZZZZZZ1', 'colour': 'red'}], [{'index': True}]):
            self.assertEqual(run(bad)[0], 1, bad)

    def test_admission_needs_complete_tuple_bound_to_release(self):
        for field in ('symbol', 'body'):
            c = complete()
            del c[field]
            self.assertEqual(run([c], mode='admit')[0], 1, field)
        for body in ('B' * 64, 'b' * 63, 7):
            self.assertEqual(run([complete(body=body)], mode='admit')[0], 1, body)
        self.assertEqual(run([complete(build='cd' * 32)], mode='admit')[0], 1)
        self.assertEqual(run([complete(), complete()], mode='admit')[0], 1)  # duplicate ids

    def test_crosswalk_is_one_to_one_within_a_release(self):
        two = lambda **kw: [complete(), complete(id='c1', problem='gfx942|12345|678|9999|1', **kw)]
        self.assertEqual(run(two(), mode='admit')[0], 0)                     # same kernel, two problems
        for kw in ({'uid': '0uZZZZZZZZZ2'},                                     # one index, two UIDs
                   {'index': 2},                                                # one UID, two indices
                   {'symbol': 'e' * 64}):                                       # one UID, two symbols
            code, out = run(two(**kw), mode='admit')
            self.assertEqual(code, 1, (kw, out))
            self.assertIn('one-to-one', out)
        other = complete(id='c1', uid='0uZZZZZZZZZ2', index=2, symbol='f' * 64)  # two UIDs, one symbol
        self.assertEqual(run([complete(), other], mode='admit')[0], 1)

    def test_identity_determines_body_and_macro_but_not_the_reverse(self):
        again = lambda **kw: [complete(), complete(id='c1', problem='gfx942|12346|678|9101|1', **kw)]
        self.assertEqual(run(again(), mode='admit')[0], 0)                   # repeated identity, same facts
        for kw in ({'body': '9e' * 32}, {'macro': 'gfx942|f16|224|160|64'}):  # reviewer R28 item 27
            code, out = run(again(**kw), mode='admit')
            self.assertEqual(code, 1, (kw, out))
            self.assertIn('an identity determines one', out)
        alias = complete(id='c1', uid='0uZZZZZZZZZ2', index=2, symbol='e' * 64, problem='gfx942|12346|678|9101|1')
        self.assertEqual(run([complete(), alias], mode='admit')[0], 0)       # real alias: same body and macro

    def test_tile_consistent_with_macro_and_kernel_name(self):
        name = 'Cijk_Alik_Bljk_HHS_BH_MT160x224x64_MI32x32x8_ISA942_SN'
        self.assertEqual(run([complete(symbol=name)], mode='admit')[0], 0)
        for kw in ({'tile': 'gfx942|1|1|1'},
                   {'symbol': name.replace('MT160x224x64', 'MT224x160x64')},
                   {'symbol': name.replace('ISA942', 'ISA1201')}):
            code, out = run([complete(**kw)], mode='admit')
            self.assertEqual(code, 1, (kw, out))

    def test_ledger_is_authenticated(self):
        self.assertEqual(run([complete()], digest='0' * 64)[0], 1)
        text = open(LEDGER).read()
        led = json.loads(text)
        led['keys']['hard']['uid'] = led['keys']['hard']['uid'][:-5]          # truncated list
        trunc = json.dumps(led, indent=1, sort_keys=True) + '\n'
        path = tmp(trunc)
        code, out = run([complete()], ledger=path, digest=hashlib.sha256(trunc.encode()).hexdigest())
        os.unlink(path)
        self.assertEqual(code, 1, out)
        self.assertIn('truncated', out)


if __name__ == '__main__':
    unittest.main()
