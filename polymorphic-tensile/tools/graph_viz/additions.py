#!/usr/bin/env python3
"""Usage: python3 -B tools/graph_viz/additions.py --check | --self-test

Verify graph/graph-additions.json against git (graph/schema-v2.md, "Graph additions ledger").

The viewer checks the ledger offline (tools/graph_viz/replay.py:additions): its shape, that
every listed id is in graph/graph-v2.json, and that graph-v2.json minus the listed ids has the
ledger's historical node count, edge count and topology digest. This tool derives those
historical values, and the commit of every listed id, from history:

  1. The historical commit is the newest commit that wrote a retrodiction record
     (graph/edits/graph-core-retro-*.json), so its overlay is the one the records were
     written against.
  2. graph/graph-v2.json at that commit has the ledger's sha256, node count, edge count and
     topology digest. Today's graph/graph-v2.json minus the listed ids has exactly its node
     ids and its edges (id, type, source, target).
  3. Each entry's commit descends from the previous one (the first from the historical
     commit) and is on HEAD's history. The entry lists exactly the overlay ids that its
     commit added: `tools/graph_core.py build` at the commit minus the same build at its
     parent, each from that commit's own graph inputs, with nothing removed or changed.

--check      the three checks above (tools/graph_viz/rebuild.sh runs it in step 2)
--self-test  the check passes on the committed ledger and refuses six damaged copies that
             the viewer's offline check accepts: an older record commit as the historical
             one, a wrong historical sha256, a dropped entry with a re-derived historical
             topology, an id under the wrong commit, an entry older than the records, and
             entries out of commit order

Read-only: it writes nothing in the repository.
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import generate
import replay

POLY = Path(__file__).resolve().parents[2]
CORE = "tools/graph_core.py"
BUILD_INPUTS = (
    "graph/param-graph.json",
    "graph/graph-delta.json",
    "graph/streamk-graph-edit.json",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(*args, check=True):
    return subprocess.run(
        ["git", "-C", str(POLY), *args], check=check, capture_output=True
    )


def show(rev, path):
    """The bytes of polymorphic-tensile/<path> at rev, or None when the path is absent."""
    result = git("show", f"{rev}:./{path}", check=False)
    return result.stdout if result.returncode == 0 else None


def resolve(rev):
    return (
        git("rev-parse", "--verify", "--end-of-options", rev + "^{commit}")
        .stdout.decode()
        .strip()
    )


def ancestor(earlier, later):
    return (
        git("merge-base", "--is-ancestor", earlier, later, check=False).returncode == 0
    )


def build_at(rev):
    """graph-v2 as tools/graph_core.py at rev builds it from rev's graph inputs."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for path in (CORE, *BUILD_INPUTS):
            data = show(rev, path)
            require(data is not None or path != CORE, f"{CORE} is absent at {rev[:11]}")
            if data is not None:
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_bytes(data)
        subprocess.run(
            [sys.executable, "-B", CORE, "build", "--out", "out.json"],
            cwd=root,
            check=True,
            capture_output=True,
        )
        return json.loads((root / "out.json").read_bytes())


def change(before, after):
    """The topology change from one overlay to another."""
    nodes = [{node["id"] for node in graph["nodes"]} for graph in (before, after)]
    edges = [
        {
            edge["id"]: (edge["type"], edge["source"], edge["target"])
            for edge in graph["edges"]
        }
        for graph in (before, after)
    ]
    return {
        "added nodes": sorted(nodes[1] - nodes[0]),
        "removed nodes": sorted(nodes[0] - nodes[1]),
        "added edges": sorted(edges[1].keys() - edges[0].keys()),
        "removed edges": sorted(edges[0].keys() - edges[1].keys()),
        "changed edges": sorted(
            key
            for key in edges[0].keys() & edges[1].keys()
            if edges[0][key] != edges[1][key]
        ),
    }


def describe(delta):
    return (
        "; ".join(f"{key} {value}" for key, value in delta.items() if value) or "none"
    )


def check(directory=generate.GRAPH_DIR, say=print):
    inputs = generate.Inputs(directory)
    overlay = inputs.read("graph-v2.json", generate.V2)
    added_nodes, added_edges, past = replay.additions(inputs, overlay)
    ledger = json.loads(inputs.raw[replay.ADDITIONS])
    history = ledger["historical"]
    head = resolve("HEAD")
    commit = resolve(history["commit"])

    newest = (
        git("log", "-1", "--format=%H", "--", ledger["records"]).stdout.decode().strip()
    )
    require(
        newest == commit,
        f"the newest commit writing {ledger['records']} is {newest[:11]}, "
        f"not the historical commit {history['commit']}",
    )
    say(f"records {ledger['records']}: last written at {commit[:11]}")

    blob = show(commit, history["path"])
    require(blob is not None, f"{history['path']} is absent at {commit[:11]}")
    digest = hashlib.sha256(blob).hexdigest()
    old = json.loads(blob)
    found = (digest, len(old["nodes"]), len(old["edges"]), replay.topology_sha256(old))
    recorded = tuple(
        history[key] for key in ("sha256", "nodes", "edges", "topology_sha256")
    )
    require(
        found == recorded,
        f"{history['path']} at {commit[:11]}: sha256 {found[0]}, {found[1]} nodes, "
        f"{found[2]} edges, topology {found[3]}; the ledger records {recorded}",
    )
    say(
        f"historical overlay {history['path']} at {commit[:11]}: sha256 {digest}, "
        f"{found[1]} nodes, {found[2]} edges, topology {found[3]}"
    )
    delta = change(old, past)
    require(
        not any(delta.values()),
        f"today's overlay minus the additions differs from {commit[:11]}: {describe(delta)}",
    )
    say(
        f"today: {len(overlay['nodes'])} nodes, {len(overlay['edges'])} edges; minus the "
        f"{len(added_nodes)} added nodes and {len(added_edges)} added edges it is the "
        f"historical topology (node ids and edge id, type, source, target)"
    )

    previous = commit
    for entry in ledger["additions"]:
        rev = resolve(entry["commit"])
        require(
            rev != previous and ancestor(previous, rev) and ancestor(rev, head),
            f"{entry['commit']}: not a descendant of {previous[:11]} on HEAD's history",
        )
        delta = change(build_at(resolve(rev + "^")), build_at(rev))
        expected = {key: [] for key in delta}
        expected.update(
            {
                "added nodes": sorted(entry["nodes"]),
                "added edges": sorted(entry["edges"]),
            }
        )
        require(
            delta == expected,
            f"{entry['commit']}: its build added {describe(delta)}; the ledger lists "
            f"{describe(expected)}",
        )
        say(
            f"{rev[:11]} added {len(entry['nodes'])} nodes and {len(entry['edges'])} edges, "
            f"exactly the ledger entry (build at the commit minus its parent)"
        )
        previous = rev
    say("check passed: the ledger explains every overlay change since the records")


def _forge(ledger, overlay):
    """Drop the first entry and re-derive the historical block from today's overlay, so the
    viewer's offline check accepts a ledger that hides an addition."""
    ledger["additions"].pop(0)
    nodes = {item for entry in ledger["additions"] for item in entry["nodes"]}
    edges = {item for entry in ledger["additions"] for item in entry["edges"]}
    past = replay.without(overlay, nodes, edges)
    ledger["historical"].update(
        nodes=len(past["nodes"]),
        edges=len(past["edges"]),
        topology_sha256=replay.topology_sha256(past),
    )


def _misattribute(ledger, overlay):
    """Move the last id of the last entry to the entry before it."""
    last, before = ledger["additions"][-1], ledger["additions"][-2]
    kind = "edges" if last["edges"] else "nodes"
    before[kind].append(last[kind].pop())


def _flip(text):
    return ("0" if text[0] != "0" else "1") + text[1:]


DAMAGE = (
    (
        "an older record commit as the historical commit",
        lambda ledger, overlay: ledger["historical"].update(commit="ba543d92523"),
        "the newest commit writing",
    ),
    (
        "a wrong historical sha256",
        lambda ledger, overlay: ledger["historical"].update(
            sha256=_flip(ledger["historical"]["sha256"])
        ),
        "the ledger records",
    ),
    (
        "a dropped entry with a re-derived historical topology",
        _forge,
        "the ledger records",
    ),
    ("an id under the wrong commit", _misattribute, "its build added"),
    (
        "an entry older than the records",
        lambda ledger, overlay: ledger["additions"][0].update(commit="0f454eb8040"),
        "not a descendant",
    ),
    (
        "entries out of commit order",
        lambda ledger, overlay: ledger["additions"].reverse(),
        "not a descendant",
    ),
)


def self_test():
    inputs = generate.Inputs(generate.GRAPH_DIR)
    overlay = inputs.read("graph-v2.json", generate.V2)
    original = json.loads(inputs.text(replay.ADDITIONS))
    with tempfile.TemporaryDirectory() as folder:
        snapshot = Path(folder)
        for path in generate.GRAPH_DIR.iterdir():
            if path.name != replay.ADDITIONS:
                (snapshot / path.name).symlink_to(path)
        target = snapshot / replay.ADDITIONS
        target.write_text(json.dumps(original, indent=1) + "\n", encoding="utf-8")
        check(snapshot, say=lambda *args: None)
        print("positive control: the committed ledger passes")
        for label, damage, expected in DAMAGE:
            ledger = json.loads(json.dumps(original))
            damage(ledger, overlay)
            require(ledger != original, f"{label}: no change")
            target.write_text(json.dumps(ledger, indent=1) + "\n", encoding="utf-8")
            viewer = generate.Inputs(snapshot)
            replay.additions(viewer, viewer.read("graph-v2.json", generate.V2))
            try:
                check(snapshot, say=lambda *args: None)
            except (ValueError, subprocess.CalledProcessError) as error:
                require(
                    expected in str(error),
                    f"{label}: refused for another reason: {error}",
                )
                print(
                    f"refused {label} (the viewer's offline check accepts it): {expected}"
                )
            else:
                raise ValueError(f"{label}: accepted")
    print(
        f"self-test passed: 1 positive control, {len(DAMAGE)} damaged ledgers refused"
    )


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true")
    group.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    try:
        self_test() if args.self_test else check()
    except (ValueError, KeyError, subprocess.CalledProcessError, OSError) as error:
        detail = (getattr(error, "stderr", b"") or b"").decode(errors="replace")[-400:]
        print(f"additions: {error} {detail}".rstrip(), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
