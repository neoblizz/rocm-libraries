#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: python3 tools/graph_reuse/spread_reuse.py --selftest | --cell 'arch=gfx1201 M=.. N=.. K=.. MT0=.. MT1=.. DU=.. SU=.. shift=.. mapping=..' [--l2-mib X]

SPREAD_REUSE (session graph-reuse, deliverable 1): the structural L2/MALL re-fetch traffic of a
launch, computed by an idealized lockstep LRU replay of its panel reads. No measured value and no
fitted constant enters; the only inputs are the cell's structure (tiles, DepthU, K, stagger
mask/shift/driver, split, WGM dispatch order, resident window) and cache capacities.

Model (every simplification is deliberate and stated):
  * Objects: one A chunk (tile0, k-iteration) of MT0*DU*bpe bytes and one B chunk
    (tile1, k-iteration) of MT1*DU*bpe_b bytes. A read of a chunk is a cache access.
  * Dispatch: hardware serial order through DefaultWGM and the GSU split decode
    (graph_core.resident_pairs); the grid runs as consecutive cohorts of `window` workgroups.
  * Lockstep: inside a cohort every workgroup issues one A and one B chunk per step, in dispatch
    order; workgroup (t0, t1, z) reads its own split's iterations rotated by its stagger start
    j << shift (j = graph_core.stagger_j: KernelWriterAssembly.py:8518-8609), modulo its loop.
  * Two LRU levels with byte capacities: L2 (capacity `l2_bytes`) inside MALL (`mall_bytes`);
    a miss in both is a DRAM read. Writes, prefetch depth and drift between workgroups are not
    modelled.
Output: bytes served by each level, the compulsory bytes (M*K*bpe + N*K*bpe_b per batch) and the
distinct chunk bytes (every (tile, k-iteration) chunk once: what an unbounded cache fetches from
DRAM, edge tiles padded to the macro tile).
"""
import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import graph_core as gc  # noqa: E402

MIB = 2 ** 20
_MEMO = {}
SRC = os.path.join(HERE, "replay.cpp")
CACHE = os.environ.get("GRAPH_REUSE_CACHE", os.path.join(tempfile.gettempdir(), "graph-reuse-replay"))


def kernel():
    """Path of the compiled replay kernel, rebuilt from the committed source when its digest
    changes (the binary is named by the source digest, so a stale binary is never used)."""
    digest = hashlib.sha256(open(SRC, "rb").read()).hexdigest()[:16]
    exe = os.path.join(CACHE, f"replay-{digest}")
    if not os.path.exists(exe):
        os.makedirs(CACHE, exist_ok=True)
        tmp = exe + f".tmp{os.getpid()}"
        subprocess.run(["g++", "-O2", "-std=c++17", "-o", tmp, SRC], check=True)
        os.replace(tmp, exe)
    return exe


def owned(z, g, gsuc, iters):
    """K iterations of split z (GSUC=0 interleaved by DepthU, GSUC=1 contiguous chunks;
    graph_core.split_starts_k)."""
    if g > 1 and gsuc == 0:
        return list(range(z, iters, g))
    if g > 1:
        q, r = divmod(iters, g)
        lo = (q + 1) * z if z < r else q * z + r
        return list(range(lo, lo + (q + 1 if z < r else q)))
    return list(range(iters))


def applicable(cell):
    """The replay needs the kernel geometry; rows that record no macro tile or DepthU (MT0, MT1
    or DU <= 1, e.g. the GEMV cells of uso_perf_cells.csv) abstain."""
    try:
        return min(int(cell["MT0"]), int(cell["MT1"]), int(cell["DU"])) > 1
    except (KeyError, TypeError, ValueError):
        return False


def schedule(cell, window):
    """[(t0, t1, z, own, start)] in dispatch order (own = the split's K iterations, start = the
    workgroup's stagger start j << shift), and the loop length."""
    st = gc.mechanism_state(cell)
    rg = st["regime"]
    T0, T1, g = rg["tiles0"], rg["tiles1"], st["g"]
    su_eff = st["SU_eff"]
    mask = su_eff - 1 if su_eff >= 2 else 0
    mapping = int(cell.get("mapping", 0) or 0)
    shift = int(cell.get("shift", 0) or 0)
    wgm = cell.get("WGM")
    wgm = int(wgm) if str(wgm).lstrip("-").isdigit() else gc.arch_of(cell).get("default_wgm", 1)
    iters = max(1, gc.ceil_div(int(cell["K"]), int(cell["DU"])))
    gsuc = int(cell.get("GSUC", 0) or 0)
    wgs = gc.resident_pairs(T0, T1, g, wgm, T0 * T1 * g, int(cell.get("GSUWGMRR", 0) or 0))
    out = []
    for x, y, z in wgs:
        j = gc.stagger_j(x, y, mapping, mask, T0, 0, T1)
        out.append((x, y, z, owned(z, g, gsuc, iters) if g > 1 else None, j << shift))
    return out, iters


def replay_py(cell, window=64, l2_bytes=8 * MIB, mall_bytes=64 * MIB):
    """Reference implementation (slow): {'l2', 'mall', 'dram', 'compulsory'} bytes of one
    launch. The C++ kernel (replay.cpp) must agree with it byte for byte (`selftest`)."""
    key = (tuple(sorted((k, repr(v)) for k, v in cell.items()
                        if k not in ("base_us", gc.REQ, "note", "features"))),
           int(window), int(l2_bytes), int(mall_bytes))
    hit = _MEMO.get(key)
    if hit is not None:
        return hit
    rg = gc.regime(cell)
    bpe, bpe_b = rg["bpe"], rg["bpe_b"]
    DU = int(cell["DU"])
    sa, sb = int(cell["MT0"]) * DU * bpe, int(cell["MT1"]) * DU * bpe_b
    wgs, _ = schedule(cell, window)
    l2, mall = OrderedDict(), OrderedDict()
    used = [0, 0]
    got = {"l2": 0, "mall": 0, "dram": 0}

    def touch(k, size):
        if k in l2:
            l2.move_to_end(k)
            got["l2"] += size
            return
        if k in mall:
            mall.move_to_end(k)
            got["mall"] += size
        else:
            got["dram"] += size
            mall[k] = size
            used[1] += size
            while used[1] > mall_bytes:
                used[1] -= mall.popitem(last=False)[1]
        l2[k] = size
        used[0] += size
        while used[0] > l2_bytes:
            used[0] -= l2.popitem(last=False)[1]

    _, iters = schedule(cell, window)
    full = list(range(iters))
    seqs = []
    for x, y, z, own, start in wgs:
        own = own if own is not None else full
        n = len(own)
        s0 = start % n if n else 0
        seqs.append((x, y, [own[(s0 + t) % n] for t in range(n)]))
    for c0 in range(0, len(seqs), window):
        coh = seqs[c0:c0 + window]
        steps = max(len(w[2]) for w in coh)
        for t in range(steps):
            for x, y, seq in coh:
                if t < len(seq):
                    kk = seq[t]
                    touch(("A", x, kk), sa)
                    touch(("B", y, kk), sb)
    batch = int(cell.get("batch", 1) or 1)
    out = {k: v * batch for k, v in got.items()}
    out["compulsory"] = batch * (int(cell["M"]) * int(cell["K"]) * bpe +
                                 int(cell["N"]) * int(cell["K"]) * bpe_b)
    out["distinct"] = batch * iters * (rg["tiles0"] * sa + rg["tiles1"] * sb)
    if len(_MEMO) > 50000:
        _MEMO.clear()
    _MEMO[key] = out
    return out


def _geometry(cell):
    rg = gc.regime(cell)
    DU = int(cell["DU"])
    return (int(cell["MT0"]) * DU * rg["bpe"], int(cell["MT1"]) * DU * rg["bpe_b"],
            int(cell.get("batch", 1) or 1),
            int(cell["M"]) * int(cell["K"]) * rg["bpe"] + int(cell["N"]) * int(cell["K"]) * rg["bpe_b"])


def replay_many(cell, caps, window=64, mall_bytes=64 * MIB):
    """{cap: {'l2', 'mall', 'dram', 'compulsory'}} for every L2 capacity in `caps`, from the C++
    kernel (identical semantics to replay_py)."""
    caps = [int(c) for c in caps]
    skey = tuple(sorted((k, repr(v)) for k, v in cell.items()
                        if k not in ("base_us", gc.REQ, "note", "features")))
    out, todo = {}, []
    for c in caps:
        hit = _MEMO.get((skey, int(window), c, int(mall_bytes)))
        if hit is None:
            todo.append(c)
        else:
            out[c] = hit
    if todo:
        sa, sb, batch, comp = _geometry(cell)
        wgs, iters = schedule(cell, window)
        st = gc.mechanism_state(cell)
        g, gsuc = st["g"], int(cell.get("GSUC", 0) or 0)
        rg = st["regime"]
        lines = [f"{len(wgs)} {int(window)} {iters} {g} {gsuc} {sa} {sb} {int(mall_bytes)} "
                 f"{rg['tiles0']} {rg['tiles1']} {len(todo)} " + " ".join(str(c) for c in todo)]
        lines += [f"{x} {y} {z} {s0}" for x, y, z, _, s0 in wgs]
        distinct = batch * iters * (rg["tiles0"] * sa + rg["tiles1"] * sb)
        res = subprocess.run([kernel()], input="\n".join(lines) + "\n", capture_output=True,
                             text=True, check=True)
        got = [list(map(int, ln.split())) for ln in res.stdout.split("\n") if ln.strip()]
        if [r[0] for r in got] != todo:
            raise RuntimeError("replay kernel returned an unexpected capacity list")
        for c, l2b, mb, db in got:
            v = {"l2": l2b * batch, "mall": mb * batch, "dram": db * batch,
                 "compulsory": comp * batch, "distinct": distinct}
            out[c] = v
            if len(_MEMO) > 200000:
                _MEMO.clear()
            _MEMO[(skey, int(window), c, int(mall_bytes))] = v
    return out


def replay(cell, window=64, l2_bytes=8 * MIB, mall_bytes=64 * MIB):
    return replay_many(cell, [l2_bytes], window, mall_bytes)[int(l2_bytes)]


def selftest():
    """The C++ kernel must equal the Python reference on a spread of small cells."""
    cells = [
        dict(M=1024, N=512, K=2048, MT0=128, MT1=256, DU=32, SU=32, shift=2, mapping=0),
        dict(M=1024, N=512, K=2048, MT0=128, MT1=256, DU=32, SU=2, shift=2, mapping=0),
        dict(M=1024, N=512, K=2048, MT0=128, MT1=256, DU=32, SU=32, shift=2, mapping=1),
        dict(M=2048, N=128, K=4096, MT0=64, MT1=64, DU=64, SU=32, shift=1, mapping=0, GSU=2,
             GSUC=0, GA=2),
        dict(M=2048, N=128, K=4096, MT0=64, MT1=64, DU=64, SU=8, shift=0, mapping=0, GSU=3,
             GSUC=1, GA=2),
        dict(M=1536, N=640, K=1000, MT0=96, MT1=160, DU=32, SU=16, shift=1, mapping=3),
        dict(M=4096, N=64, K=4096, MT0=64, MT1=64, DU=128, SU=0, shift=0, mapping=0),
    ]
    bad = 0
    for c in cells:
        cell = dict(arch="gfx1201", dtype="f16", WGM=8, **c)
        cell, _, _ = gc.apply_edit(cell, [])
        for w in (16, 64):
            for cap in (256 * 1024, 2 * MIB):
                want = replay_py(cell, w, cap, 8 * MIB)
                got = replay_many(cell, [cap], w, 8 * MIB)[cap]
                if want != got:
                    bad += 1
                    print("MISMATCH", c, w, cap, want, got)
    print(f"selftest: {len(cells) * 4 - bad}/{len(cells) * 4} replays agree")
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cell")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--window", type=int, default=64)
    ap.add_argument("--l2-mib", type=float, default=8.0)
    ap.add_argument("--mall-mib", type=float, default=64.0)
    a = ap.parse_args()
    if a.selftest:
        sys.exit(1 if selftest() else 0)
    cell = gc.parse_cell(a.cell)
    cell, _, _ = gc.apply_edit(cell, [])
    out = replay(cell, a.window, int(a.l2_mib * MIB), int(a.mall_mib * MIB))
    c = out["compulsory"]
    print({k: round(v / c, 4) for k, v in out.items()})


if __name__ == "__main__":
    main()
