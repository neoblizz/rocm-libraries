"""Usage: masked pytest test_e5.py. Synthetic GA2 launches, collisions and journal replay."""

import zlib

import msgpack
import pytest

import e1c
import e3_guard as guard
import e4_check as check
import e4_run as journal
import e5_freeze as freeze
import e5_protocol as spec
import e5_run as runner
import test_e3 as device
import test_e4 as fixture
from optgraph.bench import bench_argv, file_sha256, uid_number
from optgraph.contracts import SchemaError, encode, sha256


def example(dtype="f8_fnuz_r"):
    row, _ = fixture.example()
    row["key"].update(
        m=1920,
        n=2,
        k=4096,
        transA="T",
        transB="T",
        lda=4096,
        ldb=2,
        ldc=1920,
        ldd=1920,
        c_type=dtype,
        d_type=dtype,
        scaleC=1,
        scaleD=1,
        aux_type=1000 if dtype == "f8_fnuz_r" else 1001,
    )
    row["edit"].update({"from": 2, "to": 1})
    row["edit"]["problem"].update(m=1920, n=2, k=4096)
    row["identity"].update(helpers={spec.HELPER: "a" * 64})
    row.update(
        index=146,
        solution_index=3216,
        macro_tile=[16, 16],
        restriction=dict(slot=892),
        helper=spec.helper(row["key"]),
        aliases=[3216, 3218, 3219],
    )
    row["argv"] = bench_argv(row["edit"], row["key"], solution_index=3216) * 5
    row["stage_digests"]["S"].append(sha256(row["helper"].encode()))
    return row


def evidence(row, home):
    folder = e1c.folder(home / "pt-data", row["identity"])
    payload = " 1 1 256 1 1 0 0\t0011\t0"
    main = f"{folder}/kernel.co\tkernel\t"
    helper = f"{folder}/{spec.HELPER}\t{row['helper']}\t1024{payload}"
    traces = dict(S=[main + "61440" + payload, helper], T=[main + "30720" + payload])
    diagnostics = dict.fromkeys(
        "ST", f"E5_INIT\t3216\t{uid_number(row['solution_uid'])}\t0\n"
    )
    return traces, diagnostics


def consumer_output(row, home, mode):
    second = "; " + row["helper"] if spec.CONTROLS.get(mode) == "S" else ""
    paths = spec.libraries(home, mode == "original")
    byte = "48" if row["key"]["d_type"] == "f8_fnuz_r" else "44"
    return (
        f"device\t{device.ARCH}\t304\t0000:01:00.0\n"
        f"selected\t3216\t{uid_number(row['solution_uid'])}\t4096\n"
        f"identity\t{row['solution_name']}\tkernel{second}\n"
        f"validated\t3840\t2\t{byte}\n"
        + "".join(f"loaded\t{path}.1\n" for path in paths)
        + ("us\t120003.25\n" if mode in spec.TIMES else "")
    )


@pytest.mark.parametrize(
    "fault",
    [
        "index",
        "uid",
        "missing",
        "failed",
        "extra",
        "stage",
        "module",
        "symbol",
        "order",
        "helper grid",
        "main grid",
        "count",
    ],
)
def test_witness_refuses_incomplete_or_wrong_stage(tmp_path, fault):
    row = example()
    traces, diagnostics = evidence(row, tmp_path)
    codes = [76, 76]
    if fault == "index":
        diagnostics["S"] = diagnostics["S"].replace("3216", "3218")
    elif fault == "uid":
        diagnostics["T"] = "E5_INIT\t3216\t1\t0\n"
    elif fault == "missing":
        diagnostics["S"] = ""
    elif fault == "failed":
        diagnostics["T"] = diagnostics["T"].replace("\t0\n", "\t1\n")
    elif fault == "extra":
        traces["T"].append(traces["S"][1])
    elif fault == "stage":
        traces["S"].pop()
    elif fault == "module":
        traces["S"][1] = traces["S"][1].replace(spec.HELPER, "wrong.hsaco")
    elif fault == "symbol":
        traces["S"][1] = traces["S"][1].replace("ScaleCD", "ScaleAB")
    elif fault == "order":
        traces["S"].reverse()
    elif fault == "helper grid":
        traces["S"][1] = traces["S"][1].replace("\t1024 ", "\t768 ")
    elif fault == "main grid":
        traces["S"][0] = traces["S"][0].replace("61440", "122880")
        traces["T"][0] = traces["T"][0].replace("30720", "61440")
    else:
        codes[0] = 77
    with pytest.raises(SchemaError):
        spec.witness(row, tmp_path, traces, codes, diagnostics)


@pytest.mark.parametrize("dtype", ["f8_fnuz_r", "bf8_fnuz_r"])
@pytest.mark.parametrize("mode", [*spec.CONTROLS, "time0"])
def test_unchanged_controls_and_checked_bytes(tmp_path, dtype, mode):
    row = example(dtype)
    traces, diagnostics = evidence(row, tmp_path)
    fresh = spec.witness(row, tmp_path, traces, [76, 76], diagnostics)
    listing = consumer_output(row, tmp_path, mode)
    arm = spec.CONTROLS.get(mode)
    lines = traces[arm] if arm else []
    code = 76 if arm else 0
    args = (row, device.spec(1), tmp_path, mode)
    assert spec.consumer(*args, listing, lines, fresh, code) == (arm or 120003.25)
    for wrong in (
        listing.replace("3840\t2", "3840\t0"),
        listing.replace("3216", "3219"),
        listing.replace("3840\t2\t", "3840\t2\tff"),
        listing.replace("kernel", "other"),
    ):
        with pytest.raises(SchemaError):
            spec.consumer(*args, wrong, lines, fresh, code)
    with pytest.raises(SchemaError):
        spec.consumer(*args, listing, traces["T" if arm == "S" else "S"], fresh, code)


def test_table_alias_is_not_a_uid(tmp_path):
    row = example()
    entries = []
    for index in row["aliases"]:
        entries.append(
            dict(
                index=index,
                solutionUid=uid_number(row["solution_uid"]) + index - 3216,
                name=row["solution_name"] if index == 3216 else "another name",
                kernelName="kernel",
                libraryLogicIndex=892 + index - 3216,
                internalArgsSupport=dict(gsu=True),
                sizeMapping=dict(
                    globalSplitU=-1,
                    globalAccumulation=2,
                    globalSplitUPGR=16,
                    macroTile=[16, 16, 1],
                    workGroup=[16, 4, 4],
                ),
            )
        )
    table = tmp_path / "table"
    table.write_bytes(zlib.compress(msgpack.packb(dict(solutions=entries))))
    row["identity"]["table"] = file_sha256(table)
    assert spec.table_entry(row, table) == row["aliases"]
    with pytest.raises(SchemaError, match="not unique"):
        spec.table_entry(dict(row, solution_index=3218), table)
    with pytest.raises(SchemaError):
        spec.table_entry(dict(row, solution_name="another name"), table)


def test_stock_commands_and_interposers(tmp_path):
    row = example()
    calls = spec.schedule(tmp_path, row, 2)
    for name, call in calls.items():
        env = call["environment"]
        assert env["HIP_VISIBLE_DEVICES"] == "2" and "/e4/" not in str(call)
        if name in ("S", "T", *spec.CONTROLS):
            assert env["E1_LIMIT"] == (
                "2" if spec.CONTROLS.get(name, name) == "S" else "1"
            )
            assert env["LD_PRELOAD"].endswith(
                "e5-witness.so" if name in "ST" else "/capture.so"
            )
        else:
            assert "LD_PRELOAD" not in env and "E1_LIMIT" not in env
        if name in (*spec.CONTROLS, *spec.TIMES):
            assert call["argv"][0] == str(tmp_path / spec.BASE / "bin/e5-apply")
    assert calls["run"]["argv"][1:6] == ["-B", "-m", "optgraph", "run", "--logic"]
    assert calls["run"]["environment"]["KMP_INIT_AT_FORK"] == "FALSE"


def test_timed_helper_cannot_silently_disappear(tmp_path, monkeypatch):
    printed = fixture.printed

    def stages(command, elapsed):
        listing = printed(command, elapsed)
        return listing.replace(
            "; reduction helper", "" if "--splitk" in command else "; PostGSU2"
        )

    monkeypatch.setattr(fixture, "printed", stages)
    args = fixture.stock(tmp_path, 10)
    with pytest.raises(SchemaError, match="parse failure"):
        check.verification(*args)
    args[1]["stage_digests"]["S"].append(sha256(b"PostGSU2"))
    assert check.verification(*args)[0]["decision"] == "win"
    args[1]["stage_digests"]["S"][1] = sha256(b"PostGSU4")
    with pytest.raises(SchemaError, match="parse failure"):
        check.verification(*args)


@pytest.mark.parametrize(
    "fault", [None, "missing init", "bad helper", "wrong uid", "hold", "rank", "loss"]
)
def test_serial_journal_replay(tmp_path, monkeypatch, fault):
    root = tmp_path / spec.BASE
    root.mkdir(parents=True)
    row = example()
    rows = [dict(row, index=index) for index in spec.INDICES]
    parent = dict(devices=[device.spec(lane) for lane in range(8)])
    installed = dict(bindings={str(index): {} for index in spec.INDICES})
    preflight = dict(home=str(tmp_path), installation=installed, loader={})
    protocol = freeze.definition(tmp_path, rows, parent, preflight)
    digest = sha256(encode(protocol))
    sequence = []
    traces, diagnostics = evidence(row, tmp_path)

    def probe(command):
        if command[-1] == "sample":
            return fixture.clock_probe("0\n1\n2\n3\n4\n5\n6\n7\n")
        if command[-1] == "--showpidgpus":
            return fixture.clock_probe("No KFD PIDs currently running\n")
        assert command[-1] == "--locked-lane"
        return fixture.clock_probe(f"{device.ARCH}\t304\t0000:01:00.0\n")

    def command(directory, name, call):
        sequence.append((int(directory.name), name))
        code, output, error = 76, b"", b""
        path = directory / (name + ".trace")
        if name in ("S", "T"):
            path.write_text("\n".join(traces[name]) + "\n")
            if fault != "missing init":
                error = diagnostics[name].encode()
        elif name == "run":
            code = 3 if fault == "loss" else 0
            if fault not in ("rank", "loss"):
                (directory / "cache.csv").write_bytes(b"synthetic")
        else:
            output = consumer_output(row, tmp_path, name).encode()
            if name in spec.TIMES:
                code = 0
            else:
                lines = traces[spec.CONTROLS[name]]
                if name == "cell" and fault == "bad helper":
                    lines = lines[:1]
                if name == "apply" and fault == "wrong uid":
                    output = output.replace(
                        str(uid_number(row["solution_uid"])).encode(), b"123"
                    )
                path.write_text("\n".join(lines) + "\n")
        (directory / (name + ".out")).write_bytes(output)
        (directory / (name + ".err")).write_bytes(error)
        return dict(
            call=call,
            code=code,
            stdout=sha256(output),
            stderr=sha256(error),
            trace=file_sha256(path) if path.exists() else None,
        )

    def ready():
        if fault == "hold" and len(sequence) == 4:
            raise SchemaError("pool on hold")

    record = dict(
        decision="loss" if fault == "loss" else "win",
        argv=row["argv"],
        s_median_us=12,
        t_median_us=14 if fault == "loss" else 10,
        ln_ratio=0.15 if fault == "loss" else -0.18,
    )
    result = None if fault == "rank" else (record, [] if fault == "loss" else [{}])
    monkeypatch.setattr(guard, "capture", probe)
    monkeypatch.setattr(guard, "ready", ready)
    monkeypatch.setattr(guard, "observe", lambda *_: device.metadata())
    monkeypatch.setattr(spec, "binding", lambda *_: {})
    monkeypatch.setattr(
        spec, "controls", lambda _: {"cell.csv": b"bad", "foreign.csv": b"old"}
    )
    monkeypatch.setattr(check, "verification", lambda *_: result)
    monkeypatch.setattr(journal, "execute", command)
    monkeypatch.setattr(
        freeze, "validate", lambda *args, **kwargs: (rows, protocol, preflight)
    )
    observed = runner.process(
        journal.Journal(root, 1, digest, True), rows, protocol, preflight
    )
    spec.write(root / "run/terminal.json", observed)
    monkeypatch.setattr(guard, "capture", lambda *_: pytest.fail("probe in replay"))
    assert runner.run(root, digest) == observed and len(sequence) == len(set(sequence))
    assert observed["integrity_all_four"] == (
        fault not in ("rank", "hold", "missing init")
    )
    assert observed["controls_complete"] == (4 if not fault else 0)
    if fault == "hold":
        assert len(sequence) == 4 and observed["reason"] == "pool on hold"
    elif fault in ("missing init", "loss", "rank"):
        assert not observed["emitted"] and len(sequence) == (
            8 if fault == "missing init" else 12
        )
    else:
        assert observed["emitted"] == 4 and [
            index for index, name in sequence if name == "S"
        ] == list(spec.INDICES)
        assert all(
            len(entry["times_us"]) == (0 if fault == "wrong uid" else 5)
            for entry in observed["outcomes"]
        )
