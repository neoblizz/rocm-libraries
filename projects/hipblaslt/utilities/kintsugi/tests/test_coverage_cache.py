# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The on-disk cache of coverage.matrix and coverage.variant_rows, with fake probes. CPU only."""

import json

import pytest
from kintsugi.advisor.zeroshot import coverage

ARCH = "gfxX"
LABELS = {"a->a/a": {"key": ["A"] * 4}, "b->b/b": {"key": ["B"] * 4}}


@pytest.fixture
def fake(tmp_path, monkeypatch):
    calls = {"probe": 0, "variants": 0}
    caps = {"value": {"HasX": True}}

    def probe(arch, label, layout="NN"):
        calls["probe"] += 1
        return {
            "type": label,
            "layout": layout,
            "key": LABELS[label]["key"],
            "status": "excluded",
            "served": False,
            "reason": "rule",
            "refusals": {"[16, 16, 4]": ("isa", "refused")},
        }

    def variants(arch, rows):
        calls["variants"] += 1
        return [{"type": r["type"], "variant": "v", "status": "refused"} for r in rows]

    monkeypatch.setattr(coverage, "preflight", lambda arch: None)
    monkeypatch.setattr(coverage, "candidates", lambda: LABELS)
    monkeypatch.setattr(coverage, "probe", probe)
    monkeypatch.setattr(coverage, "layouts", lambda label: ("NN", "NT"))
    monkeypatch.setattr(coverage, "_same_kernel", lambda *args: None)
    monkeypatch.setattr(coverage, "variants", variants)
    monkeypatch.setattr(coverage, "asm_caps", lambda arch: caps["value"])
    monkeypatch.setattr(coverage, "fp8_encodings", lambda arch: frozenset({"OCP"}))
    monkeypatch.setattr(coverage, "scorer_digest", lambda arch: caps.get("scorer", "s"))
    monkeypatch.setattr(coverage, "_MATRIX", {})
    monkeypatch.setattr(coverage, "_VARIANTS", {})
    monkeypatch.setattr(coverage, "CACHE_DIR", None)
    monkeypatch.setattr(coverage, "_CACHE_DIR_SET", False)
    monkeypatch.delenv(coverage.CACHE_ENV, raising=False)
    cache = tmp_path / "cache"
    coverage.set_cache_dir(cache)
    return calls, caps, cache


def files(cache, kind="matrix"):
    return sorted(cache.glob(f"{kind}-*.json")) if cache.exists() else []


def test_first_call_writes_and_second_call_hits(fake, monkeypatch):
    calls, _, cache = fake
    first = coverage.matrix(ARCH)
    assert calls["probe"] == 4 and len(files(cache)) == 1
    record = json.loads(files(cache)[0].read_text())
    assert record["schema"] == coverage.CACHE_SCHEMA
    assert record["key"] == {
        "arch": ARCH,
        "toolchain": coverage.toolchain_digest(ARCH),
        "source": coverage.source_digest(),
        "scorer": "s",
    }
    monkeypatch.setattr(coverage, "_MATRIX", {})
    second = coverage.matrix(ARCH)
    assert calls["probe"] == 4
    assert second == first  # tuples survive the round trip
    assert second[0]["refusals"]["[16, 16, 4]"] == ("isa", "refused")


def test_changed_scorer_misses(fake, monkeypatch):
    calls, caps, cache = fake
    coverage.matrix(ARCH)
    caps["scorer"] = "other"
    monkeypatch.setattr(coverage, "_MATRIX", {})
    coverage.matrix(ARCH)
    assert calls["probe"] == 8 and len(files(cache)) == 2


def test_memo_wins_without_touching_disk(fake, monkeypatch):
    _, _, cache = fake
    monkeypatch.setattr(coverage, "_MATRIX", {ARCH: ["memo"]})
    assert coverage.matrix(ARCH) == ["memo"]
    assert not files(cache)


def test_changed_toolchain_misses(fake, monkeypatch):
    calls, caps, cache = fake
    coverage.matrix(ARCH)
    caps["value"] = {"HasX": False}
    monkeypatch.setattr(coverage, "_MATRIX", {})
    coverage.matrix(ARCH)
    assert calls["probe"] == 8 and len(files(cache)) == 2


def test_changed_source_misses(fake, monkeypatch):
    calls, _, cache = fake
    coverage.matrix(ARCH)
    monkeypatch.setattr(coverage, "source_digest", lambda: "0" * 64)
    monkeypatch.setattr(coverage, "_MATRIX", {})
    coverage.matrix(ARCH)
    assert calls["probe"] == 8 and len(files(cache)) == 2


@pytest.mark.parametrize(
    "corrupt",
    [
        lambda r: "{not json",
        lambda r: json.dumps(dict(r, schema="other/1")),
        lambda r: json.dumps(dict(r, key=dict(r["key"], source="x"))),
        lambda r: json.dumps(dict(r, rows=[1, 2])),
        lambda r: json.dumps(dict(r, rows={"__items__": [[[1], 2]]})),
    ],
)
def test_bad_file_recomputes_and_overwrites(fake, monkeypatch, corrupt):
    calls, _, cache = fake
    first = coverage.matrix(ARCH)
    (path,) = files(cache)
    path.write_text(corrupt(json.loads(path.read_text())))
    monkeypatch.setattr(coverage, "_MATRIX", {})
    assert coverage.matrix(ARCH) == first
    assert calls["probe"] == 8
    assert json.loads(path.read_text())["schema"] == coverage.CACHE_SCHEMA


def test_variant_rows_are_cached_separately(fake, monkeypatch):
    calls, _, cache = fake
    first = coverage.variant_rows(ARCH)
    assert calls["variants"] == 1 and len(files(cache, "variants")) == 1
    monkeypatch.setattr(coverage, "_MATRIX", {})
    monkeypatch.setattr(coverage, "_VARIANTS", {})
    assert coverage.variant_rows(ARCH) == first
    assert calls["variants"] == 1 and calls["probe"] == 4


def test_disabled_cache_writes_nothing(fake, monkeypatch, tmp_path):
    calls, _, cache = fake
    coverage.set_cache_dir(None)
    monkeypatch.setenv(coverage.CACHE_ENV, str(tmp_path / "env"))
    coverage.matrix(ARCH)
    assert calls["probe"] == 4
    assert not list(tmp_path.rglob("*.json"))


def test_env_names_the_cache_when_not_set(fake, monkeypatch, tmp_path):
    monkeypatch.setattr(coverage, "CACHE_DIR", None)
    monkeypatch.setattr(coverage, "_CACHE_DIR_SET", False)
    monkeypatch.setenv(coverage.CACHE_ENV, str(tmp_path / "env"))
    coverage.matrix(ARCH)
    assert files(tmp_path / "env")


def test_cli_option_sets_the_cache_dir(fake, monkeypatch, tmp_path):
    monkeypatch.setattr(coverage, "report", lambda *a, **k: (_ for _ in ()).throw(OSError("x")))
    assert coverage.main(["--arch", ARCH, "--coverage-cache", str(tmp_path / "cli")]) == 2
    assert coverage._cache_dir() == tmp_path / "cli"
