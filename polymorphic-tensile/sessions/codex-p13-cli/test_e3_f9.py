"""Usage: PYTHONPATH=projects/hipblaslt/utilities python3 -B -m pytest path/to/test_e3_f9.py"""

from pathlib import Path
from types import SimpleNamespace

import pytest

import e3_f9 as preflight
from optgraph.contracts import SchemaError

LIBS = (
    "\tlinux-vdso.so.1 (0x00001)\n"
    "\tlibc.so.6 => /lib/libc.so.6 (0x00002)\n"
    "\t/lib64/ld-linux-x86-64.so.2 (0x00003)\n"
)


@pytest.mark.parametrize(
    "code,stdout,stderr",
    [
        (1, LIBS, ""),
        (0, LIBS, "version `GLIBCXX_3.4.32' not found"),
        (0, LIBS + "libhip.so => not found\n", ""),
        (0, LIBS + "undefined symbol: hipStreamSynchronize (capture.so)\n", ""),
        (0, LIBS + LIBS, ""),
        (0, "", ""),
    ],
)
def test_fail_closed_on_loader_diagnostics(code, stdout, stderr):
    with pytest.raises(SchemaError):
        preflight.mappings(dict(code=code, stdout=stdout, stderr=stderr))


def test_preload_resolves_in_client_context_without_running_client(
    tmp_path, monkeypatch
):
    capture = tmp_path / "capture.so"
    inventory = {
        "libc.so.6": "libc.so.6",
        "ld-linux-x86-64.so.2": "ld-linux-x86-64.so.2",
    }
    frozen = dict(library_manifest=dict(mapped=inventory), capture_sha256="capture.so")
    responses = [LIBS, LIBS + f"\t{capture} (0x00004)\n"]

    def fake(command, *, env, **kwargs):
        assert command == [preflight.LOADER, "/fixture/bench"]
        assert env["LD_PRELOAD"] == str(capture)
        assert env["LD_LIBRARY_PATH"] == "/fixture/lib"
        assert env["HIP_VISIBLE_DEVICES"] == env["ROCR_VISIBLE_DEVICES"] == "-1"
        assert all(env[key] == "yes" for key in ("LD_WARN", "LD_BIND_NOW"))
        assert env["LD_TRACE_LOADED_OBJECTS"] == "1"
        return SimpleNamespace(
            returncode=0, stdout=responses.pop(0).encode(), stderr=b""
        )

    monkeypatch.setattr(preflight.subprocess, "run", fake)

    def check(label):
        return preflight.check_call(
            tmp_path,
            label,
            Path("/fixture/bench"),
            {"LD_LIBRARY_PATH": "/fixture/lib"},
            frozen,
            lambda path: path.name,
            capture,
        )

    with pytest.raises(SchemaError, match="preloaded mappings"):
        check("witness-00")
    assert (tmp_path / "witness-00.json").is_file()
    assert check("witness-01")["mapped"]["capture.so"] == "capture.so"
