#!/usr/bin/env python3
"""Usage: python3 -B tools/steer12/e1c_score.py --checkpoint DIR --roster BENCH.json --preflight PREFLIGHT.json
          (--prereg-ref REF | --prereg FILE) [--parse-only] [--json OUT]

Independent E1c scorer (steering S59-S62; review-13 R185, R197, R199). It imports nothing from Track C. Inputs:
- DIR: the checkpoint tree of Track C's frozen E1c driver: records/NNN.json (outer journal per row),
  slots/<edit_id>.json (slot receipt) and slots/NNN/<slot>-<arm>.log (exact stdout of each invocation).
- BENCH.json and PREFLIGHT.json: the roster and the untimed live preflight; their sha256 must equal the prereg.
- The prereg: graph/claude-steer-12/e1c-freeze.json, read from git at REF (or a local file for fixture tests only).
- E1b's frozen rows and the research labels, read from git at the prereg's rows_ref.

Every expected value comes from E1b's freeze, the sample, the roster bytes and the preflight bytes, never from the
journal under test. A row counts only if ALL of these hold; otherwise it is a refusal, and a refusal disagrees:
1. The journal is terminal and not an error (pending false, decision win, loss or unresolved), its receipt digest
   matches, and the receipt is complete: ten samples equal to the slot values, no failure, nothing pending.
2. Its edit id, case, index, lane (index mod 8), solution UID, ordered stage digests per arm, ten commands,
   launch environment, device provenance and the verifier, label, binary, manifest, library-manifest and context
   digests equal the values derived from the frozen inputs.
3. Ten slots S,T x5, each with exit code 0 and a retained log whose sha256 matches. An independent parse of each
   log finds one result row with the frozen problem (m, n, k, batch, transposes), a consistent Gflops value and a
   "us" equal to the journal's sample; the frozen solution index and UID; splitK equal to the argv's --splitk or
   absent; for T the exact annotation "(Custom tuning: GSU: G)", for S no annotation; per-stage kernel-name
   sha256 values equal to the frozen witness; no failure words.
4. Primary: sign(ln(median5(T) / median5(S))) from these parsed values equals the sign of the research value
   (log1p(observed / 100)). An exact tie disagrees. PASS iff at least pass_at (255) of the 272 rows agree.
Gain and loss agreement, per-cell agreement and the median |ln_bench - ln_research| are descriptive only.
--parse-only checks rows 1-3 and stops before any sign. Refusal strings are fixed text with no local paths.
"""
import argparse
import hashlib
import json
import math
import os
import re
import statistics
import subprocess
import sys

FREEZE = "polymorphic-tensile/graph/codex-sweep12p/e1b-freeze.json"
SAMPLE = "polymorphic-tensile/graph/codex-sweep12p/e1-sample.json"
PREREG = "polymorphic-tensile/graph/claude-steer-12/e1c-freeze.json"
ORDER = "ST" * 5
LANES = 8
ROOTS = {"x1": "codex-cover11/abi1", "x3f": "codex-xcov11/abi3f", "x4e": "codex-tcov11/abi4m"}
LIBRARY_PATH = "$DATA/codex-detaxis/host/build-gfx942/library:$DATA/codex-detaxis/host/build-gfx942/tensilelite:$ROCM/lib"
IDENTITY = ("Solution index", "Solution UID", "Solution name", "kernel name")
FAILURE = re.compile(r"\b(?:fail\w*|error\w*|exception\w*|abort\w*|invalid|unsupported|not supported|nan)\b", re.I)


class Refusal(Exception):
    pass


def need(cond, why):
    if not cond:
        raise Refusal(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canon(value):
    """Canonical JSON bytes (sorted keys, indent 2, trailing newline): the form Track C hashes and writes."""
    return (json.dumps(value, allow_nan=False, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def git_bytes(ref, path):
    return subprocess.check_output(["git", "show", f"{ref}:{path}"])


def flag(argv, name):
    return argv[argv.index(name) + 1] if name in argv else None


def parse_log(text, argv):
    lines = text.splitlines()
    heads = [i for i, line in enumerate(lines) if re.match(r"\s*\[\d+\]:", line)]
    need(len(heads) == 1 and heads[0] + 1 < len(lines), "result rows")
    head = heads[0]
    need(lines[head].strip().startswith("[0]:"), "result ordinal")
    names = [name.strip() for name in lines[head].strip()[4:].split(",")]
    values = [value.strip() for value in lines[head + 1].split(",")]
    need(len(set(names)) == len(names) == len(values), "result columns")
    row = dict(zip(names, values))
    ident = {}
    for i, line in enumerate(lines):
        if i in (head, head + 1):
            continue
        match = re.fullmatch(r"\s*--(Solution index|Solution UID|Solution name|kernel name):\s*(\S.*?)\s*", line)
        if match:
            need(match.group(1) not in ident, "duplicate identity line")
            ident[match.group(1)] = match.group(2)
        else:
            need(not FAILURE.search(line), "failure text")
    need(all(key in ident for key in IDENTITY), "missing identity line")
    for dim in ("m", "n", "k"):
        need(row.get(dim) == flag(argv, "-" + dim), "problem shape")
    for name in ("batch_count", "transA", "transB"):
        need(row.get(name) == flag(argv, "--" + name), "problem layout")
    us = float(row["us"])
    need(math.isfinite(us) and us > 0, "time value")
    work = 2 * math.prod(int(row[name]) for name in ("m", "n", "k", "batch_count"))
    need(math.isclose(float(row["hipblaslt-Gflops"]), work / (us * 1000), rel_tol=0.01), "rate")
    return dict(us=us, index=ident["Solution index"], uid=ident["Solution UID"], name=ident["Solution name"],
                stages=[stage.strip() for stage in ident["kernel name"].split(";")], splitk=row.get("splitK"))


def expected_rows(freeze, sample, freeze_sha):
    rows = []
    for n, (frozen, label) in enumerate(zip(freeze["rows"], sample["sample"], strict=True)):
        need(frozen["case"] == label["case"] and frozen["admitted"], "frozen inputs")
        lane = n % LANES
        rows.append(dict(
            index=n, lane=lane, case=frozen["case"], uid=label["uid"], cell=label["cell"],
            research_ln=math.log1p(label["observed"] / 100.0),
            edit_id=sha(canon([freeze_sha, frozen["case"]])),
            stage_digests={arm: [stage["symbol"] for stage in frozen["witness"][arm]["stages"]] for arm in "ST"},
            argv=[["hipblaslt-bench", *frozen["flags"][arm], *freeze["flags"]] for arm in ORDER],
            environment={
                "LD_PRELOAD": None, "LD_AUDIT": None, "OMP_NUM_THREADS": "1",
                "PT_GPU": str(lane), "HIP_VISIBLE_DEVICES": str(lane),
                "HIPBLASLT_TENSILE_LIBPATH": f"$DATA/{ROOTS[label['wire']]}/inputs/{label['release']}",
                "LD_LIBRARY_PATH": LIBRARY_PATH,
            }))
    return rows


def check_row(want, record, receipt_raw, logs, fixed):
    need(record.get("pending") is False, "pending or interrupted")
    need(record.get("decision") in ("win", "loss", "unresolved"), "driver refusal")
    for key in ("edit_id", "case", "index", "lane", "stage_digests", "environment"):
        need(record.get(key) == want[key], "journal " + key)
    need(record.get("solution_uid") == want["uid"], "journal solution_uid")
    need(record.get("argv") == want["argv"], "journal argv")
    need(record.get("provenance") == fixed["devices"][want["lane"]], "journal provenance")
    need(record.get("manifest_sha256") == fixed["manifests"][want["lane"]], "journal manifest_sha256")
    for key, value in fixed["hashes"].items():
        need(record.get(key) == value, "journal " + key)
    need(record.get("schema") == "optgraph.verify/1" and record.get("verifier") == "bench"
         and record.get("repeats") == 5, "journal schema")
    need(receipt_raw is not None and sha(receipt_raw) == record.get("receipt_sha256"), "receipt digest")
    receipt = json.loads(receipt_raw)
    slots = record.get("slots")
    need(isinstance(slots, list) and len(slots) == 10, "slot count")
    need(receipt.get("schema") == "optgraph.checkpoint/1" and receipt.get("failure") is None
         and receipt.get("pending") is None and receipt.get("attempted") == 10
         and receipt.get("slots") == slots and receipt.get("samples") == [slot.get("us") for slot in slots],
         "receipt contents")
    pairs = record.get("pairs_us")
    need(isinstance(pairs, list) and len(pairs) == 5, "pair count")
    times = {"S": [], "T": []}
    for j, (arm, slot) in enumerate(zip(ORDER, slots)):
        need(slot.get("slot") == j and slot.get("arm") == arm, "slot order")
        need(slot.get("code") == 0, "slot exit code")
        path = os.path.join(logs, f"{j}-{arm}.log")
        need(os.path.isfile(path), "slot log missing")
        with open(path, "rb") as fh:
            raw = fh.read()
        need(sha(raw) == slot.get("sha256"), "slot log digest")
        argv = want["argv"][j]
        got = parse_log(raw.decode("utf-8", errors="strict"), argv)
        need(got["us"] == slot.get("us") == pairs[j // 2].get(arm), "slot time differs from journal")
        need(got["index"] == flag(argv, "--solution_index"), "solution index")
        need(got["uid"] == want["uid"], "solution UID")
        need(got["splitk"] == flag(argv, "--splitk"), "splitK column")
        if arm == "T":
            need(got["name"].endswith(f" (Custom tuning: GSU: {flag(argv, '--splitk')})")
                 and got["name"].count("Custom tuning") == 1, "T annotation")
        else:
            need("Custom tuning" not in got["name"], "S annotated")
        need([sha(stage.encode()) for stage in got["stages"]] == want["stage_digests"][arm], "stage digests")
        times[arm].append(got["us"])
    return math.log(statistics.median(times["T"]) / statistics.median(times["S"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--roster", required=True)
    ap.add_argument("--preflight", required=True)
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--prereg-ref")
    source.add_argument("--prereg")
    ap.add_argument("--parse-only", action="store_true")
    ap.add_argument("--json")
    args = ap.parse_args()
    if args.prereg_ref:
        prereg = json.loads(git_bytes(args.prereg_ref, PREREG))
    else:
        with open(args.prereg, "rb") as fh:
            prereg = json.loads(fh.read())
    freeze_raw = git_bytes(prereg["rows_ref"], FREEZE)
    sample_raw = git_bytes(prereg["rows_ref"], SAMPLE)
    with open(args.roster, "rb") as fh:
        roster_raw = fh.read()
    with open(args.preflight, "rb") as fh:
        flight_raw = fh.read()
    need(sha(freeze_raw) == prereg["freeze_sha256"], "E1b freeze digest")
    need(sha(sample_raw) == prereg["label_source_sha256"], "label digest")
    need(sha(roster_raw) == prereg["roster_sha256"], "roster digest")
    need(sha(flight_raw) == prereg["preflight_sha256"], "preflight digest")
    freeze, sample, roster, flight = (json.loads(raw) for raw in (freeze_raw, sample_raw, roster_raw, flight_raw))
    need(freeze["sample"] == prereg["label_source_sha256"] and freeze["order"] == ["ST"] * 5, "E1b freeze")
    need(roster["verifier_git"] == prereg["verifier_git"] and roster["binaries"] == freeze["binaries"], "roster")
    need(flight["bench_input_sha256"] == prereg["roster_sha256"], "preflight roster")
    need(sha(canon(flight["library_manifest"])) == flight["library_manifest_sha256"], "library manifest")
    need(len(flight["devices"]) == LANES, "preflight devices")
    rows = expected_rows(freeze, sample, prereg["freeze_sha256"])
    need(len(rows) == 272 and [roster["cases"][i]["index"] for i in roster["order"]] == list(range(272)), "roster order")
    fixed = dict(
        devices=flight["devices"],
        manifests=[sha(canon(dict(roster, provenance=flight["devices"][lane],
                                  library_manifest_sha256=flight["library_manifest_sha256"])))
                   for lane in range(LANES)],
        hashes=dict(verifier_git=prereg["verifier_git"], label_source_sha256=prereg["label_source_sha256"],
                    binary_sha256=freeze["binaries"]["hipblaslt-bench"],
                    library_manifest_sha256=flight["library_manifest_sha256"],
                    context_sha256=prereg["preflight_sha256"]))
    out, refusals = [], {}
    for want in rows:
        rec = {key: want[key] for key in ("index", "case", "cell", "research_ln")}
        path = os.path.join(args.checkpoint, "records", f"{want['index']:03d}.json")
        try:
            need(os.path.isfile(path), "unrun")
            with open(path, "rb") as fh:
                record = json.loads(fh.read())
            receipt = os.path.join(args.checkpoint, "slots", want["edit_id"] + ".json")
            receipt_raw = None
            if os.path.isfile(receipt):
                with open(receipt, "rb") as fh:
                    receipt_raw = fh.read()
            ln = check_row(want, record, receipt_raw,
                           os.path.join(args.checkpoint, "slots", f"{want['index']:03d}"), fixed)
            if not args.parse_only:
                rec["bench_ln"] = ln
                rec["agree"] = ln != 0 and (ln > 0) == (want["research_ln"] > 0)
        except (Refusal, OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as err:
            why = str(err) if isinstance(err, Refusal) else type(err).__name__
            rec["refusal"] = why
            rec["agree"] = False
            refusals[why] = refusals.get(why, 0) + 1
        out.append(rec)
    counted = [r for r in out if "refusal" not in r]
    summary = {"rows": len(out), "counted": len(counted), "refusals": dict(sorted(refusals.items())),
               "prereg": {key: prereg[key] for key in ("roster_sha256", "preflight_sha256", "verifier_git")}}
    if not args.parse_only:
        agree = sum(r["agree"] for r in out)
        summary.update(agree=agree, pass_at=prereg["pass_at"],
                       decision="PASS" if agree >= prereg["pass_at"] else "FAIL",
                       gains_agree=[sum(r["agree"] for r in out if r["research_ln"] < 0),
                                    sum(1 for r in out if r["research_ln"] < 0)],
                       losses_agree=[sum(r["agree"] for r in out if r["research_ln"] > 0),
                                     sum(1 for r in out if r["research_ln"] > 0)],
                       cells={cell: [sum(r["agree"] for r in out if r["cell"] == cell),
                                     sum(1 for r in out if r["cell"] == cell)]
                              for cell in sorted({r["cell"] for r in out})},
                       ties=sum(1 for r in counted if r["bench_ln"] == 0),
                       median_abs_gap=statistics.median(abs(r["bench_ln"] - r["research_ln"]) for r in counted)
                       if counted else None)
    print(json.dumps(summary, sort_keys=True))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"summary": summary, "rows": out}, fh, sort_keys=True, indent=2)
            fh.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
