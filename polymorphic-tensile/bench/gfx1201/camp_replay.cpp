// Copyright Advanced Micro Devices, Inc., or its affiliates.
// SPDX-License-Identifier: MIT
//
// Usage: camp_replay [--reps R] [--warm W] < configs.txt
//   one config per line (blank lines and lines starting with '#' are ignored):
//     <id> <M> <K> <bpe> <MT0> <DU> <T1> <wgm> <n_res> <SUon> <shiftOn> <mapOn> <SUoff> <shiftOff> <mapOff> [<N> <MT1>]
//   with the optional <N> <MT1> the B operand (N x K, K contiguous) is replayed as well.
//   SU* are EFFECTIVE stagger values (after the device clamp, graph_core.effective_su).
//
// Session graph-mag-2, mechanism M1 (notes/graph-mag-2.md section 2): an A-operand READ REPLAY.
// No hipBLASLt kernel runs here.  For a TN GEMM (A is M x K, K contiguous, row pitch K*bpe) the
// kernel replays only the A global-read stream of a macro-tile kernel: workgroup serial s is
// mapped to its tile (t0, t1) by DefaultWGM (graph_core.wgm_tile, WorkGroupMappingAlgos.py:
// 359-439), starts its K loop at the stagger offset j*(1<<shift)*DU elements, j = (SU-1) &
// {t0, t1, 0, serial}[mapping] (KernelWriterAssembly.py:8518-8555), and reads MT0 rows x DU*bpe
// bytes per iteration for floor(K/DU) iterations, wrapping at the end of K.  A persistent grid
// of n_res workgroups walks the serials in dispatch order, so at any time about n_res tiles are
// in flight (the graph's concurrency window).  ON = the incumbent stagger, OFF = the clamped one
// (USO=1: SU=shift=mapping=0).  Output per config:
//   RES <id> on_us=<median> off_us=<median> on_gbs=<GB/s> off_gbs=<GB/s> bytes=<A bytes read>
// with medians over R alternating ON/OFF/OFF/ON launches after W warm launches of each (warm:
// the A matrix stays in the 64 MiB MALL between launches when it fits, as in the GEMM benches).
// The file ends with "DONE".  Exit status != 0 on any HIP error.
#include <hip/hip_runtime.h>

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#define CHECK(x)                                                                         \
    do {                                                                                 \
        hipError_t e_ = (x);                                                             \
        if (e_ != hipSuccess) {                                                          \
            std::fprintf(stderr, "HIP error %s at %s:%d\n", hipGetErrorString(e_), __FILE__, \
                         __LINE__);                                                      \
            std::exit(3);                                                                \
        }                                                                                \
    } while (0)

// tiles[s] = (row base of tile t0 in rows, K-start offset in 16-byte units)
__global__ __launch_bounds__(256) void areplay(const uint4* __restrict__ A, long long pitch16,
                                               long long rowsM, int MT0, int chunk16, int iters,
                                               int ntiles, const int2* __restrict__ tiles,
                                               uint4* __restrict__ sink,
                                               const uint4* __restrict__ B, long long rowsN,
                                               int MT1, const int* __restrict__ tile1)
{
    uint4 acc = make_uint4(0, 0, 0, 0);
    const int loadsA = MT0 * chunk16;           // 16-byte loads per iteration per workgroup
    const int loadsB = B ? MT1 * chunk16 : 0;   // B (N x K, K contiguous) when replayed
    const int loads = loadsA + loadsB;
    const long long kext = (long long)iters * chunk16;
    for (int s = blockIdx.x; s < ntiles; s += gridDim.x) {
        const int2 t = tiles[s];
        const long long row0 = (long long)t.x;
        const long long col0 = B ? (long long)tile1[s] : 0;
        long long kk = t.y;
        for (int i = 0; i < iters; ++i) {
            // up to 4 independent loads in flight per thread before they are consumed
            for (int l0 = threadIdx.x; l0 < loads; l0 += 4 * blockDim.x) {
                uint4 v[4];
#pragma unroll
                for (int u = 0; u < 4; ++u) {
                    const int l = l0 + u * blockDim.x;
                    v[u] = make_uint4(0, 0, 0, 0);
                    if (l < loadsA) {
                        const int r = l / chunk16, c = l - r * chunk16;
                        const long long row = row0 + r;
                        if (row < rowsM) v[u] = A[row * pitch16 + kk + c];
                    } else if (l < loads) {
                        const int lb = l - loadsA;
                        const int r = lb / chunk16, c = lb - r * chunk16;
                        const long long row = col0 + r;
                        if (row < rowsN) v[u] = B[row * pitch16 + kk + c];
                    }
                }
#pragma unroll
                for (int u = 0; u < 4; ++u) {
                    acc.x ^= v[u].x; acc.y ^= v[u].y; acc.z ^= v[u].z; acc.w ^= v[u].w;
                }
            }
            kk += chunk16;
            if (kk >= kext) kk -= kext;
        }
    }
    if ((acc.x & acc.y & acc.z & acc.w) == 0xdeadbeefu) sink[blockIdx.x] = acc;   // never true
}

static void wgm_tile(long s, long T0, long T1, long wgm, long& x, long& y)
{
    long h0 = s % T0, h1 = s / T0;
    long W = wgm < 0 ? -wgm : wgm;
    if (W <= 1 || (wgm >= 0 && wgm <= 1)) { x = h0; y = h1; return; }
    long first, second, nf, ns;
    if (wgm > 0) { first = h0; second = h1; nf = T0; ns = T1; }
    else { first = h1; second = h0; nf = T1; ns = T0; }
    long block = second / W;
    long ser = first + (second % W) * nf;
    long q = ns / W;
    long rem = (ns - W * q) ? (ns - W * q) : W;
    long div = block >= q ? rem : W;
    long nfirst = ser / div, nsecond = ser % div + block * W;
    if (wgm > 0) { x = nfirst; y = nsecond; } else { x = nsecond; y = nfirst; }
}

struct Cfg {
    std::string id;
    long M, K, bpe, MT0, DU, T1, wgm, nres, su[2], shift[2], map[2];
    long N = 0, MT1 = 0;     // optional trailing fields: replay B too when both are given
};

static std::vector<int2> table(const Cfg& c, int which, long T0)
{
    std::vector<int2> t;
    const long mask = c.su[which] >= 2 ? c.su[which] - 1 : 0;
    for (long s = 0; s < T0 * c.T1; ++s) {
        long x, y;
        wgm_tile(s, T0, c.T1, c.wgm, x, y);
        long in = 0;
        switch (c.map[which]) {
            case 0: in = x; break;
            case 1: in = y; break;
            case 2: in = 0; break;
            case 3: in = x + T0 * y; break;
            default: in = -1;
        }
        long j = mask ? (in & mask) : 0;
        long offElems = j * (1L << c.shift[which]) * c.DU;
        long iters = c.K / c.DU;
        offElems %= (iters * c.DU);
        t.push_back(make_int2((int)(x * c.MT0), (int)(offElems * c.bpe / 16)));
    }
    return t;
}

int main(int argc, char** argv)
{
    int reps = 7, warm = 2;
    for (int i = 1; i < argc; ++i) {
        if (!std::strcmp(argv[i], "--reps") && i + 1 < argc) reps = std::atoi(argv[++i]);
        else if (!std::strcmp(argv[i], "--warm") && i + 1 < argc) warm = std::atoi(argv[++i]);
        else { std::fprintf(stderr, "unknown arg %s\n", argv[i]); return 2; }
    }
    std::vector<Cfg> cfgs;
    std::string line;
    while (std::getline(std::cin, line)) {
        if (line.empty() || line[0] == '#') continue;
        std::istringstream is(line);
        Cfg c;
        if (!(is >> c.id >> c.M >> c.K >> c.bpe >> c.MT0 >> c.DU >> c.T1 >> c.wgm >> c.nres >>
              c.su[0] >> c.shift[0] >> c.map[0] >> c.su[1] >> c.shift[1] >> c.map[1])) {
            std::fprintf(stderr, "malformed config line: %s\n", line.c_str());
            return 2;
        }
        if ((c.DU * c.bpe) % 16 || (c.K * c.bpe) % 16 || c.K < c.DU || c.MT0 < 1 || c.nres < 1) {
            std::fprintf(stderr, "unsupported config (16-byte rows/chunks required): %s\n",
                         line.c_str());
            return 2;
        }
        long n = 0, mt1 = 0;
        if (is >> n >> mt1) { c.N = n; c.MT1 = mt1; }
        cfgs.push_back(c);
    }
    size_t maxBytes = 0, maxB = 16;
    for (auto& c : cfgs) {
        maxBytes = std::max(maxBytes, (size_t)(c.M * c.K * c.bpe));
        maxB = std::max(maxB, (size_t)(c.N * c.K * c.bpe));
    }
    hipDeviceProp_t prop;
    CHECK(hipGetDeviceProperties(&prop, 0));
    std::printf("DEVICE %s cus=%d\n", prop.gcnArchName, prop.multiProcessorCount);
    uint4* A = nullptr;
    uint4* sink = nullptr;
    int2* dt = nullptr;
    CHECK(hipMalloc(&A, maxBytes));
    CHECK(hipMemset(A, 0x5a, maxBytes));
    CHECK(hipMalloc(&sink, 1 << 20));
    uint4* Bm = nullptr;
    CHECK(hipMalloc(&Bm, maxB));
    CHECK(hipMemset(Bm, 0x33, maxB));
    int* dt1 = nullptr;
    hipEvent_t e0, e1;
    CHECK(hipEventCreate(&e0));
    CHECK(hipEventCreate(&e1));
    for (auto& c : cfgs) {
        const long T0 = (c.M + c.MT0 - 1) / c.MT0;
        const long ntiles = T0 * c.T1;
        const int iters = (int)(c.K / c.DU);
        const int chunk16 = (int)(c.DU * c.bpe / 16);
        const long long pitch16 = c.K * c.bpe / 16;
        const int grid = (int)std::min<long>(ntiles, c.nres);
        std::vector<int2> tab[2] = {table(c, 0, T0), table(c, 1, T0)};
        CHECK(hipMalloc(&dt, 2 * ntiles * sizeof(int2)));
        CHECK(hipMemcpy(dt, tab[0].data(), ntiles * sizeof(int2), hipMemcpyHostToDevice));
        CHECK(hipMemcpy(dt + ntiles, tab[1].data(), ntiles * sizeof(int2), hipMemcpyHostToDevice));
        const bool withB = c.N > 0 && c.MT1 > 0;
        std::vector<int> t1v;
        for (long s2 = 0; s2 < ntiles; ++s2) {
            long x, y;
            wgm_tile(s2, T0, c.T1, c.wgm, x, y);
            t1v.push_back((int)(y * c.MT1));
        }
        CHECK(hipMalloc(&dt1, ntiles * sizeof(int)));
        CHECK(hipMemcpy(dt1, t1v.data(), ntiles * sizeof(int), hipMemcpyHostToDevice));
        auto run = [&](int which) {
            CHECK(hipEventRecord(e0));
            hipLaunchKernelGGL(areplay, dim3(grid), dim3(256), 0, 0, A, pitch16, (long long)c.M,
                               (int)c.MT0, chunk16, iters, (int)ntiles, dt + which * ntiles, sink,
                               withB ? Bm : nullptr, (long long)c.N, (int)c.MT1, dt1);
            CHECK(hipGetLastError());
            CHECK(hipEventRecord(e1));
            CHECK(hipEventSynchronize(e1));
            float ms = 0;
            CHECK(hipEventElapsedTime(&ms, e0, e1));
            return 1000.0 * ms;
        };
        for (int w = 0; w < warm; ++w) { run(0); run(1); }
        std::vector<double> on, off;
        for (int r = 0; r < reps; ++r) {
            if (r % 2 == 0) { on.push_back(run(0)); off.push_back(run(1)); }
            else { off.push_back(run(1)); on.push_back(run(0)); }
        }
        std::sort(on.begin(), on.end());
        std::sort(off.begin(), off.end());
        const double mon = on[on.size() / 2], moff = off[off.size() / 2];
        const double bytes = (double)(c.MT0 + (withB ? c.MT1 : 0)) * c.DU * c.bpe * iters * ntiles;
        std::printf("RES %s on_us=%.3f off_us=%.3f on_gbs=%.1f off_gbs=%.1f bytes=%.0f "
                    "on_min=%.3f on_max=%.3f off_min=%.3f off_max=%.3f\n",
                    c.id.c_str(), mon, moff, bytes / mon / 1e3, bytes / moff / 1e3, bytes,
                    on.front(), on.back(), off.front(), off.back());
        std::fflush(stdout);
        CHECK(hipFree(dt));
        CHECK(hipFree(dt1));
    }
    CHECK(hipFree(A));
    CHECK(hipFree(sink));
    std::printf("DONE\n");
    return 0;
}
