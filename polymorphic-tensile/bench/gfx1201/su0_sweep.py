#!/usr/bin/env python3
"""Resumable hipblaslt-bench sweep runner for the su0-retune experiments (E1-E4).

Usage:
  su0_sweep.py --jobs JOBS.csv --out RESULTS.csv [--build-dir DIR] [--max-seconds N]
               [--repeats N] [--bench BIN] [--dry-run]

Must be run under polymorphic-tensile/orchestration/gpu-lock.sh; it does not take the lock
itself. It is resumable: every completed (job_id, repeat) is appended to RESULTS.csv
immediately and skipped on a later invocation, so a run cut short by --max-seconds (to hand
the GPU lock back to another session) loses nothing.

JOBS.csv columns (header required):
  job_id      unique string
  arm         label for the A/B arm, e.g. "base" / "su0" -- used by the analysis, not the run
  group       label for the comparison group (one noise floor / one delta per group)
  M,N,K,batch problem size
  dtype       f16_r / bf16_r / f32_r ... (hipblaslt-bench --precision)
  transA,transB  N / T
  env         space-separated KEY=VAL pairs applied to this run (may be empty)
  solution_index  -1 to let the heuristic choose, else pin with --algo_method index

RESULTS.csv columns: the job columns plus repeat, mean_us, min_us, us, cv, rel_iqr, status,
gflops, solution_index_used, solution_name, ts.

Repeats are interleaved ABBA-style by the caller's job ordering: the runner executes
repeat 0 of every job in file order, then repeat 1 in *reverse* file order, then repeat 2 in
file order, and so on. With jobs written as A,B pairs this gives A B B A A B ... so a
monotonic drift in machine speed cancels between the two arms of a group.
"""
import argparse
import csv
import os
import re
import subprocess
import sys
import time

RESULT_FIELDS = [
    "job_id", "arm", "group", "M", "N", "K", "batch", "dtype", "transA", "transB",
    "env", "solution_index", "repeat", "mean_us", "min_us", "us", "cv", "rel_iqr",
    "status", "gflops", "solution_index_used", "solution_name", "ts",
    # optional, carried through from the jobs file when present (E2)
    "a_type", "cd_type", "compute_type", "stratum", "effective_SU", "origami_SU", "MT",
    "bench",
]
JOB_FIELDS = ["job_id", "arm", "group", "M", "N", "K", "batch", "dtype",
              "transA", "transB", "env", "solution_index",
              "a_type", "cd_type", "compute_type", "stratum", "effective_SU",
              "origami_SU", "MT", "bench"]


def parse_bench_output(text):
    """Pull the CSV data row and the --print_kernel_info lines out of bench stdout."""
    out = {}
    header = None
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("[") and "transA,transB" in s:
            header = s.split("]:", 1)[1].split(",")
        elif header and s and not s.startswith("-") and "," in s and s[0] in "NTC":
            vals = s.split(",")
            if len(vals) == len(header):
                row = dict(zip(header, vals))
                for k_src, k_dst in (("mean_us", "mean_us"), ("min_us", "min_us"),
                                     ("us", "us"), ("cv", "cv"), ("rel_iqr", "rel_iqr"),
                                     ("status", "status"), ("hipblaslt-Gflops", "gflops")):
                    if k_src in row:
                        out[k_dst] = row[k_src]
                header = None
        elif s.startswith("--Solution index:"):
            out["solution_index_used"] = s.split(":", 1)[1].strip()
        elif s.startswith("--Solution name:"):
            out["solution_name"] = s.split(":", 1)[1].strip()
    return out


def run_job(job, bench, repeat):
    # A job may name its own benchmark binary (the fairpair A/B runs one arm against the
    # baseline build and the other against the converted SU=0 build); otherwise use the default.
    bench = job.get("bench") or bench
    cmd = [bench,
           "--transA", job["transA"], "--transB", job["transB"],
           "-m", job["M"], "-n", job["N"], "-k", job["K"],
           "--batch_count", job["batch"],
           "--adaptive", "--adaptive_min_iters", "20",
           "--print_kernel_info"]
    # Two ways to say what the types are. If the job carries the explicit a_type/cd_type/
    # compute_type triple (E2, whose shapes come from logic files with mixed in/out types),
    # use those; otherwise `dtype` is a plain --precision value (E1/E3).
    if job.get("a_type"):
        cmd += ["--a_type", job["a_type"], "--b_type", job["a_type"],
                "--c_type", job["cd_type"], "--d_type", job["cd_type"],
                "--compute_type", job["compute_type"]]
    else:
        cmd += ["--precision", job["dtype"]]
    si = (job.get("solution_index") or "-1").strip()
    if si not in ("", "-1"):
        cmd += ["--algo_method", "index", "--solution_index", si]

    env = dict(os.environ)
    # Clear any stagger override inherited from the parent, so an empty `env` column
    # really means "library default" rather than "whatever the shell had set".
    for k in ("TENSILE_FIXED_STAGGERU", "TENSILE_FIXED_STAGGERU_MAPPING",
              "TENSILE_FIXED_STAGGERU_STRIDE_SHIFT", "TENSILE_DISABLE_STAGGERU"):
        env.pop(k, None)
    for kv in (job.get("env") or "").split():
        k, _, v = kv.partition("=")
        env[k] = v

    try:
        p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=600)
    except subprocess.TimeoutExpired:
        return {"status": "TIMEOUT"}
    res = parse_bench_output(p.stdout)
    if not res:
        res = {"status": "PARSE_FAIL"}
        sys.stderr.write(f"[warn] {job['job_id']} rep{repeat}: could not parse output\n"
                         f"{p.stdout[-800:]}\n{p.stderr[-400:]}\n")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--build-dir", default=os.path.expanduser("~/pt-build/gfx1201/release"))
    ap.add_argument("--bench", default=None)
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--max-seconds", type=float, default=0,
                    help="stop cleanly after this long so the GPU lock can be handed back "
                         "(0 = no limit)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    bench = args.bench or os.path.join(args.build_dir, "clients", "hipblaslt-bench")
    if not args.dry_run and not os.path.exists(bench):
        sys.exit(f"bench binary not found: {bench}")

    with open(args.jobs) as f:
        jobs = list(csv.DictReader(f))
    if not jobs:
        sys.exit("no jobs")

    done = set()
    if os.path.exists(args.out):
        with open(args.out) as f:
            for r in csv.DictReader(f):
                done.add((r["job_id"], r["repeat"]))

    new = not os.path.exists(args.out) or os.path.getsize(args.out) == 0
    fh = open(args.out, "a", newline="")
    w = csv.DictWriter(fh, fieldnames=RESULT_FIELDS)
    if new:
        w.writeheader()
        fh.flush()

    t0 = time.time()
    todo = sum(1 for rep in range(args.repeats) for j in jobs
               if (j["job_id"], str(rep)) not in done)
    print(f"{len(jobs)} jobs x {args.repeats} repeats; {todo} runs remaining", flush=True)

    n = 0
    for rep in range(args.repeats):
        # alternate direction per repeat -> ABBA interleaving across the arms of a group
        order = jobs if rep % 2 == 0 else list(reversed(jobs))
        for job in order:
            if (job["job_id"], str(rep)) in done:
                continue
            if args.max_seconds and time.time() - t0 > args.max_seconds:
                print(f"[stop] --max-seconds reached; {todo - n} runs left, resume by "
                      f"re-running the same command", flush=True)
                fh.close()
                return
            if args.dry_run:
                print(f"DRY {job['job_id']} rep{rep}")
                continue
            res = run_job(job, bench, rep)
            row = {k: job.get(k, "") for k in JOB_FIELDS}
            row["repeat"] = rep
            row["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
            for k in ("mean_us", "min_us", "us", "cv", "rel_iqr", "status", "gflops",
                      "solution_index_used", "solution_name"):
                row[k] = res.get(k, "")
            w.writerow(row)
            fh.flush()
            n += 1
            if n % 10 == 0 or n == 1:
                print(f"  {n}/{todo} ({time.time()-t0:.0f}s) "
                      f"last={job['job_id']} rep{rep} {row['mean_us']}us {row['status']}",
                      flush=True)
    fh.close()
    print(f"done: {n} runs in {time.time()-t0:.0f}s -> {args.out}", flush=True)


if __name__ == "__main__":
    main()
