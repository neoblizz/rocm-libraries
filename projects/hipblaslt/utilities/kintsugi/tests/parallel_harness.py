# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Real spawned processes and a stub generator, to test that results do not depend on how many
processes produced them.

- ``StubOracle``: ``oracle.Oracle`` with TensileLite replaced by fixed rules on the parameters.
  It keeps ``Oracle.derive_many``, so code behind that call runs as it would in synthesis.
- ``synthesize``: a small synthesis with the signature of ``synth.synthesize`` that derives
  through ``StubOracle.derive_many`` in batches with duplicate requests, refusals before and
  during code generation, and candidates that tie on the certificate digest and on the score.
- ``worker``: the driver's worker with that synthesis, for a spawned pool process.
- ``install``: ``driver.build_all`` with a real spawn-context pool, the stub worker, and the
  matrix, gate and provenance of ``zeroshot_fakes``.
- ``comparable``: what must be identical between two runs of one request (the plan's list),
  after checking that every record's solution UIDs are the ones its logic file holds.

Failures are injected per library through ``FAILURES_ENV`` (``"label layout=die"`` ends the
process, ``=raise`` raises), which spawned processes inherit. Every function is importable by a
spawned process.
"""

import contextlib
import hashlib
import json
import os
import random
import re
import time
import types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from kintsugi.advisor import library as advisor_library
from kintsugi.advisor.zeroshot import driver
from kintsugi.advisor.zeroshot import oracle as oracle_module
from kintsugi.advisor.zeroshot import stages as stages_module
from kintsugi.advisor.zeroshot import synth

from . import zeroshot_fakes

ARCH = "gfx1201"
REAL_WORKER = driver._worker
FAILURES_ENV = "KINTSUGI_TEST_STUB_FAILURES"
REFUSE_ALL = "refused"  # a label whose every candidate the stub refuses
DIE, RAISE = 97, 98  # values of ``a`` that end the deriving process, or raise
DELAY_S = 0.002
# The first library waits for the last one, so that with enough workers it finishes after it.
WAITS = {("a", "NN"): ("b", "TT")}
WAIT_S = 3.0


class StubOracle(oracle_module.Oracle):
    """An Oracle whose generator is a rule on the parameters ``{"a", "b", "pad"}``.

    Refused when ``a * b`` is a multiple of 7; refused in code generation when ``a + b`` is a
    multiple of 11; else legal with the state ``{"a", "b"}``, so candidates that differ only in
    ``pad`` share a digest. ``a`` of ``DIE`` ends the process, ``RAISE`` raises. Each
    derivation sleeps a few milliseconds that depend on the candidate, so that work spread over
    processes finishes out of order.
    """

    def _generator(self):
        return contextlib.nullcontext()

    def _setup(self):
        self.problem = types.SimpleNamespace(state=dict(self.requested_type))
        self.problem_name = "Stub_" + "_".join(str(v) for v in self.requested_type.values())
        self.constants = {}
        self.isa = (0, 0, 0)
        self.facts = {"isa": [0, 0, 0], "stub": True}

    def _derive(self, genome):
        self.derived += 1
        a, b, pad = genome["a"], genome["b"], genome.get("pad", 0)
        time.sleep(DELAY_S * ((a * 31 + b * 17 + pad * 13) % 5))
        if a == DIE:
            os._exit(70)
        if a == RAISE:
            raise RuntimeError("stub: the derivation failed")
        if (a * b) % 7 == 0:
            return oracle_module.Certificate(genome, False, [f"stub: a*b={a * b} divides by 7"])
        self.codegens += 1
        if (a + b) % 11 == 0:
            return oracle_module.Certificate(genome, False, [f"codegen: stub: a+b={a + b}"])
        state = {"a": a, "b": b}
        digest = hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()
        return oracle_module.Certificate(genome, True, [], state, None, digest)


def score(state):
    """The stub's utility of a kernel: few values, so kernels tie."""
    return (state["a"] * state["b"]) % 5


def stub_batches(seed=1, batches=6, size=24):
    """Batches of parameters with duplicate requests within and across batches, ties on the
    digest (``pad``), refusals before and during code generation, and nothing that fails."""
    rng = random.Random(seed)
    out, seen = [], []
    for _ in range(batches):
        batch = []
        while len(batch) < size:
            choice = rng.random()
            if seen and choice < 0.15:
                batch.append(dict(rng.choice(seen)))  # requested again
            elif seen and choice < 0.3:
                batch.append(dict(rng.choice(seen), pad=rng.randint(1, 3)))  # same digest
            else:
                item = {"a": rng.randint(1, 30), "b": rng.randint(1, 30), "pad": 0}
                batch.append(item)
                seen.append(item)
        out.append(batch)
    return out


def derivation_record(oracle, batches):
    """What synthesis keeps from deriving ``batches`` in order with ``oracle``: per request the
    verdict, reasons and digest; the row of each digest (its first legal genome); refusals per
    reason, counted per request; and the oracle's count of distinct derivations."""
    rows, refusals, requests = {}, {}, []
    for batch in batches:
        for genome, certificate in zip(batch, oracle.derive_many(batch)):
            requests.append([certificate.legal, list(certificate.reasons), certificate.digest])
            if not certificate.legal:
                refusals[certificate.reasons[0]] = refusals.get(certificate.reasons[0], 0) + 1
            elif certificate.digest not in rows:
                rows[certificate.digest] = [len(rows), oracle_module.genome_key(genome)]
    return {"requests": requests, "rows": rows, "refusals": refusals, "derived": oracle.derived}


def failures():
    """``{(label, layout): "die" | "raise"}`` from ``FAILURES_ENV``."""
    found = {}
    for item in filter(None, os.environ.get(FAILURES_ENV, "").split(";")):
        task, how = item.rsplit("=", 1)
        label, layout = task.rsplit(" ", 1)
        found[(label, layout)] = how
    return found


def synthesize(
    arch,
    label,
    layout,
    out_dir,
    *,
    progress=print,
    targets=None,
    seed=20261225,
    generations=40,
    offspring=48,
    taken_uids=(),
    always_on=None,
    stages=None,
):
    """A stub library with ``synth.synthesize``'s signature and record fields."""
    stages = stages or stages_module.Stages()
    stages.lap("setup")
    started = time.monotonic()
    rng = random.Random(f"{seed}/{label}/{layout}")
    # Libraries take different times, so that a pool finishes them out of submission order.
    time.sleep(0.1 * (sum(map(ord, label + layout)) % 4))
    marker = str(Path(out_dir).parent / ".stub-finished-{}-{}")
    if (label, layout) in WAITS:
        awaited = Path(marker.format(*WAITS[label, layout]))
        deadline = time.monotonic() + WAIT_S
        while not awaited.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
    oracle = StubOracle(arch, {"label": label, "layout": layout})
    stages.counting(lambda: {"derivations": oracle.derived})
    kernels, index, refusals = [], {}, {}

    def add(genomes):
        rows = []
        for genome, certificate in zip(genomes, oracle.derive_many(genomes)):
            if not certificate.legal:
                reason = certificate.reasons[0]
                refusals[reason] = refusals.get(reason, 0) + 1
                continue
            if certificate.digest not in index:  # the first genome of a digest is kept
                index[certificate.digest] = len(kernels)
                kernels.append((certificate, genome))
            rows.append(index[certificate.digest])
        return sorted(set(rows))

    stages.lap("seeds")
    if label == REFUSE_ALL:
        seeds = [{"a": 7, "b": b, "pad": 0} for b in range(1, 9)]
    else:
        seeds = [g for batch in stub_batches(rng.randint(0, 1 << 30), 1, 24) for g in batch]
    add(seeds)
    record = {
        "schema": synth.SCHEMA,
        "arch": arch,
        "type": label,
        "layout": layout,
        "problem_type": oracle.problem_name,
        "targets": dict(synth.DEFAULT_TARGETS, **(targets or {})),
        "search": {"seed": seed, "generations": generations, "offspring": offspring},
        "seed_legal": len(kernels),
        "seed_refused": sum(refusals.values()),
    }
    how = failures().get((label, layout))
    if how == "die":
        os._exit(70)
    if how == "raise":
        raise RuntimeError("stub: the library failed")
    if not kernels:
        record.update(outcome="failed", reason="the stub refused every seed", refusals=refusals)
        stages.close()
        record["timing"] = stages.record()
        return record
    stages.lap("search")
    for _ in range(min(generations, 3)):
        elites = sorted(range(len(kernels)), key=lambda k: (-score(kernels[k][0].state), k))[:4]
        parents = [kernels[k][1] for k in elites]
        add(
            [
                dict(rng.choice(parents), b=rng.randint(1, 30), pad=rng.randint(0, 1))
                for _ in range(min(offspring, 12))
            ]
        )
    chosen = sorted(range(len(kernels)), key=lambda k: (-score(kernels[k][0].state), k))[:4]
    stages.lap("write")
    uids = [f"stub-{os.urandom(6).hex()}" for _ in chosen]  # fresh, as a real writer's are
    text = f"ArchitectureName: {arch}\nSolutions:\n" + "".join(
        f"- {{SolutionUID: {uid!r}, a: {kernels[k][0].state['a']}, "
        f"b: {kernels[k][0].state['b']}}}\n"
        for uid, k in zip(uids, chosen)
    )
    target = Path(out_dir) / f"{arch}_{oracle.problem_name}.yaml"
    sha = advisor_library.publish(target, text.encode())
    Path(marker.format(label, layout)).write_text("")
    record.update(
        outcome="accepted",
        logic_file=str(target),
        validation={"status": "accepted", "sha256": sha},
        certificate={"passes": True, "reasons": []},
        kernel_count=len(chosen),
        kernels=[
            {
                "certificate_sha256": kernels[k][0].digest,
                "genome": kernels[k][1],
                "solution_uid": uid,
            }
            for uid, k in zip(uids, chosen)
        ],
        refusals_top=dict(sorted(refusals.items(), key=lambda item: (-item[1], item[0]))),
        generator_derivations=oracle.derived,
        elapsed_s=round(time.monotonic() - started, 2),
    )
    stages.close()
    record["timing"] = stages.record()
    return record


def worker(arch, label, layout, out_dir, deny, options):
    """``driver._worker`` with the stub synthesis, in the process that runs it."""
    synth.synthesize = synthesize
    return REAL_WORKER(arch, label, layout, out_dir, deny, options)


def install(monkeypatch, labels):
    """``driver.build_all`` over ``labels`` (4 layouts each) with real spawned processes."""
    zeroshot_fakes.install(monkeypatch, labels=labels, arch=ARCH)
    monkeypatch.setattr(driver, "ProcessPoolExecutor", ProcessPoolExecutor)
    monkeypatch.setattr(driver, "_worker", worker)


def build(directory, workers, completions=None):
    """One job; ``completions`` collects the order in which libraries finished."""

    def progress(message):
        if completions is not None and message.startswith("["):
            completions.append(" ".join(message.split(":")[0].split(" ")[1:]))

    return driver.build_all(
        ARCH,
        directory,
        workers=workers,
        progress=progress,
        attestation=lambda: {"status": "guarded", "violations": 0},
    )


# --- comparison ----------------------------------------------------------------------------

VOLATILE = {"elapsed_s", "timing", "frozen_at", "pid", "distinct_paths"}
UID = re.compile(r"SolutionUID: '[^']*'")


def _uids_bound(root):
    """Every published record's solution UIDs are distinct and exactly its logic file's."""
    for path in sorted(root.glob("*/record_*.json")):
        record = json.loads(path.read_text())
        if not record.get("logic_file"):
            continue
        listed = [kernel["solution_uid"] for kernel in record["kernels"]]
        logic = Path(record["logic_file"])
        if not logic.is_file():  # withdrawn by the driver after a missing or failed audit
            logic = root / "withdrawn-audit" / logic.name
        in_file = [m.split("'")[1] for m in UID.findall(logic.read_text())]
        assert len(set(listed)) == len(listed) and listed == in_file, path


def _masked(value, root, key=None):
    if key in ("solution_uid", "solution_uids", "sha256", "digest", "list_digest"):
        return "<volatile>"
    if isinstance(value, dict):
        return {k: _masked(v, root, k) for k, v in value.items() if k not in VOLATILE}
    if isinstance(value, list):
        if key == "log":  # "  12.3s message": the message only
            return [str(line).split("s ", 1)[-1] for line in value]
        return [_masked(item, root) for item in value]
    if isinstance(value, str):
        return value.replace(root, "<out>")
    return value


def comparable(result):
    """The job's result, records, freeze and logic files as they must agree between runs:
    times, solution UIDs and the hashes that cover them masked, paths relative to the job."""
    root = Path(result["out_dir"])
    _uids_bound(root)
    found = {"result": _masked(dict(result, workers=None), str(root))}
    for path in sorted(root.rglob("*")):
        name = path.relative_to(root).as_posix()
        if path.is_dir() or name.startswith("audit/"):
            continue
        if path.suffix == ".json":
            content = json.loads(path.read_text())
            if name == "zero-shot-job.json":
                content["workers"] = None
            if name == "freeze.json":
                content["records"] = sorted(content["records"])
            found[name] = _masked(content, str(root))
        elif path.suffix in (".yaml", ".yml"):
            found[name] = UID.sub("SolutionUID: <volatile>", path.read_text())
        elif name not in ("FROZEN", "libraries.sha256"):  # hashes over the UIDs
            found[name] = path.read_text()
    found["audits"] = sorted(p.name for p in (root / "audit").glob("*.json"))
    return found
