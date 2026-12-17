#!/usr/bin/env python3
"""Independent exposure ledger for phase-6 panels (steering audit, not a selector).

Usage:
  python3 tools/steer6/exposure_ledger.py build [--base REV] [--ext REV] [--split REV] [--out graph/steer6/exposure-ledger.json]
  python3 tools/steer6/exposure_ledger.py lookup CANDIDATES.json --ledger-sha256 HEX [--ledger PATH]
  python3 tools/steer6/exposure_ledger.py admit  CANDIDATES.json --ledger-sha256 HEX --release HEX [--ledger PATH]

Ledger 6 = ledger 5 (tools/steer5/exposure_ledger.py, unchanged rules) rebuilt on the phase-6 base, plus the
phase-5 follow-up registrations named in specs/graph-predict-6.md "Exclusions" (steer-5 T47 item 6) as HARD keys:
  * kstart K1 probe frame (graph/origami/kstart/probe.json, 8 rows) and K5 panel frame
    (graph/origami/kstart/panel.json, 19 planned rows including the 9 never acquired), each sha256-pinned to its
    approved registration (0330df99ac3, a2e253e85ea), with every declared release alias (index, symbol, UID) and
    every kernel body;
  * the splitx B20 alias crosswalk (graph/splitx/aliases.json, 4f6e204f510): every alias UID/symbol/body/macro of
    every registered split body on both arches, gfx1201 alias indices, and the historical-index collisions.
Phase-6 registrations themselves (splitcost, usotail) are screened against each other separately (steer-6 T0).

build   Reads committed objects only (git show REV:path), never the working tree.
        HARD tier = phase<=4 evaluation and identification sets: E/STRUCT panel, codex-struct pins and
        cases, F (rows, kernels, exclusion lists), every graph-mag2 group cell (gfx1201 and gfx942,
        including M3/phase-2 Stream-K), graph-mag2-split.csv, graph/measurements.csv, the CDNA
        feature-enable / codex-ws / graph-mag Stream-K data files (UIDs, kernel symbols, problems,
        tiles, including declined plans), every UID and symbol in the ext counter and ext edit
        records (incumbent and edit arms), and all 45 shipped phase-2 gfx942 incumbents resolved
        from their exact logic file, file-local source index and shape (timed or not).
        Rule: an incumbent with any recorded outcome under ANY edit (timed, or failed validation)
        is hard-excluded; a declaration never admits it.
        Phase-5 registrations are HARD as registered (exposure = registration, not survivors):
        demand A6 (graph/origami/demand/panel.json on base, sha256-pinned: 111 rows including the two
        unpriced, every declared alias UID/symbol and every kernel body) and splitx B1
        (graph/splitx/plan.json at --split, sha256-pinned and unchanged on origin/pt/codex-splitx:
        60 rows including refusals, with their kernel bodies).  B aliases are covered by body keys
        only (the plan declares no alias list); use the release tables for UID/symbol aliases.
        SOFT tier = any other UID, kernel symbol, problem or tile mentioned in tracked
        polymorphic-tensile/{data,graph,bench} files on base and ext.
lookup  Optional diagnostic for partial identities. Exit 1 on any hard hit.
admit   Final admission: every candidate must carry the complete tuple
        {id, arch, uid, index, symbol, body, macro, problem, build}; body is the sha256 of the kernel
        symbol's .text bytes as tools/codex_review_library.py:bodies extracts them (abi.text_sha256 in
        the demand and splitx panels; aliases share it); build must equal --release (the
        sha256 of the library the panel runs); soft hits must be listed in the candidate's
        declared_soft list; exit 1 on any hard hit, undeclared soft hit or malformed record.
Both check modes authenticate the ledger bytes (--ledger-sha256), verify its internal counts and
ordering, and reject duplicate JSON keys, unknown fields, non-canonical or >= 2**64 UIDs and
malformed keys.  They also require a one-to-one identity crosswalk within each (arch, build):
index <-> uid <-> symbol; each identity determines one body and one macro (not the reverse, so aliases
and shared macros pass); and a tile consistent with the macro and the kernel name.  Fail closed.
SCOPE: admit is an exclusion SCREEN.  It does not prove that an identity exists in --release
(a caller-supplied library hash cannot authenticate a device table); bind each candidate to the
release's own mapping tables separately (e.g. the panel's frame / inverse-mapping check).
"""
import argparse, csv, hashlib, io, json, re, subprocess, sys

ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
UID_RE = re.compile(r'\b0u[1-9A-Za-z][0-9A-Za-z]{5,10}\b')
SYM_RE = re.compile(r'\bCijk_[A-Za-z0-9_]+')
ISA = {'ISA942': 'gfx942', 'ISA950': 'gfx950', 'ISA1201': 'gfx1201'}
ARCHES = ('gfx1201', 'gfx942', 'gfx950')
DTYPES = ('f16', 'bf16', 'f32', 'f64', 'xf32', 'fp8', 'bf8', 'i8', 'i32', 'f8', 'b8', 'c64', 'c128', 'i8x4', 'i64')
KINDS = ('uid', 'index', 'macro', 'tile', 'problem', 'symbol', 'body')
SCHEMA = 'polymorphic-tensile/steer6-exposure-ledger/6'
ROOT = 'polymorphic-tensile'
REQUIRED = ['graph/origami/fresh.json', 'graph/origami/panel.json', 'graph/codex-struct/panel.json',
            'graph/eval/graph-mag2-sets.json', 'graph/eval/graph-mag2-split.csv', 'graph/measurements.csv']
EXT_REQUIRED = ['graph/origami/counter-pins.json']
# phase<=4 CDNA evaluation/identification files promoted to the hard tier (token + CSV scan)
HARD_BASE = re.compile(r'^data/(feature_enable_.*gfx9(42|50)|codex_ws_|graph_mag2?_sk_|graph_mag2?_.*gfx942)')
HARD_EXT = re.compile(r'^graph/(origami/counter-|edits/codex-origami-ext-)')
CAND_FIELDS = {'id', 'arch', 'uid', 'index', 'symbol', 'body', 'macro', 'tile', 'problem', 'build', 'declared_soft'}
DEMAND_PANEL = 'graph/origami/demand/panel.json'
DEMAND_PANEL_SHA256 = '36b76b69698f9194f3bd8e36961a00c5136b0cd3d9b3813db5f47ef4387196f0'
DEMAND_ROWS = 111
SPLIT_PLAN = 'graph/splitx/plan.json'
SPLIT_PLAN_SHA256 = 'b730e78f39c8106989d5b6ef851de0c91112c3e27fb806167236802d41bc5af2'
SPLIT_BRANCH = 'origin/pt/codex-splitx'
SPLIT_ROWS = 60
KSTART = (('probe', 'graph/origami/kstart/probe.json', 'dcfcd5dbd2ff9f7ee8ae2eb302296385101b33bd17c6d2fa7405b9efebd79c31', 8),
          ('panel', 'graph/origami/kstart/panel.json', 'f90742a14758d356319768a6a35d03e628cba6472eb7ffbaa2785f8ff394b747', 19))
SPLIT_ALIASES = 'graph/splitx/aliases.json'
SPLIT_ALIASES_SHA256 = 'd457b8dd6104e81c72abe55458256deff2bb8a3816955c18d8e27bab6dc32d77'
HEX64 = re.compile(r'[0-9a-f]{64}')
LOGIC_942 = 'projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram'
P2_FROZEN = 'data/feature_enable_p2_frozen_gfx942.csv'
P2_ROWS = 45
# ProblemType DataType code -> macro dtype token (same tokens as the phase-4 macro keys)
DT_TOKENS = ('f32', 'f64', 'c64', 'c128', 'f16', 'i8x4', 'i32', 'bf16', 'i8', 'i64', 'xf32',
             'fp8', 'bf8', 'fp8', 'bf8', 'fp8', 'bf8')


def die(msg):
    sys.exit(f'exposure_ledger: {msg}')


def strict_load(text, what):
    def pairs(items):
        keys = [k for k, _ in items]
        if len(keys) != len(set(keys)):
            die(f'{what}: duplicate JSON key {sorted(k for k in keys if keys.count(k) > 1)[0]!r}')
        return dict(items)
    try:
        return json.loads(text, object_pairs_hook=pairs)
    except json.JSONDecodeError as e:
        die(f'{what}: malformed JSON ({e})')


def git(*args):
    top = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True).stdout.strip()
    if not top:
        die('not inside a git checkout')
    r = subprocess.run(['git', '-C', top, *args], capture_output=True)
    if r.returncode:
        die(f'git {" ".join(args)} failed: {r.stderr.decode().strip()}')
    return r.stdout


def show(rev, path):
    return git('show', f'{rev}:{ROOT}/{path}')


def show_repo(rev, path):
    return git('show', f'{rev}:{path}')


def uid_int(v):
    """Canonical base62 ('0u...') or decimal UID below 2**64, else None."""
    if isinstance(v, bool) or not isinstance(v, (str, int)):
        return None
    v = str(v).strip()
    n = None
    if re.fullmatch(r'0u[1-9A-Za-z][0-9A-Za-z]{0,10}', v):
        n = 0
        for d in v[2:]:
            n = n * 62 + ALPHABET.index(d)
    elif re.fullmatch(r'[1-9][0-9]{0,19}', v):
        n = int(v)
    return n if n is not None and 0 < n < 2 ** 64 else None


def sym_tile(sym):
    isa = next((ISA[t] for t in ISA if re.search(rf'_{t}(_|$)', sym)), None)
    mt = re.search(r'_MT(\d+)x(\d+)x(\d+)_', sym)
    return f'{isa}|{int(mt.group(1))}|{int(mt.group(2))}|{int(mt.group(3))}' if isa and mt else None


def num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return int(f) if f == int(f) and f > 0 else None


def arch_of(text):
    for a in ('gfx1201', 'gfx942', 'gfx950', 'aquavanjaram'):
        if a in text:
            return 'gfx942' if a == 'aquavanjaram' else a
    return None


class Tier:
    def __init__(self):
        self.k = {n: set() for n in KINDS}

    def add(self, kind, value):
        if value is not None and value != '':
            self.k[kind].add(str(value))

    def uid(self, value):
        n = uid_int(value)
        if n is not None:
            self.k['uid'].add(str(n))

    def cell(self, arch, dtype, t0, t1, du, m, n, k, b=1):
        t0, t1, du, m, n, k = (num(x) for x in (t0, t1, du, m, n, k))
        if t0 and t1 and du:
            self.add('tile', f'{arch}|{t0}|{t1}|{du}')
            if dtype:
                self.add('macro', f'{arch}|{dtype}|{t0}|{t1}|{du}')
        if m and n and k:
            self.add('problem', f'{arch}|{m}|{n}|{k}|{num(b) or 1}')


def scan_csv(T, path, text):
    try:
        rows = list(csv.DictReader(io.StringIO(text)))
    except csv.Error:
        return
    if not rows:
        return
    cols = {c.lower(): c for c in rows[0].keys() if c}
    pick = lambda *names: next((cols[n] for n in names if n in cols), None)
    cm, cn, ck, cb = pick('m'), pick('n'), pick('k'), pick('batch', 'b', 'batch_count')
    ca, cd = pick('arch'), pick('dtype')
    c0, c1, cu = pick('mt0'), pick('mt1'), pick('du', 'depthu')
    cs = pick('solution', 'source_index', 'pin')
    for r in rows:
        arch = arch_of(str(r.get(ca, '')) if ca else '') or arch_of(path)
        if not arch:
            continue
        g = lambda c: r.get(c) if c else None
        T.cell(arch, g(cd), g(c0), g(c1), g(cu), g(cm), g(cn), g(ck), g(cb) or 1)
        if cs and arch == 'gfx1201' and num(g(cs)):
            T.add('index', f'gfx1201|{num(g(cs))}')


def scan_text(T, path, text):
    for t in UID_RE.findall(text):
        T.uid(t)
    for s in SYM_RE.findall(text):
        T.add('symbol', hashlib.sha256(s.encode()).hexdigest())
        T.add('tile', sym_tile(s))
    if path.endswith('.csv'):
        scan_csv(T, path, text)


def structured(H, rev):
    f = strict_load(show(rev, 'graph/origami/fresh.json'), 'fresh.json')
    ex = f['exclusions']
    for i in ex['indices']:
        H.add('index', f'gfx1201|{int(i)}')
    for m in ex['macros']:
        H.add('macro', m)
        a, _, t0, t1, du = m.split('|')
        H.add('tile', f'{a}|{t0}|{t1}|{du}')
    for p in ex['problems']:
        H.add('problem', p)
    for s in ex['symbols']:
        H.add('symbol', s)
    for u in ex['uids']:
        H.uid(u)
    if len(f['kernels']) != 8 or len(f['rows']) != 9:
        die('F support changed (expected 8 kernels, 9 rows)')
    for uid, kern in f['kernels'].items():
        H.uid(uid)
        H.add('index', f"{kern['arch']}|{kern['index']}")
        H.add('symbol', kern.get('symbol_sha256'))
    for r in f['rows']:
        c = r['cell']
        H.cell(c['arch'], c['dtype'], c['MT0'], c['MT1'], c['DU'], c['M'], c['N'], c['K'], c['batch'])
        H.uid(r.get('uid'))
    p = strict_load(show(rev, 'graph/origami/panel.json'), 'panel.json')
    for uid, kern in p['kernels'].items():
        H.uid(uid)
        if kern['arch'] == 'gfx1201':
            H.add('index', f"gfx1201|{kern['index']}")
        H.add('symbol', kern.get('symbol_sha256'))
    for i in p['local_id_pins']:
        H.add('index', f'gfx1201|{int(i)}')
    for r in p['rows']:
        c = r['cell']
        H.cell(c['arch'], c['dtype'], c['MT0'], c['MT1'], c['DU'], c['M'], c['N'], c['K'], c['batch'])
        H.uid(r.get('uid'))
        if c['arch'] == 'gfx1201' and r.get('source_index') is not None:
            H.add('index', f"gfx1201|{r['source_index']}")
    s = strict_load(show(rev, 'graph/codex-struct/panel.json'), 'codex-struct panel')
    for pin in s['pins']:
        H.add('index', f"gfx1201|{pin['index']}")
        H.uid(pin['uid'])
        H.add('symbol', pin.get('symbol_sha256'))
        H.cell('gfx1201', 'f16', pin['height'], pin['width'], pin['step'], None, None, None)
    for c in s['cases']:
        H.add('problem', f"gfx1201|{c['rows']}|{c['cols']}|{c['depth']}|1")
    g = strict_load(show(rev, 'graph/eval/graph-mag2-sets.json'), 'graph-mag2-sets')
    for part in ('e', 'identification_union'):
        for kk, vals in g[part].items():
            if not isinstance(vals, list):
                continue
            for v in vals:
                if kk == 'macro_keys':
                    H.add('macro', v)
                    a, _, t0, t1, du = v.split('|')
                    H.add('tile', f'{a}|{t0}|{t1}|{du}')
                elif kk == 'problem_keys' and v.count('|') == 4:
                    H.add('problem', v)
                elif kk == 'uids':
                    H.uid(v)
                elif kk == 'solution_keys' and v.startswith('gfx1201|'):
                    H.add('index', f"gfx1201|{v.split('|')[2]}")
    for group in g['groups']:
        for v in group.get('uids') or []:
            H.uid(v)
        for cell in group['cells']:
            arch = cell['arch']
            m, n, k = (cell['problem'].split('x') + [None] * 3)[:3]
            H.cell(arch, cell.get('dtype'), cell.get('MT0'), cell.get('MT1'), cell.get('DU'), m, n, k, 1)
            for v in cell.get('uids') or []:
                H.uid(v)
            if arch == 'gfx1201' and cell.get('pin') is not None:
                H.add('index', f"gfx1201|{int(cell['pin'])}")
    for name in ('graph/measurements.csv', 'graph/eval/graph-mag2-split.csv'):
        for r in csv.DictReader(io.StringIO(show(rev, name).decode())):
            a = r.get('arch')
            if a not in ARCHES:
                continue
            H.cell(a, r.get('dtype'), r.get('MT0'), r.get('MT1'), r.get('DU'), r.get('M'), r.get('N'), r.get('K'),
                   r.get('batch') or 1)
            if a == 'gfx1201' and num(r.get('solution')):
                H.add('index', f"gfx1201|{num(r['solution'])}")


def top_block(text, key):
    """Lines of one top-level mapping block (2-space keys) of a dict-form logic file."""
    m = re.search(rf'(?m)^{key}:\n', text)
    if not m:
        die(f'logic file has no {key}')
    rest = text[m.end():]
    end = re.search(r'(?m)^[A-Za-z_]', rest)
    return rest[:end.start()] if end else rest


def scalar(block, name):
    vals = re.findall(rf'(?m)^[- ] {name}: (\S+)$', block)
    return vals[0] if len(vals) == 1 else None


def logic_entry(text, index, shape):
    """Independent resolver: ExactLogic must map this exact shape to `index`, and exactly one
    Solutions item must carry SolutionIndex == index.  Returns (uid, mt0, mt1, du, datatype)."""
    if text.count('\nSolutions:\n') != 1 or text.count('\nExactLogic:\n') != 1:
        die('unexpected logic file layout')
    sols = top_block(text, 'Solutions')
    exact = top_block(text, 'ExactLogic')
    items = [it for it in re.split(r'(?m)^(?=- )', sols)
             if re.search(rf'(?m)^[- ] SolutionIndex: {index}$', it)]
    if len(items) != 1:
        die(f'source index {index}: {len(items)} Solutions items')
    dims = ', '.join(str(v) for v in shape)
    if not re.search(rf'(?m)^- - \[{dims}(?:,|\]).*\n  - \[{index},', exact):
        die(f'ExactLogic does not map {shape} to {index}')
    item, default = items[0], top_block(text, 'DefaultSolution')
    get = lambda name: scalar(item, name) if scalar(item, name) is not None else scalar(default, name)
    uid = uid_int(scalar(item, 'SolutionUID'))
    dt = scalar(top_block(text, 'ProblemType'), 'DataType')
    vals = [get(n) for n in ('MacroTile0', 'MacroTile1', 'DepthU')]
    if uid is None or dt is None or not all(v and v.isdigit() for v in vals):
        die(f'source index {index}: missing SolutionUID, DataType or tile')
    return (uid, *(int(v) for v in vals), int(dt))


def p2_incumbents(H, rev):
    """All shipped phase-2 gfx942 incumbents (45 cells), timed or not: UID, macro, tile, problem."""
    rows = list(csv.DictReader(io.StringIO(show(rev, P2_FROZEN).decode())))
    if len(rows) != P2_ROWS:
        die(f'{P2_FROZEN}: expected {P2_ROWS} rows, found {len(rows)}')
    cache, uids = {}, set()
    for r in rows:
        path = f"{LOGIC_942}/{r['group']}/{r['file']}"
        if path not in cache:
            cache[path] = show_repo(rev, path).decode()
        shape = tuple(int(r[k]) for k in ('M', 'N', 'B', 'K'))
        uid, t0, t1, du, dt = logic_entry(cache[path], int(r['solution']), shape)
        if (t0, t1, du) != tuple(int(r[k]) for k in ('mt0', 'mt1', 'depthu')) or dt != int(r['pt_DataType']):
            die(f"P2 cell {r['cell']}: logic tile or dtype differs from the frozen row")
        H.uid(uid)
        H.cell('gfx942', DT_TOKENS[dt], t0, t1, du, shape[0], shape[1], shape[3], shape[2])
        uids.add(uid)
    if len(uids) != P2_ROWS:
        die(f'P2 incumbents: {len(uids)} distinct UIDs, expected {P2_ROWS}')
    return len(uids)


def registered_row(H, r, what):
    """One registered (arch, uid, symbol, macro, problem, cell) row; fail closed on any inconsistency."""
    c = r['cell']
    arch = r['arch']
    if c['arch'] != arch or arch not in ARCHES or uid_int(r['uid']) is None or not HEX64.fullmatch(r['symbol']):
        die(f"{what} row {r.get('id')}: malformed identity")
    if r['problem'] != f"{arch}|{c['M']}|{c['N']}|{c['K']}|{c['batch']}":
        die(f"{what} row {r.get('id')}: problem key does not match its cell")
    if r['macro'] != f"{arch}|{c['dtype']}|{c['MT0']}|{c['MT1']}|{c['DU']}":
        die(f"{what} row {r.get('id')}: macro key does not match its cell")
    H.uid(r['uid'])
    H.add('symbol', r['symbol'])
    H.add('macro', r['macro'])
    H.add('problem', r['problem'])
    H.cell(arch, c['dtype'], c['MT0'], c['MT1'], c['DU'], c['M'], c['N'], c['K'], c['batch'])


def body_of(kernel, what):
    b = kernel['abi']['text_sha256']
    if not HEX64.fullmatch(b):
        die(f'{what}: malformed kernel body hash')
    return b


def phase5(H, base, split):
    """Phase-5 registrations; the registration is the exposure set (refusals and unpriced rows included)."""
    raw = show(base, DEMAND_PANEL)
    if hashlib.sha256(raw).hexdigest() != DEMAND_PANEL_SHA256:
        die('demand panel is not the approved A6 registration')
    a = strict_load(raw.decode(), 'demand panel')
    if not len(a['rows']) == len(a['kernels']) == DEMAND_ROWS or {r['uid'] for r in a['rows']} != set(a['kernels']):
        die('demand registration incomplete')
    aliases, bodies = set(), set()
    for r in a['rows']:
        ident = {'index': r['index'], 'symbol': r['symbol'], 'uid': r['uid']}
        if ident not in a['kernels'][r['uid']]['aliases']:
            die(f"demand row {r['id']}: identity is not among its kernel's declared aliases")
        registered_row(H, r, 'demand')
    for uid, k in a['kernels'].items():
        bodies.add(body_of(k, f'demand kernel {uid}'))
        for al in k['aliases']:
            if uid_int(al['uid']) is None or not HEX64.fullmatch(al['symbol']):
                die(f'demand kernel {uid}: malformed alias')
            H.uid(al['uid'])
            H.add('symbol', al['symbol'])
            aliases.add(al['uid'])
    try:
        git('merge-base', '--is-ancestor', split, SPLIT_BRANCH)
    except SystemExit:
        die(f'--split {split} is not on {SPLIT_BRANCH}')
    raw = show(split, SPLIT_PLAN)
    if hashlib.sha256(raw).hexdigest() != SPLIT_PLAN_SHA256:
        die('split plan is not the approved B1 registration')
    if show(SPLIT_BRANCH, SPLIT_PLAN) != raw:
        die('split registration changed after approval')
    b = strict_load(raw.decode(), 'split plan')
    if len(b['rows']) != SPLIT_ROWS or len({r['id'] for r in b['rows']}) != SPLIT_ROWS:
        die('split registration incomplete')
    split_bodies = set()
    for r in b['rows']:
        registered_row(H, r, 'split')
        k = b['panels'][r['arch']]['kernels'][r['uid']]
        split_bodies.add(body_of(k, f"split kernel {r['uid']}"))
        if r['arch'] == 'gfx1201':
            H.add('index', f"gfx1201|{int(r['index'])}")
    for x in bodies | split_bodies:
        H.add('body', x)
    return {'demand': {'path': DEMAND_PANEL, 'sha256': DEMAND_PANEL_SHA256, 'rows': len(a['rows']),
                       'alias_uids': len(aliases), 'bodies': len(bodies)},
            'split': {'path': SPLIT_PLAN, 'revision': split, 'sha256': SPLIT_PLAN_SHA256, 'rows': len(b['rows']),
                      'uids': len({r['uid'] for r in b['rows']}), 'bodies': len(split_bodies)}}


def followups(H, base):
    """Phase-5 follow-up registrations (steer-5 T47 item 6): kstart K1/K5 frames with aliases and bodies, and the
    splitx B20 crosswalk.  Registration = exposure: the 9 never-acquired K5 rows are included."""
    out = {}
    for name, path, digest, nrows in KSTART:
        raw = show(base, path)
        if hashlib.sha256(raw).hexdigest() != digest:
            die(f'kstart {name} is not the approved registration')
        d = strict_load(raw.decode(), f'kstart {name}')
        rows, kernels = d['rows'], d['kernels']
        if len(rows) != nrows or len({r['id'] for r in rows}) != nrows or {r['uid'] for r in rows} != set(kernels):
            die(f'kstart {name} registration incomplete')
        bodies, aliases = set(), set()
        for r in rows:
            registered_row(H, r, f'kstart {name}')
            k = kernels[r['uid']]
            if r['body'] != body_of(k, f"kstart {name} kernel {r['uid']}"):
                die(f"kstart {name} row {r['id']}: row body differs from its kernel body")
            if {'index': r['index'], 'symbol': r['symbol'], 'uid': r['uid']} not in k['aliases']:
                die(f"kstart {name} row {r['id']}: identity is not among its kernel's declared aliases")
        for uid, k in kernels.items():
            bodies.add(body_of(k, f'kstart {name} kernel {uid}'))
            for al in k['aliases']:
                if uid_int(al['uid']) is None or not HEX64.fullmatch(al['symbol']):
                    die(f'kstart {name} kernel {uid}: malformed alias')
                H.uid(al['uid'])
                H.add('symbol', al['symbol'])
                aliases.add(al['uid'])
        for x in bodies:
            H.add('body', x)
        out[f'kstart_{name}'] = {'path': path, 'sha256': digest, 'rows': len(rows), 'uids': len(kernels),
                                 'alias_uids': len(aliases), 'bodies': len(bodies)}
    raw = show(base, SPLIT_ALIASES)
    if hashlib.sha256(raw).hexdigest() != SPLIT_ALIASES_SHA256:
        die('splitx alias crosswalk is not the B20 file')
    x = strict_load(raw.decode(), 'splitx aliases')
    summary = {}
    for arch, panel in sorted(x['panels'].items()):
        if arch not in ARCHES:
            die(f'splitx aliases: unknown arch {arch}')
        n_alias, bodies = 0, set()
        for body, g in panel['groups'].items():
            if not HEX64.fullmatch(body) or not re.fullmatch(rf'{arch}\|[a-z0-9]+\|\d+\|\d+\|\d+', g['macro']):
                die(f'splitx aliases {arch}: malformed group')
            H.add('body', body)
            H.add('macro', g['macro'])
            _, _, t0, t1, du = g['macro'].split('|')
            H.add('tile', f'{arch}|{int(t0)}|{int(t1)}|{int(du)}')
            bodies.add(body)
            for al in g['aliases']:
                if uid_int(al['uid']) is None or not HEX64.fullmatch(al['symbol']):
                    die(f'splitx aliases {arch}: malformed alias')
                H.uid(al['uid'])
                H.add('symbol', al['symbol'])
                if arch == 'gfx1201':
                    H.add('index', f"gfx1201|{int(al['index'])}")
                n_alias += 1
        for c in panel['collisions']:
            H.uid(c['uid'])
            H.add('symbol', c['symbol'])
            H.add('body', c['body'])
            H.add('macro', c['macro'])
            if arch == 'gfx1201':
                H.add('index', f"gfx1201|{int(c['index'])}")
        summary[arch] = {'groups': len(panel['groups']), 'aliases': n_alias, 'collisions': len(panel['collisions'])}
    out['splitx_aliases'] = {'path': SPLIT_ALIASES, 'sha256': SPLIT_ALIASES_SHA256, 'panels': summary}
    return out


def tracked(rev, sub):
    out = git('ls-tree', '-r', '--name-only', rev, '--', f'{ROOT}/{sub}').decode().split('\n')
    return [p[len(ROOT) + 1:] for p in out if p]


def finish(T):
    keys = {n: sorted(v) for n, v in T.k.items()}
    keys['uid'] = sorted(T.k['uid'], key=int)
    return keys


def build(a):
    H, S = Tier(), Tier()
    revs = {name: git('rev-parse', getattr(a, name)).decode().strip() for name in ('base', 'ext', 'split')}
    for path in REQUIRED:
        show(revs['base'], path)
    for path in EXT_REQUIRED:
        show(revs['ext'], path)
    structured(H, revs['base'])
    p2 = p2_incumbents(H, revs['base'])
    p5 = phase5(H, revs['base'], revs['split'])
    if show(revs['base'], SPLIT_PLAN) != show(revs['split'], SPLIT_PLAN):
        die('split plan on base differs from the B1 registration')
    p6 = followups(H, revs['base'])
    scanned, promoted = 0, []
    for which, subs, hard in (('base', ('data', 'graph', 'bench'), HARD_BASE), ('ext', ('data', 'graph'), HARD_EXT)):
        for path in (p for s in subs for p in tracked(revs[which], s)):
            if not path.endswith(('.csv', '.json', '.txt', '.md', '.yaml', '.tsv')) or path.startswith(('graph/steer5/', 'graph/steer6/')):
                continue
            blob = show(revs[which], path)
            if len(blob) > 64 * 2 ** 20:
                continue
            target = H if hard.match(path) else S
            if target is H:
                promoted.append(f'{which}:{path}')
            scan_text(target, path, blob.decode('utf-8', 'replace'))
            scanned += 1
    cp = strict_load(show(revs['ext'], 'graph/origami/counter-pins.json'), 'counter-pins')
    for key, rec in cp['records'].items():
        arch = key.split(':')[0]
        H.uid(rec['incumbent'])
        for arm in rec['pins'].values():
            for field in ('name', 'symbol'):
                if arm.get(field):
                    H.add('symbol', hashlib.sha256(arm[field].encode()).hexdigest())
                    H.add('tile', sym_tile(arm[field]))
        mm = re.search(r'-m (\d+) -n (\d+) -k (\d+) --batch_count (\d+)', rec['args'])
        if mm:
            H.add('problem', f'{arch}|{mm.group(1)}|{mm.group(2)}|{mm.group(3)}|{mm.group(4)}')
    hard, soft = finish(H), finish(S)
    out = {'schema': SCHEMA,
           'about': 'exposed kernel and problem keys through phase-5 registrations and their follow-ups (audit list '
                    'for phase-6 kernel disjointness; not a ranking or selector)',
           'revisions': revs, 'files_scanned': scanned, 'hard_files': sorted(promoted),
           'tiers': {'hard': 'phase<=4 evaluation and identification sets (structured sources, all shipped P2 '
                             'gfx942 incumbents resolved from logic, plus the promoted CDNA data files and ext '
                             'counter/edit records listed in hard_files) and the phase-5 demand A6 and splitx B1 '
                             'registrations with aliases and bodies (see phase5), the kstart K1/K5 frames with aliases and bodies '
                             'and the splitx B20 crosswalk (see phase5_followups); an incumbent with any recorded '
                             'outcome under any edit, or any phase-5 registration, is excluded; declarations never admit it',
                     'soft': 'any other UID, kernel symbol, problem or tile mentioned in tracked data/graph/bench '
                             'files; exposure of some outcome, possibly of a different edit'},
           'rule': 'admit: hard hit or undeclared soft hit fails; lookup: hard hit fails; tile-only is info; '
                   'admit is an exclusion screen, not authentication of identities against a device table',
           'p2_incumbents_resolved': p2,
           'phase5': p5,
           'phase5_followups': p6,
           'counts': {t: {n: len(v) for n, v in keys.items()} for t, keys in (('hard', hard), ('soft', soft))},
           'keys': {'hard': hard, 'soft': soft}}
    text = json.dumps(out, indent=1, sort_keys=True) + '\n'
    open(a.out, 'w').write(text)
    print(f'wrote {a.out} sha256={hashlib.sha256(text.encode()).hexdigest()} files={scanned} hard_files={len(promoted)}')
    for t in ('hard', 'soft'):
        print(t, ' '.join(f'{n}={c}' for n, c in out['counts'][t].items()))


def load_ledger(a):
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
    for r in led['revisions'].values():
        if not re.fullmatch(r'[0-9a-f]{40}', r):
            die('ledger revision malformed')
    return {t: {n: set(led['keys'][t][n]) for n in KINDS} for t in ('hard', 'soft')}


def validate(i, c, complete, release):
    if not isinstance(c, dict):
        die(f'candidate {i}: not an object')
    extra = set(c) - CAND_FIELDS
    if extra:
        die(f'candidate {i}: unknown field(s) {sorted(extra)}')
    arch = c.get('arch')
    if arch is not None and arch not in ARCHES:
        die(f'candidate {i}: unknown arch {arch!r}')
    if c.get('uid') is not None and uid_int(c['uid']) is None:
        die(f'candidate {i}: malformed or out-of-range uid {c["uid"]!r}')
    if c.get('index') is not None and (isinstance(c['index'], bool) or not isinstance(c['index'], int) or c['index'] < 0):
        die(f'candidate {i}: index must be a non-negative integer')
    sym = c.get('symbol')
    if sym is not None and not (isinstance(sym, str) and (re.fullmatch(r'[0-9a-f]{64}', sym) or SYM_RE.fullmatch(sym))):
        die(f'candidate {i}: symbol must be a Cijk_ kernel name or its sha256')
    body = c.get('body')
    if body is not None and not (isinstance(body, str) and HEX64.fullmatch(body)):
        die(f'candidate {i}: body must be the 64-hex sha256 of the kernel code-object text')
    for kind, pat in (('macro', r'(gfx[0-9]+)\|([a-z0-9]+)\|[1-9][0-9]*\|[1-9][0-9]*\|[1-9][0-9]*'),
                      ('problem', r'(gfx[0-9]+)\|[1-9][0-9]*\|[1-9][0-9]*\|[1-9][0-9]*\|[1-9][0-9]*'),
                      ('tile', r'(gfx[0-9]+)\|[1-9][0-9]*\|[1-9][0-9]*\|[1-9][0-9]*')):
        v = c.get(kind)
        if v is None:
            continue
        m = re.fullmatch(pat, v) if isinstance(v, str) else None
        if not m or m.group(1) not in ARCHES or (arch and m.group(1) != arch):
            die(f'candidate {i}: malformed {kind} {v!r} (or arch mismatch)')
        if kind == 'macro' and m.group(2) not in DTYPES:
            die(f'candidate {i}: unknown dtype in macro {v!r}')
    mt = None
    if c.get('macro') is not None:
        a_, _, t0, t1, du = c['macro'].split('|')
        mt = f'{a_}|{int(t0)}|{int(t1)}|{int(du)}'
    st = sym_tile(sym) if isinstance(sym, str) and SYM_RE.fullmatch(sym) else None
    if st and arch and st.split('|')[0] != arch:
        die(f'candidate {i}: kernel name ISA {st.split("|")[0]} differs from arch {arch}')
    for label, a_t, b_t in (('tile vs macro', c.get('tile'), mt), ('kernel name vs macro', st, mt),
                            ('tile vs kernel name', c.get('tile'), st)):
        if a_t and b_t and a_t != b_t:
            die(f'candidate {i}: {label} inconsistent ({a_t} != {b_t})')
    ds = c.get('declared_soft', [])
    if not isinstance(ds, list) or not all(isinstance(x, str) for x in ds):
        die(f'candidate {i}: declared_soft must be a list of strings')
    if complete:
        missing = [f for f in ('id', 'arch', 'uid', 'index', 'symbol', 'body', 'macro', 'problem', 'build')
                   if c.get(f) is None]
        if missing:
            die(f'candidate {i}: admission needs the complete identity tuple; missing {missing}')
        if c['build'] != release:
            die(f'candidate {i}: build {c["build"]!r} is not the declared release')
    elif not any(c.get(f) is not None for f in ('uid', 'symbol', 'body', 'macro', 'problem', 'index')):
        die(f'candidate {i}: no identity key')


def sym_hash(sym):
    if not sym:
        return None
    return sym if re.fullmatch(r'[0-9a-f]{64}', sym) else hashlib.sha256(sym.encode()).hexdigest()


def crosswalk(cands):
    """One-to-one identity within each (arch, build): index <-> uid <-> symbol.  The same kernel may
    appear on several problems; two different identities may not share any of the three keys.
    Each identity key also determines one body and one macro (identity -> body, identity -> macro),
    but not the reverse: real aliases share a body and different kernels may share a macro."""
    maps = {}
    for i, c in enumerate(cands):
        ident = {'index': c.get('index'), 'symbol': sym_hash(c.get('symbol')),
                 'uid': uid_int(c['uid']) if c.get('uid') is not None else None}
        for src in ident:
            for dst in ident:
                if src == dst or ident[src] is None or ident[dst] is None:
                    continue
                m = maps.setdefault((c.get('arch'), c.get('build'), src, dst), {})
                seen = m.setdefault(ident[src], (ident[dst], c.get('id', i)))
                if seen[0] != ident[dst]:
                    die(f'candidate {c.get("id", i)}: {src} {ident[src]} maps to two {dst}s '
                        f'(also candidate {seen[1]}); the crosswalk must be one-to-one within a release')
            for dep in ('body', 'macro'):
                if ident[src] is None or c.get(dep) is None:
                    continue
                m = maps.setdefault((c.get('arch'), c.get('build'), src, dep), {})
                seen = m.setdefault(ident[src], (c[dep], c.get('id', i)))
                if seen[0] != c[dep]:
                    die(f'candidate {c.get("id", i)}: {src} {ident[src]} has two {dep} values '
                        f'(also candidate {seen[1]}); an identity determines one {dep} within a release')


def check(a, complete):
    tiers = load_ledger(a)
    if complete and not re.fullmatch(r'[0-9a-f]{64}', a.release or ''):
        die('--release must be the 64-hex sha256 of the library the panel runs')
    cands = strict_load(open(a.candidates, 'rb').read().decode(), 'candidates')
    if not isinstance(cands, list) or not cands:
        die('candidates must be a non-empty list')
    ids = [c.get('id') for c in cands if isinstance(c, dict)]
    if complete and len(set(ids)) != len(ids):
        die('candidate ids must be unique')
    report = {'VIOLATION': [], 'UNDECLARED-SOFT': [], 'warning': [], 'info': []}
    for i, c in enumerate(cands):
        validate(i, c, complete, a.release)
    crosswalk(cands)
    for i, c in enumerate(cands):
        u = uid_int(c['uid']) if c.get('uid') is not None else None
        sym = c.get('symbol')
        h = sym_hash(sym)
        tile = c.get('tile') or (sym_tile(sym) if sym and not re.fullmatch(r'[0-9a-f]{64}', sym) else None)
        found = {}
        for t in ('hard', 'soft'):
            K, f = tiers[t], []
            if u is not None and str(u) in K['uid']:
                f.append(f'uid:{c["uid"]}')
            if h and h in K['symbol']:
                f.append(f'symbol:{h[:12]}')
            if c.get('body') and c['body'] in K['body']:
                f.append(f"body:{c['body'][:12]}")
            if c.get('index') is not None and c.get('arch') == 'gfx1201' and f"gfx1201|{c['index']}" in K['index']:
                f.append(f'index:{c["index"]}')
            for kind in ('macro', 'problem'):
                if c.get(kind) and c[kind] in K[kind]:
                    f.append(f'{kind}:{c[kind]}')
            found[t] = f
        tiles = [f'{t} tile:{tile}' for t in ('hard', 'soft') if tile and tile in tiers[t]['tile']]
        cid = c.get('id', i)
        if found['hard']:
            report['VIOLATION'].append((cid, found['hard']))
        elif found['soft']:
            undeclared = [x for x in found['soft'] if x not in c.get('declared_soft', [])]
            if complete and undeclared:
                report['UNDECLARED-SOFT'].append((cid, undeclared))
            else:
                report['warning'].append((cid, found['soft']))
        elif tiles:
            report['info'].append((cid, tiles))
    for label, items in report.items():
        for cid, f in items:
            print(f'{label} {cid}: ' + '; '.join(f))
    print(f"{len(cands)} candidates: " + ', '.join(f'{len(v)} {k}' for k, v in report.items()))
    print('scope: exclusion screen; identities are not authenticated against the release device table')
    sys.exit(1 if report['VIOLATION'] or report['UNDECLARED-SOFT'] else 0)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build')
    b.add_argument('--base', default='origin/polymorphic-tensile')
    b.add_argument('--ext', default='origin/pt/codex-origami-ext')
    b.add_argument('--split', default='5ecb01fd1f70909cb81dbd74ced6631c74df19a6')
    b.add_argument('--out', default='graph/steer6/exposure-ledger.json')
    for name in ('lookup', 'admit'):
        c = sub.add_parser(name)
        c.add_argument('candidates')
        c.add_argument('--ledger', default='graph/steer6/exposure-ledger.json')
        c.add_argument('--ledger-sha256', required=True)
        c.add_argument('--release', default=None)
    a = ap.parse_args()
    if a.cmd == 'build':
        build(a)
    else:
        check(a, a.cmd == 'admit')


if __name__ == '__main__':
    main()
