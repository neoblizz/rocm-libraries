# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""CPU fakes for zero-shot job tests: a pool, a worker and a coverage gate, no generator."""

import json
from concurrent.futures import Future
from pathlib import Path

from kintsugi.advisor.zeroshot import coverage, driver, provenance, scoring

LAYOUTS = coverage.LAYOUTS


def row(label, status="served", reason="r"):
    verdict = {"status": status, "reason": reason}
    return {
        "type": label,
        "key": [],
        "status": status,
        "served": status == "served",
        "origami_scoreable": True,
        "reason": reason,
        "layouts": {layout: dict(verdict) for layout in LAYOUTS},
    }


class Pool:
    worker = None

    def __init__(self, **_):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def submit(self, function, *args):
        future = Future()
        future.set_result(Pool.worker(*args))
        return future


def worker(overrides=None):
    """A worker that writes a small logic file and a clean audit; ``overrides`` per (type, layout)."""
    overrides = overrides or {}

    def run(arch, label, layout, out_dir, deny, options):
        audit = Path(out_dir) / "audit" / f"{driver.slug(label)}_{layout}.json"
        audit.parent.mkdir(parents=True, exist_ok=True)
        audit.write_text("{}")
        logic = Path(out_dir) / driver.slug(label) / f"{arch}_{layout}.yaml"
        logic.parent.mkdir(parents=True, exist_ok=True)
        logic.write_text(f"ArchitectureName: {arch}\nSolutions: [{label!r}, {layout!r}]\n")
        record = {
            "type": label,
            "layout": layout,
            "outcome": "accepted",
            "kernel_count": 2,
            "logic_file": str(logic),
            "validation": {"status": "accepted"},
            "certificate": {"passes": True},
            "library_free_audit": {"file": str(audit), "library_free": True, "violations": 0},
        }
        record["kernels"] = [{"solution_uid": uid(label, layout, i)} for i in range(2)]
        record["rounds"] = [{"worst_holes": [{"m": 77, "n": 79, "k": 83, "regret": 0.2}]}]
        record.update(overrides.get((label, layout), {}))
        if record.get("logic_file") is None:
            logic.unlink()
        (logic.parent / f"record_{layout}.json").write_text(json.dumps(record))
        return record

    return run


def uid(label, layout, index):
    return 1000 * (ord(label[0]) - 96) + 10 * LAYOUTS.index(layout) + index


def install(monkeypatch, labels=("a",), gate_passes=True, overrides=None, arch="gfx1201"):
    """Patch the matrix, the pool and the gate for ``driver.build_all``."""
    monkeypatch.setattr(coverage, "_MATRIX", {arch: [row(label) for label in labels]})
    monkeypatch.setattr(coverage, "_VARIANTS", {arch: []})
    monkeypatch.setattr(driver, "ProcessPoolExecutor", Pool)
    Pool.worker = worker(overrides)

    def report(arch, rows=None, libraries=None, types=None, **_):
        return {
            "kind": "gate" if libraries is not None else "probe",
            "scope": "architecture" if types is None else "subset",
            "gaps": [],
            "inconclusive": [],
            "errors": [],
            "architecture_complete": gate_passes,
            "passes": gate_passes,
            "reasons": [] if gate_passes else ["gap: b NN: fake"],
            "counts": {},
            "covered": [
                [lib["type"], lib["layout"]]
                for lib in libraries or []
                if lib.get("outcome") == "accepted"
            ],
            "uncovered": [],
            "required": [],
        }

    monkeypatch.setattr(coverage, "report", report)
    monkeypatch.setattr(scoring, "probe_native", probe(True))
    monkeypatch.setattr(provenance, "collect", lambda arch, **_: complete_provenance(arch))


def complete_provenance(arch="gfx1201"):
    ok = {"status": "ok"}
    return {
        "schema": provenance.SCHEMA,
        "arch": arch,
        "git": dict(ok, commit="0" * 40, dirty=False),
        "sources": dict(ok, sha256="1" * 64),
        "scorer": dict(ok, module_sha256="2" * 64),
        "toolchain": dict(ok, sha256="3" * 64),
        "certificate_targets": dict(driver.search_constants()["targets"], overridable=False),
        "search": {k: v for k, v in driver.search_constants().items() if k != "targets"},
        "server": provenance.server_mode(True, ["/denied"]),
    }


def probe(available, profile=None):
    def run(executable=None, *, arch):
        return {
            "available": available,
            "module": "/fake/_origami_edit_delta.so" if available else None,
            "detail": "" if available else "no scorer",
            "runtime_profile": profile or {"status": "unknown", "detail": "fake"},
        }

    return run


def load(path):
    return json.loads(Path(path).read_text())
