// Copyright Advanced Micro Devices, Inc., or its affiliates.
// SPDX-License-Identifier: MIT
// Usage: replay < job   (built and driven by tools/graph_reuse/spread_reuse.py)
//
// Exact C++ transcription of spread_reuse.py:replay_py (lockstep two-level LRU replay of the
// panel-chunk reads of one launch); dense object ids and array-linked LRU lists.
// Input (whitespace separated integers):
//   n_wg window iters g gsuc sizeA sizeB mall T0 T1 n_caps cap_1 .. cap_n
//   then n_wg lines: tile0 tile1 split start
// Output: one line per capacity: cap l2_bytes mall_bytes dram_bytes
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <vector>

struct Lru {  // doubly linked list over dense ids; head = least recent
    int64_t cap, used = 0;
    std::vector<int64_t> prv, nxt;
    std::vector<char> in;
    const std::vector<int64_t>* size;
    int64_t head = -1, tail = -1;
    Lru(int64_t c, size_t n, const std::vector<int64_t>* s)
        : cap(c), prv(n, -1), nxt(n, -1), in(n, 0), size(s) {}
    void unlink(int64_t k) {
        if (prv[k] >= 0) nxt[prv[k]] = nxt[k]; else head = nxt[k];
        if (nxt[k] >= 0) prv[nxt[k]] = prv[k]; else tail = prv[k];
        prv[k] = nxt[k] = -1;
    }
    void push(int64_t k) {
        prv[k] = tail; nxt[k] = -1;
        if (tail >= 0) nxt[tail] = k; else head = k;
        tail = k;
    }
    bool hit(int64_t k) {
        if (!in[k]) return false;
        unlink(k); push(k);
        return true;
    }
    void insert(int64_t k) {
        in[k] = 1; push(k); used += (*size)[k];
        while (used > cap) {
            int64_t f = head;
            unlink(f); in[f] = 0; used -= (*size)[f];
        }
    }
};

int main() {
    long long n, window, iters, g, gsuc, sa, sb, mall, T0, T1, nc;
    if (scanf("%lld %lld %lld %lld %lld %lld %lld %lld %lld %lld %lld", &n, &window, &iters, &g,
              &gsuc, &sa, &sb, &mall, &T0, &T1, &nc) != 11) return 2;
    std::vector<long long> caps(nc);
    for (auto& c : caps) if (scanf("%lld", &c) != 1) return 2;
    std::vector<long long> X(n), Y(n), Z(n), S(n);
    for (long long i = 0; i < n; ++i) {
        if (scanf("%lld %lld %lld %lld", &X[i], &Y[i], &Z[i], &S[i]) != 4) return 2;
        if (X[i] < 0 || X[i] >= T0 || Y[i] < 0 || Y[i] >= T1 || Z[i] < 0 || Z[i] >= g) return 3;
    }
    std::vector<std::vector<long long>> own(g);   // spread_reuse.py:owned
    for (long long z = 0; z < g; ++z) {
        if (g > 1 && gsuc == 0) {
            for (long long k = z; k < iters; k += g) own[z].push_back(k);
        } else if (g > 1) {
            long long q = iters / g, r = iters % g;
            long long lo = z < r ? (q + 1) * z : q * z + r, len = z < r ? q + 1 : q;
            for (long long k = lo; k < lo + len; ++k) own[z].push_back(k);
        } else {
            for (long long k = 0; k < iters; ++k) own[z].push_back(k);
        }
    }
    const size_t nobj = (size_t)(T0 + T1) * (size_t)iters;
    std::vector<int64_t> size(nobj);
    for (size_t i = 0; i < nobj; ++i) size[i] = i < (size_t)(T0 * iters) ? sa : sb;
    for (long long cap : caps) {
        Lru l2(cap, nobj, &size), ml(mall, nobj, &size);
        long long b_l2 = 0, b_mall = 0, b_dram = 0;
        auto touch = [&](int64_t key) {
            int64_t s = size[key];
            if (l2.hit(key)) { b_l2 += s; return; }
            if (ml.hit(key)) b_mall += s;
            else { b_dram += s; ml.insert(key); }
            l2.insert(key);
        };
        for (long long c0 = 0; c0 < n; c0 += window) {
            long long c1 = std::min(n, c0 + window), steps = 0;
            for (long long w = c0; w < c1; ++w) steps = std::max<long long>(steps, own[Z[w]].size());
            for (long long t = 0; t < steps; ++t)
                for (long long w = c0; w < c1; ++w) {
                    const auto& o = own[Z[w]];
                    long long L = o.size();
                    if (t >= L) continue;
                    long long kk = o[(S[w] % L + t) % L];
                    touch(X[w] * iters + kk);
                    touch(T0 * iters + Y[w] * iters + kk);
                }
        }
        printf("%lld %lld %lld %lld\n", cap, b_l2, b_mall, b_dram);
    }
    return 0;
}
