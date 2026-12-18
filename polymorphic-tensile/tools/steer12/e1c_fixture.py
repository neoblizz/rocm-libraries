#!/usr/bin/env python3
"""Usage: PYTHONPATH=SRC/projects/hipblaslt/utilities:SRC/polymorphic-tensile/sessions/codex-p13-cli \
    python3 -B tools/steer12/e1c_fixture.py --archive E1B_TIMED --roster BENCH.json --freeze E1B_FREEZE.json \
    --preflight PREFLIGHT.json --prereg PREREG.json --out DIR

Fixture and negative controls for tools/steer12/e1c_score.py. SRC is a `git archive` of the frozen Track C verifier.
Track C's own e1c.record_row writes the checkpoint on the workstation, with subprocess.run replaced by a reader of
E1b's archived raw slot logs (E1B_TIMED/RRR-J-A.log), so journals, receipts and logs have C's exact format. No GPU and
no timing. Rows without all ten archived logs stay unrun. The scorer runs --parse-only on the E1b-derived fixture,
so no E1b sign is computed or printed. The sign path runs only on copies whose times are all forged. Each control
mutates one row (re-sealing digests where the control targets a later check) and must add exactly its refusal.
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import e1c
from optgraph.bench import BenchVerifier
from optgraph.contracts import decode, encode, sha256

SCORER = Path(__file__).with_name("e1c_score.py")


def build(args, out):
    freeze = e1c.pinned(Path(args.freeze), e1c.FREEZE)
    roster = e1c.load_roster(Path(args.roster), freeze)
    flight = decode(Path(args.preflight).read_bytes())
    data, hold = out / "data", out / "HOLD"
    data.mkdir(parents=True)
    (out / "records").mkdir()
    frozen = roster["binaries"]["hipblaslt-bench"]
    real_sha = e1c.file_sha256
    current = {}

    def fake_run(argv, env=None, timeout=None, stdout=None, stderr=None, **kwargs):
        n, j = current["row"], current["slot"]
        arm = "ST"[j % 2]
        assert argv[1:] == roster["cases"][current["id"]]["argv"][j][1:], "unexpected command"
        assert env["OMP_NUM_THREADS"] == "1" and "LD_PRELOAD" not in env
        stdout.write((Path(args.archive) / f"{n:03d}-{j}-{arm}.log").read_bytes())
        current["slot"] += 1
        return SimpleNamespace(returncode=0, stderr=b"")

    real_run = subprocess.run
    subprocess.run = fake_run
    complete = 0
    for lane in range(e1c.LANES):
        os.environ["PT_GPU"] = os.environ["HIP_VISIBLE_DEVICES"] = str(lane)
        manifest = dict(roster, provenance=flight["devices"][lane],
                        library_manifest_sha256=flight["library_manifest_sha256"])
        verifier = BenchVerifier(manifest, 0, sys.executable, context_sha256=sha256(encode(flight)),
                                 checkpoint_dir=out / "slots")
        verifier.binary_sha256 = frozen
        e1c.file_sha256 = lambda path, v=verifier: frozen if str(path) == v.executable else real_sha(path)
        for identifier in roster["order"][lane::e1c.LANES]:
            n = roster["cases"][identifier]["index"]
            if not all((Path(args.archive) / f"{n:03d}-{j}-{'ST'[j % 2]}.log").is_file() for j in range(10)):
                continue
            current.update(row=n, slot=0, id=identifier)
            e1c.record_row(verifier, roster, identifier, out / "records" / f"{n:03d}.json", data, hold)
            complete += 1
    e1c.file_sha256 = real_sha
    subprocess.run = real_run
    shutil.rmtree(data)
    return complete


def score(args, directory, *extra):
    text = subprocess.check_output(
        [sys.executable, "-B", str(SCORER), "--checkpoint", str(directory), "--roster", args.roster,
         "--preflight", args.preflight, "--prereg", args.prereg, *extra], text=True)
    return json.loads(text)


class Row:
    """One row of a fixture copy: journal, receipt and logs, with digest re-sealing."""

    def __init__(self, root, n):
        self.path = root / "records" / f"{n:03d}.json"
        self.record = json.loads(self.path.read_bytes())
        self.receipt_path = root / "slots" / (self.record["edit_id"] + ".json")
        self.receipt = json.loads(self.receipt_path.read_bytes())
        self.logs = root / "slots" / f"{n:03d}"

    def log(self, j):
        return self.logs / f"{j}-{'ST'[j % 2]}.log"

    def edit_log(self, j, change):
        path = self.log(j)
        path.write_bytes(change(path.read_bytes().decode()).encode())

    def seal(self, logs=True):
        if logs:
            for j, slot in enumerate(self.record["slots"]):
                slot["sha256"] = sha256(self.log(j).read_bytes())
        self.receipt["slots"] = self.record["slots"]
        self.receipt["samples"] = [slot["us"] for slot in self.record["slots"]]
        self.receipt_path.write_bytes(encode(self.receipt))
        self.record["receipt_sha256"] = sha256(self.receipt_path.read_bytes())
        self.save()

    def save(self):
        self.path.write_bytes(encode(self.record))


def set_time(text, us):
    """Rewrite us and a consistent Gflops in the single result row of one log."""
    lines = text.split("\n")
    head = next(i for i, line in enumerate(lines) if line.lstrip().startswith("[0]:"))
    names = [name.strip() for name in lines[head].strip()[4:].split(",")]
    values = lines[head + 1].split(",")
    row = dict(zip(names, (value.strip() for value in values)))
    work = 2 * math.prod(int(row[name]) for name in ("m", "n", "k", "batch_count"))
    values[names.index("us")] = repr(us)
    values[names.index("hipblaslt-Gflops")] = repr(work / (us * 1000))
    lines[head + 1] = ",".join(values)
    return "\n".join(lines)


def forge_times(row, s_us, t_us):
    pairs = []
    for j, slot in enumerate(row.record["slots"]):
        us = s_us if j % 2 == 0 else t_us
        row.edit_log(j, lambda text, us=us: set_time(text, us))
        slot["us"] = us
        if j % 2:
            pairs.append(dict(S=s_us, T=t_us))
    row.record["pairs_us"] = pairs
    row.seal()


def controls(n):
    """Mutation, expected refusal."""

    def strip_t(text):
        line = next(line for line in text.split("\n") if line.lstrip().startswith("--Solution name:"))
        return text.replace(line, line[: line.index(" (Custom tuning: ")])

    def mark_s(text):
        line = next(line for line in text.split("\n") if line.lstrip().startswith("--Solution name:"))
        return text.replace(line, line.rstrip() + " (Custom tuning: GSU: 2)")

    def uid(text):
        line = next(line for line in text.split("\n") if line.lstrip().startswith("--Solution UID:"))
        return text.replace(line, line.rstrip()[:-1] + ("0" if line.rstrip()[-1] != "0" else "1"))

    def kernel(text):
        line = next(line for line in text.split("\n") if line.lstrip().startswith("--kernel name:"))
        return text.replace(line, line.rstrip() + "x")

    def splitk(text):
        lines = text.split("\n")
        head = next(i for i, line in enumerate(lines) if line.lstrip().startswith("[0]:"))
        names = [name.strip() for name in lines[head].strip()[4:].split(",")]
        values = lines[head + 1].split(",")
        values[names.index("splitK")] = str(int(values[names.index("splitK")]) + 1)
        lines[head + 1] = ",".join(values)
        return "\n".join(lines)

    def logged(j, change, reseal=True):
        def apply(row):
            row.edit_log(j, change)
            if reseal:
                row.seal()
        return apply

    def journal(change, reseal=False):
        def apply(row):
            change(row)
            row.seal(logs=False) if reseal else row.save()
        return apply

    def time_only(row):
        row.edit_log(2, lambda text: set_time(text, row.record["slots"][2]["us"] * 1.5))
        row.seal()

    def rate(row):
        lines = row.log(2).read_bytes().decode().split("\n")
        head = next(i for i, line in enumerate(lines) if line.lstrip().startswith("[0]:"))
        names = [name.strip() for name in lines[head].strip()[4:].split(",")]
        values = lines[head + 1].split(",")
        us = row.record["slots"][2]["us"] * 1.5
        values[names.index("us")] = repr(us)
        lines[head + 1] = ",".join(values)
        row.log(2).write_bytes("\n".join(lines).encode())
        row.record["slots"][2]["us"] = us
        row.record["pairs_us"][1]["S"] = us
        row.seal()

    def code(row):
        row.record["slots"][4]["code"] = 1
        row.seal(logs=False)

    return [
        ("T annotation", logged(1, strip_t)),
        ("S annotated", logged(0, mark_s)),
        ("solution UID", logged(2, uid)),
        ("failure text", logged(3, lambda text: text + "hipblaslt error: device lost\n")),
        ("result rows", logged(5, lambda text: text + "[1]:m,n\n1,2\n")),
        ("stage digests", logged(4, kernel)),
        ("splitK column", logged(7, splitk)),
        ("slot time differs from journal", time_only),
        ("rate", rate),
        ("slot log digest", logged(6, lambda text: text + "\n", reseal=False)),
        ("slot exit code", code),
        ("pending or interrupted", journal(lambda row: row.record.update(pending=True))),
        ("driver refusal", journal(lambda row: row.record.update(decision="error"))),
        ("journal environment", journal(lambda row: row.record["environment"].update(OMP_NUM_THREADS="2"))),
        ("journal argv", journal(lambda row: row.record["argv"][3].__setitem__(-1, "--flush"))),
        ("journal lane", journal(lambda row: row.record.update(lane=(row.record["lane"] + 1) % 8))),
        ("journal binary_sha256", journal(lambda row: row.record.update(binary_sha256="0" * 64))),
        ("receipt digest", lambda row: row.receipt_path.write_bytes(row.receipt_path.read_bytes() + b" ")),
        ("receipt contents", journal(lambda row: row.receipt.update(failure="x"), reseal=True)),
        ("unrun", lambda row: row.path.unlink()),
    ]


def main():
    ap = argparse.ArgumentParser()
    for name in ("--archive", "--roster", "--freeze", "--preflight", "--prereg", "--out"):
        ap.add_argument(name, required=True)
    args = ap.parse_args()
    out = Path(args.out)
    base = out / "base"
    require_empty = not out.exists() or not any(out.iterdir())
    assert require_empty, "output directory must be empty"
    complete = build(args, base)
    first = score(args, base, "--parse-only")
    unrun = 272 - complete
    ok = first["counted"] == complete and first["refusals"] == ({"unrun": unrun} if unrun else {})
    print(json.dumps(dict(fixture="parse-only", complete=complete, counted=first["counted"],
                          refusals=first["refusals"], ok=ok)))
    target = min(int(p.stem) for p in (base / "records").glob("*.json"))
    failures = 0 if ok else 1
    for want, mutate in controls(target):
        copy = out / "control"
        shutil.rmtree(copy, ignore_errors=True)
        shutil.copytree(base, copy)
        mutate(Row(copy, target))
        got = score(args, copy, "--parse-only")
        expected = {"unrun": unrun + 1} if want == "unrun" else dict({"unrun": unrun} if unrun else {}, **{want: 1})
        passed = got["refusals"] == expected and got["counted"] == complete - 1
        failures += not passed
        print(json.dumps(dict(control=want, refusals=got["refusals"], ok=passed)))
    shutil.rmtree(out / "control", ignore_errors=True)
    sign = out / "sign"
    shutil.copytree(base, sign)
    sample = json.loads(subprocess.check_output(
        ["git", "show", "ba0e25cf448:polymorphic-tensile/graph/codex-sweep12p/e1-sample.json"]))["sample"]
    rows = sorted(int(p.stem) for p in (sign / "records").glob("*.json"))
    tie, flip = rows[0], rows[1]
    for n in rows:
        observed = sample[n]["observed"]
        ratio = 1.0 if n == tie else (1 + observed / 100) if n != flip else 1 / (1 + observed / 100)
        forge_times(Row(sign, n), 100.0, 100.0 * ratio)
    got = score(args, sign)
    passed = (got["counted"] == complete and got["agree"] == complete - 2 and got["ties"] == 1
              and got["decision"] == ("PASS" if complete - 2 >= 255 else "FAIL"))
    failures += not passed
    print(json.dumps(dict(fixture="forged signs", counted=got["counted"], agree=got["agree"], ties=got["ties"],
                          decision=got["decision"], expected_agree=complete - 2, ok=passed)))
    shutil.rmtree(sign)
    print(json.dumps(dict(failures=failures)))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
