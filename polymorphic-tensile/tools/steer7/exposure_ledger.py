#!/usr/bin/env python3
"""Ledger 7: exposure ledger for phase-7 panels (steering audit, not a selector).

Usage (from polymorphic-tensile/):
  python3 tools/steer7/exposure_ledger.py build [--base REV] [--out graph/steer7/exposure-ledger.json]
  python3 tools/steer7/exposure_ledger.py lookup CANDIDATES.json --ledger-sha256 HEX [--ledger PATH]
  python3 tools/steer7/exposure_ledger.py admit  CANDIDATES.json --ledger-sha256 HEX --release HEX
                                                 [--ledger PATH] [--reserved item3]
  python3 tools/steer7/exposure_ledger.py disjoint A.json B.json [C.json ...]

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
RESERVED tier: the 40 U2 probe and panel rows were gated (bitwise) but never timed.  graph-predict-7 item 3 resumes
the T13 tree "on still-untimed bodies", so those exact rows may be admitted by pt-codex-chanphase only, with
`admit --reserved item3`, only when the candidate's full identity tuple and id equal a reserved row, and only for keys
that no other source makes hard ("reserved_only").  Any other use is a hard violation.  The six U6 local rows were
timed: hard, never reserved.
SOFT tier = ledger 6 soft plus any UID (base62 or decimal), kernel symbol (name or sha256 under a symbol key), body
(sha256 under a body key), problem or macro key, tile or gfx1201 index mentioned in tracked
polymorphic-tensile/{data,graph,bench} files on --base (JSON-aware; ledger files themselves are skipped), minus hard.
admit/lookup rules, the identity crosswalk and the fail-closed parsing are ledger 6's (tools/steer6/exposure_ledger.py),
loaded from that file.  disjoint: every candidate file (one per target) must share no uid, symbol, body, macro,
problem or (arch, index) with any other file; exit 1 otherwise.
SCOPE: an exclusion screen.  It does not authenticate identities against a device table.
"""
import argparse, hashlib, importlib.util, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('steer6_ledger', os.path.join(HERE, '..', 'steer6', 'exposure_ledger.py'))
L6 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(L6)

die, strict_load, show, git, uid_int, Tier, KINDS, HEX64 = (L6.die, L6.strict_load, L6.show, L6.git, L6.uid_int,
                                                            L6.Tier, L6.KINDS, L6.HEX64)
SCHEMA = 'polymorphic-tensile/steer7-exposure-ledger/7'
LEDGER6 = 'graph/steer6/exposure-ledger.json'
LEDGER6_SHA256 = '918d7ca3d7fe882b29ee4d1af05832c091ccc0d086a4a03a7d2035dcba0780cc'
SPLITCOST = (('C2', 'graph/splitcost/plan.json', 'd6719b7c22e9f6301c204bff254338840666afd1',
              'eaabfc7b3b0391545655e51c6650c40085b0b80efafeebaa72ca4f9b9253e37a', 175),
             ('S1', 'graph/splitcost/supplement.json', 'f15c794dc0a9bd2e99f49aeb1aaf4ae40eacfd1e',
              '0e1343c5e7be3e61fd487e9f4416cb24752939a2f3c12a6ed3cdc367b774aff8', 12))
USOTAIL_REG = '619fe78f46de7df8c31a0ea47af153370443c562'
USOTAIL = (('U2-local', 'graph/origami/usotail/local.json',
            'b135738a2b7dc239c82389115acca52b9b53f526a71929cfcd90b35ba496c602', 6, False),
           ('U2-probe', 'graph/origami/usotail/probe.json',
            '6c61d93cfbe0430cfb3f4306f27d95a1645259c3a55304a3c60b91accb91be6b', 8, True),
           ('U2-panel', 'graph/origami/usotail/panel.json',
            '23d7fcd7819329c35f4811725b1d2006dc9792d5e082c7e6c560faf434190b5b', 32, True))
SKIP = ('graph/steer5/', 'graph/steer6/', 'graph/steer7/')
PROBLEM_RE = re.compile(r'(gfx942|gfx950|gfx1201)\|[1-9][0-9]*\|[1-9][0-9]*\|[1-9][0-9]*\|[1-9][0-9]*')
MACRO_RE = re.compile(r'(gfx942|gfx950|gfx1201)\|([a-z0-9]+)\|([1-9][0-9]*)\|([1-9][0-9]*)\|([1-9][0-9]*)')
SYMBOL_KEYS = ('symbol', 'symbol_sha256')
BODY_KEYS = ('body', 'text_sha256')
IDENT = ('arch', 'uid', 'index', 'symbol', 'body', 'macro', 'problem')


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


def usotail(H, R, base):
    out, reserved = {}, []
    for name, path, digest, n, is_reserved in USOTAIL:
        d = pinned(base, path, USOTAIL_REG, digest)
        T = R if is_reserved else H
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
            if is_reserved:
                reserved.append(dict({key: r[key] for key in IDENT}, id=r['id'], frame=name,
                                     registration=USOTAIL_REG))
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
                     'bodies': len(bodies), 'alias_uids': len(alias_uids), 'reserved_item3': is_reserved}
    return out, sorted(reserved, key=lambda r: r['id'])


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
    H, S, R = Tier(), Tier(), Tier()
    for tier, T in (('hard', H), ('soft', S)):
        for kind in KINDS:
            vals = led6['keys'][tier][kind]
            if len(vals) != led6['counts'][tier][kind]:
                die(f'ledger 6 {tier}.{kind} truncated')
            T.k[kind] |= set(vals)
    p6 = splitcost(H, base)
    u6, reserved = usotail(H, R, base)
    p6.update(u6)
    reserved_only = {kind: sorted(R.k[kind] - H.k[kind]) for kind in KINDS}
    for kind in KINDS:
        H.k[kind] |= R.k[kind]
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
                             'registered row with aliases, bodies and splitcost source problems',
                     'soft': 'ledger 6 soft plus identity keys mentioned in tracked data/graph/bench files (JSON-aware), '
                             'minus hard',
                     'reserved_item3': 'the 40 U2 probe/panel rows (gate-exposed, never timed); admissible only to '
                                       'pt-codex-chanphase item 3 as the exact registered rows (admit --reserved item3)'},
           'rule': 'admit: hard hit or undeclared soft hit fails; a reserved row passes only with --reserved item3, '
                   'an exact id and identity match, and hits limited to reserved_only keys; lookup: hard hit fails; '
                   'tile-only is info; an exclusion screen, not authentication against a device table',
           'phase6': p6,
           'reserved': {'item3': {'rows': reserved,
                                  'reserved_only_counts': {k: len(v) for k, v in reserved_only.items()},
                                  'reserved_only': reserved_only}},
           'counts': {t: {n: len(v) for n, v in keys.items()} for t, keys in (('hard', hard), ('soft', soft))},
           'keys': {'hard': hard, 'soft': soft}}
    text = json.dumps(out, indent=1, sort_keys=True) + '\n'
    open(a.out, 'w').write(text)
    print(f'wrote {a.out} sha256={hashlib.sha256(text.encode()).hexdigest()} files={scanned}')
    for t in ('hard', 'soft'):
        print(t, ' '.join(f'{n}={c}' for n, c in out['counts'][t].items()))
    print('reserved item3 rows', len(reserved), 'reserved_only', out['reserved']['item3']['reserved_only_counts'])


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
    res = led['reserved']['item3']
    only = {n: set(res['reserved_only'][n]) for n in KINDS}
    if any(not only[n] <= set(led['keys']['hard'][n]) for n in KINDS) or \
            {n: len(only[n]) for n in KINDS} != res['reserved_only_counts']:
        die('reserved_only keys inconsistent with the hard tier')
    if len(res['rows']) != 40 or len({r['id'] for r in res['rows']}) != 40:
        die('reserved rows incomplete')
    if not re.fullmatch(r'[0-9a-f]{40}', led['revisions']['base']):
        die('ledger revision malformed')
    tiers = {t: {n: set(led['keys'][t][n]) for n in KINDS} for t in ('hard', 'soft')}
    return tiers, res['rows'], only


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
    tiers, reserved, only = load(a)
    if complete and not re.fullmatch(r'[0-9a-f]{64}', a.release or ''):
        die('--release must be the 64-hex sha256 of the library the panel runs')
    if a.reserved not in (None, 'item3'):
        die('--reserved accepts only item3')
    cands = strict_load(open(a.candidates, 'rb').read().decode(), 'candidates')
    if not isinstance(cands, list) or not cands:
        die('candidates must be a non-empty list')
    ids = [c.get('id') for c in cands if isinstance(c, dict)]
    if complete and len(set(ids)) != len(ids):
        die('candidate ids must be unique')
    for i, c in enumerate(cands):
        L6.validate(i, c, complete, a.release)
    L6.crosswalk(cands)
    by_id = {r['id']: r for r in reserved}
    report = {'VIOLATION': [], 'UNDECLARED-SOFT': [], 'RESERVED-ADMITTED': [], 'warning': [], 'info': []}
    for i, c in enumerate(cands):
        cid = c.get('id', i)
        hard = hits(tiers['hard'], c)
        soft = hits(tiers['soft'], c)
        fmt = lambda found: [label for _, _, label in found]
        if hard and a.reserved == 'item3' and complete and cid in by_id:
            r = by_id[cid]
            exact = all(L6.sym_hash(c[k]) == r[k] if k == 'symbol' else
                        (uid_int(c[k]) == uid_int(r[k]) if k == 'uid' else c[k] == r[k]) for k in IDENT)
            if exact and all(v in only[k] for k, v, _ in hard) and not soft:
                report['RESERVED-ADMITTED'].append((cid, fmt(hard)))
                continue
        if hard:
            report['VIOLATION'].append((cid, fmt(hard)))
        elif soft:
            undeclared = [x for x in fmt(soft) if x not in c.get('declared_soft', [])]
            if complete and undeclared:
                report['UNDECLARED-SOFT'].append((cid, undeclared))
            else:
                report['warning'].append((cid, fmt(soft)))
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
    print('scope: exclusion screen; identities are not authenticated against the release device table')
    sys.exit(1 if report['VIOLATION'] or report['UNDECLARED-SOFT'] else 0)


def disjoint(a):
    seen, bad = {}, []
    for path in a.files:
        cands = strict_load(open(path, 'rb').read().decode(), path)
        if not isinstance(cands, list) or not cands:
            die(f'{path}: candidates must be a non-empty list')
        for c in cands:
            keys = {('uid', str(uid_int(c['uid']))) if c.get('uid') is not None else None,
                    ('symbol', L6.sym_hash(c.get('symbol'))) if c.get('symbol') else None,
                    ('body', c.get('body')) if c.get('body') else None,
                    ('macro', c.get('macro')) if c.get('macro') else None,
                    ('problem', c.get('problem')) if c.get('problem') else None,
                    ('index', f"{c.get('arch')}|{c['index']}") if c.get('index') is not None else None} - {None}
            for key in keys:
                owner = seen.setdefault(key, path)
                if owner != path:
                    bad.append((key, owner, path))
    for (kind, value), first, second in bad:
        print(f'SHARED {kind}:{str(value)[:24]} {first} {second}')
    print(f'{len(a.files)} files: {len(bad)} shared keys')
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
        c.add_argument('--reserved', default=None)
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
