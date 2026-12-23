# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The MCP server: the protocol in process, and the three modes end to end over stdio on the CPU."""

import io
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from ..advisor import corpus, engine, jobs
from ..advisor.spec import from_arguments
from ..mcp.server import INVALID_PARAMS, INVALID_REQUEST, METHOD_NOT_FOUND, PARSE_ERROR, Server
from ..mcp.server import arguments as server_arguments
from ..mcp.tools import PROMPTS, TOOLS
from .advisor_cases import (
    calls,
    cpu_environment,
    fake_bench,
    fake_gpu,
    isolate_cache,
    make_root,
    needs_generator,
)

HELLO = {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {"name": "test", "version": "1"},
}

UTILITIES = Path(__file__).resolve().parents[2]
LIBRARY_REQUEST = (
    "Build me a complete Origami library for fp16 GEMM, NN layout, no bias, fp32 accumulate, on "
    "gfx942 with 80% or above performance without using any GPUs, within 2 minutes, use roofline"
)


@pytest.fixture
def root(tmp_path, monkeypatch):
    isolate_cache(monkeypatch, tmp_path)
    return make_root(tmp_path / "logic")


def message(identifier, method, params=None):
    item = {"jsonrpc": "2.0", "id": identifier, "method": method}
    if params is not None:
        item["params"] = params
    return item


def call(identifier, name, arguments):
    return message(identifier, "tools/call", {"name": name, "arguments": arguments})


def ready(tmp_path, version="2025-06-18", **options):
    """A server past initialization."""
    server = Server(tmp_path, **options)
    reply = server.handle(message(0, "initialize", dict(HELLO, protocolVersion=version)))
    assert "result" in reply, reply
    server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"})
    return server


def lines(server, *items):
    """Serve raw lines and return the decoded replies."""
    output = io.BytesIO()
    data = b"".join(
        (item if isinstance(item, bytes) else json.dumps(item).encode()) + b"\n" for item in items
    )
    server.serve(io.BytesIO(data), output)
    return [json.loads(line) for line in output.getvalue().splitlines()]


def payload(response):
    """The tool's JSON document, checking that the text and structured forms agree."""
    result = response["result"]
    document = json.loads(result["content"][0]["text"])
    assert result["structuredContent"] == document
    return document


# --- protocol, in process -------------------------------------------------------------------


def test_initialize_lists_tools_and_prompts(tmp_path):
    server = Server(tmp_path)
    assert server.handle(message(9, "tools/list"))["error"]["code"] == INVALID_REQUEST
    reply = server.handle(
        message(
            1,
            "initialize",
            {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "t", "version": "0"},
            },
        )
    )["result"]
    assert reply["protocolVersion"] == "2025-03-26"
    assert set(reply["capabilities"]) == {"tools", "prompts"}
    assert "three modes" in reply["instructions"] and "never invent" in reply["instructions"]
    again = server.handle(message(2, "initialize", dict(HELLO, protocolVersion="2099-01-01")))
    assert again["error"]["code"] == INVALID_REQUEST  # initialized once
    newer = Server(tmp_path).handle(message(2, "initialize", dict(HELLO, protocolVersion="2099")))
    assert newer["result"]["protocolVersion"] == "2025-06-18"
    assert server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert server.handle(message(3, "ping")) == {"jsonrpc": "2.0", "id": 3, "result": {}}
    tools = server.handle(message(4, "tools/list"))["result"]["tools"]
    assert [tool["name"] for tool in tools] == [tool["name"] for tool in TOOLS]
    for tool in tools:
        assert tool["description"] and tool["inputSchema"]["type"] == "object"
        json.dumps(tool)
    prompts = server.handle(message(5, "prompts/list"))["result"]["prompts"]
    assert {item["name"] for item in prompts} == {item["name"] for item in PROMPTS}
    text = server.handle(
        message(
            6, "prompts/get", {"name": "build-library", "arguments": {"request": "bf16 on gfx950"}}
        )
    )["result"]["messages"][0]["content"]["text"]
    assert "bf16 on gfx950" in text and "kintsugi_build_library" in text
    assert "mode library" not in text  # the build tool has no mode argument
    for arguments in (None, {}, {"request": ""}, {"request": 3}, "text", {"other": "x"}):
        bad = server.handle(
            message(7, "prompts/get", {"name": "build-library", "arguments": arguments})
        )
        assert bad["error"]["code"] == INVALID_PARAMS, arguments
    incomplete = Server(tmp_path).handle(
        message(1, "initialize", {"protocolVersion": "2025-06-18"})
    )
    assert incomplete["error"]["code"] == INVALID_PARAMS


def test_protocol_errors_are_json_rpc_errors(tmp_path):
    server = ready(tmp_path)
    assert server.handle(message(1, "resources/list"))["error"]["code"] == METHOD_NOT_FOUND
    assert server.handle(call(2, "kintsugi_nothing", {}))["error"]["code"] == INVALID_PARAMS
    assert (
        server.handle(message(3, "prompts/get", {"name": "nope"}))["error"]["code"]
        == INVALID_PARAMS
    )
    assert (
        server.handle(message(4, "tools/call", ["not", "an", "object"]))["error"]["code"]
        == INVALID_PARAMS
    )
    assert server.handle({"jsonrpc": "1.0", "id": 5, "method": "ping"})["error"]["code"] == -32600
    assert server.handle({"jsonrpc": "2.0", "method": "no/such/notification"}) is None
    for params in ({"name": 3}, {"name": "kintsugi_capabilities", "_meta": []}):
        assert server.handle(message(6, "tools/call", params))["error"]["code"] == INVALID_PARAMS
    output = io.BytesIO()
    server.serve(io.BytesIO(b"{not json\n\n"), output)
    assert json.loads(output.getvalue())["error"]["code"] == PARSE_ERROR


def test_malformed_input_never_stops_the_server(tmp_path):
    server = ready(tmp_path)
    replies = lines(
        server,
        b'{"jsonrpc":"2.0","id":1e400,"method":"ping"}',
        b'{"jsonrpc":"2.0","id":"\\ud800","method":"ping"}',
        b'{"jsonrpc":"2.0","id":1,"id":2,"method":"ping"}',
        b"[" * 100000,
        {"jsonrpc": "2.0", "id": True, "method": "ping"},
        {"jsonrpc": "2.0", "id": None, "method": "ping"},
        {"jsonrpc": "2.0", "id": [1], "method": "ping"},
        [{"jsonrpc": "2.0", "id": 8, "method": "ping"}],  # no batches under 2025-06-18
        {"jsonrpc": "2.0", "id": 9, "method": "ping"},
    )
    codes = [reply.get("error", {}).get("code") for reply in replies]
    assert codes == [PARSE_ERROR] * 4 + [INVALID_REQUEST] * 4 + [None]
    assert all(reply["id"] is None for reply in replies[:-1])
    assert replies[-1] == {"jsonrpc": "2.0", "id": 9, "result": {}}


def test_batches_follow_the_negotiated_version(tmp_path):
    server = ready(tmp_path, version="2025-03-26")
    replies = lines(
        server,
        [],
        [{"jsonrpc": "2.0", "id": 1, "method": "ping"}, {"jsonrpc": "2.0", "method": "x"}],
    )
    assert replies[0]["error"]["code"] == INVALID_REQUEST
    assert replies[1] == [{"jsonrpc": "2.0", "id": 1, "result": {}}]


def test_notifications_never_run_requests_and_requests_wait_for_initialize(tmp_path, monkeypatch):
    server = Server(tmp_path)
    called = []
    monkeypatch.setattr(server.handlers, "call", lambda *arguments: called.append(arguments))
    assert (
        server.handle({"jsonrpc": "2.0", "method": "tools/call", "params": {"name": "x"}}) is None
    )
    early = server.handle(call(1, "kintsugi_capabilities", {}))
    assert (
        early["error"]["code"] == INVALID_REQUEST and "not initialized" in early["error"]["message"]
    )
    assert server.handle(message(2, "ping")) == {"jsonrpc": "2.0", "id": 2, "result": {}}
    assert called == []


@pytest.mark.parametrize(
    "name, arguments",
    [
        ("kintsugi_parse_request", {}),  # description is required
        ("kintsugi_parse_request", {"description": "fp16", "surprise": 1}),
        ("kintsugi_parse_request", {"description": "fp16", "bias": "false"}),
        ("kintsugi_parse_request", {"description": "fp16", "logic_root": "/"}),
        ("kintsugi_optimize_gemm", {"description": "fp16", "bench": "/bin/sh"}),
        ("kintsugi_optimize_gemm", {"description": "fp16", "wait_seconds": "soon"}),
        ("kintsugi_optimize_gemm", {"description": "fp16", "devices": "0,1"}),
        ("kintsugi_optimize_gemm", {"description": "fp16", "problems": [{"m": 1, "n": 1}]}),
        ("kintsugi_build_library", {"description": "fp16", "time_budget_s": 1e12}),
        ("kintsugi_build_library", {"description": "fp16", "hardware": {"clock_ghz": -1}}),
        ("kintsugi_build_library", {"description": "fp16", "max_kernels": True}),
        ("kintsugi_job", {"job_id": 3}),
    ],
)
def test_arguments_are_checked_against_the_schema_before_anything_runs(
    tmp_path, monkeypatch, name, arguments
):
    server = ready(tmp_path / "work")
    started = []
    monkeypatch.setattr(server.jobs, "start", lambda *a, **k: started.append(a))
    reply = server.handle(call(1, name, arguments))
    assert reply["error"]["code"] == INVALID_PARAMS, reply
    work = tmp_path / "work"
    assert started == [] and (not work.exists() or not any(work.iterdir()))


@needs_generator
@pytest.mark.parametrize(
    "output_dir", ["/tmp/elsewhere", "../escape", "a/../../b", "taken", "link"]
)
def test_output_directories_stay_inside_the_work_directory(tmp_path, root, output_dir):
    work = tmp_path / "work"
    (work / "taken").mkdir(parents=True)
    (work / "taken" / "file.yaml").write_text("x", encoding="utf-8")
    (work / "link").symlink_to(tmp_path)
    server = ready(work, logic_root=str(root))
    reply = server.handle(
        call(
            1,
            "kintsugi_optimize_gemm",
            {
                "description": "fp16 NN gfx942 64x64x64 cpu only, roofline",
                "output_dir": output_dir,
                "wait_seconds": 0,
            },
        )
    )
    assert reply["error"]["code"] == INVALID_PARAMS, reply
    assert sorted(path.name for path in work.iterdir()) == ["link", "taken"]


@pytest.mark.parametrize(
    "description",
    [
        "fp16 NN gfx942 64x64x64 without using a GPU",
        "I do not have a GPU, 64x64x64 fp16 on gfx942",
        "do not benchmark on GPU, fp16 64x64x64 gfx942",
    ],
)
def test_a_refused_gpu_never_runs_the_benchmark(tmp_path, root, monkeypatch, description):
    fake_gpu(monkeypatch, tmp_path)
    bench, sweep = fake_bench(tmp_path, [])
    server = ready(tmp_path / "work", logic_root=str(root), bench=str(bench))
    parsed = payload(server.handle(call(1, "kintsugi_parse_request", {"description": description})))
    assert parsed["mode"] == "analytical" and parsed["no_gpu"]
    forced = payload(
        server.handle(
            call(2, "kintsugi_optimize_gemm", {"description": description, "mode": "gpu"})
        )
    )
    assert "rules out a GPU" in " ".join(forced["needs_input"])
    work = tmp_path / "work"
    assert calls(sweep) == [] and (not work.exists() or not any(work.iterdir()))


def test_parse_request_says_what_to_ask(tmp_path):
    server = ready(tmp_path)
    vague = payload(
        server.handle(call(1, "kintsugi_parse_request", {"description": "make my GEMM fast"}))
    )
    assert not vague["ready"] and vague["next_tool"] is None
    assert len(vague["questions"]) == 3
    library = payload(
        server.handle(call(2, "kintsugi_parse_request", {"description": LIBRARY_REQUEST}))
    )
    assert library["ready"] and library["next_tool"] == "kintsugi_build_library"
    assert library["spec"]["a"] == "H" and library["spec"]["bias"] is False
    assert library["time_budget_s"] == 120 and library["backend"] == "roofline"


def test_optimize_asks_for_the_mode_and_refuses_a_gpu_in_cpu_modes(tmp_path, root):
    server = ready(tmp_path, logic_root=str(root))
    asked = payload(
        server.handle(
            call(
                1,
                "kintsugi_optimize_gemm",
                {"arch": "gfx942", "a_type": "fp16", "problems": ["64x64x64"]},
            )
        )
    )
    assert "Which mode: 'gpu'" in asked["needs_input"][0]
    refused = payload(
        server.handle(
            call(
                2, "kintsugi_build_library", {"arch": "gfx942", "a_type": "fp16", "backend": "gpu"}
            )
        )
    )
    assert "runs no GPU" in refused["needs_input"][0]
    missing = payload(
        server.handle(call(3, "kintsugi_optimize_gemm", {"mode": "analytical", "a_type": "fp16"}))
    )
    assert any("architecture" in question for question in missing["needs_input"])


def test_capabilities_and_find_logic(tmp_path, root, monkeypatch):
    monkeypatch.setenv("KINTSUGI_SCORER", str(tmp_path / "missing-scorer"))
    server = ready(tmp_path, logic_root=str(root))
    found = payload(server.handle(call(1, "kintsugi_capabilities", {})))
    assert found["logic_tree"]["architectures"] == {"gfx942": 3}
    assert found["logic_tree"]["unreadable_files"] == 0
    assert found["modes"]["gpu"]["graph_edits"]["available"] is False
    empty = tmp_path / "empty"
    empty.mkdir()
    nothing = payload(
        ready(tmp_path / "w2", logic_root=str(empty)).handle(call(1, "kintsugi_capabilities", {}))
    )
    assert nothing["logic_tree"]["files"] == 0 and not nothing["modes"]["analytical"]["available"]
    assert found["backends"]["roofline"]["available"] is True
    assert found["backends"]["origami-analytical"]["available"] is False
    assert found["backends"]["auto"]["resolves_to"] == "roofline"
    assert found["modes"]["analytical"]["available"] and found["modes"]["library"]["available"]
    logic = payload(
        server.handle(call(2, "kintsugi_find_logic", {"description": "bf16 with bias on gfx942"}))
    )
    assert logic["exact"] == 1 and logic["matches"][0]["logic_file"].endswith(
        "BBS_BH_Bias_UserArgs.yaml"
    )
    none = payload(server.handle(call(3, "kintsugi_find_logic", {"description": "fp32 gfx942"})))
    assert none["exact"] == 0 and none["matches"][0]["differences"]


@needs_generator
def test_jobs_run_in_the_background_and_can_be_polled(tmp_path, root):
    server = ready(tmp_path, logic_root=str(root))
    started = payload(
        server.handle(
            call(1, "kintsugi_build_library", {"description": LIBRARY_REQUEST, "wait_seconds": 0})
        )
    )
    assert started["state"] in ("running", "succeeded") and started["job_id"].startswith("library-")
    deadline = time.monotonic() + 120
    status = started
    while status["state"] == "running" and time.monotonic() < deadline:
        status = payload(
            server.handle(call(2, "kintsugi_job", {"job_id": started["job_id"], "wait_seconds": 5}))
        )
    assert status["state"] == "succeeded", status
    assert status["result"]["target_met"] and status["progress"]
    assert (Path(status["directory"]) / "job.json").is_file()
    assert status["persisted"]["file"].endswith("job.json")
    unknown = server.handle(call(3, "kintsugi_job", {"job_id": "nope"}))
    assert unknown["result"]["isError"]


def test_job_ids_are_unique_and_failures_are_reported(tmp_path):
    first, second = jobs.Jobs(tmp_path), jobs.Jobs(tmp_path)
    one = first.start("library", lambda job: {"outcome": "accepted"}, wait=5)
    two = second.start("library", lambda job: {"outcome": "accepted"}, wait=5)
    assert one.id != two.id and one.directory != two.directory
    failed = first.start(
        "analytical",
        lambda job: {
            "outcome": "failed",
            "validation": {"reason": "loader_refused", "detail": "no"},
        },
        wait=5,
    )
    described = failed.describe()
    assert described["state"] == "failed" and described["error"]["reason"] == "loader_refused"

    def boom(job):
        raise KeyError("secret/path")

    internal = first.start("analytical", boom, wait=5).describe()
    assert internal["error"]["reason"] == "internal_error"
    assert "traceback" not in json.dumps(internal) and "secret/path" not in json.dumps(internal)


def test_a_failed_job_is_a_tool_error(tmp_path, monkeypatch):
    server = ready(tmp_path, logic_root=str(tmp_path))
    from ..advisor import engine as advisor_engine

    monkeypatch.setattr(
        advisor_engine,
        "analytical",
        lambda *a, **k: {"outcome": "failed", "validation": {"status": "refused", "detail": "no"}},
    )
    reply = server.handle(
        call(1, "kintsugi_optimize_gemm", {"description": "fp16 NN gfx942 64x64x64 cpu only"})
    )
    assert reply["result"]["isError"] is True and payload(reply)["state"] == "failed"


def test_progress_ends_with_the_request_and_end_of_input_stops_jobs(tmp_path, monkeypatch):
    server = ready(tmp_path, logic_root=str(tmp_path))
    output = io.BytesIO()
    server.output = output
    running = []

    def slow(request, directory, progress=None, **options):
        progress("started")
        while True:  # runs until the server cancels it
            time.sleep(0.05)
            progress("still working")

    def keep(kind, function, **options):
        job = original(kind, function, **options)
        running.append(job)
        return job

    original = server.jobs.start
    monkeypatch.setattr(server.jobs, "start", keep)
    monkeypatch.setattr(engine, "build_library", slow)
    reply = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "kintsugi_build_library",
                "arguments": {"description": LIBRARY_REQUEST, "wait_seconds": 0.3},
                "_meta": {"progressToken": 7},
            },
        }
    )
    assert payload(reply)["state"] == "running"
    job = running[0]
    assert job.listeners == []  # progress belonged to the request, which has ended
    sent = output.getvalue()
    assert b'"progressToken": 7' in sent or b'"progressToken":7' in sent
    time.sleep(0.3)
    assert output.getvalue() == sent
    server.serve(io.BytesIO(b""), io.BytesIO())  # end of input cancels running jobs
    assert job.done.wait(30) and job.describe()["error"]["reason"] == "cancelled"


# --- the three modes, end to end over stdio -------------------------------------------------


class Client:
    """A minimal MCP client of a server process, with deadlines on every read."""

    def __init__(self, *arguments, cwd, env, timeout=120):
        self.process = subprocess.Popen(
            [sys.executable, "-B", "-m", "kintsugi.mcp", *map(str, arguments)],
            cwd=cwd,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.next = 0
        self.timeout = timeout
        self.lines = queue.Queue()
        self.stderr = []
        self.notifications = []
        threading.Thread(
            target=self._pump, args=(self.process.stdout, self.lines), daemon=True
        ).start()
        threading.Thread(target=self._drain, daemon=True).start()

    @staticmethod
    def _pump(stream, sink):
        for line in iter(stream.readline, b""):
            sink.put(line)
        sink.put(None)

    def _drain(self):
        for line in iter(self.process.stderr.readline, b""):
            self.stderr.append(line.decode("utf-8", errors="replace"))

    def send(self, item):
        self.process.stdin.write((json.dumps(item) + "\n").encode("utf-8"))
        self.process.stdin.flush()

    def request(self, method, params=None):
        self.next += 1
        self.send(message(self.next, method, params))
        deadline = time.monotonic() + self.timeout
        while True:
            try:
                line = self.lines.get(timeout=max(0.1, deadline - time.monotonic()))
            except queue.Empty:
                raise AssertionError(f"no reply to {method} in {self.timeout} s") from None
            assert line, "".join(self.stderr)[-2000:]
            reply = json.loads(line)  # every byte on stdout is a protocol message
            if "id" not in reply:
                assert reply["method"] == "notifications/progress", reply
                self.notifications.append(reply)
                continue
            assert reply["id"] == self.next, f"unexpected reply {reply}"
            return reply

    def tool(self, name, **arguments):
        return payload(self.request("tools/call", {"name": name, "arguments": arguments}))

    def until_done(self, job, timeout=300):
        deadline = time.monotonic() + timeout
        while job.get("state") == "running" and time.monotonic() < deadline:
            job = self.tool("kintsugi_job", job_id=job["job_id"], wait_seconds=10)
        return job

    def close(self):
        self.process.stdin.close()
        code = self.process.wait(timeout=60)
        self.process.stdout.close()
        self.process.stderr.close()
        return code


@needs_generator
def test_a_library_for_every_data_type_needs_no_type_question(tmp_path, root, monkeypatch):
    monkeypatch.setenv("KINTSUGI_SCORER", str(tmp_path / "missing-scorer"))
    server = ready(tmp_path / "work", logic_root=str(root))
    text = "Build me a complete Origami library for all data types on gfx942, without any GPU."
    parsed = payload(server.handle(call(1, "kintsugi_parse_request", {"description": text})))
    assert parsed["ready"] and parsed["all_types"] and not parsed["questions"]
    assert parsed["next_tool"] == "kintsugi_build_library"
    assert parsed["data_types"]["served"] == ["fp16", "bf16"]
    assert any(item["type"] == "fp32" for item in parsed["data_types"]["not_served"])
    started = payload(
        server.handle(
            call(2, "kintsugi_build_library", {"description": text, "time_budget_s": 120})
        )
    )
    status = started
    deadline = time.monotonic() + 240
    while status["state"] == "running" and time.monotonic() < deadline:
        status = payload(
            server.handle(call(3, "kintsugi_job", {"job_id": started["job_id"], "wait_seconds": 5}))
        )
    assert status["state"] == "succeeded", status
    result = status["result"]
    assert result["kind"] == "library-set" and result["outcome"] == "accepted"
    assert [row["type"] for row in result["data_types"]] == ["fp16", "bf16"]
    assert all(
        row["validation"] == "accepted" and row["kernels"] > 0 for row in result["data_types"]
    )
    # The structured field does the same; a type named beside it is a question.
    structured = payload(
        server.handle(
            call(
                4,
                "kintsugi_build_library",
                {"arch": "gfx942", "all_types": True, "a_type": "fp16"},
            )
        )
    )
    assert "fp16 and all data types" in structured["needs_input"][0]
    one_type = payload(
        server.handle(
            call(
                5,
                "kintsugi_optimize_gemm",
                {"description": text + " 64x64x64", "mode": "analytical"},
            )
        )
    )
    assert any("applies to a library build" in q for q in one_type["needs_input"])


def test_parsing_never_recommends_a_build_no_data_type_can_serve(tmp_path, root):
    server = ready(tmp_path / "work", logic_root=str(root))
    arguments = {
        "description": "Build a complete Origami library for all data types on gfx942, no GPU.",
        "d_type": "fp6",
    }
    parsed = payload(server.handle(call(1, "kintsugi_parse_request", arguments)))
    assert parsed["all_types"] and parsed["data_types"]["served"] == []
    assert not parsed["ready"] and parsed["next_tool"] is None
    assert parsed["questions"][0].startswith("No data type has a pool of checked kernels")
    assert "fp16:" in parsed["questions"][0]
    # The build says the same instead of starting a job that cannot succeed.
    built = payload(server.handle(call(2, "kintsugi_build_library", arguments)))
    assert built["needs_input"] == parsed["questions"]


@needs_generator
def test_three_modes_end_to_end_over_stdio(tmp_path, root):
    environment = cpu_environment()
    environment["KINTSUGI_CACHE_DIR"] = str(tmp_path / "cache")
    environment["KINTSUGI_SCORER"] = str(tmp_path / "no-origami-score")  # CPU, built-in model only
    environment["PYTHONPATH"] = os.pathsep.join(
        [str(UTILITIES), *filter(None, environment.get("PYTHONPATH", "").split(os.pathsep))]
    )
    work = tmp_path / "work"
    bench, sweep = fake_bench(tmp_path, [])
    client = Client(
        "--work-dir",
        work,
        "--logic-root",
        root,
        "--bench",
        bench,
        "--wait",
        "1",
        cwd=tmp_path,
        env=environment,
    )
    try:
        hello = client.request("initialize", HELLO)
        assert hello["result"]["serverInfo"]["name"] == "hipblaslt-kintsugi"
        client.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        capabilities = client.tool("kintsugi_capabilities")
        assert capabilities["tensilelite_loader"]["available"] is True
        assert capabilities["backends"]["auto"]["resolves_to"] == "roofline"

        # Mode 3: a complete Origami library from plain English, within its budget, no GPU.
        parsed = client.tool("kintsugi_parse_request", description=LIBRARY_REQUEST)
        assert parsed["ready"] and parsed["mode"] == "library"
        started = payload(
            client.request(
                "tools/call",
                {
                    "name": "kintsugi_build_library",
                    "arguments": {"description": LIBRARY_REQUEST},
                    "_meta": {"progressToken": "build"},
                },
            )
        )
        built = client.until_done(started)
        assert client.notifications and all(
            item["params"]["progressToken"] == "build" for item in client.notifications
        )
        assert built["state"] == "succeeded", built
        library = built["result"]
        assert library["target_met"] and library["budget"]["within_budget"]
        assert library["coverage"]["all_sizes_at_target"] and library["outcome"] == "accepted"
        assert library["validation"]["status"] == "accepted"
        assert library["backend"]["name"] == "roofline" and library["evidence"] == "analytical"
        assert Path(library["logic_file"]).is_relative_to(work)
        assert corpus.read_logic(library["logic_file"])["LibraryType"] == "Prediction"

        # Mode 2: CPU only, sizes given; a valid Equality YAML, nothing run on a GPU.
        analytical = client.until_done(
            client.tool(
                "kintsugi_optimize_gemm",
                description="fp16 NN on gfx942 for 4096x4096x1024 and 512x512x8192, cpu only",
                output_dir="analytical",
            )
        )
        assert analytical["state"] == "succeeded", analytical
        result = analytical["result"]
        assert result["kind"] == "analytical" and result["validation"]["status"] == "accepted"
        assert Path(result["logic_file"]).parent == work / "analytical"
        assert [size["problem"]["k"] for size in result["sizes"]] == [1024, 8192]

        # Mode 1 under GPU masks: the server refuses and runs nothing (see the in-process
        # test below for mode 1 against a stand-in bench).
        refused = client.until_done(
            client.tool(
                "kintsugi_optimize_gemm",
                mode="gpu",
                arch="gfx942",
                a_type="fp16",
                transpose="NN",
                problems=[{"m": 640, "n": 480, "k": 320}],
            )
        )
        assert refused["state"] == "failed" and refused["error"]["reason"] == "needs_input"
        assert "No GPU is visible" in refused["error"]["questions"][0]
        assert calls(sweep) == []
    finally:
        assert client.close() == 0


def test_the_cli_serves_mcp(tmp_path):
    environment = cpu_environment()
    environment["PYTHONPATH"] = os.pathsep.join(
        [str(UTILITIES), *filter(None, environment.get("PYTHONPATH", "").split(os.pathsep))]
    )
    process = subprocess.run(
        [sys.executable, "-B", "-m", "kintsugi", "mcp", "--work-dir", str(tmp_path)],
        input=(json.dumps(message(1, "ping")) + "\n").encode("utf-8"),
        capture_output=True,
        cwd=tmp_path,
        env=environment,
        timeout=60,
    )
    assert process.returncode == 0
    assert json.loads(process.stdout) == {"jsonrpc": "2.0", "id": 1, "result": {}}


@needs_generator
def test_gpu_mode_end_to_end_through_the_server(tmp_path, root, monkeypatch):
    """Mode 1 through the MCP handlers, against a stand-in bench and stubbed GPU discovery."""
    fake_gpu(monkeypatch, tmp_path)
    request = from_arguments(
        {"arch": "gfx942", "a_type": "fp16", "transpose": "NN", "problems": ["64x64x64"]}
    )
    kernel = engine.context(request, root).kernels[2]
    bench, sweep = fake_bench(
        tmp_path, [{"index": 4, "uid": kernel.solution["SolutionUID"], "us": 7.5}]
    )
    server = ready(tmp_path / "work", logic_root=str(root), bench=str(bench))
    measured = payload(
        server.handle(
            call(
                1,
                "kintsugi_optimize_gemm",
                {
                    "description": "most optimized fp16 NN kernel on gfx942, I have the GPU",
                    "problems": [{"m": 640, "n": 480, "k": 320}],
                    "devices": "0",
                    "wait_seconds": 120,
                },
            )
        )
    )
    assert measured["state"] == "succeeded", measured
    result = measured["result"]
    assert result["evidence"] == "measured" and result["backend"]["name"] == "gpu"
    assert result["sizes"][0]["chosen"]["kernel"] == kernel.name
    assert result["sizes"][0]["chosen"]["measured_us"] == 7.5
    assert result["validation"]["status"] == "accepted" and result["outcome"] == "accepted"
    assert len(calls(sweep)) == 1


def test_each_wait_description_states_the_default_its_tool_uses():
    """Polling a job waits 0 s by default; only the tools that start a job wait for the server's
    --wait (50 s). A client reads these descriptions to decide how to call."""
    waits = {tool["name"]: tool["inputSchema"]["properties"].get("wait_seconds") for tool in TOOLS}
    assert "(default 0)" in waits["kintsugi_job"]["description"]
    starters = [name for name, wait in waits.items() if wait and name != "kintsugi_job"]
    assert starters
    for name in starters:
        assert "(default 50)" in waits[name]["description"]


def test_tools_list_states_the_wait_the_server_was_started_with(tmp_path):
    """With --wait 3 the job-starting tools advertise 3 s in tools/list; polling stays at 0."""
    assert server_arguments(["--wait", "3"]).wait == 3.0
    server = ready(tmp_path, default_wait=3.0)
    assert server.default_wait == 3.0
    tools = server.handle(message(1, "tools/list"))["result"]["tools"]
    waits = {tool["name"]: tool["inputSchema"]["properties"].get("wait_seconds") for tool in tools}
    assert "(default 0)" in waits["kintsugi_job"]["description"]
    starters = [name for name, wait in waits.items() if wait and name != "kintsugi_job"]
    assert sorted(starters) == ["kintsugi_build_library", "kintsugi_optimize_gemm"]
    for name in starters:
        assert "(default 3)" in waits[name]["description"]
        assert "(default 50)" not in waits[name]["description"]
    # The module-level schemas are unchanged.
    for tool in TOOLS:
        wait = tool["inputSchema"]["properties"].get("wait_seconds")
        if wait and tool["name"] != "kintsugi_job":
            assert "(default 50)" in wait["description"]
