"""Usage: PYTHONPATH=projects/hipblaslt/utilities python3 -B -m pytest path/to/test_e1c.py"""

import json
import subprocess
import sys
from types import SimpleNamespace

import pytest

import e1c
from optgraph.bench import BenchVerifier, bench_argv
from optgraph.checkpoint import Paused
from optgraph.contracts import SchemaError, decode, encode, sha256
from optgraph.tests.test_bench import bench_case, printed


def test_offline_dry_run(tmp_path, capsys):
    source = "ba0e25cf448:polymorphic-tensile/graph/codex-sweep12p/"
    freeze, sample = (tmp_path / name for name in ("e1b-freeze.json", "e1-sample.json"))
    for path in (freeze, sample):
        path.write_bytes(subprocess.check_output(["git", "show", source + path.name]))
    output = tmp_path / "input.json"
    assert (
        e1c.main(
            [
                "build",
                "--freeze",
                str(freeze),
                "--sample",
                str(sample),
                "--verifier-sha",
                "c" * 40,
                "--output",
                str(output),
            ]
        )
        == 0
    )
    capsys.readouterr()
    sample.unlink()
    verify = [
        "verify",
        "--dry-run",
        "--freeze",
        str(freeze),
        "--bench-input",
        str(output),
    ]
    assert e1c.main(verify) == 0
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    reference = decode(freeze.read_bytes())
    assert rows == [
        ["hipblaslt-bench", *row["flags"][arm], *reference["flags"]]
        for row in reference["rows"]
        for arm in "ST" * 5
    ]
    assert len(rows) == 2720
    assert all(
        field not in output.read_bytes()
        for field in (b'"observed"', b'"cell"', b'"bus"')
    )
    roster = decode(output.read_bytes())
    cases = [roster["cases"][identifier] for identifier in roster["order"]]
    assert [row["lane"] for row in cases] == list(range(8)) * 34
    cases[0]["argv"][0][-1] = "changed"
    output.write_bytes(encode(roster))
    with pytest.raises(SchemaError, match="roster or verifier"):
        e1c.main(verify)


@pytest.mark.parametrize("interrupted", [None, 0, 2, "failure"])
def test_outer_journal_no_retry_or_midrow_hold(tmp_path, monkeypatch, interrupted):
    proposal, manifest = bench_case()
    verifier = BenchVerifier(
        manifest,
        0,
        sys.executable,
        context_sha256="d" * 64,
        checkpoint_dir=tmp_path / "slots",
    )
    identifier = proposal["id"]
    case = manifest["cases"][identifier]
    case.update(
        index=0,
        case="test",
        lane=0,
        identity=dict(wire="x1", release="test"),
        argv=bench_argv(proposal, case["key"]) * 5,
        stage_digests={
            arm: [sha256(b"kernel"), sha256(b"reduction helper")] for arm in "ST"
        },
    )
    manifest.update(verifier_git="a" * 40, label_source_sha256="e" * 64)
    path, hold = tmp_path / "000.json", tmp_path / "HOLD"
    calls = []

    def run(command, **kwargs):
        assert decode(path.read_bytes())["pending"]
        assert kwargs["env"]["OMP_NUM_THREADS"] == "1"
        assert "LD_PRELOAD" not in kwargs["env"]
        calls.append(command)
        hold.touch()
        if interrupted == len(calls):
            raise KeyboardInterrupt
        raw = (
            printed(command, 9 if "--splitk" in command else 10)
            .replace("\n", "\r\n")
            .encode()
        )
        kwargs["stdout"].write(raw)
        return SimpleNamespace(
            returncode=17 if interrupted == "failure" else 0, stderr=b""
        )

    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt

    def resume():
        return e1c.record_row(verifier, manifest, identifier, path, tmp_path, hold)

    monkeypatch.setattr(subprocess, "run", run)
    hold.touch()
    with pytest.raises(Paused):
        resume()
    assert not path.exists()
    hold.unlink()
    if interrupted == 0:
        monkeypatch.setattr(verifier, "run_pair", interrupt)
    if isinstance(interrupted, int):
        with pytest.raises(KeyboardInterrupt):
            resume()
        assert decode(path.read_bytes())["pending"]
    checked = resume()
    assert not checked["pending"]
    assert checked["environment"]["OMP_NUM_THREADS"] == "1"
    assert checked["environment"]["LD_PRELOAD"] is None
    assert checked["environment"]["HIPBLASLT_TENSILE_LIBPATH"].startswith("$DATA/")
    assert str(tmp_path).encode() not in encode(checked)
    assert checked["decision"] == ("win" if interrupted is None else "error")
    assert checked == resume()
    assert (
        len(calls)
        == len(checked["argv"])
        == {None: 10, 0: 0, 2: 2, "failure": 1}[interrupted]
    )
    if calls:
        log = tmp_path / "slots" / "000" / "0-S.log"
        raw = printed(calls[0], 10).replace("\n", "\r\n").encode()
        assert log.read_bytes() == raw
        assert checked["slots"][0] == dict(
            slot=0,
            arm="S",
            sha256=sha256(raw),
            code=17 if interrupted == "failure" else 0,
            us=None if interrupted == "failure" else 10,
        )
        log.write_bytes(raw + b"changed")
        with pytest.raises(SchemaError, match="log changed"):
            resume()
        assert log.read_bytes() == raw + b"changed"
        assert len(calls) == len(checked["argv"])


def test_interposer_refused_and_paths_pinned(tmp_path, monkeypatch):
    identity = dict(wire="x1", release="test")
    monkeypatch.setenv("LD_PRELOAD", "reject")
    with pytest.raises(SchemaError, match="interposer"):
        e1c.environment(tmp_path, identity)
    monkeypatch.delenv("LD_PRELOAD")
    monkeypatch.setenv("OMP_NUM_THREADS", "9")
    monkeypatch.setenv("LD_LIBRARY_PATH", "unexpected")
    monkeypatch.setenv("HIPBLASLT_TENSILE_LIBPATH", "unexpected")
    actual = e1c.environment(tmp_path, identity)
    assert actual["OMP_NUM_THREADS"] == "1"
    assert actual["HIPBLASLT_TENSILE_LIBPATH"] == str(e1c.folder(tmp_path, identity))
    assert actual["LD_LIBRARY_PATH"].endswith(":/opt/rocm/lib")


def test_preflight_checks_every_frozen_file_and_all_file_backed_mappings(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(e1c, "ROCM", tmp_path / "rocm")
    monkeypatch.setattr(e1c, "PCI", tmp_path / "devices")
    (e1c.ROCM / ".info").mkdir(parents=True)
    (e1c.ROCM / ".info/version").write_text("7.2.0")
    binaries = {}
    for name, relative in e1c.BINARIES.items():
        file = tmp_path / relative
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(name)
        binaries[name] = sha256(name.encode())
    _, roster = bench_case()
    roster.update(binaries=binaries, order=list(roster["cases"]))
    identity = dict(
        wire="x1",
        release="test",
        main="main.co",
        image=sha256(b"main.co"),
        helpers={"extra.hsaco": sha256(b"extra.hsaco")},
    )
    roster["cases"][roster["order"][0]]["identity"] = identity
    root = e1c.folder(tmp_path, identity)
    root.mkdir(parents=True)
    for name in ("main.co", "extra.hsaco", "index.dat"):
        (root / name).write_text(name)
    meta = dict(sku="TEST", power_cap_w=[750] * 8)
    freeze = dict(rocm="7.2.0", before=meta, pci=[])
    for lane in range(8):
        directory = e1c.PCI / str(lane)
        directory.mkdir(parents=True)
        ids = ["0x1002", "0x74a9", "0x00"]
        freeze["pci"].append(dict(gpu=lane, bus=str(lane), ids=ids))
        for field, value in zip(
            ("vendor", "device", "revision", "vbios_version"), [*ids, "TEST-1"]
        ):
            (directory / field).write_text(value)
    loader = tmp_path / "ld.so"
    loader.write_text("loader")
    lines = [
        f"{name}.1 => {tmp_path / relative} (address)"
        for name, relative in e1c.BINARIES.items()
        if name.endswith(".so")
    ]
    lines += [f"{loader} (address)", "linux-vdso.so.1 (address)"]

    def ldd(command, **kwargs):
        assert command[0] == "ldd" and kwargs["env"]["HIP_VISIBLE_DEVICES"] == "-1"
        return SimpleNamespace(stdout="\n".join(lines))

    def preflight():
        return e1c.preflight(tmp_path, roster, freeze, meta)

    monkeypatch.setattr(subprocess, "run", ldd)
    flight = preflight()
    assert len(flight["library_manifest"]["mapped"]) == 3
    assert len(flight["library_manifest"]["objects"]["x1/test"]) == 3
    assert str(tmp_path).encode() not in encode(flight)
    loader.write_text("different")
    assert flight["library_manifest_sha256"] != preflight()["library_manifest_sha256"]
    for file in [
        *(tmp_path / value for value in e1c.BINARIES.values()),
        root / "main.co",
        root / "extra.hsaco",
    ]:
        original = file.read_bytes()
        file.write_text("different")
        with pytest.raises(SchemaError, match="mismatch"):
            preflight()
        file.write_bytes(original)
    lines.append("libmissing.so => not found")
    with pytest.raises(SchemaError, match="unresolved"):
        preflight()
