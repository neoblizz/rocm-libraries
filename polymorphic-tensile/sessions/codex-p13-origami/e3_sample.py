#!/usr/bin/env python3
"""Usage: python3 -B e3_sample.py draw CACHE OUT | inputs SAMPLE.json OUT (masked CPU, repo root)."""

import argparse
from collections import Counter, defaultdict, deque
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

import yaml

from optgraph.bench import check_key, uid_number
from optgraph.contracts import encode, require

from e3_population import (
    INDEX,
    LOGIC,
    ROW,
    SEED,
    cached,
    files,
    full_key,
    masked,
    profile,
    ticket,
)


LANES = 8
PER_LANE = 50
FILE_CAP = 40
CLAIM = "incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown"


def digest(data):
    return sha256(data).hexdigest()


class Components:
    """Union UID aliases by compiled symbol, either text extent or YAML kernel name."""

    def __init__(self, catalog):
        self.parents = {}
        self.first = {}
        for number, entries in catalog.items():
            for symbol, body, code in entries:
                self.link(number, "symbol", symbol)
                self.link(number, "text", body)
                self.link(number, "text", code)

    def root(self, number):
        self.parents.setdefault(number, number)
        while number != self.parents[number]:
            self.parents[number] = self.parents[self.parents[number]]
            number = self.parents[number]
        return number

    def link(self, number, field, token):
        first = self.first.setdefault((field, token), number)
        left, right = sorted((self.root(first), self.root(number)))
        self.parents[right] = left


def raw_aliases(raw, components, blocked):
    """YAML KernelNameMin need not be identical to the installed code-object symbol."""
    body = raw.split(b"\nSolutions:\n")[1].split(b"\nIndexOrder:", 1)[0]
    fragments = re.split(rb"^- ", body, flags=re.M)[1:]
    for fragment in fragments:
        uid = re.search(rb"(?:^|\n  )SolutionUID: (\S+)", fragment)
        symbol = re.search(rb"(?:^|\n  )KernelNameMin: (\S+)", fragment)
        require(uid is not None and uid_number(uid[1].decode()), "missing UID")
        if symbol:
            number = str(uid_number(uid[1].decode()))
            name = digest(symbol[1])
            components.link(number, "symbol", name)
            if name in blocked["symbol"]:
                blocked["uid"].add(number)
    return len(fragments)


def population(cache, product, catalog, blocked):
    components = Components(catalog)
    paths = files()
    listing = subprocess.check_output(
        [
            "git",
            "ls-tree",
            "-r",
            "--name-only",
            product,
            "--",
            str(LOGIC / "Equality"),
            str(LOGIC / "GridBased"),
        ],
        text=True,
    )
    require(
        [str(path) for path in paths]
        == sorted(name for name in listing.splitlines() if name.endswith(".yaml")),
        "changed file inventory",
    )
    subprocess.run(
        ["git", "diff", "--exit-code", "--quiet", product, "--", str(LOGIC)], check=True
    )
    frames = []
    for path in paths:
        frame = cached(path, cache)
        frame["census_sha256"] = digest(encode(frame))
        frame["slots"] = raw_aliases(path.read_bytes(), components, blocked)
        frames.append(frame)
    excluded = {components.root(number) for number in blocked["uid"]}
    excluded_text = blocked["body"] | blocked["code"]
    slot_reasons = Counter()
    totals = Counter()
    available = defaultdict(list)
    for frame in frames:
        counts = frame["counts"]
        rows = frame.pop("rows")
        frame["eligible_slots"] = len(rows)
        require(
            sum(row["eligible"] for row in rows) == counts.pop("eligible", 0),
            "lost candidate key",
        )
        for row in rows:
            number = str(uid_number(row["uid"]))
            component = components.root(number)
            name = digest(row["symbol"].encode())
            require(
                components.root(components.first["symbol", name]) == component,
                "raw name binding",
            )
            if number in blocked["uid"]:
                reason = "prior_compiled_identity"
            elif component in excluded:
                reason = "prior_yaml_alias_component"
            elif len(catalog.get(number, set())) != 1:
                reason = "missing_or_ambiguous_compiled_identity"
            else:
                reason = "available"
                symbol, body, code = next(iter(catalog[number]))
                require(
                    symbol not in blocked["symbol"]
                    and not {body, code} & excluded_text,
                    "compiled alias escaped closure",
                )
                available[frame["file"]].append(
                    dict(
                        component=component,
                        solution_uid=row["uid"],
                        yaml_symbol_sha256=name,
                        symbol_sha256=symbol,
                        body_sha256=body,
                        code_sha256=code,
                        fnuz_output=row["fnuz_output"],
                        dimensions=row["dimensions"],
                        split=row["split"],
                        source=frame["file"],
                        source_sha256=frame["sha256"],
                        slot=row["slot"],
                        exact_index=row["exact_index"],
                    )
                )
            slot_reasons[reason] += 1
            counts[reason] = counts.get(reason, 0) + row["eligible"]
        require(sum(counts.values()) == frame["exact"], "unpartitioned file")
        totals.update(counts)
    unique = {row["component"] for group in available.values() for row in group}
    census = dict(
        schema="e3/census/1",
        product=product,
        claim=CLAIM,
        files=frames,
        exact=sum(totals.values()),
        counts=totals,
        eligible_slots=sum(slot_reasons.values()),
        slot_counts=slot_reasons,
        available_files=len(available),
        available_components=len(unique),
    )
    print(
        "census",
        census["exact"],
        totals,
        slot_reasons,
        len(available),
        len(unique),
        flush=True,
    )
    return census, available


def choose(available):
    """Fixed-order file rounds. No plan, score, timing, sign, or outcome affects a draw."""
    queues = {}
    for name in sorted(available, key=lambda path: ticket("file", path)):
        queues[name] = deque(
            sorted(available[name], key=lambda row: ticket("slot", name, row["slot"]))
        )
    selected = []
    groups = set()
    for _ in range(FILE_CAP):
        for queue in queues.values():
            while queue:
                row = queue.popleft()
                if row["component"] in groups:
                    continue
                groups.add(row["component"])
                selected.append(row)
                break
            if len(selected) == LANES * PER_LANE:
                return sorted(
                    selected, key=lambda item: ticket("lane", item["solution_uid"])
                )
    raise ValueError(f"only {len(selected)} independent draws under cap {FILE_CAP}")


def restrictions(path, rows):
    """Like e2_prepare.restrict(stock=True); also support non-SolutionIndex-first mappings."""
    raw = path.read_bytes()
    fingerprint = digest(raw)
    head, body = raw.split(b"\nSolutions:\n")
    template = profile(yaml.load(head, Loader=yaml.CSafeLoader)["ProblemType"])
    solutions, tail = body.split(INDEX)
    exact, rest = tail.split(b"\nRangeLogic:")
    fragments = re.split(rb"^(?=- )", solutions, flags=re.M)[1:]
    requests = {row["exact_index"]: row for row in rows}
    require(len(rows) == len(requests), "duplicate file ordinal")
    for ordinal, match in enumerate(ROW.finditer(exact)):
        if ordinal not in requests:
            continue
        row = requests.pop(ordinal)
        dimensions = [int(value) for value in match[1].split(b", ")]
        require(
            row["source_sha256"] == fingerprint
            and row["dimensions"] == dimensions
            and row["slot"] == int(match[2]),
            "different exact input",
        )
        solution = fragments[row["slot"]].rstrip(b"\n")
        state = yaml.load(solution, Loader=yaml.CSafeLoader)[0]
        require(
            state["SolutionUID"] == row["solution_uid"]
            and state["GlobalSplitU"] == -1
            and digest(state["KernelNameMin"].encode()) == row["yaml_symbol_sha256"],
            "changed raw incumbent",
        )
        key = full_key(template, dimensions, row["split"])
        require(isinstance(key, dict) and row["split"] > 1, "inadmissible key")
        start, end = match.span(2)
        rebound = exact[match.start() : start] + b"0" + exact[end : match.end()]
        restricted = (
            head
            + b"\nSolutions:\n"
            + solution
            + INDEX
            + rebound
            + b"\nRangeLogic:"
            + rest
        )
        binding = dict(
            solution_sha256=digest(solution),
            exact_sha256=digest(match[0]),
            restricted_sha256=digest(restricted),
            key=key,
        )
        yield row, binding, restricted
        if not requests:
            break
    require(not requests, "missing exact ordinals")


def materialize(rows, directory=None):
    groups = defaultdict(list)
    for index, row in enumerate(rows):
        require(row["index"] == index and row["lane"] == index % LANES, "lane drift")
        groups[Path(row["source"])].append(row)
    if directory is not None:
        directory.mkdir(parents=True, exist_ok=True)
    for path, records in groups.items():
        for row, binding, raw in restrictions(path, records):
            if directory is None:
                row.update(binding)
            else:
                require(
                    all(row[key] == value for key, value in binding.items()),
                    "restriction drift",
                )
                (directory / f"{row['index']:03d}.yaml").write_bytes(raw)


def validate(rows):
    require(len(rows) == LANES * PER_LANE, "wrong sample size")
    require(
        max(Counter(row["source"] for row in rows).values()) <= FILE_CAP, "file cap"
    )
    for field in (
        "component",
        "solution_uid",
        "yaml_symbol_sha256",
        "symbol_sha256",
        "body_sha256",
        "code_sha256",
        "restricted_sha256",
        "key",
    ):
        require(
            len({encode(row[field]) for row in rows}) == len(rows), "reused " + field
        )
    for index, row in enumerate(rows):
        require(row["index"] == index and row["lane"] == index % LANES, "lane binding")
        rows_m, cols, batch, depth = row["dimensions"][:4]
        problem = dict(m=rows_m, n=cols, k=depth, batch=batch)
        check_key(
            row["key"],
            "gfx942",
            dict(problem=problem, derived_changes={"AutoGSU": [-1, row["split"]]}),
        )


def store(sample, output):
    """Keep individual files below the pre-commit size limit; hash the full interleaved sample."""
    descriptor = {key: value for key, value in sample.items() if key != "rows"}
    descriptor.update(
        schema="e3/index/1", sample_sha256=digest(encode(sample)), shards=[]
    )
    for lane in range(LANES):
        name = f"e3-lane-{lane}.json"
        raw = encode(
            dict(schema="e3/lane/1", lane=lane, rows=sample["rows"][lane::LANES])
        )
        (output / name).write_bytes(raw)
        descriptor["shards"].append(dict(path=name, sha256=digest(raw)))
    (output / "e3-sample.json").write_bytes(encode(descriptor))


def load(path):
    data = json.loads(path.read_bytes())
    require(
        data["schema"] == "e3/index/1" and len(data["shards"]) == LANES, "bad E3 index"
    )
    expected = data.pop("sample_sha256")
    rows = []
    for lane, item in enumerate(data.pop("shards")):
        require(item["path"] == f"e3-lane-{lane}.json", "misplaced shard")
        raw = (path.parent / item["path"]).read_bytes()
        require(digest(raw) == item["sha256"], "changed shard")
        shard = json.loads(raw)
        require(
            shard["schema"] == "e3/lane/1" and shard["lane"] == lane, "changed lane"
        )
        require(
            [row["index"] for row in shard["rows"]]
            == list(range(lane, LANES * PER_LANE, LANES)),
            "changed lane order",
        )
        rows.extend(shard["rows"])
    data.update(schema="e3/sample/1", rows=sorted(rows, key=lambda row: row["index"]))
    require(digest(encode(data)) == expected, "changed sample")
    validate(data["rows"])
    return data


def draw(cache, output):
    from e3_history import PRODUCT, closure

    blocked, catalog, proof = closure()
    census, available = population(cache, PRODUCT, catalog, blocked)
    rows = choose(available)
    for index, row in enumerate(rows):
        row.update(index=index, lane=index % LANES)
    materialize(rows)
    validate(rows)
    selection = Counter(row["source"] for row in rows)
    for item in census["files"]:
        item["sampled"] = selection[item["file"]]
    sample = dict(
        schema="e3/sample/1",
        claim=CLAIM,
        product=PRODUCT,
        seed=SEED,
        file_cap=FILE_CAP,
        lanes=LANES,
        rows_per_lane=PER_LANE,
        census_sha256=digest(encode(census)),
        exclusions_sha256=digest(encode(proof)),
        rows=rows,
        edit=dict(
            param="GlobalSplitU",
            raw=-1,
            resolved_from="rows[].split",
            to=1,
            path=["AutoGSU", "GlobalSplitU", "WorkspaceCheck", "same-incumbent time"],
            prediction="pending separate integrated plan+score freeze",
            measured_delta=None,
        ),
    )
    output.mkdir(parents=True, exist_ok=True)
    for name, data in (("exclusions", proof), ("census", census)):
        (output / f"e3-{name}.json").write_bytes(encode(data))
    store(sample, output)
    require(load(output / "e3-sample.json") == sample, "sample did not round-trip")
    print(
        "sample",
        digest(encode(sample)),
        len(selection),
        max(selection.values()),
        "FNUZ outputs",
        sum(row["fnuz_output"] for row in rows),
        flush=True,
    )


def main():
    masked()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("draw", "inputs"))
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.action == "draw":
        draw(args.source, args.output)
    else:
        data = load(args.source)
        materialize(data["rows"], args.output)
        (args.output / "e3-full.json").write_bytes(encode(data))


if __name__ == "__main__":
    main()
