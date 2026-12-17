#!/usr/bin/env python3
"""Ledger 7: exposure ledger for phase-7 panels (steering audit, not a selector).

Usage (from polymorphic-tensile/):
  python3 tools/steer7/exposure_ledger.py build [--base REV] [--out graph/steer7/exposure-ledger.json]
  python3 tools/steer7/exposure_ledger.py lookup CANDIDATES.json --ledger-sha256 HEX [--ledger PATH]
  python3 tools/steer7/exposure_ledger.py admit  CANDIDATES.json --ledger-sha256 HEX --release HEX [--ledger PATH]
  python3 tools/steer7/exposure_ledger.py disjoint A.json B.json [C.json ...]

Revision 2 (steer-7 T3, review-8 R4 #7-#8): no reserved tier (graph-predict-7 requires fresh kernel-disjoint bodies
for timing AND all U17 exclusions, so the 40 gated-but-untimed U2 rows are plainly hard); admit fails on ANY soft hit,
declared or not (the phase-7 policy is zero declared soft hits); disjoint validates complete records first.  The hard
and soft key sets are byte-identical to revision 1 (sha256 d8415bec...).

Tool revision 2.1 (steer-7 T4; the ledger bytes and sha256 55a3897b... are unchanged): review-8 R6 #12, the soft tier
keeps 69 macros in Tensile type spelling (HHS, BBS) that admit grammar rejects, so lookup, joint checks and counts
normalize HHS -> f16 and BBS -> bf16 on load (raw strings stay frozen in the file); review-8 R7 #15, a host build is
not the index namespace, so in disjoint an index collision between different identities is printed as INDEX-ONLY
(check the device mapping digest) and does not fail; uid, symbol, body, macro and problem still fail.  admit keeps
failing closed on an index hit, with a hint when the index is the only hard key.

Ledger 7 = ledger 6 (graph/steer6/exposure-ledger.json, sha256-pinned, same rules) plus every phase-6 frame as HARD
(orchestration/specs/graph-predict-7.md: "ledger 6 exclusions plus all phase-6 C16/C21/U17 frames"; review-8 R1 #1).
Registration = exposure: refusals, untimed rows and never-acquired rows are included.
  * splitcost C2 plan (graph/splitcost/plan.json, registered d6719b7c22e, 175 rows) and S1 supplement
    (graph/splitcost/supplement.json, registered f15c794dc0a, 12 rows): every row's uid, symbol, body, macro,
    problem, tile and gfx1201 index; every row's SOURCE problem key (51, of which 41 are not run keys); every kernel
    of both panels with all declared aliases (uid, symbol, body, macro, gfx1201 index).  C16 (test archive), C17
    and C21 (pattern) only score these rows.
  * usotail U2 frames (graph/origami/usotail/{local,probe,panel}.json, registered 619fe78f46d; 6 + 8 + 32 rows):
    the same keys, kernel bodies (abi.body) and all declared aliases.  U4/U6/U11/U17 only gate or score these rows.
SOFT tier = ledger 6 soft plus any UID (base62 or decimal), kernel symbol (name or sha256 under a symbol key), body
(sha256 under a body key), problem or macro key, tile or gfx1201 index mentioned in tracked
polymorphic-tensile/{data,graph,bench} files on --base (JSON-aware; ledger files themselves are skipped), minus hard.
admit/lookup parsing, record validation and the identity crosswalk are ledger 6's (tools/steer6/exposure_ledger.py),
loaded from that file; admit additionally rejects every soft hit.  disjoint: each file (one target's complete
candidate tuples, build = that release's sha256) is validated as admit validates it (complete tuple, unique ids,
one-to-one crosswalk); then no two files may share a uid, symbol, body (aliases share bodies), macro, problem, or an
index of the same (arch, build); an index is release-local, so equal indices in different builds are not a match.
SCOPE: an exclusion screen.  It does not authenticate identities against a device table.
"""
import argparse, hashlib, importlib.util, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('steer6_ledger', os.path.join(HERE, '..', 'steer6', 'exposure_ledger.py'))
L6 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(L6)

die, strict_load, show, git, uid_int, Tier, KINDS, HEX64 = (L6.die, L6.strict_load, L6.show, L6.git, L6.uid_int,
                                                            L6.Tier, L6.KINDS, L6.HEX64)
SCHEMA = 'polymorphic-tensile/steer7-exposure-ledger/7.2'
LEDGER6 = 'graph/steer6/exposure-ledger.json'
LEDGER6_SHA256 = '918d7ca3d7fe882b29ee4d1af05832c091ccc0d086a4a03a7d2035dcba0780cc'
SPLITCOST = (('C2', 'graph/splitcost/plan.json', 'd6719b7c22e9f6301c204bff254338840666afd1',
              'eaabfc7b3b0391545655e51c6650c40085b0b80efafeebaa72ca4f9b9253e37a', 175),
             ('S1', 'graph/splitcost/supplement.json', 'f15c794dc0a9bd2e99f49aeb1aaf4ae40eacfd1e',
              '0e1343c5e7be3e61fd487e9f4416cb24752939a2f3c12a6ed3cdc367b774aff8', 12))
USOTAIL_REG = '619fe78f46de7df8c31a0ea47af153370443c562'
USOTAIL = (('U2-local', 'graph/origami/usotail/local.json',
            'b135738a2b7dc239c82389115acca52b9b53f526a71929cfcd90b35ba496c602', 6),
           ('U2-probe', 'graph/origami/usotail/probe.json',
            '6c61d93cfbe0430cfb3f4306f27d95a1645259c3a55304a3c60b91accb91be6b', 8),
           ('U2-panel', 'graph/origami/usotail/panel.json',
            '23d7fcd7819329c35f4811725b1d2006dc9792d5e082c7e6c560faf434190b5b', 32))
SKIP = ('graph/steer5/', 'graph/steer6/', 'graph/steer7/')
PROBLEM_RE = re.compile(r'(gfx942|gfx950|gfx1201)\|[1-9][0-9]*\|[1-9][0-9]*\|[1-9][0-9]*\|[1-9][0-9]*')
MACRO_RE = re.compile(r'(gfx942|gfx950|gfx1201)\|([a-z0-9]+)\|([1-9][0-9]*)\|([1-9][0-9]*)\|([1-9][0-9]*)')
SYMBOL_KEYS = ('symbol', 'symbol_sha256')
BODY_KEYS = ('body', 'text_sha256')


def pinned(base, path, reg, digest):
    """The file on base must be byte-identical to its approved registration commit."""
    git('merge-base', '--is-ancestor', reg, base)
    raw = show(base, path)
    if hashlib.sha256(raw).hexdigest() != digest:
        die(f'{path} on base is not the pinned registration bytes')
    if show(reg, path) != raw:
        die(f'{path} changed after its registration {reg[:11]}')
    return strict_load(raw.decode(), path)


def add_alias(T, arch, al, body):
    if uid_int(al['uid']) is None or not HEX64.fullmatch(al['symbol']) or not MACRO_RE.fullmatch(al['macro']):
        die(f'malformed alias {al}')
    T.uid(al['uid'])
    T.add('symbol', al['symbol'])
    T.add('body', body)
    T.add('macro', al['macro'])
    _, _, t0, t1, du = al['macro'].split('|')
    T.add('tile', f'{arch}|{int(t0)}|{int(t1)}|{int(du)}')
    if arch == 'gfx1201':
        T.add('index', f"gfx1201|{int(al['index'])}")


def row_keys(T, r, body, what):
    L6.registered_row(T, r, what)
    if not HEX64.fullmatch(body or ''):
        die(f"{what} row {r.get('id')}: malformed body")
    T.add('body', body)
    if r['arch'] == 'gfx1201':
        T.add('index', f"gfx1201|{int(r['index'])}")


def splitcost(H, base):
    out, rows = {}, []
    plan = None
    for name, path, reg, digest, n in SPLITCOST:
        d = pinned(base, path, reg, digest)
        if len(d['rows']) != n or len({r['id'] for r in d['rows']}) != n:
            die(f'splitcost {name}: expected {n} distinct rows')
        if name == 'C2':
            plan = d
        rows += [(name, r) for r in d['rows']]
    if len({r['id'] for _, r in rows}) != len(rows):
        die('splitcost: C2 and S1 row ids overlap')
    bodies, uids, sources = set(), set(), set()
    for name, r in rows:
        k = plan['panels'][r['arch']]['kernels'].get(r['uid'])
        if k is None or k['abi']['text_sha256'] != r['body']:
            die(f"splitcost {name} row {r['id']}: kernel or body not in the C2 panel")
        ident = {key: r[key] for key in ('body', 'index', 'macro', 'symbol', 'uid')}
        if ident not in k['aliases']:
            die(f"splitcost {name} row {r['id']}: identity is not a declared alias")
        row_keys(H, r, r['body'], f'splitcost {name}')
        if not PROBLEM_RE.fullmatch(r['source']) or not r['source'].startswith(r['arch'] + '|'):
            die(f"splitcost {name} row {r['id']}: malformed source key")
        H.add('problem', r['source'])
        sources.add(r['source'])
        bodies.add(r['body'])
        uids.add(r['uid'])
    alias_uids = set()
    for arch, panel in plan['panels'].items():
        for uid, k in panel['kernels'].items():
            body = k['abi']['text_sha256']
            if not HEX64.fullmatch(body) or not k['aliases']:
                die(f'splitcost kernel {uid}: malformed body or no aliases')
            H.add('body', body)
            for al in k['aliases']:
                if al['body'] != body:
                    die(f'splitcost kernel {uid}: alias body differs from kernel body')
                add_alias(H, arch, al, body)
                alias_uids.add(al['uid'])
    run = {r['problem'] for _, r in rows}
    out['splitcost'] = {'files': {name: {'path': path, 'registration': reg, 'sha256': digest, 'rows': n}
                                  for name, path, reg, digest, n in SPLITCOST},
                        'rows': len(rows), 'uids': len(uids), 'bodies': len(bodies),
                        'kernels': sum(len(p['kernels']) for p in plan['panels'].values()),
                        'alias_uids': len(alias_uids), 'run_problems': len(run), 'source_problems': len(sources),
                        'source_only_problems': len(sources - run)}
    return out


def usotail(H, base):
    out = {}
    for name, path, digest, n in USOTAIL:
        d = pinned(base, path, USOTAIL_REG, digest)
        T = H
        if len(d['rows']) != n or len({r['id'] for r in d['rows']}) != n or {r['uid'] for r in d['rows']} != set(d['kernels']):
            die(f'usotail {name}: registration incomplete')
        alias_uids, bodies = set(), set()
        for r in d['rows']:
            k = d['kernels'][r['uid']]
            if k['abi']['body'] != r['body']:
                die(f"usotail {name} row {r['id']}: row body differs from kernel body")
            if {key: r[key] for key in ('index', 'macro', 'symbol', 'uid')} not in k['aliases']:
                die(f"usotail {name} row {r['id']}: identity is not a declared alias")
            row_keys(T, r, r['body'], f'usotail {name}')
            bodies.add(r['body'])
        arch = d['arch']
        if arch not in L6.ARCHES or {r['arch'] for r in d['rows']} != {arch}:
            die(f'usotail {name}: rows are not all on the frame arch')
        for uid, k in d['kernels'].items():
            if not HEX64.fullmatch(k['abi']['body']) or not k['aliases']:
                die(f'usotail kernel {uid}: malformed body or no aliases')
            T.add('body', k['abi']['body'])
            for al in k['aliases']:
                add_alias(T, arch, al, k['abi']['body'])
                alias_uids.add(al['uid'])
        out[name] = {'path': path, 'registration': USOTAIL_REG, 'sha256': digest, 'rows': n,
                     'bodies': len(bodies), 'alias_uids': len(alias_uids)}
    return out


def walk(T, node, ctx_arch=None):
    """JSON-aware soft scan: identity values under identity keys, and problem/macro keys anywhere."""
    if isinstance(node, dict):
        arch = node.get('arch') if node.get('arch') in L6.ARCHES else ctx_arch
        macro = node.get('macro')
        if isinstance(macro, str) and MACRO_RE.fullmatch(macro):
            arch = arch or macro.split('|')[0]
        for key, val in node.items():
            if isinstance(val, str):
                if key in SYMBOL_KEYS and HEX64.fullmatch(val):
                    T.add('symbol', val)
                elif key in BODY_KEYS and HEX64.fullmatch(val):
                    T.add('body', val)
                elif key == 'uid':
                    T.uid(val)
            elif isinstance(val, int) and not isinstance(val, bool):
                if key == 'uid':
                    T.uid(val)
                elif key == 'index' and arch == 'gfx1201' and val >= 0:
                    T.add('index', f'gfx1201|{val}')
            walk(T, val, arch)
    elif isinstance(node, list):
        for v in node:
            walk(T, v, ctx_arch)
    elif isinstance(node, str):
        if PROBLEM_RE.fullmatch(node):
            T.add('problem', node)
        else:
            m = MACRO_RE.fullmatch(node)
            if m and m.group(2) in L6.DTYPES:
                T.add('macro', node)
                T.add('tile', f'{m.group(1)}|{m.group(3)}|{m.group(4)}|{m.group(5)}')


def build(a):
    base = git('rev-parse', a.base).decode().strip()
    raw6 = show(base, LEDGER6)
    if hashlib.sha256(raw6).hexdigest() != LEDGER6_SHA256:
        die('ledger 6 on base is not the pinned ledger')
    led6 = strict_load(raw6.decode(), 'ledger 6')
    if led6.get('schema') != L6.SCHEMA:
        die('ledger 6 schema mismatch')
    H, S = Tier(), Tier()
    for tier, T in (('hard', H), ('soft', S)):
        for kind in KINDS:
            vals = led6['keys'][tier][kind]
            if len(vals) != led6['counts'][tier][kind]:
                die(f'ledger 6 {tier}.{kind} truncated')
            T.k[kind] |= set(vals)
    p6 = splitcost(H, base)
    p6.update(usotail(H, base))
    scanned = 0
    for sub in ('data', 'graph', 'bench'):
        for path in L6.tracked(base, sub):
            if path.startswith(SKIP) or not path.endswith(('.csv', '.json', '.txt', '.md', '.yaml', '.tsv')):
                continue
            blob = show(base, path)
            if len(blob) > 64 * 2 ** 20:
                continue
            text = blob.decode('utf-8', 'replace')
            L6.scan_text(S, path, text)
            if path.endswith('.json'):
                try:
                    walk(S, json.loads(text))
                except json.JSONDecodeError:
                    pass
            scanned += 1
    for kind in KINDS:
        S.k[kind] -= H.k[kind]
    hard, soft = L6.finish(H), L6.finish(S)
    out = {'schema': SCHEMA,
           'about': 'exposed kernel and problem keys through phase 6 (ledger 6 plus every phase-6 registered frame); '
                    'audit list for phase-7 kernel disjointness; not a ranking or selector',
           'revisions': {'base': base}, 'ledger6': {'path': LEDGER6, 'sha256': LEDGER6_SHA256,
                                                    'counts': led6['counts']},
           'files_scanned': scanned,
           'tiers': {'hard': 'ledger 6 hard plus every phase-6 splitcost (C2, S1) and usotail (U2: local, probe, panel) '
                             'registered row with aliases, bodies and splitcost source problems; no reservations',
                     'soft': 'ledger 6 soft plus identity keys mentioned in tracked data/graph/bench files (JSON-aware), '
                             'minus hard'},
           'rule': 'admit: any hard or soft hit fails (declarations never admit); lookup: hard hit fails; tile-only is '
                   'info; an exclusion screen, not authentication against a device table',
           'phase6': p6,
           'counts': {t: {n: len(v) for n, v in keys.items()} for t, keys in (('hard', hard), ('soft', soft))},
           'keys': {'hard': hard, 'soft': soft}}
    text = json.dumps(out, indent=1, sort_keys=True) + '\n'
    open(a.out, 'w').write(text)
    print(f'wrote {a.out} sha256={hashlib.sha256(text.encode()).hexdigest()} files={scanned}')
    for t in ('hard', 'soft'):
        print(t, ' '.join(f'{n}={c}' for n, c in out['counts'][t].items()))


MACRO_SPELLING = {'HHS': 'f16', 'BBS': 'bf16'}     # Tensile A/B/compute letters found in the soft tier (R6 #12)


def norm_macro(m):
    arch, dtype, *rest = m.split('|')
    dtype = MACRO_SPELLING.get(dtype, dtype)
    if dtype not in L6.DTYPES:
        die(f'ledger macro {m!r} has an unknown type spelling')
    return '|'.join([arch, dtype, *rest])


def load(a):
    raw = open(a.ledger, 'rb').read()
    if not re.fullmatch(r'[0-9a-f]{64}', a.ledger_sha256 or ''):
        die('--ledger-sha256 must be a 64-hex digest')
    if hashlib.sha256(raw).hexdigest() != a.ledger_sha256:
        die('ledger bytes do not match --ledger-sha256 (truncated, edited or wrong file)')
    led = strict_load(raw.decode(), 'ledger')
    if led.get('schema') != SCHEMA:
        die('ledger schema mismatch')
    for t in ('hard', 'soft'):
        keys = led['keys'][t]
        if set(keys) != set(KINDS) or set(led['counts'][t]) != set(KINDS):
            die(f'ledger {t} tier incomplete')
        for n in KINDS:
            v = keys[n]
            order = sorted(v, key=int) if n == 'uid' else sorted(v)
            if len(v) != led['counts'][t][n] or v != order or len(set(v)) != len(v):
                die(f'ledger {t}.{n} truncated, unsorted or duplicated')
        if t == 'soft' and any(set(keys[n]) & set(led['keys']['hard'][n]) for n in KINDS):
            die('ledger soft tier overlaps hard')
    if 'reserved' in led:
        die('ledger 7 revision 2 has no reserved tier')
    if not re.fullmatch(r'[0-9a-f]{40}', led['revisions']['base']):
        die('ledger revision malformed')
    tiers = {t: {n: set(led['keys'][t][n]) for n in KINDS} for t in ('hard', 'soft')}
    for t in ('hard', 'soft'):
        tiers[t]['macro'] = {norm_macro(m) for m in tiers[t]['macro']}
    tiers['soft']['macro'] -= tiers['hard']['macro']      # a respelled soft macro that is also hard is hard
    return tiers


def hits(K, c):
    """(kind, ledger key, ledger-6-style label) for every key of candidate c found in tier K."""
    u = uid_int(c['uid']) if c.get('uid') is not None else None
    h = L6.sym_hash(c.get('symbol'))
    f = []
    if u is not None and str(u) in K['uid']:
        f.append(('uid', str(u), f'uid:{c["uid"]}'))
    if h and h in K['symbol']:
        f.append(('symbol', h, f'symbol:{h[:12]}'))
    if c.get('body') and c['body'] in K['body']:
        f.append(('body', c['body'], f"body:{c['body'][:12]}"))
    if c.get('index') is not None and c.get('arch') == 'gfx1201' and f"gfx1201|{c['index']}" in K['index']:
        f.append(('index', f"gfx1201|{c['index']}", f'index:{c["index"]}'))
    for kind in ('macro', 'problem'):
        if c.get(kind) and c[kind] in K[kind]:
            f.append((kind, c[kind], f'{kind}:{c[kind]}'))
    return f


def check(a, complete):
    tiers = load(a)
    if complete and not re.fullmatch(r'[0-9a-f]{64}', a.release or ''):
        die('--release must be the 64-hex sha256 of the library the panel runs')
    cands = strict_load(open(a.candidates, 'rb').read().decode(), 'candidates')
    if not isinstance(cands, list) or not cands:
        die('candidates must be a non-empty list')
    ids = [c.get('id') for c in cands if isinstance(c, dict)]
    if complete and len(set(ids)) != len(ids):
        die('candidate ids must be unique')
    for i, c in enumerate(cands):
        L6.validate(i, c, complete, a.release)
    L6.crosswalk(cands)
    report = {'VIOLATION': [], 'SOFT': [], 'warning': [], 'info': []}
    for i, c in enumerate(cands):
        cid = c.get('id', i)
        hard = hits(tiers['hard'], c)
        soft = hits(tiers['soft'], c)
        fmt = lambda found: [label for _, _, label in found]
        if hard:
            if {kind for kind, _, _ in hard} == {'index'}:
                hard = hard + [('index', None, 'index-only: compare the device mapping digest with steering')]
            report['VIOLATION'].append((cid, fmt(hard)))
        elif soft:
            # phase-7 policy: zero soft hits, declared or not (review-8 R4 #8.2); lookup only warns
            report['SOFT' if complete else 'warning'].append((cid, fmt(soft)))
        else:
            sym = c.get('symbol')
            tile = c.get('tile') or (L6.sym_tile(sym) if sym and not HEX64.fullmatch(sym) else None)
            if c.get('macro') and not tile:
                _, _, t0, t1, du = c['macro'].split('|')
                tile = f"{c['macro'].split('|')[0]}|{int(t0)}|{int(t1)}|{int(du)}"
            tl = [f'{t} tile:{tile}' for t in ('hard', 'soft') if tile and tile in tiers[t]['tile']]
            if tl:
                report['info'].append((cid, tl))
    for label, items in report.items():
        for cid, f in items:
            print(f'{label} {cid}: ' + '; '.join(f))
    print(f"{len(cands)} candidates: " + ', '.join(f'{len(v)} {k}' for k, v in report.items()))
    print('normalized macros (HHS->f16, BBS->bf16): ' +
          ', '.join(f"{t} {len(tiers[t]['macro'])}" for t in ('hard', 'soft')))
    print('scope: exclusion screen; identities are not authenticated against the release device table')
    sys.exit(1 if report['VIOLATION'] or report['SOFT'] else 0)


def disjoint(a):
    if len(set(map(os.path.abspath, a.files))) != len(a.files) or len(a.files) < 2:
        die('disjoint needs at least two distinct files')
    seen, bad, index_seen, index_only = {}, [], {}, []
    for path in a.files:
        cands = strict_load(open(path, 'rb').read().decode(), path)
        if not isinstance(cands, list) or not cands:
            die(f'{path}: candidates must be a non-empty list')
        ids = [c.get('id') if isinstance(c, dict) else None for c in cands]
        if None in ids or len(set(ids)) != len(ids):
            die(f'{path}: every candidate needs a unique id')
        for i, c in enumerate(cands):
            build = c.get('build')
            if not isinstance(build, str) or not re.fullmatch(r'[0-9a-f]{64}', build):
                die(f'{path}: candidate {c.get("id")}: build must be the 64-hex release sha256')
            L6.validate(i, c, True, build)
        L6.crosswalk(cands)
        for c in cands:
            ident = (str(uid_int(c['uid'])), L6.sym_hash(c['symbol']), c['body'])
            keys = {('uid', ident[0]), ('symbol', ident[1]), ('body', ident[2]),
                    ('macro', c['macro']), ('problem', c['problem'])}
            for key in keys:
                owner = seen.setdefault(key, path)
                if owner != path:
                    bad.append((key, owner, path))
            # R7 #15: the build is the host library, not the device table that numbers kernels; an index shared by
            # two different identities is a namespace coincidence to cross-check, not a shared kernel
            first = index_seen.setdefault(f"{c['arch']}|{c['build']}|{c['index']}", (path, ident))
            if first[0] != path and first[1] != ident:
                index_only.append((f"{c['arch']}|{c['index']}", first[0], path))
    for (kind, value), first, second in bad:
        print(f'SHARED {kind}:{str(value)[:24]} {first} {second}')
    for value, first, second in index_only:
        print(f'INDEX-ONLY {value} {first} {second}: different identities; compare the device mapping digests')
    print(f'{len(a.files)} files: {len(bad)} shared keys, {len(index_only)} index-only collisions (not failing)')
    sys.exit(1 if bad else 0)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build')
    b.add_argument('--base', default='origin/polymorphic-tensile')
    b.add_argument('--out', default='graph/steer7/exposure-ledger.json')
    for name in ('lookup', 'admit'):
        c = sub.add_parser(name)
        c.add_argument('candidates')
        c.add_argument('--ledger', default='graph/steer7/exposure-ledger.json')
        c.add_argument('--ledger-sha256', required=True)
        c.add_argument('--release', default=None)
    d = sub.add_parser('disjoint')
    d.add_argument('files', nargs='+')
    a = ap.parse_args()
    if a.cmd == 'build':
        build(a)
    elif a.cmd == 'disjoint':
        disjoint(a)
    else:
        check(a, a.cmd == 'admit')


if __name__ == '__main__':
    main()
