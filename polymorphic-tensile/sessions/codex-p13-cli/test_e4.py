"""Usage: masked pytest test_e4.py. Synthetic CLI, pipes, admission, control and replay fixtures."""

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

import e1c
import e3_guard as guard
import e4_check as check
import e4_freeze as freeze
import e4_protocol as spec
import e4_run as runner
import optgraph
import test_e3 as fixture
from optgraph.bench import bench_argv, file_sha256, uid_number
from optgraph.contracts import SchemaError, encode, sha256
from optgraph.tests.test_bench import bench_case, printed
from optgraph.tests.test_cli import documents


def script(path, body):
    path.write_text(f"#!{sys.executable}\nimport sys\n" + body)
    path.chmod(0o700)
    return path


def example():
    edit, manifest = bench_case()
    manifest["provenance"]["git_sha"] = spec.PRODUCT
    case = manifest["cases"][edit["id"]]
    commands = bench_argv(edit, case["key"], solution_index=case["solution_index"])
    row = dict(
        case,
        index=21,
        edit=edit,
        argv=commands * 5,
        stage_digests={arm: [sha256(b"kernel")] for arm in "ST"},
        source=documents(edit)[0]["source"],
        plan_sha256=manifest["plan_sha256"],
        threads=256,
        macro_tile=[16, 64],
        identity=dict(
            wire="x1",
            release="example",
            main="kernel.co",
            image="a" * 64,
            table="b" * 64,
        ),
    )
    return row, manifest


def stock(tmp_path, elapsed, *, mismatch=False):
    row, manifest = example()
    plan, scores = documents(row["edit"])
    spec.write(tmp_path / "edits.json", plan)
    spec.write(tmp_path / "bench.json", manifest)
    scorer = script(
        tmp_path / "scorer",
        f"sys.stdin.buffer.read()\nsys.stdout.buffer.write({encode(scores)!r})\n",
    )
    listings = [
        printed(command, value).replace("; reduction helper", "")
        for command, value in zip(row["argv"][:2], (12, elapsed or 1))
    ]
    if not elapsed:
        listings[1] = "No solution"
    bench = script(
        tmp_path / "test-bench", f"print({listings!r}[int('--splitk' in sys.argv)])\n"
    )
    logs = tmp_path / "logs"
    logs.mkdir()
    env = dict(
        freeze.MASK,
        PATH=os.defpath,
        LC_ALL="C.UTF-8",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONPATH=os.pathsep.join(
            map(
                str,
                (
                    Path(__file__).parent / "e4_observer",
                    Path(optgraph.__file__).parents[1],
                ),
            )
        ),
        E4_LOGDIR=str(logs),
        E4_PLAN=row["plan_sha256"],
        E4_FIRST="f" * 64 if mismatch else row["edit"]["id"],
        E4_SCORER=str(scorer),
        E4_BENCH=str(bench),
    )
    command = [
        sys.executable,
        "-B",
        "-m",
        "optgraph",
        "run",
        "--edits",
        "edits.json",
        "--scorer",
        str(scorer),
        "--limit",
        "1",
        "--lane",
        "0/1",
        "--json",
        "--verifier",
        "bench",
        "--bench",
        str(bench),
        "--bench-input",
        "bench.json",
        "--checkpoint-dir",
        "receipts",
        "--overlay",
        "cache.csv",
        "--output",
        "report.json",
    ]
    process = subprocess.run(
        command, env=env, cwd=tmp_path, capture_output=True, timeout=40
    )
    (tmp_path / "run.out").write_bytes(process.stdout)
    if mismatch:
        assert process.returncode != 0 and b"rank 1 differs" in process.stderr
        return
    assert process.returncode in (0, 3, 4), (process.stdout, process.stderr)
    pins = dict(
        first=row["edit"]["id"],
        rank=file_sha256(logs / "rank.json"),
        scores=sha256(encode(scores)),
        plan=sha256(encode(plan)),
    )
    preflight = dict(
        ranks={"21": pins}, installation=dict(host=dict(bench=file_sha256(bench)))
    )
    return (
        tmp_path,
        row,
        dict(argv=command, environment=env),
        process.returncode,
        manifest,
        preflight,
    )


@pytest.mark.parametrize(
    "elapsed,decision", [(10, "win"), (12, "unresolved"), (13, "loss"), (None, "error")]
)
def test_parent_capture_and_stock_decision(tmp_path, elapsed, decision):
    args = stock(tmp_path, elapsed)
    record, emitted = check.verification(*args)
    assert record["decision"] == decision and len(emitted) == int(decision == "win")
    assert len(record["argv"]) == (2 if elapsed is None else 10)
    if emitted:
        controls = spec.controls(emitted[0])
        valid = (tmp_path / "cache.csv").read_bytes()
        assert controls["cell.csv"].replace(b",750.00,", b",750,") == valid
        assert (
            spec.TOOLS.encode() in controls["foreign.csv"]
            and spec.PRODUCT.encode() not in controls["foreign.csv"]
        )
        with pytest.raises(SchemaError, match="record"):
            check.delivery(tmp_path, "win", [], emitted)
        with pytest.raises(SchemaError, match="record"):
            check.delivery(tmp_path, "win", emitted * 2, emitted)
    (tmp_path / "cache.csv").write_bytes(b"wrong")
    with pytest.raises(SchemaError, match="disk"):
        check.verification(*args)
    (tmp_path / "logs/0.log").write_text("changed")
    with pytest.raises(SchemaError, match="bench command"):
        check.verification(*args)


def test_rank_guard_precedes_verify(tmp_path):
    stock(tmp_path, 10, mismatch=True)
    assert (
        not (tmp_path / "receipts").exists() and not (tmp_path / "cache.csv").exists()
    )
    assert sorted(path.name for path in (tmp_path / "logs").iterdir()) == [
        "plan.json",
        "rank.json",
        "scores.json",
    ]


def test_win_is_not_erased_by_an_integrity_failure(tmp_path):
    args = stock(tmp_path, 10)
    report = (tmp_path / "run.out").read_bytes()
    (tmp_path / "cache.csv").unlink()
    with pytest.raises(SchemaError, match="disk"):
        check.verification(*args)
    failed = check.failed_delivery(report, False)
    assert failed["reported_emissions"] == 1 and failed["reported_decisions"] == ["win"]
    assert failed["controls"] == dict.fromkeys(spec.CONTROLS, "missing")


def trace(row, home, arm):
    module = e1c.folder(home / "pt-data", row["identity"]) / "kernel.co"
    grid = 92 * 256 * (row["edit"]["from"] if arm == "S" else 1)
    return f"{module}\tkernel\t{grid} 1 1 256 1 1 0 0\t0011\t0"


def output(row, home, mode):
    paths = spec.libraries(home, mode == "original")
    return (
        f"device\t{fixture.ARCH}\t304\t0000:01:00.0\n"
        f"selected\t2219\t{uid_number(row['solution_uid'])}\t0\n"
        "identity\tincumbent with spaces\tkernel\nvalidated\t11776\t32800\n"
        + "".join(f"loaded\t{path}.1\n" for path in paths)
        + ("us\t8.5\n" if mode in spec.TIMES else "")
    )


@pytest.mark.parametrize("mode", [*spec.CONTROLS, *spec.TIMES])
def test_fresh_absolute_geometry_and_key(tmp_path, mode):
    row, _ = example()
    traces = {arm: [trace(row, tmp_path, arm)] for arm in "ST"}
    fresh = spec.witness(row, tmp_path, traces, [76, 76])
    selected = output(row, tmp_path, mode)
    arm = spec.CONTROLS.get(mode)
    lines = traces[arm] if arm else []
    args = row, fixture.spec(), tmp_path, mode
    code = 76 if arm else 0
    assert spec.consumer(*args, selected, lines, fresh, code) == (arm or 8.5)
    for old, new in (
        ("2219", "2218"),
        ("11776", "1"),
        ("304", "303"),
        (".so.1", ".so.2"),
    ):
        with pytest.raises(SchemaError):
            spec.consumer(*args, selected.replace(old, new), lines, fresh, code)
    if arm:
        with pytest.raises(SchemaError, match="absolute"):
            spec.consumer(
                *args, selected, traces["S" if arm == "T" else "T"], fresh, code
            )
        with pytest.raises(SchemaError, match="module"):
            spec.consumer(
                *args,
                selected,
                [lines[0].replace("kernel.co", "other.co")],
                fresh,
                code,
            )


def test_schedule_is_one_stock_run(tmp_path):
    row, _ = example()
    schedule = spec.schedule(tmp_path, row, 6)
    assert schedule["run"]["environment"]["KMP_INIT_AT_FORK"] == "FALSE"
    assert (
        spec.schedule(tmp_path, row, 6, tmp_path)["environment"]["KMP_INIT_AT_FORK"]
        == "FALSE"
    )
    command = schedule["run"]["argv"]
    assert command[:5] == [spec.PYTHON, "-B", "-m", "optgraph", "run"]
    assert not {"--edits", "--scores", "--dry-run"}.intersection(command)
    assert command[command.index("--limit") + 1] == "1" and "--overlay" in command
    for name, call in schedule.items():
        env = call["environment"]
        assert env["HIP_VISIBLE_DEVICES"] == env["PT_GPU"] == "6"
        assert ("LD_PRELOAD" in env) == (name in (*spec.CONTROLS, "S", "T"))
        assert ("HIPBLASLT_TUNING_CACHE_PATH" in env) == (
            name in ("off", "cell", "foreign", "apply", *spec.TIMES)
        )
        assert ("HIPBLASLT_TUNING_OVERLAY" in env) == (
            name in ("cell", "foreign", "apply", *spec.TIMES)
        )
    assert len(spec.TIMES) == 5


def clock_probe(text):
    return fixture.event(text, start=time.monotonic_ns())


def simulate(tmp_path, monkeypatch, fault):
    home = tmp_path
    root = home / spec.BASE
    root.mkdir(parents=True)
    row, _ = example()
    rows = [dict(row, index=index) for index in spec.INDICES]
    parent = dict(devices=[fixture.spec(lane) for lane in range(8)])
    installed = dict(bindings={str(index): {} for index in spec.INDICES})
    preflight = dict(home=str(home), installation=installed, loader={})
    protocol = freeze.definition(home, rows, parent, preflight)
    digest = sha256(encode(protocol))
    sequence = []

    def probe(command):
        if command[-1] == "sample":
            return clock_probe("0\n1\n2\n3\n4\n5\n6\n7\n")
        if command[-1] == "--showpidgpus":
            return clock_probe(
                "PID 3 is using 1 DRM device(s): 1\n"
                if fault == "busy"
                else "No KFD PIDs currently running\n"
            )
        assert command[-1] == "--locked-lane"
        return clock_probe(f"{fixture.ARCH}\t304\t0000:01:00.0\n")

    def command(directory, name, call):
        sequence.append((int(directory.name), name))
        code, raw = 76, b""
        path = directory / (name + ".trace")
        if name in ("S", "T"):
            if fault == "no witness" and name == "T":
                code = 0
            else:
                path.write_text(trace(row, home, name) + "\n")
        elif name == "run":
            code = 0
            (directory / "cache.csv").write_bytes(b"synthetic")
        else:
            raw = output(row, home, name).encode()
            if name in spec.TIMES:
                code = 0
            else:
                arm = "S" if fault == "fallback" else spec.CONTROLS[name]
                path.write_text(trace(row, home, arm) + "\n")
        (directory / (name + ".out")).write_bytes(raw)
        (directory / (name + ".err")).write_bytes(b"")
        return dict(
            call=call,
            code=code,
            stdout=sha256(raw),
            stderr=sha256(b""),
            trace=file_sha256(path) if path.exists() else None,
        )

    def ready():
        if fault == "hold" and len(sequence) == 4:
            raise SchemaError("pool on hold")

    record = dict(
        decision="win", argv=row["argv"], s_median_us=12, t_median_us=10, ln_ratio=-0.18
    )
    monkeypatch.setattr(guard, "capture", probe)
    monkeypatch.setattr(guard, "ready", ready)
    monkeypatch.setattr(guard, "observe", lambda *_: fixture.metadata())
    monkeypatch.setattr(spec, "binding", lambda *_: {})
    monkeypatch.setattr(
        spec, "controls", lambda _: {"cell.csv": b"bad", "foreign.csv": b"old"}
    )
    monkeypatch.setattr(check, "verification", lambda *_: (record, [{}]))
    monkeypatch.setattr(runner, "execute", command)
    monkeypatch.setattr(
        freeze, "validate", lambda *args, **kwargs: (rows, protocol, preflight)
    )
    if fault == "cutoff":
        monkeypatch.setattr(spec, "LIMIT_NS", 1)
    journal = runner.Journal(root, 1, digest, True)
    observed = runner.process(journal, rows, protocol, preflight)
    spec.write(root / "run/terminal.json", observed)
    monkeypatch.setattr(guard, "capture", lambda *_: pytest.fail("probe in replay"))
    assert runner.run(root, digest) == observed
    return observed, sequence


@pytest.mark.parametrize(
    "fault", [None, "hold", "busy", "no witness", "cutoff", "fallback"]
)
def test_replay_and_no_retry(tmp_path, monkeypatch, fault):
    observed, sequence = simulate(tmp_path, monkeypatch, fault)
    assert observed["exclusive_ns"] > 0 and len(sequence) == len(set(sequence))
    if fault in ("busy", "cutoff"):
        assert not sequence and not observed["integrity_all_four"]
    elif fault == "hold":
        assert (
            len(sequence) == 4
            and observed["emitted"] == 1
            and observed["controls_complete"] == 0
        )
    elif fault == "no witness":
        assert (
            len(sequence) == 8
            and not observed["emitted"]
            and not observed["integrity_all_four"]
        )
    else:
        assert observed["integrity_all_four"] and observed["emitted"] == 4
        assert observed["controls_complete"] == (0 if fault else 4)
        assert sequence == [
            (index, name)
            for index in spec.INDICES
            for name in (
                "S",
                "T",
                "run",
                *spec.CONTROLS,
                *([] if fault else spec.TIMES),
            )
        ]
