#!/usr/bin/env python3
"""Independent exposure ledger for phase-5 panels (steering audit, not a selector).

Usage:
  python3 tools/steer5/exposure_ledger.py build [--base REV] [--ext REV] [--out graph/steer5/exposure-ledger.json]
  python3 tools/steer5/exposure_ledger.py lookup CANDIDATES.json --ledger-sha256 HEX [--ledger PATH]
  python3 tools/steer5/exposure_ledger.py admit  CANDIDATES.json --ledger-sha256 HEX --release HEX [--ledger PATH]

build   Reads committed objects only (git show REV:path), never the working tree.
        HARD tier = phase<=4 evaluation and identification sets: E/STRUCT panel, codex-struct pins and
        cases, F (rows, kernels, exclusion lists), every graph-mag2 group cell (gfx1201 and gfx942,
        including M3/phase-2 Stream-K), graph-mag2-split.csv, graph/measurements.csv, the CDNA
        feature-enable / codex-ws / graph-mag Stream-K data files (UIDs, kernel symbols, problems,
        tiles, including declined plans), and every UID and symbol in the ext counter and ext edit
        records (incumbent and edit arms).
        SOFT tier = any other UID, kernel symbol, problem or tile mentioned in tracked
        polymorphic-tensile/{data,graph,bench} files on base and ext.
lookup  Optional diagnostic for partial identities. Exit 1 on any hard hit.
admit   Final admission: every candidate must carry the complete tuple
        {id, arch, uid, index, symbol, macro, problem, build}; build must equal --release (the
        sha256 of the library the panel runs); soft hits must be listed in the candidate's
        declared_soft list; exit 1 on any hard hit, undeclared soft hit or malformed record.
Both check modes authenticate the ledger bytes (--ledger-sha256), verify its internal counts and
ordering, and reject duplicate JSON keys, unknown fields, non-canonical or >= 2**64 UIDs and
malformed keys.  Fail closed everywhere.
"""
import argparse, csv, hashlib, io, json, re, subprocess, sys

ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
UID_RE = re.compile(r'\b0u[1-9A-Za-z][0-9A-Za-z]{5,10}\b')
SYM_RE = re.compile(r'\bCijk_[A-Za-z0-9_]+')
ISA = {'ISA942': 'gfx942', 'ISA950': 'gfx950', 'ISA1201': 'gfx1201'}
ARCHES = ('gfx1201', 'gfx942', 'gfx950')
DTYPES = ('f16', 'bf16', 'f32', 'f64', 'xf32', 'fp8', 'bf8', 'i8', 'i32', 'f8', 'b8', 'c64', 'c128', 'i8x4', 'i64')
KINDS = ('uid', 'index', 'macro', 'tile', 'problem', 'symbol')
SCHEMA = 'polymorphic-tensile/steer5-exposure-ledger/3'
ROOT = 'polymorphic-tensile'
REQUIRED = ['graph/origami/fresh.json', 'graph/origami/panel.json', 'graph/codex-struct/panel.json',
            'graph/eval/graph-mag2-sets.json', 'graph/eval/graph-mag2-split.csv', 'graph/measurements.csv']
EXT_REQUIRED = ['graph/origami/counter-pins.json']
# phase<=4 CDNA evaluation/identification files promoted to the hard tier (token + CSV scan)
HARD_BASE = re.compile(r'^data/(feature_enable_.*gfx9(42|50)|codex_ws_|graph_mag2?_sk_|graph_mag2?_.*gfx942)')
HARD_EXT = re.compile(r'^graph/(origami/counter-|edits/codex-origami-ext-)')
CAND_FIELDS = {'id', 'arch', 'uid', 'index', 'symbol', 'macro', 'tile', 'problem', 'build', 'declared_soft'}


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


def tracked(rev, sub):
    out = git('ls-tree', '-r', '--name-only', rev, '--', f'{ROOT}/{sub}').decode().split('\n')
    return [p[len(ROOT) + 1:] for p in out if p]


def finish(T):
    keys = {n: sorted(v) for n, v in T.k.items()}
    keys['uid'] = sorted(T.k['uid'], key=int)
    return keys


def build(a):
    H, S = Tier(), Tier()
    revs = {'base': git('rev-parse', a.base).decode().strip(), 'ext': git('rev-parse', a.ext).decode().strip()}
    for path in REQUIRED:
        show(revs['base'], path)
    for path in EXT_REQUIRED:
        show(revs['ext'], path)
    structured(H, revs['base'])
    scanned, promoted = 0, []
    for which, subs, hard in (('base', ('data', 'graph', 'bench'), HARD_BASE), ('ext', ('data', 'graph'), HARD_EXT)):
        for path in (p for s in subs for p in tracked(revs[which], s)):
            if not path.endswith(('.csv', '.json', '.txt', '.md', '.yaml', '.tsv')) or path.startswith('graph/steer5/'):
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
           'about': 'exposed kernel and problem keys before phase 5 (audit list for kernel disjointness; not a ranking or selector)',
           'revisions': revs, 'files_scanned': scanned, 'hard_files': sorted(promoted),
           'tiers': {'hard': 'phase<=4 evaluation and identification sets (structured sources plus the promoted '
                             'CDNA data files and ext counter/edit records listed in hard_files)',
                     'soft': 'any other UID, kernel symbol, problem or tile mentioned in tracked data/graph/bench '
                             'files; exposure of some outcome, possibly of a different edit'},
           'rule': 'admit: hard hit or undeclared soft hit fails; lookup: hard hit fails; tile-only is info',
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
    ds = c.get('declared_soft', [])
    if not isinstance(ds, list) or not all(isinstance(x, str) for x in ds):
        die(f'candidate {i}: declared_soft must be a list of strings')
    if complete:
        missing = [f for f in ('id', 'arch', 'uid', 'index', 'symbol', 'macro', 'problem', 'build') if c.get(f) is None]
        if missing:
            die(f'candidate {i}: admission needs the complete identity tuple; missing {missing}')
        if c['build'] != release:
            die(f'candidate {i}: build {c["build"]!r} is not the declared release')
    elif not any(c.get(f) is not None for f in ('uid', 'symbol', 'macro', 'problem', 'index')):
        die(f'candidate {i}: no identity key')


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
        u = uid_int(c['uid']) if c.get('uid') is not None else None
        sym = c.get('symbol')
        h = None
        if sym:
            h = sym if re.fullmatch(r'[0-9a-f]{64}', sym) else hashlib.sha256(sym.encode()).hexdigest()
        tile = c.get('tile') or (sym_tile(sym) if sym and not re.fullmatch(r'[0-9a-f]{64}', sym) else None)
        found = {}
        for t in ('hard', 'soft'):
            K, f = tiers[t], []
            if u is not None and str(u) in K['uid']:
                f.append(f'uid:{c["uid"]}')
            if h and h in K['symbol']:
                f.append(f'symbol:{h[:12]}')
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
    sys.exit(1 if report['VIOLATION'] or report['UNDECLARED-SOFT'] else 0)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build')
    b.add_argument('--base', default='origin/polymorphic-tensile')
    b.add_argument('--ext', default='origin/pt/codex-origami-ext')
    b.add_argument('--out', default='graph/steer5/exposure-ledger.json')
    for name in ('lookup', 'admit'):
        c = sub.add_parser(name)
        c.add_argument('candidates')
        c.add_argument('--ledger', default='graph/steer5/exposure-ledger.json')
        c.add_argument('--ledger-sha256', required=True)
        c.add_argument('--release', default=None)
    a = ap.parse_args()
    if a.cmd == 'build':
        build(a)
    else:
        check(a, a.cmd == 'admit')


if __name__ == '__main__':
    main()
