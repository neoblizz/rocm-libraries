"""Usage: imported by e3r.py. One parent releases four locked workers or cancels all."""

import time

import e1c
import e3_guard as guard
import e3_protocol as protocol
import e3_replay as replay
from optgraph.bench import file_sha256
from optgraph.checkpoint import save_record
from optgraph.contracts import SchemaError, encode, require, sha256

LANES = (3, 4, 6, 7)
WAIT_NS = 600 * 10**9
TIMEOUT = "barrier timeout"
INVALID = "invalid barrier evidence"
SAFETY = ("pool on hold", "low disk")


def participant(bench, lane):
    require(lane in LANES, "not a replication lane")
    rows = [
        [
            bench["cases"][identifier]["index"],
            identifier,
            bench["cases"][identifier]["solution_uid"],
        ]
        for identifier in bench["order"][lane :: protocol.LANES]
    ]
    return dict(lane=lane, gpu=lane, rows_sha256=sha256(encode(rows)))


class Barrier:
    def __init__(self, run, start, bench, frozen):
        self.run = run
        self.campaign = sha256(encode(start))
        self.start = guard.timestamp(start["barrier_start_ns"])
        self.deadline = self.start + WAIT_NS
        self.participants = {lane: participant(bench, lane) for lane in LANES}
        self.devices = frozen["devices"]
        self.path = run / "barrier.json"

    def marker(self, lane):
        return self.run / f"lane-{lane}/arrival.json"

    def arrive(self, lane, start_ns, reason):
        """Publish only after guard_lane returns or refuses, never on a partial probe."""
        path = self.marker(lane)
        require(not path.exists(), "duplicate arrival")
        entry = dict(
            **self.participants[lane],
            campaign_sha256=self.campaign,
            guard_sha256=file_sha256(path.with_name("guard.json")),
            start_ns=start_ns,
            end_ns=time.monotonic_ns(),
            reason=reason,
        )
        save_record(path, entry)
        return sha256(encode(entry))

    def arrival(self, lane, earliest, latest):
        path = self.marker(lane)
        entry = protocol.read(path)
        require(
            entry["campaign_sha256"] == self.campaign
            and all(
                entry[key] == value for key, value in self.participants[lane].items()
            ),
            "stale or foreign arrival",
        )
        guard.interval(entry, earliest, latest)
        evidence = e1c.pinned(path.with_name("guard.json"), entry["guard_sha256"])
        guard.timeline(evidence, entry["start_ns"], entry["end_ns"])
        require(evidence["lane"] == lane, "wrong guard lane")
        expected = self.devices[lane]
        if "halt" in evidence:
            reason = guard.check_halt(lane, expected, evidence)
        else:
            reason = None
            try:
                guard.check_guard(lane, expected, evidence)
            except SchemaError as error:
                reason = str(error)
        require(entry["reason"] == reason, "wrong arrival outcome")
        return entry

    def certificates(self, latest):
        entries = [self.arrival(lane, self.start, latest) for lane in LANES]
        for entry in entries:
            require(entry["reason"] not in SAFETY, entry["reason"])
        return [sha256(encode(entry)) for entry in entries]

    def coordinate(self, processes):
        """The parent alone issues an atomic release. An ordinary refusal also arrives."""
        reason, hashes = None, []
        try:
            while True:
                guard.ready()
                require(time.monotonic_ns() < self.deadline, TIMEOUT)
                for lane in LANES:
                    process = processes.get(lane)
                    if process is None or process.poll() is not None:
                        require(self.marker(lane).is_file(), INVALID)
                if all(self.marker(lane).is_file() for lane in LANES):
                    hashes = self.certificates(time.monotonic_ns())
                    guard.ready()
                    break
                time.sleep(0.05)
        except replay.EVIDENCE_ERRORS as error:
            reason = str(error) if str(error) in (*SAFETY, TIMEOUT) else INVALID
        resolved = time.monotonic_ns()
        if reason is None and resolved >= self.deadline:
            reason = TIMEOUT
        decision = dict(
            campaign_sha256=self.campaign,
            arrivals_sha256=hashes if reason is None else [],
            resolved_ns=resolved,
            reason=reason,
        )
        require(not self.path.exists(), "duplicate barrier decision")
        save_record(self.path, decision)
        return sha256(encode(decision))

    def check(self, decision, latest):
        resolved = guard.timestamp(decision["resolved_ns"])
        require(
            decision["campaign_sha256"] == self.campaign
            and self.start <= resolved <= latest,
            "stale barrier decision",
        )
        reason = decision["reason"]
        if reason is None:
            require(
                resolved < self.deadline
                and decision["arrivals_sha256"] == self.certificates(resolved),
                "invalid release",
            )
        else:
            require(
                not decision["arrivals_sha256"]
                and (
                    reason in SAFETY
                    or (reason == TIMEOUT and resolved >= self.deadline)
                ),
                INVALID,
            )
        return reason

    def wait(self):
        while not self.path.exists():
            require(time.monotonic_ns() < self.deadline, TIMEOUT)
            time.sleep(0.05)
        decision = protocol.read(self.path)
        reason = self.check(decision, time.monotonic_ns())
        require(reason is None, reason)
        require(time.monotonic_ns() < self.deadline, TIMEOUT)
        guard.ready()
        return sha256(encode(decision))

    def audit(self, decision, worker, status):
        """Check every lane's first span against the same release, including stopped lanes."""
        lane = worker["lane"]
        entry = self.arrival(lane, worker["start_ns"], status["end_ns"])
        require(
            status["arrival_sha256"] == sha256(encode(entry))
            and status["guard_sha256"] == entry["guard_sha256"]
            and status["start_ns"] == entry["start_ns"],
            "unbound terminal evidence",
        )
        if entry["reason"] is not None:
            require(
                status["state"] == "prebench_refusal"
                and status["reason"] == entry["reason"]
                and not status["spans"],
                "guard refusal not terminal",
            )
        elif "release_sha256" in status:
            first = (
                status["spans"][0]["start_ns"] if status["spans"] else status["held_ns"]
            )
            require(
                decision["reason"] is None
                and status["release_sha256"] == sha256(encode(decision))
                and decision["resolved_ns"] <= first,
                "work before release",
            )
        else:
            held = guard.timestamp(status["held_ns"])
            reason = status["reason"]
            require(
                status["state"] == "stopped"
                and not status["spans"]
                and held >= entry["end_ns"]
                and (reason in SAFETY or (reason == TIMEOUT and held >= self.deadline)),
                "work without release",
            )
