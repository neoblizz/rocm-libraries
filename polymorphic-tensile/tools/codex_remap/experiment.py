#!/usr/bin/env python3
"""Usage: run.sh verify|bench|confirm [case ...]. Offline: experiment.py report [case] [--recorded] or archive."""

import argparse
import csv
import filecmp
import hashlib
import itertools
import math
import os
import re
import statistics
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path

from panels import BUILD, CASES, DATA, DENSE, GAP, PANEL, solutions


ARMS = ("on", "off", "panel")
CLIENT = BUILD / "validate_remap"
ITERATIONS = 96
CONFIRM = ("q128", "gate128")
RECORD = Path(__file__).resolve().parents[2] / "data/codex_remap_gfx1201.csv"


def protocol(confirm):
    if confirm:
        pair = ("on", "panel")
        return "confirm.csv", 4 * ITERATIONS, pair, [pair, pair[::-1]] * 3
    return "times.csv", ITERATIONS, ARMS, list(itertools.permutations(ARMS))


def invocation(action, arm, case, folder):
    root = PANEL if arm in ("panel", "pitch") else DENSE
    item = solutions(root)[case.index]
    args = [CLIENT, action, arm, case.rows, case.tokens, case.depth, case.height, case.index,
            GAP, item["kernelName"], folder / f"{arm}.bin"]
    env = {key: value for key, value in os.environ.items() if not key.startswith(("TENSILE_", "HIPBLASLT_"))}
    env["HIPBLASLT_TENSILE_LIBPATH"] = str(root / "library/gfx1201")
    if action == "verify":
        env["TENSILE_DB"] = "0x8040"
    return dict(args=list(map(str, args)), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def fingerprint(case):
    digest = hashlib.sha256(str(case).encode())
    paths = [CLIENT, BUILD / "release/library/libhipblaslt.so",
             BUILD / "release/tensilelite/libtensilelite-host.so"]
    for root in (DENSE, PANEL):
        files = sorted(path for path in (root / "library").rglob("*") if path.is_file())
        assert any(".dat" in path.name for path in files) and any(path.suffix == ".co" for path in files)
        paths.extend(files)
    for path in paths:
        digest.update(str(path.relative_to(BUILD)).encode() + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def verify(case, folder):
    stamp = folder / "verified"
    stamp.unlink(missing_ok=True)
    for arm in ARMS:
        run = subprocess.run(**invocation("verify", arm, case, folder), timeout=90)
        log = folder / f"{arm}.log"
        log.write_text(run.stdout)
        if run.returncode:
            raise RuntimeError(f"{arm} failed ({run.returncode}); see {log.name}")
        checks = dict(re.findall(r"CHECK mode=(\w+) mismatches=(\d+)", run.stdout))
        assert set(checks) == {"integer", "row", "col", "general"}
        shift = (GAP // (2 * case.unroll)).bit_length() - 1
        expected = 1 | (32 << 16) | (shift << 24) if arm == "on" else 1
        grid = (case.rows // case.height) * (case.tokens // case.width)
        for field, value in (("internalArgs", expected), ("internalArgs1", (32 << 22) | (1 << 16) | 8),
                             ("numWorkGroups", grid), ("strideA1", case.depth), ("strideB1", case.depth)):
            args = re.findall(field + r":\s+(?:[\da-fA-F]{2}\s+){4}\((\d+)\)", run.stdout)
            assert len(args) == 4 and set(map(int, args)) == {value}, (field, args)
        print(re.search(r"CONFIG .*", run.stdout)[0], f"arg0={expected:#010x}", checks, flush=True)
        assert (folder / f"{arm}.bin").stat().st_size == 4 * case.rows * case.tokens * 2
        time.sleep(0.1)
    assert filecmp.cmp(folder / "off.bin", folder / "panel.bin", shallow=False), "panel differs from dense USO"
    stamp.write_text(fingerprint(case))
    print("All four output buffers bitwise equal: off vs panel.")


def read_until(worker, prefix):
    for line in worker.stdout:
        if line.startswith(prefix):
            return line.strip()
        if line.startswith("ERROR:"):
            raise RuntimeError(line.strip())
    raise RuntimeError(f"worker terminated before {prefix}")


def bench(case, folder, confirm):
    assert (folder / "verified").read_text() == fingerprint(case), "validate the current binaries first"
    filename, iterations, arms, orders = protocol(confirm)
    with ExitStack() as stack:
        workers = {}
        for arm in arms:
            worker = stack.enter_context(subprocess.Popen(
                **invocation("bench", arm, case, folder), stdin=subprocess.PIPE, bufsize=1))
            workers[arm] = worker
            print(read_until(worker, "CONFIG "), flush=True)
            read_until(worker, "READY")
        with (folder / filename).open("x") as output:
            writer = csv.writer(output, lineterminator="\n")
            writer.writerow(("repeat", "slot", "arm", "us"))
            for repeat, order in enumerate(orders, 1):
                for slot, arm in enumerate(order + order[::-1], 1):
                    time.sleep(0.05)
                    worker = workers[arm]
                    print(iterations, file=worker.stdin, flush=True)
                    elapsed = float(read_until(worker, "TIME ").split()[1])
                    assert math.isfinite(elapsed) and elapsed > 0
                    writer.writerow((repeat, slot, arm, elapsed))
                output.flush()
        for worker in workers.values():
            print(0, file=worker.stdin, flush=True)
            assert worker.wait(timeout=20) == 0


def blocks(folder, confirm, recorded):
    filename, iterations, arms, orders = protocol(confirm)
    if recorded:
        with RECORD.open() as source:
            rows = [row for row in csv.DictReader(source) if row["case"] == folder.name
                    and int(row["launches"]) == iterations]
        assert len(rows) == len(orders)
    else:
        with (folder / filename).open() as source:
            rows = list(csv.DictReader(source))
        assert len(rows) == 2 * len(orders) * len(arms)
    for repeat, order in enumerate(orders, 1):
        sequence = order + order[::-1]
        block = [row for row in rows if int(row["repeat"]) == repeat]
        if recorded:
            (row,) = block
            assert row["order"].split("/") == list(sequence)
            values = [float(row[f"slot{slot}_us"]) for slot in range(1, len(sequence) + 1)]
        else:
            assert tuple(row["arm"] for row in block) == sequence
            assert [int(row["slot"]) for row in block] == list(range(1, len(sequence) + 1))
            values = [float(row["us"]) for row in block]
        assert all(math.isfinite(value) and value > 0 for value in values)
        yield repeat, sequence, values


def archive():
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["case", "launches", "repeat", "order", *[f"slot{slot}_us" for slot in range(1, 7)]])
    for name in CASES:
        for confirm in ([False, True] if name in CONFIRM else [False]):
            for repeat, sequence, values in blocks(DATA / name, confirm, False):
                writer.writerow([name, protocol(confirm)[1], repeat, "/".join(sequence),
                                 *values, *([""] * (6 - len(sequence)))])


def report(folder, confirm=False, recorded=False):
    filename, iterations, arms, _ = protocol(confirm)
    print(f"{filename}: {iterations} launches/slot")
    pairs = {arm: [] for arm in arms}
    noise = {arm: [] for arm in arms}
    for _, sequence, values in blocks(folder, confirm, recorded):
        for arm in arms:
            first, second = [value for tag, value in zip(sequence, values) if tag == arm]
            pairs[arm].append((first + second) / 2)
            noise[arm].append(100 * math.log(first / second) / math.sqrt(2))
    for arm in arms:
        print(f"{arm} {statistics.mean(pairs[arm]):.3f} us SD {statistics.stdev(pairs[arm]):.3f}; "
              f"duplicate SD {statistics.stdev(noise[arm]):.2f}%")
    for test, base in (("off", "on"), ("panel", "on"), ("panel", "off")):
        if test not in arms or base not in arms:
            continue
        ratios = [100 * (candidate / reference - 1) for candidate, reference in zip(pairs[test], pairs[base])]
        print(f"{test}/{base}: {statistics.mean(ratios):+.2f}% SD {statistics.stdev(ratios):.2f} pp; "
              f"median {statistics.median(ratios):+.2f}%, blocks", " ".join(f"{delta:+.1f}" for delta in ratios))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify", "bench", "confirm", "report", "archive"))
    parser.add_argument("name", choices=CASES, nargs="?")
    parser.add_argument("--recorded", action="store_true", help="read the committed blocks, not local run files")
    options = parser.parse_args()
    if options.action == "archive":
        archive()
        sys.exit()
    if options.recorded and options.action != "report":
        parser.error("--recorded is for offline reports only")
    for name in ([options.name] if options.name else CASES):
        print(name, options.action, flush=True)
        target = DATA / name
        if options.action != "report":
            if not options.name or not __debug__ or os.getenv("PANEL_UNDER_LOCK") != "1":
                parser.error("run one case at a time via run.sh")
            target.mkdir(parents=True, exist_ok=True)
            if options.action == "verify":
                verify(CASES[name], target)
                continue
            confirm = options.action == "confirm"
            if confirm and name not in CONFIRM:
                parser.error("confirmation only for the two high-noise contrasts")
            bench(CASES[name], target, confirm)
            report(target, confirm)
        else:
            report(target, recorded=options.recorded)
            if name in CONFIRM and (options.recorded or (target / "confirm.csv").exists()):
                report(target, True, options.recorded)
