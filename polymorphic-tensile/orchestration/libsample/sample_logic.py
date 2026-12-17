#!/usr/bin/env python3
"""Sample incumbent gfx942 kernels from Logic ExactLogic entries, stratified.
Usage: sample_logic.py OUT_JSON [per_stratum] [seed]
Reads Logic YAML from git (origin/polymorphic-tensile) so no checkout of projects/ is needed."""
import json, re, subprocess, sys, random, collections
D = 'projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942'
REF = 'origin/polymorphic-tensile'
out = sys.argv[1]; per = int(sys.argv[2]) if len(sys.argv) > 2 else 40; seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1217
files = subprocess.run(['git', 'ls-tree', '-r', '--name-only', REF, D + '/GridBased'], capture_output=True, text=True, check=True).stdout.split()
files = [f for f in files if f.endswith('.yaml')]
LAY = {'Ailk_Bljk': 'NN', 'Alik_Bljk': 'TN', 'Ailk_Bjlk': 'NT', 'Alik_Bjlk': 'TT'}
DT = {'HHS': ('f16_r', 'f16'), 'HSS': ('f16_r', 'f16'), 'BBS': ('bf16_r', 'bf16'), 'BSS': ('bf16_r', 'bf16')}
rows = []
for f in files:
    base = f.rsplit('/', 1)[1]
    m = re.match(r'aquavanjaram_Cijk_([A-Za-z]+_[A-Za-z]+)_([A-Z0-9]+)_', base)
    if not m or m.group(1) not in LAY or m.group(2) not in DT: continue
    lay, dt = LAY[m.group(1)], m.group(2)
    txt = subprocess.run(['git', 'show', f'{REF}:{f}'], capture_output=True, text=True, check=True).stdout
    sols = {}
    for sm in re.finditer(r'^- SolutionIndex: (\d+)\n(.*?)(?=^- SolutionIndex: |\nIndexOrder|\nExactLogic|\Z)', txt, re.S | re.M):
        body = sm.group(2)
        def g(k, default=None):
            mm = re.search(r'^\s+' + k + r': (.*)$', body, re.M)
            return mm.group(1).strip() if mm else default
        name = g('SolutionNameMin', '')
        mt = re.search(r'_MT(\d+)x(\d+)x(\d+)_', name)
        sols[int(sm.group(1))] = dict(name=name, MT0=int(mt.group(1)) if mt else None, MT1=int(mt.group(2)) if mt else None,
            DU=int(mt.group(3)) if mt else None, staggerU=g('StaggerU'), shift=g('StaggerUStride'), mapping=g('StaggerUMapping'),
            gsu=g('GlobalSplitU'), wgmxcc=g('WorkGroupMappingXCC'))
    ei = txt.find('\nExactLogic:')
    if ei < 0: continue
    ex = txt[ei:]
    for em in re.finditer(r'^- - \[([0-9, ]+)\]\n  - \[(\d+),', ex, re.M):
        dims = [int(x) for x in em.group(1).split(',')]
        idx = int(em.group(2))
        if idx not in sols: continue
        s = sols[idx]
        M, N = dims[0], dims[1]; batch = dims[2] if len(dims) == 4 else 1; K = dims[-1]
        rows.append(dict(file=base, layout=lay, dtype=DT[dt][1], precision=DT[dt][0], logic_index=idx, M=M, N=N, batch=batch, K=K, **s))
def size_class(r):
    mx = max(r['M'], r['N'])
    sc = 'small' if mx <= 512 else ('medium' if mx <= 4096 else 'large')
    kc = 'shortK' if r['K'] <= 512 else ('midK' if r['K'] <= 4096 else 'longK')
    return sc + '/' + kc
strata = collections.defaultdict(list)
seen = set()
for r in rows:
    if r['batch'] != 1: continue
    key = (r['file'], r['logic_index'])  # one incumbent kernel per (library, solution)
    if key in seen: continue
    seen.add(key)
    r['size_class'] = size_class(r)
    r['mt'] = f"{r['MT0']}x{r['MT1']}x{r['DU']}"
    strata[(r['dtype'], r['layout'], r['size_class'])].append(r)
rng = random.Random(seed)
sample = []
for k in sorted(strata):
    lst = strata[k]; rng.shuffle(lst)
    # prefer distinct macro tiles within the stratum
    bymt = collections.defaultdict(list)
    for r in lst: bymt[r['mt']].append(r)
    pick = []
    while len(pick) < min(per, len(lst)):
        for mt in sorted(bymt):
            if bymt[mt] and len(pick) < per: pick.append(bymt[mt].pop())
    sample += pick
for i, r in enumerate(sample): r['id'] = f"s{i:05d}"
json.dump(dict(ref=REF, n_logic_rows=len(rows), n_unique_kernels=len(seen), n_strata=len(strata), per_stratum=per, seed=seed, sample=sample), open(out, 'w'), indent=1)
print(f"rows={len(rows)} unique_kernels={len(seen)} strata={len(strata)} sample={len(sample)}")
