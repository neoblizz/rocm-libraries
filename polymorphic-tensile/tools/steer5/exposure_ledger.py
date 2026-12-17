#!/usr/bin/env python3
"""Independent exposure ledger for phase-5 panels (steering audit, not a selector).

Usage:
  python3 tools/steer5/exposure_ledger.py build [--base REV] [--ext REV] [--out graph/steer5/exposure-ledger.json]
  python3 tools/steer5/exposure_ledger.py check CANDIDATES.json [--ledger graph/steer5/exposure-ledger.json]

build: reads committed objects only (git show REV:path), never the working tree, so the ledger is
pinned to commits.  Sources: F registration (exclusions, kernels, rows), the E/STRUCT panel,
codex-struct pins and cases, graph-mag2 sets, graph/measurements.csv, every tracked text file
under polymorphic-tensile/{data,graph,bench} (token scan for base62 UIDs and Cijk_ kernel symbols,
CSV scan for problem and tile columns), and the ext branch's graph/ and data/ files.
check: CANDIDATES.json is a list of objects with any of: arch, uid (base62 or decimal), index,
build (library build id, required to compare indices on CDNA), macro (arch|dtype|MT0|MT1|DU),
tile (arch|MT0|MT1|DU), problem (arch|M|N|K|batch), symbol (kernel name or its sha256).
Exit 0 only when no candidate hits a HARD key (phase<=4 evaluation/identification sets); SOFT hits
(other tracked mentions) are warnings to declare; tile-only hits are info.
Fails closed on missing sources, malformed JSON or candidates without any identity key.
"""
import argparse, csv, hashlib, io, json, re, subprocess, sys

ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
UID_RE = re.compile(r'\b0u[1-9A-Za-z][0-9A-Za-z]{5,10}\b')
SYM_RE = re.compile(r'\bCijk_[A-Za-z0-9_]+')
ISA = {'ISA942': 'gfx942', 'ISA950': 'gfx950', 'ISA1201': 'gfx1201', 'ISA1200': 'gfx1200'}
ROOT = 'polymorphic-tensile'
REQUIRED = ['graph/origami/fresh.json', 'graph/origami/panel.json', 'graph/codex-struct/panel.json',
            'graph/eval/graph-mag2-sets.json', 'graph/measurements.csv']
EXT_REQUIRED = ['graph/origami/counter-pins.json']


def die(msg):
    sys.exit(f'exposure_ledger: {msg}')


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
    v = str(v).strip()
    if re.fullmatch(r'0u[1-9A-Za-z][0-9A-Za-z]{0,10}', v):
        n = 0
        for d in v[2:]:
            n = n * 62 + ALPHABET.index(d)
        return n
    if re.fullmatch(r'[1-9][0-9]{5,19}', v):
        n = int(v)
        if n < 2 ** 64:
            return n
    return None


def sym_macro(sym):
    """(arch, tile) from a kernel symbol; dtype is not decoded (tile keys are info-level)."""
    isa = next((ISA[t] for t in ISA if f'_{t}_' in sym or sym.endswith('_' + t)), None)
    mt = re.search(r'_MT(\d+)x(\d+)x(\d+)_', sym)
    if not (isa and mt):
        return None
    return f'{isa}|{mt.group(1)}|{mt.group(2)}|{mt.group(3)}'


class Ledger:
    def __init__(self):
        self.k = {n: set() for n in ('uid', 'index', 'macro', 'tile', 'problem', 'symbol')}
        self.src = {}

    def add(self, kind, value):
        if value is not None and value != '':
            self.k[kind].add(value)


def arch_of(text, default=None):
    for a in ('gfx1201', 'gfx942', 'gfx950', 'aquavanjaram'):
        if a in text:
            return 'gfx942' if a == 'aquavanjaram' else a
    return default


def num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return int(f) if f == int(f) and f > 0 else None


def scan_csv(L, path, text):
    try:
        rows = list(csv.DictReader(io.StringIO(text)))
    except csv.Error:
        return
    if not rows:
        return
    cols = {c.lower(): c for c in rows[0].keys() if c}
    pick = lambda *names: next((cols[n] for n in names if n in cols), None)
    cm, cn, ck = pick('m'), pick('n'), pick('k')
    cb = pick('batch', 'b', 'batch_count')
    ca, cd = pick('arch'), pick('dtype')
    c0, c1, cu = pick('mt0'), pick('mt1'), pick('du', 'depthu')
    cs = pick('solution', 'index', 'source_index', 'pin')
    for r in rows:
        arch = arch_of(str(r.get(ca, '')) if ca else '', None) or arch_of(path)
        if not arch:
            continue
        m, n, k = (num(r.get(c)) if c else None for c in (cm, cn, ck))
        b = num(r.get(cb)) if cb else 1
        if m and n and k:
            L.add('problem', f'{arch}|{m}|{n}|{k}|{b or 1}')
        t0, t1, du = (num(r.get(c)) if c else None for c in (c0, c1, cu))
        if t0 and t1 and du:
            L.add('tile', f'{arch}|{t0}|{t1}|{du}')
            if cd and r.get(cd):
                L.add('macro', f'{arch}|{r[cd]}|{t0}|{t1}|{du}')
        if cs and arch == 'gfx1201' and num(r.get(cs)):
            L.add('index', f'gfx1201|{num(r.get(cs))}')


def scan_text(L, path, text):
    for t in UID_RE.findall(text):
        L.add('uid', uid_int(t))
    for s in SYM_RE.findall(text):
        L.add('symbol', hashlib.sha256(s.encode()).hexdigest())
        L.add('tile', sym_macro(s))
    if path.endswith('.csv'):
        scan_csv(L, path, text)


def structured(L, rev):
    f = json.loads(show(rev, 'graph/origami/fresh.json'))
    ex = f['exclusions']
    for i in ex['indices']:
        L.add('index', f'gfx1201|{int(i)}')
    for m in ex['macros']:
        L.add('macro', m)
        a, _, t0, t1, du = m.split('|')
        L.add('tile', f'{a}|{t0}|{t1}|{du}')
    for p in ex['problems']:
        L.add('problem', p)
    for s in ex['symbols']:
        L.add('symbol', s)
    for u in ex['uids']:
        L.add('uid', uid_int(u))
    for uid, kern in f['kernels'].items():
        L.add('uid', uid_int(uid))
        L.add('index', f"{kern['arch']}|{kern['index']}")
        L.add('symbol', kern.get('symbol_sha256'))
    for r in f['rows']:
        c = r['cell']
        L.add('macro', f"{c['arch']}|{c['dtype']}|{c['MT0']}|{c['MT1']}|{c['DU']}")
        L.add('tile', f"{c['arch']}|{c['MT0']}|{c['MT1']}|{c['DU']}")
        L.add('problem', f"{c['arch']}|{c['M']}|{c['N']}|{c['K']}|{c['batch']}")
        L.add('uid', uid_int(r['uid']) if r.get('uid') else None)
    p = json.loads(show(rev, 'graph/origami/panel.json'))
    for uid, kern in p['kernels'].items():
        L.add('uid', uid_int(uid))
        if kern['arch'] == 'gfx1201':
            L.add('index', f"gfx1201|{kern['index']}")
        L.add('symbol', kern.get('symbol_sha256'))
    for i in p['local_id_pins']:
        L.add('index', f'gfx1201|{int(i)}')
    for r in p['rows']:
        c = r['cell']
        L.add('macro', f"{c['arch']}|{c['dtype']}|{c['MT0']}|{c['MT1']}|{c['DU']}")
        L.add('tile', f"{c['arch']}|{c['MT0']}|{c['MT1']}|{c['DU']}")
        L.add('problem', f"{c['arch']}|{c['M']}|{c['N']}|{c['K']}|{c['batch']}")
        if r.get('uid'):
            L.add('uid', uid_int(r['uid']))
        if c['arch'] == 'gfx1201' and r.get('source_index') is not None:
            L.add('index', f"gfx1201|{r['source_index']}")
    s = json.loads(show(rev, 'graph/codex-struct/panel.json'))
    tiles = {}
    for pin in s['pins']:
        L.add('index', f"gfx1201|{pin['index']}")
        L.add('uid', uid_int(pin['uid']))
        L.add('symbol', pin.get('symbol_sha256'))
        L.add('macro', f"gfx1201|f16|{pin['height']}|{pin['width']}|{pin['step']}")
        L.add('tile', f"gfx1201|{pin['height']}|{pin['width']}|{pin['step']}")
        tiles[pin['index']] = pin
    for c in s['cases']:
        L.add('problem', f"gfx1201|{c['rows']}|{c['cols']}|{c['depth']}|1")
    g = json.loads(show(rev, 'graph/eval/graph-mag2-sets.json'))
    for part in ('e', 'identification_union'):
        for kk, vals in g[part].items():
            if not isinstance(vals, list):
                continue
            for v in vals:
                if kk == 'macro_keys':
                    L.add('macro', v)
                    a, _, t0, t1, du = v.split('|')
                    L.add('tile', f'{a}|{t0}|{t1}|{du}')
                elif kk == 'problem_keys':
                    L.add('problem', v if v.count('|') == 4 else None)
                elif kk == 'uids':
                    L.add('uid', uid_int(v))
                elif kk == 'solution_keys':
                    a, _, idx = v.split('|')
                    if a == 'gfx1201':
                        L.add('index', f'gfx1201|{idx}')
    m = show(rev, 'graph/measurements.csv').decode()
    for r in csv.DictReader(io.StringIO(m)):
        a = r['arch']
        if all(num(r[c]) for c in ('M', 'N', 'K')):
            L.add('problem', f"{a}|{num(r['M'])}|{num(r['N'])}|{num(r['K'])}|{num(r['batch']) or 1}")
        if all(num(r[c]) for c in ('MT0', 'MT1', 'DU')):
            L.add('macro', f"{a}|{r['dtype']}|{num(r['MT0'])}|{num(r['MT1'])}|{num(r['DU'])}")
            L.add('tile', f"{a}|{num(r['MT0'])}|{num(r['MT1'])}|{num(r['DU'])}")
        if a == 'gfx1201' and num(r['solution']):
            L.add('index', f"gfx1201|{num(r['solution'])}")


def tracked(rev, sub):
    out = git('ls-tree', '-r', '--name-only', rev, '--', f'{ROOT}/{sub}').decode().split('\n')
    return [p[len(ROOT) + 1:] for p in out if p]


def build(a):
    L, S = Ledger(), Ledger()
    revs = {'base': git('rev-parse', a.base).decode().strip(), 'ext': git('rev-parse', a.ext).decode().strip()}
    for path in REQUIRED:
        show(revs['base'], path)
    for path in EXT_REQUIRED:
        show(revs['ext'], path)
    structured(L, revs['base'])
    scanned = 0
    for which, subs in (('base', ('data', 'graph', 'bench')), ('ext', ('data', 'graph'))):
        for path in (p for s in subs for p in tracked(revs[which], s)):
            if not path.endswith(('.csv', '.json', '.txt', '.md', '.yaml', '.tsv')):
                continue
            if path.startswith('graph/steer5/'):
                continue
            blob = show(revs[which], path)
            if len(blob) > 64 * 2 ** 20:
                continue
            scan_text(S, path, blob.decode('utf-8', 'replace'))
            scanned += 1
    cp = json.loads(show(revs['ext'], 'graph/origami/counter-pins.json'))
    for key, rec in cp['records'].items():
        arch = key.split(':')[0]
        L.add('uid', uid_int(rec['incumbent']))
        mm = re.search(r'-m (\d+) -n (\d+) -k (\d+) --batch_count (\d+)', rec['args'])
        if mm:
            L.add('problem', f'{arch}|{mm.group(1)}|{mm.group(2)}|{mm.group(3)}|{mm.group(4)}')
    for T in (L, S):
        T.k['uid'].discard(None)
    tiers = {}
    for name, T in (('hard', L), ('soft', S)):
        keys = {n: sorted(v, key=str) for n, v in T.k.items()}
        keys['uid'] = sorted(T.k['uid'])
        tiers[name] = keys
    out = {'schema': 'polymorphic-tensile/steer5-exposure-ledger/2',
           'about': 'exposed kernel and problem keys before phase 5 (audit list for kernel disjointness; not a ranking or selector)',
           'revisions': revs, 'files_scanned': scanned,
           'tiers': {'hard': 'phase<=4 evaluation and identification sets: E, STRUCT/ID, F with its exclusion lists, M4 and '
                             'graph-mag2 sets, graph/measurements.csv, ext counter endpoints (structured sources)',
                     'soft': 'any other kernel or problem mentioned in tracked data/graph/bench files (token and CSV scan); '
                             'exposure of some outcome, possibly of a different edit'},
           'rule': 'violation: candidate matches a hard uid, symbol, macro, problem or gfx1201 index; warning: soft match; '
                   'info: tile-only match',
           'keys': tiers}
    text = json.dumps(out, indent=1, sort_keys=True) + '\n'
    out_digest = hashlib.sha256(text.encode()).hexdigest()
    open(a.out, 'w').write(text)
    print(f'wrote {a.out} sha256={out_digest} files={scanned}')
    for name, T in (('hard', L), ('soft', S)):
        print(name, ' '.join(f'{n}={len(v)}' for n, v in T.k.items()))


def check(a):
    led = json.load(open(a.ledger))
    if led.get('schema') != 'polymorphic-tensile/steer5-exposure-ledger/2':
        die('ledger schema mismatch')
    tiers = {t: {n: set(map(str, v)) for n, v in led['keys'][t].items()} for t in ('hard', 'soft')}
    cands = json.load(open(a.candidates))
    if not isinstance(cands, list) or not cands:
        die('candidates must be a non-empty list')
    report = {'hard': [], 'soft': [], 'tile': []}
    for i, c in enumerate(cands):
        if not isinstance(c, dict):
            die(f'candidate {i}: not an object')
        found = {'hard': [], 'soft': [], 'tile': []}
        ident = 0
        u = h = None
        if c.get('uid') is not None:
            u = uid_int(c['uid'])
            if u is None:
                die(f'candidate {i}: unparsable uid {c["uid"]!r}')
            ident += 1
        if c.get('symbol'):
            sym = c['symbol']
            h = sym if re.fullmatch(r'[0-9a-f]{64}', sym) else hashlib.sha256(sym.encode()).hexdigest()
            ident += 1
            if not re.fullmatch(r'[0-9a-f]{64}', sym) and sym_macro(sym):
                c = dict(c, tile=c.get('tile') or sym_macro(sym))
        for t in ('hard', 'soft'):
            K = tiers[t]
            if u is not None and str(u) in K['uid']:
                found[t].append(f'uid {c["uid"]}')
            if h and h in K['symbol']:
                found[t].append('symbol')
            if c.get('index') is not None and c.get('arch') == 'gfx1201' and f"gfx1201|{int(c['index'])}" in K['index']:
                found[t].append(f'index {c["index"]}')
            for kind in ('macro', 'problem'):
                if c.get(kind) and c[kind] in K[kind]:
                    found[t].append(f'{kind} {c[kind]}')
            if c.get('tile') and c['tile'] in K['tile']:
                found['tile'].append(f'{t} tile {c["tile"]}')
        ident += sum(1 for kind in ('macro', 'problem') if c.get(kind))
        ident += 1 if (c.get('index') is not None and c.get('arch') == 'gfx1201') else 0
        if not ident:
            die(f'candidate {i}: no identity key')
        for t in ('hard', 'soft', 'tile'):
            if found[t] and (t == 'hard' or not found['hard']) and (t != 'tile' or not (found['hard'] or found['soft'])):
                report[t].append((c.get('id', i), found[t]))
    for t, label in (('hard', 'VIOLATION'), ('soft', 'warning'), ('tile', 'info')):
        for cid, f in report[t]:
            print(f'{label} {cid}: ' + '; '.join(f))
    print(f"{len(cands)} candidates: {len(report['hard'])} hard violations, {len(report['soft'])} soft warnings, "
          f"{len(report['tile'])} tile-only")
    sys.exit(1 if report['hard'] else 0)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build')
    b.add_argument('--base', default='origin/polymorphic-tensile')
    b.add_argument('--ext', default='origin/pt/codex-origami-ext')
    b.add_argument('--out', default='graph/steer5/exposure-ledger.json')
    c = sub.add_parser('check')
    c.add_argument('candidates')
    c.add_argument('--ledger', default='graph/steer5/exposure-ledger.json')
    a = ap.parse_args()
    build(a) if a.cmd == 'build' else check(a)


if __name__ == '__main__':
    main()
