#!/usr/bin/env python3
"""Usage: python3 tools/steer7/test_exposure_ledger.py  (from polymorphic-tensile/; uses the committed ledger 7)"""
import hashlib, json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PT = os.path.join(HERE, '..', '..')
TOOL = os.path.join(HERE, 'exposure_ledger.py')
LEDGER = os.path.join(PT, 'graph', 'steer7', 'exposure-ledger.json')
LEDGER6 = os.path.join(PT, 'graph', 'steer6', 'exposure-ledger.json')
DIGEST = hashlib.sha256(open(LEDGER, 'rb').read()).hexdigest()
RELEASE = 'ab' * 32
BASE = '6cec8bbf141795f115aba95fe9242cb18c6d28be'


def load(path):
    return json.load(open(os.path.join(PT, path)))


def tmp(text):
    f = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False)
    f.write(text)
    f.close()
    return f.name


def run(cands, mode='lookup', ledger=LEDGER, digest=DIGEST, raw=None, release=RELEASE, extra=()):
    path = tmp(raw if raw is not None else json.dumps(cands))
    cmd = [sys.executable, TOOL, mode, path, '--ledger', ledger, '--ledger-sha256', digest]
    if mode == 'admit':
        cmd += ['--release', release]
    cmd += list(extra)
    r = subprocess.run(cmd, capture_output=True, text=True)
    os.unlink(path)
    return r.returncode, r.stdout + r.stderr


def complete(**kw):
    c = {'id': 'c0', 'arch': 'gfx942', 'uid': '0uZZZZZZZZZ1', 'index': 1, 'symbol': 'f' * 64, 'body': '0b' * 32,
         'macro': 'gfx942|f16|160|224|64', 'problem': 'gfx942|12345|678|9101|1', 'build': RELEASE}
    c.update(kw)
    return c


def as_candidate(r, **kw):
    c = {k: r[k] for k in ('id', 'arch', 'uid', 'index', 'symbol', 'body', 'macro', 'problem')}
    c['build'] = RELEASE
    c.update(kw)
    return c


SPLIT = load('graph/splitcost/plan.json')
SUPP = load('graph/splitcost/supplement.json')
CROWS = SPLIT['rows'] + SUPP['rows']
U = {n: load(f'graph/origami/usotail/{n}.json') for n in ('local', 'probe', 'panel')}
UROWS = [r for n in ('local', 'probe', 'panel') for r in U[n]['rows']]


class Ledger7(unittest.TestCase):
    def test_rebuild_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, 'l7.json')
            r = subprocess.run([sys.executable, TOOL, 'build', '--base', BASE, '--out', out],
                               capture_output=True, text=True, cwd=PT)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(open(out, 'rb').read(), open(LEDGER, 'rb').read())

    def test_ledger6_is_contained(self):
        l6, l7 = json.load(open(LEDGER6)), json.load(open(LEDGER))
        for kind in l6['keys']['hard']:
            h6, s6 = set(l6['keys']['hard'][kind]), set(l6['keys']['soft'][kind])
            h7, s7 = set(l7['keys']['hard'][kind]), set(l7['keys']['soft'][kind])
            self.assertLessEqual(h6, h7, kind)
            self.assertLessEqual(s6, h7 | s7, kind)
            self.assertFalse(h7 & s7, kind)

    def test_review8_r1_counts(self):
        """review-8 R1 #1: 187 C rows on 51 bodies, 41 source-only problems, 46 U rows; 97 bodies, 274 problems."""
        l6, l7 = json.load(open(LEDGER6)), json.load(open(LEDGER))
        p6 = l7['phase6']
        self.assertEqual(p6['splitcost']['rows'], 187)
        self.assertEqual(p6['splitcost']['bodies'], 51)
        self.assertEqual(p6['splitcost']['source_only_problems'], 41)
        self.assertEqual(sum(p6[n]['rows'] for n in ('U2-local', 'U2-probe', 'U2-panel')), 46)
        bodies = {r['body'] for r in CROWS} | {r['body'] for r in UROWS}
        problems = {r['problem'] for r in CROWS} | {r['source'] for r in CROWS} | {r['problem'] for r in UROWS}
        self.assertEqual((len(bodies), len(problems)), (97, 274))
        h6 = l6['keys']['hard']
        self.assertEqual(len(set(l7['keys']['hard']['body']) - set(h6['body'])), 97)
        self.assertEqual(len(set(l7['keys']['hard']['problem']) - set(h6['problem'])), 274)

    def test_every_phase6_row_and_source_is_hard(self):
        cands = [as_candidate(r, id=f'c{i}') for i, r in enumerate(CROWS + UROWS)]
        cands += [{'id': f's{i}', 'arch': r['arch'], 'problem': r['source']} for i, r in enumerate(CROWS)]
        for c in cands:
            code, out = run([c])
            self.assertEqual(code, 1, (c, out))
            self.assertIn('VIOLATION', out)

    def test_aliases_and_kernel_bodies_are_hard(self):
        cands = []
        for arch, panel in SPLIT['panels'].items():
            for k in panel['kernels'].values():
                for al in k['aliases']:
                    cands += [{'arch': arch, 'uid': al['uid']}, {'arch': arch, 'symbol': al['symbol']},
                              {'arch': arch, 'body': al['body']}]
        for n, d in U.items():
            for k in d['kernels'].values():
                cands.append({'arch': d['arch'], 'body': k['abi']['body']})
                for al in k['aliases']:
                    cands += [{'arch': d['arch'], 'uid': al['uid']}, {'arch': d['arch'], 'symbol': al['symbol']}]
                    if d['arch'] == 'gfx1201':
                        cands.append({'arch': 'gfx1201', 'index': al['index']})
        self.assertGreater(len(cands), 300)
        for c in cands:
            code, out = run([c])
            self.assertEqual(code, 1, (c, out))

    def test_no_reservation(self):
        """review-8 R4 #7/#8.1: the 40 gated-but-untimed U2 rows are plain hard rows; no option admits them."""
        self.assertNotIn('reserved', json.load(open(LEDGER)))
        rows = U['probe']['rows'] + U['panel']['rows']
        self.assertEqual(len(rows), 40)
        for r in rows:
            code, out = run([as_candidate(r)], 'admit')
            self.assertEqual(code, 1, out)
            self.assertIn('VIOLATION', out)
        code, out = run([as_candidate(rows[0])], 'admit', extra=['--reserved', 'item3'])
        self.assertEqual(code, 2, out)                                          # argparse: unknown option
        self.assertIn('unrecognized arguments', out)

    def test_soft_inventory_mentions_fail_admission(self):
        l7 = json.load(open(LEDGER))
        inv = load('graph/splitcost/inventory.json')
        hard_uids = set(l7['keys']['hard']['uid'])
        soft_only = None
        for arch, panel in inv['panels'].items():
            for uid in panel['kernels']:
                n = subprocess.run([sys.executable, '-c', f'import sys; sys.path.insert(0, "{HERE}/../steer6");'
                                    f'import exposure_ledger as L; print(L.uid_int("{uid}"))'],
                                   capture_output=True, text=True).stdout.strip()
                if n not in hard_uids:
                    soft_only = (arch, uid)
                    break
            if soft_only:
                break
        self.assertIsNotNone(soft_only)
        cand = complete(arch=soft_only[0], uid=soft_only[1], macro=f'{soft_only[0]}|f16|160|224|64',
                        problem=f'{soft_only[0]}|12345|678|9101|1')
        code, out = run([cand], 'admit')
        self.assertEqual(code, 1, out)
        self.assertIn('1 SOFT', out)
        label = [ln for ln in out.splitlines() if ln.startswith('SOFT ')][0].split(': ', 1)[1].split('; ')
        code, out = run([dict(cand, declared_soft=label)], 'admit')             # R4 #8.2: declaring never admits
        self.assertEqual(code, 1, out)
        self.assertIn('1 SOFT', out)
        code, out = run([cand], 'lookup')                                       # lookup only warns on soft
        self.assertEqual(code, 0, out)
        self.assertIn('1 warning', out)

    def test_fresh_candidate_admits(self):
        code, out = run([complete()], 'admit')
        self.assertEqual(code, 0, out)

    def test_fail_closed(self):
        self.assertEqual(run([complete()], 'admit', digest='0' * 64)[0], 1)
        led = json.load(open(LEDGER))
        led['keys']['hard']['body'] = led['keys']['hard']['body'][1:]
        bad = tmp(json.dumps(led, indent=1, sort_keys=True) + '\n')
        digest = hashlib.sha256(open(bad, 'rb').read()).hexdigest()
        code, out = run([complete()], 'admit', ledger=bad, digest=digest)
        self.assertEqual(code, 1, out)
        led = json.load(open(LEDGER))
        led['reserved'] = {'item3': {'rows': []}}                               # a revision-1 reservation
        bad = tmp(json.dumps(led, indent=1, sort_keys=True) + '\n')
        digest = hashlib.sha256(open(bad, 'rb').read()).hexdigest()
        code, out = run([complete()], 'admit', ledger=bad, digest=digest)
        self.assertEqual(code, 1, out)
        self.assertIn('no reserved tier', out)
        self.assertEqual(run(None, 'admit', raw='[{"id": "a", "id": "b"}]')[0], 1)
        self.assertEqual(run([complete(extra=1)], 'admit')[0], 1)
        self.assertEqual(run([complete(build='cd' * 32)], 'admit')[0], 1)

    def test_disjoint(self):
        a = tmp(json.dumps([complete()]))
        b = tmp(json.dumps([complete(id='c1', uid='0uZZZZZZZZZ2', index=2, symbol='e' * 64, body='0c' * 32,
                                     macro='gfx942|f16|160|224|32', problem='gfx942|1|2|3|1')]))
        c = tmp(json.dumps([complete(id='c2', uid='0uZZZZZZZZZ3', index=3, symbol='d' * 64,
                                     macro='gfx942|f16|96|224|32', problem='gfx942|4|5|6|1')]))   # shares body with a
        ok = subprocess.run([sys.executable, TOOL, 'disjoint', a, b], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout)
        shared = subprocess.run([sys.executable, TOOL, 'disjoint', a, b, c], capture_output=True, text=True)
        self.assertEqual(shared.returncode, 1, shared.stdout)
        self.assertIn('SHARED body', shared.stdout)

    def test_disjoint_validates_complete_records(self):
        """review-8 R4 #8.3: [{}], id-only and partial records fail; an index is keyed by (arch, build, index)."""
        good = tmp(json.dumps([complete()]))
        dj = lambda *files: subprocess.run([sys.executable, TOOL, 'disjoint', *files], capture_output=True, text=True)
        fresh = dict(id='c1', uid='0uZZZZZZZZZ2', symbol='e' * 64, body='0c' * 32, macro='gfx942|f16|160|224|32',
                     problem='gfx942|1|2|3|1')
        for bad in ([{}], [{'id': 'x'}], [complete(build=None)], [complete(build='nothex')],
                    {k: v for k, v in complete().items() if k != 'body'}, [complete(extra=1)], []):
            self.assertEqual(dj(good, tmp(json.dumps(bad if isinstance(bad, list) else [bad]))).returncode, 1, bad)
        dup = [complete(**dict(fresh, id='a')), complete(**dict(fresh, id='a'))]
        self.assertEqual(dj(good, tmp(json.dumps(dup))).returncode, 1)          # duplicate ids within one file
        self.assertEqual(dj(good, good).returncode, 1)                          # the same file twice
        self.assertEqual(dj(good).returncode, 1)                                # a single file
        same_index_other_build = tmp(json.dumps([complete(index=1, build='cd' * 32, **fresh)]))
        r = dj(good, same_index_other_build)
        self.assertEqual(r.returncode, 0, r.stdout)                             # indices are release-local
        same_index_same_build = tmp(json.dumps([complete(index=1, **fresh)]))
        r = dj(good, same_index_same_build)
        self.assertEqual(r.returncode, 0, r.stdout)                             # R7 #15: host build != index namespace
        self.assertIn('INDEX-ONLY gfx942|1', r.stdout)
        self.assertIn('1 index-only collisions (not failing)', r.stdout)
        same_identity = tmp(json.dumps([complete(id='z')]))                     # same kernel in two files still fails
        r = dj(good, same_identity)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('SHARED uid', r.stdout)
        self.assertNotIn('INDEX-ONLY', r.stdout)

    def test_type_spelling_is_normalized(self):
        """review-8 R6 #12: the soft macro gfx1201|HHS|128|128|16 must catch the canonical gfx1201|f16|128|128|16."""
        l7 = json.load(open(LEDGER))
        self.assertIn('gfx1201|HHS|128|128|16', l7['keys']['soft']['macro'])
        self.assertNotIn('gfx1201|f16|128|128|16', l7['keys']['hard']['macro'] + l7['keys']['soft']['macro'])
        code, out = run([complete(arch='gfx1201', index=999999, macro='gfx1201|f16|128|128|16',
                                  problem='gfx1201|12345|678|9101|1')], 'admit')
        self.assertEqual(code, 1, out)
        self.assertIn('SOFT c0: macro:gfx1201|f16|128|128|16', out)
        self.assertIn('normalized macros (HHS->f16, BBS->bf16): hard 343, soft 24', out)   # R6 #12: 367 = 343 + 24
        code, out = run([complete(arch='gfx1201', index=999999, macro='gfx1201|HHS|128|128|16',
                                  problem='gfx1201|12345|678|9101|1')], 'admit')
        self.assertEqual(code, 1, out)                                          # the raw spelling stays malformed
        self.assertIn("malformed macro 'gfx1201|HHS|128|128|16'", out)


if __name__ == '__main__':
    unittest.main()
