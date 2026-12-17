#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: param_graph_build.py [--tensilelite DIR] [--stats DIR] [--cond-nmi FILE] [--out FILE]

Build polymorphic-tensile/graph/param-graph.json: the TensileLite tuning-parameter
graph. Nodes are solution parameters; edges are the relations between them, each
carrying evidence that points back at a path:line in the generator.

Sources, and the edge kind each produces:

  constraint  Solution.py `reject(state, ...)` sites. Every parameter named in
              the guarding `if` test is linked to every other one, with the
              rejection message as evidence. These are the hard validity rules.
  derivation  Solution.py assignments `state["X"] = <expr mentioning state["Y"]>`
              (including augmented assignment). Y -> X.
  codegen     Two parameters read inside the same function of a kernel-generation
              module (KernelWriter*.py, Components/*.py). Weighted by how many
              functions they co-occur in; only pairs above --min-codegen are kept,
              since nearly everything co-occurs somewhere in KernelWriter.
  empirical   Normalized mutual information between the two parameters' values
              across the shipped logic of one arch, from logic_param_stats.py.
              Only pairs at or above --min-nmi on at least one arch. Where
              logic_param_cond.py has written a conditional table (--cond-nmi),
              each edge also carries nmi_cond: the same NMI measured *within*
              problem classes and averaged, which separates a real interaction
              from two knobs that merely differ per data type.

Node fields: id, subsystem, default, values, defined_at, default_at, codegen_refs,
shipped (per-arch distribution summary). Edge fields: src, dst, kind, directed,
weight, evidence, and (schema 2) id, confidence, confidence_basis. The id is
v1:{kind}:{src}->{dst}; confidence is one of high/medium/low/unrated, set by
rate_edge() from the edge's own kind and evidence (rule and counts in
graph/schema-v2.md). tools/param_graph_migrate.py --check proves the committed
schema-2 file is the last schema-1 file plus exactly those three fields.

Run logic_param_stats.py first so --stats has per-arch JSON; without it the graph
is built from code alone and carries no empirical edges (verified: 3603 edges,
nodes keep their definitions, defaults, codegen refs and derivation formulas).

Reproducibility: the output is byte-identical across runs and across
PYTHONHASHSEED values. That is a property to preserve -- nothing that reaches the
artifact may iterate a set directly, since Python randomizes string hashing per
process. Check with:

    python3 param_graph_build.py --out /tmp/a.json
    PYTHONHASHSEED=999 python3 param_graph_build.py --out /tmp/b.json
    diff /tmp/a.json /tmp/b.json
"""

import argparse
import ast
import copy
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_TL = REPO / "projects/hipblaslt/tensilelite/tensilelite"
DEFAULT_STATS = Path.home() / "pt-data" / "param-graph"
DEFAULT_OUT = REPO / "polymorphic-tensile/graph/param-graph.json"

# Subsystem assignment. First matching rule wins; order matters.
# Each entry is (subsystem, regex over the parameter name).
# Per-node caveats, attached to the node as "note". These mark places where the raw
# shipped distribution of a single key is misleading on its own.
NODE_NOTES = {
    k: ("Execution policy has two equivalent spellings in shipped logic: the canonical "
        "(TileProcessingStrategy, WorkAssignment) pair and the legacy StreamK integer, "
        "mapped {StaticGrid: 3, DynamicWorkQueue: 4, Hybrid: 5} by "
        "tensilelite/ExecutionPolicy.py:172-176. The per-key 'shipped' counts here are "
        "therefore NOT the policy mix -- reading WorkAssignment alone says gfx950 is 10% "
        "Hybrid, resolving both spellings says 85%. Use `logic_param_cond.py policy`, or "
        "notes/param-streamk-policy.md.")
    for k in ("StreamK", "StreamKForceDPOnly", "TileProcessingStrategy", "WorkAssignment")
}
NODE_NOTES["WorkQueueStealing"] = (
    "Valid only for StreamK with DynamicWorkQueue or Hybrid "
    "(Common/ValidParameters.py:990-997), so its addressable set is the Hybrid/Dynamic "
    "share of the resolved policy, not the whole library. It is 0 in every shipped "
    "solution that records it.")

SUBSYSTEM_RULES = [
    ("tile", r"^(MacroTile|ThreadTile|WorkGroup$|WorkGroupReduction|WavefrontSize|"
             r"MatrixInstruction|MIWave|MIBlock|MIInput|MatrixInst|EnableMatrixInstruction|"
             r"MaxOccupancy|CUOccupancy|LocalSplitU|WaveSplitK|Sparse)"),
    ("depthu", r"^(DepthU|InnerUnroll|LoopUnroll|LoopIters|AssertSummationElementMultiple)"),
    ("workgroup-mapping", r"^(WorkGroupMapping|SpaceFillingAlgo|SFCWGM|ClusterDim|"
                          r"ClusterAIDMapping|PersistentXCCMapping|MagicDivAlg)"),
    ("staggeru", r"^StaggerU"),
    ("gsu", r"^(GlobalSplitU|AdaptiveGemmGSUA|MbskPrefetch)"),
    ("streamk", r"^(StreamK|TileProcessingStrategy|WorkAssignment|WorkQueueStealing|"
                r"DebugStreamK|DebugPersistentKernelLoopForever)"),
    ("persistent", r"^(PrefetchAcrossPersistent|ReuseAcrossPersistent)"),
    ("prefetch", r"^(PrefetchGlobalRead|PrefetchLocalRead|PrefetchGL2|HalfPLR|UsePLRPack|"
                 r"SuppressNoLoadLoop|OptNoLoadLoop|TailloopInNll|PostLoopStoreInNll|"
                 r"ExpandPointerSwap|SwInstructionPrefetch|PreloadKernArgs)"),
    ("global-read", r"^(GlobalReadVectorWidth|GlobalReadPerMfma|NumLoadsCoalesced|"
                    r"WaveSeparateGlobalRead|DirectToVgpr|DirectToLds|BufferLoad|"
                    r"UseSgprForGRO|UseInstOffsetForGRO|Use64bShadowLimit|"
                    r"SwapGlobalReadOrder|UnrollLoopSwapGlobalReadOrder|ScheduleGlobalRead|"
                    r"MinGRIncPerMfma|ScheduleGROverBarrier)"),
    ("lds", r"^(LdsPad|LdsBlockSizePerPad|LdsNum|LdsOffset|LdsBytes|MaxLDS|1LDSBuffer|"
            r"TransposeLDS|LocalReadVectorWidth|LocalWritePerMfma|ScheduleLocalWrite|"
            r"ClusterLocalRead|LDSSegment|LDSTr|DtlPlusLdsBuf|TDMPlusLdsBuf|"
            r"ConvertAfterDS|LocalWriteUseSgpr)"),
    ("tdm", r"^(TDM|MXLoadInst|MXScale|MXScaleVgpr)"),
    ("store", r"^(BufferStore|Store|VectorStore|GlobalWriteVectorWidth|NumElementsPerBatchStore|"
              r"GroupLoadStore|InterleaveAlpha|CompactLoopStore|AdaptiveGemm$|"
              r"AdaptiveGemmNTAB|VectorWidth|SourceSwap|Activation|BiasSrc|"
              r"WorkGroupReduction)"),
    ("cache-hints", r"^(NonTemporal|TemporalHint|NonVolatile)"),
    ("scheduling", r"^(ScheduleIterAlg|UseCustomMainLoopSchedule|ExtraLatencyForLR|"
                   r"ExtraMiLatencyLeft|StorePriorityOpt|StoreSyncOpt|Priority|"
                   r"ExpertSchedulingMode|MIArchVgpr|StinkyTofu|DebugDisableInstrMask)"),
    ("assertions", r"^(Assert|GuaranteeNoPartial|EdgeType|NoReject)"),
    ("isa-arch", r"^(ISA|KernelLanguage|CodeObjectVersion|CUCount|CustomKernel|"
                 r"UseDualFMAC|UseF32X|EnableF32Xdl|UseDirect32X|F32XdlMathOp|"
                 r"InitCIterWmma|ForceDisableShadowInit|UseSubtileImpl|FusedA2A|A2A)"),
]


def subsystem_of(name):
    for sub, pattern in SUBSYSTEM_RULES:
        if re.match(pattern, name):
            return sub
    return "other"


# ---------------------------------------------------------------- definitions


def load_valid_parameters(tl):
    """Return {name: {"values": ..., "defined_at": "path:line"}} from ValidParameters.py.

    The table is imported rather than parsed so computed value lists (makeValidWorkGroups,
    the MFMA tables, range() expansions) are the real ones; line numbers come from a
    regex over the source, since import loses them.
    """
    path = tl / "Common/ValidParameters.py"
    try:
        validParameters = _exec_valid_parameters(path)
    except Exception as exc:  # pragma: no cover
        print(f"warning: could not evaluate validParameters ({exc}); "
              "falling back to names only", file=sys.stderr)
        validParameters = _parse_valid_parameters_source(path)

    lines = {}
    with open(path) as fh:
        for i, line in enumerate(fh, 1):
            m = re.match(r'\s*"([A-Za-z0-9_]+)":\s', line)
            if m and m.group(1) not in lines:
                lines[m.group(1)] = i

    rel = os.path.relpath(path, REPO)
    out = {}
    for name, values in validParameters.items():
        if values == -1:
            vals = "unconstrained (sentinel -1: validated elsewhere)"
        elif isinstance(values, list) and len(values) > 64:
            vals = {"count": len(values), "sample": [repr(v) for v in values[:16]],
                    "truncated": True}
        else:
            vals = [repr(v) for v in values] if isinstance(values, list) else repr(values)
        out[name] = {
            "values": vals,
            "defined_at": f"{rel}:{lines.get(name, '?')}",
        }
    return out


def _exec_valid_parameters(path):
    """Evaluate ValidParameters.py in isolation and return its validParameters dict.

    Importing it for real pulls Common/Architectures.py, which imports the compiled
    rocisa extension (Common/Architectures.py:37) purely to query the assembler.
    Requiring a built TensileLite toolchain to read a dict of allowed values is not
    worth it, so the module source is executed with its three module-level imports
    stubbed. Everything the table itself computes -- makeValidWorkGroups, the MFMA /
    WMMA tables, the range() expansions -- still runs for real, so the values are
    the generator's own, not a transcription.

    The stubs are deliberately narrow: SUPPORTED_ISA only seeds the ISA entry, and
    ldsPadValues / ldsBlockValues are used solely by validParametersForArch, which
    this does not call. If any of those three ever starts feeding the base table,
    this returns a wrong ISA list rather than silently nothing, so the assertion
    below guards the shape we rely on.
    """
    src = open(path).read()
    src = re.sub(r"^from \.[A-Za-z]+ import .*$", "", src, flags=re.MULTILINE)
    ns = {
        "__name__": "_validparameters_isolated",
        "SUPPORTED_ISA": [],
        "ldsPadValues": lambda: set(),
        "ldsBlockValues": lambda: set(),
        "IsaVersion": lambda *a: tuple(a),
    }
    exec(compile(src, str(path), "exec"), ns)  # noqa: S102 - in-repo generator source
    vp = ns["validParameters"]
    assert isinstance(vp, dict) and "StaggerU" in vp, "unexpected validParameters shape"
    return vp


def _parse_valid_parameters_source(path):  # pragma: no cover - fallback only
    tree = ast.parse(open(path).read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "validParameters":
            return {k.value: -1 for k in node.value.keys if isinstance(k, ast.Constant)}
    return {}


def load_defaults(tl):
    """Return {name: {"default": repr, "default_at": "path:line"}} from GlobalParameters.py.

    defaultBenchmarkCommonParameters is the list the generator folds into
    defaultSolution (GlobalParameters.py:782-785), which is also what the current
    logic-YAML writer subtracts from each shipped solution.
    """
    path = tl / "Common/GlobalParameters.py"
    rel = os.path.relpath(path, REPO)
    out = {}
    src = open(path).read()
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Assign)
                and any(getattr(t, "id", "") == "defaultBenchmarkCommonParameters"
                        for t in node.targets)):
            continue
        for item in node.value.elts:
            if not isinstance(item, ast.Dict):
                continue
            for k, v in zip(item.keys, item.values):
                if not isinstance(k, ast.Constant):
                    continue
                try:
                    val = ast.literal_eval(v)
                except (ValueError, SyntaxError):
                    val = None
                out[k.value] = {
                    "default": repr(val[0]) if isinstance(val, list) and val else None,
                    "default_at": f"{rel}:{k.lineno}",
                }
    return out


# ------------------------------------------------------- constraints and derivations


class _ParamRefs(ast.NodeVisitor):
    """Collect `state["X"]` / `kernel["X"]` / `solution["X"]` parameter names in a subtree."""

    BASES = {"state", "kernel", "solution", "self.states", "ks"}

    def __init__(self):
        self.names = set()
        self.locals_read = set()

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Load):
            self.locals_read.add(node.id)

    def visit_Call(self, node):
        # `state.get("ClusterDim", [1, 1])` reads a parameter just as
        # `state["ClusterDim"]` does, and the generator uses it wherever a key may
        # be absent -- including the guards that force StaggerU off
        # (Solution.py:583, 592). Missing it drops those edges entirely.
        func = node.func
        if isinstance(func, ast.Attribute) and func.attr in ("get", "setdefault") \
                and isinstance(func.value, ast.Name) and func.value.id in self.BASES \
                and node.args and isinstance(node.args[0], ast.Constant) \
                and isinstance(node.args[0].value, str):
            self.names.add(node.args[0].value)
        self.generic_visit(node)

    def visit_Subscript(self, node):
        base = node.value
        base_name = base.id if isinstance(base, ast.Name) else None
        if base_name in self.BASES and isinstance(node.slice, ast.Constant) \
                and isinstance(node.slice.value, str):
            self.names.add(node.slice.value)
        self.generic_visit(node)


def _refs(node, aliases=None):
    v = _ParamRefs()
    v.visit(node)
    names = v.names
    if aliases:
        for local in v.locals_read:
            if local in aliases:
                names |= aliases[local]
    return names


class _AliasInliner(ast.NodeTransformer):
    """Replace local names with the expression they were bound to.

    Solution.py routinely lifts a sub-expression into a local and writes the rule
    against the local -- `bufferLoad = state["BufferLoad"] and ...` then
    `if not bufferLoad: ...`. Recording the guard verbatim leaves it unevaluable,
    which is the single largest reason a derived field cannot be replayed.
    Inlining the binding makes the rule self-contained.

    Bounded recursion: an alias may be defined in terms of another. Depth is
    capped so a self-referential or mutually-referential binding cannot loop.
    """

    def __init__(self, bindings, depth=4):
        self.bindings = bindings
        self.depth = depth

    def visit_Name(self, node):
        if self.depth <= 0 or not isinstance(node.ctx, ast.Load):
            return node
        repl = self.bindings.get(node.id)
        if repl is None:
            return node
        inner = _AliasInliner(self.bindings, self.depth - 1).visit(
            copy.deepcopy(repl))
        return inner


def inline_aliases(node, bindings):
    """A copy of `node` with single-assignment local names inlined."""
    if not bindings:
        return node
    return ast.fix_missing_locations(
        _AliasInliner(bindings).visit(copy.deepcopy(node)))


def build_alias_exprs(func):
    """{local name: bound expression AST} for locals assigned exactly once.

    Same single-assignment restriction as build_aliases: a name rebound later is
    dropped rather than mis-inlined.
    """
    counts = Counter()
    bound = {}
    for node in ast.walk(func):
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.For, ast.NamedExpr)):
            targets = (node.targets if isinstance(node, ast.Assign) else [node.target])
            for t in targets:
                for sub in ast.walk(t):
                    if isinstance(sub, ast.Name):
                        counts[sub.id] += 1
        if isinstance(node, ast.Assign) and len(node.targets) == 1 \
                and isinstance(node.targets[0], ast.Name):
            bound[node.targets[0].id] = node.value
    return {k: v for k, v in bound.items() if counts[k] == 1}


def build_aliases(func):
    """{local name: parameter} for locals bound exactly once to a `state[...]` read.

    Solution.py routinely lifts a parameter into a local and then writes the rule
    against the local -- `bufferLoad = state["BufferLoad"]` at the top of a block,
    then `if not bufferLoad: state["StaggerU"] = 0` (Solution.py:3866-3872). Without
    resolving the alias that rule has no source parameter and the edge is lost.

    An alias maps to the SET of parameters its defining expression reads, since the
    binding is often a small predicate rather than a bare read -- `bufferLoad =
    state["BufferLoad"] and state["KernelLanguage"] == "Assembly"` (Solution.py:3865)
    stands for both. Only names assigned exactly once in the function are kept, so a
    local later rebound to something else is dropped rather than mis-attributed.

    This is a heuristic: it credits a rule to every parameter its guard expression
    transitively reads, which can be broader than the one that actually decides.
    Edges from it are still anchored to a path:line the reader can check.
    """
    counts = Counter()
    bound = {}
    for node in ast.walk(func):
        if not isinstance(node, (ast.Assign, ast.AugAssign, ast.For, ast.NamedExpr)):
            continue
        targets = (node.targets if isinstance(node, ast.Assign)
                   else [node.target] if isinstance(node, (ast.AugAssign, ast.NamedExpr, ast.For))
                   else [])
        for t in targets:
            for sub in ast.walk(t):
                if isinstance(sub, ast.Name):
                    counts[sub.id] += 1
        if isinstance(node, ast.Assign) and len(node.targets) == 1 \
                and isinstance(node.targets[0], ast.Name):
            v = _ParamRefs()
            v.visit(node.value)
            if v.names:
                bound[node.targets[0].id] = frozenset(v.names)
    return {k: v for k, v in bound.items() if counts[k] == 1}


def _reject_message(call):
    """The human-readable reason string of a reject(state, printRejectionReason, msg) call."""
    parts = []
    for arg in call.args[2:]:
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            parts.append(arg.value)
        elif isinstance(arg, ast.JoinedStr):
            parts.append("".join(p.value for p in arg.values
                                 if isinstance(p, ast.Constant) and isinstance(p.value, str)))
        elif isinstance(arg, ast.BinOp):  # "..." % (...)
            left = arg.left
            if isinstance(left, ast.Constant) and isinstance(left.value, str):
                parts.append(left.value)
        elif isinstance(arg, ast.Call) and isinstance(arg.func, ast.Attribute) \
                and arg.func.attr == "format":
            tmpl = arg.func.value
            if isinstance(tmpl, ast.Constant) and isinstance(tmpl.value, str):
                parts.append(tmpl.value)
    return " ".join(p.strip() for p in parts if p).strip()


# Node types an expression may contain and still be mechanically re-evaluable
# from a solution dict. Anything else (a call into a helper, an attribute, a
# comprehension) is recorded symbolically but not marked pure.
_PURE_NODES = (
    ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant, ast.Subscript,
    ast.Name, ast.Load, ast.Index, ast.Tuple, ast.List,
    ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow,
    ast.USub, ast.UAdd, ast.Compare, ast.Eq, ast.NotEq, ast.Lt, ast.LtE,
    ast.Gt, ast.GtE, ast.IfExp, ast.BoolOp, ast.And, ast.Or, ast.Not,
    # Membership and identity: the generator guards many derivations with
    # `'SubGroup0' in state` (Solution.py:1575). Omitting ast.In silently made
    # every such guard unevaluable, which dropped MacroTile0 and NumThreads --
    # two of the most useful identities -- out of the verified set.
    ast.In, ast.NotIn, ast.Is, ast.IsNot, ast.Invert, ast.Slice,
)
_PURE_CALLS = {"min", "max", "abs", "int", "len", "round"}


def _is_pure(value, known):
    """True when `value` is arithmetic over solution fields and literals only.

    A pure expression can be re-evaluated from a solution dict, which is what
    makes the graph executable rather than only navigable. Bare local Names are
    rejected: without the enclosing function's bindings they are not resolvable.
    """
    for sub in ast.walk(value):
        if isinstance(sub, ast.Call):
            if not (isinstance(sub.func, ast.Name) and sub.func.id in _PURE_CALLS):
                return False
            continue
        if isinstance(sub, ast.Subscript):
            base = sub.value
            if isinstance(base, ast.Name) and base.id in _ParamRefs.BASES:
                continue
            if isinstance(base, ast.Subscript):
                continue  # state["MIWaveGroup"][0]
            return False
        if isinstance(sub, ast.Name):
            if sub.id in _ParamRefs.BASES or sub.id in _PURE_CALLS:
                continue
            return False
        if not isinstance(sub, _PURE_NODES):
            return False
    return True


def extract_constraints_and_derivations(path, known):
    """Walk one generator module for reject() guards and state[...] derivations."""
    rel = os.path.relpath(path, REPO)
    tree = ast.parse(open(path).read(), filename=str(path))
    constraints = []
    derivations = []

    # Map each node to its enclosing If chain so a reject() can be attributed
    # to the test that guards it.
    parents = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[child] = node

    alias_cache = {}
    alias_expr_cache = {}

    def alias_exprs_for(node):
        """Inlinable local bindings of the function this node sits in."""
        cur = node
        while cur in parents:
            cur = parents[cur]
            if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if id(cur) not in alias_expr_cache:
                    alias_expr_cache[id(cur)] = build_alias_exprs(cur)
                return alias_expr_cache[id(cur)]
        return {}

    def aliases_for(node):
        """Alias map of the function this node sits in ({} at module level)."""
        cur = node
        while cur in parents:
            cur = parents[cur]
            if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if id(cur) not in alias_cache:
                    alias_cache[id(cur)] = build_aliases(cur)
                return alias_cache[id(cur)]
        return {}

    def enclosing_tests(node):
        """Tests of the If statements this node sits inside, innermost first."""
        out = []
        cur = node
        while cur in parents:
            parent = parents[cur]
            if isinstance(parent, ast.If) and cur in parent.body:
                out.append(parent.test)
            cur = parent
        return out

    # Module-level helpers that mutate state, e.g. _disableRuntimeStaggerU
    # (Solution.py:568) which zeroes StaggerU / StaggerUMapping / StaggerUStride.
    # Without resolving these, every parameter whose value is forced through a
    # helper rather than an inline assignment loses its incoming edges -- which is
    # most of what turns StaggerU off.
    helper_writes = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            writes = set()
            for sub in ast.walk(node):
                if isinstance(sub, (ast.Assign, ast.AugAssign)):
                    targets = sub.targets if isinstance(sub, ast.Assign) else [sub.target]
                    for t in targets:
                        writes |= _refs(t)
            writes &= known
            calls = {c.func.id for c in ast.walk(node)
                     if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)}
            if writes or calls:
                helper_writes[node.name] = [writes, node.lineno, calls]

    # Close over helper-to-helper calls: _disableUnsupportedRuntimeStaggerU
    # (Solution.py:575) writes nothing itself, it calls _disableRuntimeStaggerU.
    # Without this the parameters that force StaggerU off through it -- ClusterDim
    # and ReuseAcrossPersistent -- have no edge at all.
    for _ in range(4):
        changed = False
        for name, (writes, _line, calls) in helper_writes.items():
            for callee in calls:
                if callee in helper_writes and callee != name:
                    new = helper_writes[callee][0] - writes
                    if new:
                        writes |= new
                        changed = True
        if not changed:
            break
    helper_writes = {k: (v[0], v[1]) for k, v in helper_writes.items() if v[0]}

    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") in helper_writes:
            writes, def_line = helper_writes[node.func.id]
            al = aliases_for(node)
            srcs = set()
            for t in enclosing_tests(node)[:2]:
                srcs |= _refs(t, al) & known
            srcs -= writes
            for dst in sorted(writes):
                for _ in (0,):
                    derivations.append({
                        "dst": dst,
                        "srcs": sorted(srcs),
                        "at": f"{rel}:{node.lineno}",
                        "via": f"{node.func.id}() defined at {rel}:{def_line}",
                    })

        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "reject":
            al = aliases_for(node)
            tests = enclosing_tests(node)
            names = set()
            for t in tests[:2]:  # innermost two guards; outer ones are broad context
                names |= _refs(t, al)
            names &= known
            if len(names) < 1:
                continue
            constraints.append({
                "params": sorted(names),
                "at": f"{rel}:{node.lineno}",
                "reason": _reject_message(node)[:300],
            })

        if isinstance(node, (ast.Assign, ast.AugAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            dsts = set()
            for t in targets:
                dsts |= _refs(t)
            dsts &= known
            if not dsts:
                continue
            al = aliases_for(node)
            srcs = _refs(node.value, al) & known
            # Guards above a derivation are part of how it is computed. Two levels:
            # the generator commonly puts the deciding condition on an outer `if`
            # and groups several forced assignments under it.
            for t in enclosing_tests(node)[:2]:
                srcs |= _refs(t, al) & known
            srcs -= dsts
            if not srcs:
                continue
            # An augmented assignment mutates the field rather than defining it.
            # Recording only its right-hand side would read as a definition --
            # `LoopIters //= MatrixInstK` (Solution.py:8804) would show as
            # "LoopIters = MatrixInstK", which is simply false. Keep the operator.
            op = "="
            if isinstance(node, ast.AugAssign):
                op = {
                    ast.Add: "+=", ast.Sub: "-=", ast.Mult: "*=", ast.Div: "/=",
                    ast.FloorDiv: "//=", ast.Mod: "%=", ast.Pow: "**=",
                    ast.BitOr: "|=", ast.BitAnd: "&=", ast.BitXor: "^=",
                    ast.LShift: "<<=", ast.RShift: ">>=",
                }.get(type(node.op), "op=")
            # Inline single-assignment locals so the recorded rule is
            # self-contained; purity is judged on the inlined form, since that
            # is what a replay would evaluate.
            ax = alias_exprs_for(node)
            value_inl = inline_aliases(node.value, ax)
            guards = enclosing_tests(node)[:1]
            guard_inl = inline_aliases(guards[0], ax) if guards else None
            try:
                expr = ast.unparse(value_inl)
            except Exception:  # pragma: no cover - very old Python
                expr = None
            try:
                guard = ast.unparse(guard_inl) if guard_inl is not None else None
            except Exception:  # pragma: no cover
                guard = None
            pure = isinstance(node, ast.Assign) and _is_pure(value_inl, known)
            guard_pure = guard_inl is not None and _is_pure(guard_inl, known)
            for dst in sorted(dsts):
                derivations.append({
                    "dst": dst,
                    "srcs": sorted(srcs),
                    "at": f"{rel}:{node.lineno}",
                    "expr": expr,
                    "op": op,
                    "guard": guard,
                    "guard_pure": guard_pure,
                    "line": node.lineno,
                    "pure": pure,
                })
    return constraints, derivations


def collect_derived_names(paths):
    """Names assigned as `state["X"]` in the generator but absent from validParameters.

    These are the derived solution fields: MacroTile0, LoopIters, LdsNumBytes,
    DirectToLdsA, _staggerStrideShift and so on. They appear in shipped logic YAMLs
    alongside the tunable knobs and are what most tunable knobs actually act
    through, so the graph needs them as nodes for a derivation chain to be
    traceable end to end.
    """
    names = set()
    for path in paths:
        if not path.is_file():
            continue
        tree = ast.parse(open(path).read(), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, (ast.Assign, ast.AugAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for t in targets:
                    names |= _refs(t)
    return names


def extract_codegen_refs(roots, known):
    """Where each parameter is read, at file and function granularity.

    Returns ``(refs, sites, cooc)``:
      refs  {param: {file}}                  -- which modules read it
      sites {param: {"path:line func"}}      -- which functions read it, navigable
      cooc  {(a, b): {"path:func"}}          -- functions reading both

    The spec asks for the codegen *files and functions* that read a parameter. The
    function granularity is what makes a codegen reference actionable: knowing
    DepthU is read in KernelWriter.py narrows nothing, since that module reads
    almost everything.
    """
    refs = defaultdict(set)
    sites = defaultdict(set)
    cooc = defaultdict(set)
    for root in roots:
        files = [root] if root.is_file() else sorted(root.rglob("*.py"))
        for path in files:
            if "Tests" in path.parts or path.name.startswith("test_"):
                continue
            rel = os.path.relpath(path, REPO)
            try:
                tree = ast.parse(open(path).read(), filename=str(path))
            except SyntaxError:  # pragma: no cover
                continue
            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                names = sorted(_refs(node) & known)
                for n in names:
                    refs[n].add(rel)
                    sites[n].add(f"{rel}:{node.lineno} {node.name}")
                key = f"{rel}:{node.name}"
                for i, a in enumerate(names):
                    for b in names[i + 1:]:
                        cooc[(a, b)].add(key)
    return refs, sites, cooc


# ------------------------------------------------------------------- empirical




# ---- schema 2: a stable id and an explicit confidence on every edge.
#
# Schema 2 adds exactly three edge fields and changes nothing else. The id is the
# one consumers derived locally from schema 1 (v1:{kind}:{src}->{dst}), so every
# reference minted against schema 1 still resolves. The confidence rates how
# directly the edge's own evidence shows that the two parameters are related; it
# is not a rating of how much the relation matters for performance.

PARAM_GRAPH_SCHEMA = 2
CONFIDENCE_LEVELS = ("high", "medium", "low", "unrated")
SCHEMA2_EDGE_FIELDS = ("id", "confidence", "confidence_basis")


def edge_id(edge):
    """The stable id of an edge: v1:{kind}:{src}->{dst} (undirected edges keep min->max)."""
    return f"v1:{edge['kind']}:{edge['src']}->{edge['dst']}"


def rate_edge(edge):
    """(confidence, confidence_basis) of one edge, from its kind and evidence only.

    derivation  high when every site is recorded and is a pure expression over
                solution fields (re-evaluable, see _is_pure); else medium.
    constraint  medium: a static reject site, but guard attribution can name a
                parameter the guard reads without deciding the outcome.
    codegen     low: two parameters read in the same kernel-generation function.
    empirical   low when class-conditioned NMI survives on at least one arch;
                unrated when every arch's pooled NMI weakens or is family
                structure once problem class is held fixed.
    The basis string starts with the rule tag, then the counts it was decided on.
    """
    kind, evidence, sites = edge["kind"], edge["evidence"], edge["weight"]
    if kind == "derivation":
        pure = sum(1 for ev in evidence if ev.get("pure"))
        if pure == sites:
            return "high", f"derivation-pure: all {sites} site(s) pure"
        return "medium", f"derivation-not-pure: {pure} of {sites} site(s) pure"
    if kind == "constraint":
        return "medium", f"constraint-static: {sites} reject site(s), guard attribution unverified"
    if kind == "codegen":
        (ev,) = evidence
        return "low", f"codegen-cooccurrence: {ev['count']} function(s)"
    if kind == "empirical":
        survives = sorted(ev["arch"] for ev in evidence if ev.get("verdict") == "survives")
        if survives:
            return "low", f"empirical-survives: {','.join(survives)}"
        verdicts = sorted({ev.get("verdict") or "unconditioned" for ev in evidence})
        return "unrated", f"empirical-no-survivor: {','.join(verdicts)}"
    raise ValueError(f"no confidence rule for edge kind {kind!r}")


def annotate_edges(edges):
    """Add the schema-2 fields to every edge in place. Refuses a duplicate id."""
    seen = set()
    for edge in edges:
        eid = edge_id(edge)
        if eid in seen:
            raise ValueError(f"duplicate edge id {eid}")
        seen.add(eid)
        edge["id"] = eid
        edge["confidence"], edge["confidence_basis"] = rate_edge(edge)
    return edges


# ----------------------------------------------------------------------- build


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tensilelite", type=Path, default=DEFAULT_TL)
    ap.add_argument("--stats", type=Path, default=DEFAULT_STATS)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--min-nmi", type=float, default=0.05)
    ap.add_argument("--min-n", type=int, default=500,
                    help="minimum solutions carrying both params for an empirical edge")
    ap.add_argument("--cond-nmi", type=Path,
                    default=DEFAULT_STATS / "pair_nmi_cond.json",
                    help="class-conditional NMI from logic_param_cond.py (optional)")
    ap.add_argument("--min-codegen", type=int, default=6,
                    help="minimum shared codegen functions for a codegen edge")
    args = ap.parse_args()

    tl = args.tensilelite
    valid = load_valid_parameters(tl)
    defaults = load_defaults(tl)
    tunable = set(valid) | set(defaults)
    solution_files = [tl / "SolutionStructs/Solution.py", tl / "SolutionStructs/Problem.py"]
    derived = collect_derived_names(solution_files) - tunable
    known = tunable | derived
    print(f"{len(valid)} validParameters entries, {len(defaults)} defaults, "
          f"{len(derived)} derived-only fields", file=sys.stderr)

    # Constraints and derivations: the generator's own validity logic.
    constraints, derivations = [], []
    for path in solution_files:
        if path.is_file():
            c, d = extract_constraints_and_derivations(path, known)
            constraints += c
            derivations += d
    print(f"{len(constraints)} reject sites, {len(derivations)} derivation sites",
          file=sys.stderr)

    codegen_roots = [tl / "KernelWriter.py", tl / "KernelWriterAssembly.py",
                     tl / "Components", tl / "SolutionStructs"]
    codegen_roots = [p for p in codegen_roots if p.exists()]
    codegen_refs, codegen_sites, codegen_cooc = extract_codegen_refs(codegen_roots, known)
    print(f"codegen refs for {len(codegen_refs)} params "
          f"({sum(len(v) for v in codegen_sites.values())} function sites), "
          f"{len(codegen_cooc)} pairs", file=sys.stderr)

    stats = {}
    if args.stats.is_dir():
        for path in sorted(args.stats.glob("*_params.json")):
            with open(path) as fh:
                d = json.load(fh)
            stats[d["arch"]] = d
    print(f"shipped stats for {len(stats)} archs", file=sys.stderr)

    # Assignment sites per derived field, carrying the symbolic right-hand side.
    sites = defaultdict(list)
    for d in derivations:
        if not d.get("expr") or d.get("via"):
            continue
        sites[d["dst"]].append({
            "at": d["at"], "expr": d["expr"], "op": d.get("op", "="),
            "guard": d["guard"], "guard_pure": d.get("guard_pure", False),
            "pure": d["pure"], "srcs": d["srcs"],
            "_line": d.get("line", 0),
        })

    # Source order matters: a field's value is the last applicable assignment,
    # so the sites have to be replayed in the order the generator runs them.
    # ast.walk yields breadth-first, not by line.
    for lst in sites.values():
        lst.sort(key=lambda x: (x["at"].rsplit(":", 1)[0], x["_line"]))
        for x in lst:
            x.pop("_line", None)

    # Spec task 1 lists derived-from / derives and the rejection rules as
    # per-parameter attributes. They are all recoverable from the edge list, but a
    # node that cannot answer "what rejects me and why" without a join is not
    # really an inventory entry, so they are denormalised onto the node too.
    derived_from = defaultdict(set)
    derives = defaultdict(set)
    for d in derivations:
        for src in d["srcs"]:
            derived_from[d["dst"]].add(src)
            derives[src].add(d["dst"])

    rejections = defaultdict(dict)
    for c in constraints:
        for param in c["params"]:
            # Dedupe on (site, reason): one reject() can name several parameters
            # and the same guard can appear under more than one of them.
            rejections[param][(c["at"], c["reason"])] = None

    # ---- nodes
    nodes = {}
    for name in sorted(known):
        info = valid.get(name, {})
        d = defaults.get(name, {})
        shipped = {}
        for arch, s in stats.items():
            p = s["params"].get(name)
            if not p:
                continue
            shipped[arch] = {
                "n": p["n"],
                "distinct": p["distinct"],
                "entropy_bits": p["entropy_bits"],
                "mode": p["mode"],
                "mode_frac": p["mode_frac"],
                "explicit_frac": p["explicit_frac"],
                "top": dict(sorted(p["values"].items(), key=lambda kv: -kv[1])[:8]),
            }
        nodes[name] = {
            "id": name,
            # tunable: a knob a tuning config may set (it is in validParameters
            # and/or defaultBenchmarkCommonParameters).
            # derived: computed by the generator from other fields; it appears in
            # shipped logic but a config cannot set it directly.
            "kind": "tunable" if name in tunable else "derived",
            "subsystem": subsystem_of(name),
            "default": d.get("default"),
            "default_at": d.get("default_at"),
            "values": info.get("values"),
            "defined_at": info.get("defined_at"),
            "codegen_refs": sorted(codegen_refs.get(name, [])),
            # Capped: a handful of parameters are read in hundreds of functions and
            # the tail adds size without adding navigability.
            "codegen_functions": sorted(codegen_sites.get(name, []))[:60],
            "n_codegen_functions": len(codegen_sites.get(name, [])),
            "shipped": shipped,
        }
        df = sorted(derived_from.get(name, ()))
        dv = sorted(derives.get(name, ()))
        if df:
            nodes[name]["derived_from"] = df
        if dv:
            nodes[name]["derives"] = dv
        rej = sorted(rejections.get(name, {}))
        if rej:
            nodes[name]["rejection_rules"] = [
                {"at": at, "reason": reason} for at, reason in rej[:40]
            ]
            nodes[name]["n_rejection_rules"] = len(rej)
        if name in NODE_NOTES:
            nodes[name]["note"] = NODE_NOTES[name]
        mine = sites.get(name, [])
        if mine:
            # Cap: a few fields are assigned in dozens of places and the long
            # tail is all narrow special cases.
            nodes[name]["derivation_sites"] = mine[:40]
            nodes[name]["n_derivation_sites"] = len(mine)
            # The first arithmetic site, preferring an unguarded one. A guarded
            # site is still evaluable -- the guard says when it applies -- so it
            # is kept, with the guard alongside rather than dropped.
            pure_sites = [x for x in mine if x["pure"] and x.get("op", "=") == "="]
            chosen = next((x for x in pure_sites if not x["guard"]),
                          pure_sites[0] if pure_sites else None)
            if chosen:
                nodes[name]["pure_formula"] = {
                    "expr": chosen["expr"], "guard": chosen["guard"],
                    "at": chosen["at"],
                    "exclusive": len(pure_sites) == len(mine) == 1,
                }

    # ---- edges
    # Edge order is part of the committed artifact, so nothing below may iterate a
    # set directly: Python randomizes string hashing per process, which silently
    # made param-graph.json differ between runs of the same code.
    edges = []
    seen = {}

    def add(src, dst, kind, evidence, directed):
        key = (src, dst, kind) if directed else (min(src, dst), max(src, dst), kind)
        if key in seen:
            e = seen[key]
            if len(e["evidence"]) < 12:
                e["evidence"].append(evidence)
            e["weight"] += 1
            return
        e = {"src": key[0], "dst": key[1], "kind": kind, "directed": directed,
             "weight": 1, "evidence": [evidence]}
        seen[key] = e
        edges.append(e)

    for c in constraints:
        ps = c["params"]
        ev = {"at": c["at"], "reason": c["reason"]}
        if len(ps) == 1:
            # A self-constraint: the parameter's own value is rejected here.
            add(ps[0], ps[0], "constraint", ev, False)
            continue
        for i, a in enumerate(ps):
            for b in ps[i + 1:]:
                add(a, b, "constraint", ev, False)

    for d in derivations:
        for s in d["srcs"]:
            ev = {"at": d["at"]}
            if d.get("via"):
                ev["via"] = d["via"]
            if d.get("expr"):
                ev["expr"] = d["expr"][:200]
                if d.get("pure"):
                    ev["pure"] = True
            add(s, d["dst"], "derivation", ev, True)

    for (a, b), funcs in sorted(codegen_cooc.items()):
        if len(funcs) < args.min_codegen:
            continue
        add(a, b, "codegen", {"functions": sorted(funcs)[:6], "count": len(funcs)}, False)

    cond = {}
    if args.cond_nmi and args.cond_nmi.is_file():
        with open(args.cond_nmi) as fh:
            cond = json.load(fh)
        print(f"conditional NMI for {len(cond)} archs", file=sys.stderr)

    for arch, s in sorted(stats.items()):
        for pair, res in sorted(s.get("pair_nmi", {}).items()):
            a, b = pair.split("|", 1)
            # A pair measured over a handful of solutions reports NMI 1.0 simply
            # because those solutions are one tuning family. The floor drops that.
            if res["nmi"] < args.min_nmi or res["n"] < args.min_n:
                continue
            ev = {"arch": arch, "nmi": res["nmi"], "n": res["n"]}
            c = cond.get(arch, {}).get(pair) or cond.get(arch, {}).get(f"{b}|{a}")
            if c:
                ev["nmi_cond"] = c["nmi_cond"]
                ev["classes"] = c["classes"]
                # A pair that loses most of its NMI once problem class is held
                # fixed was never an interaction; it was two knobs that each
                # track the data type.
                ev["verdict"] = ("family-structure" if c["delta"] < -0.15
                                 else "weakened" if c["delta"] < -0.05
                                 else "survives")
            add(a, b, "empirical", ev, False)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    annotate_edges(edges)
    kinds = Counter(e["kind"] for e in edges)
    graph = {
        "schema": PARAM_GRAPH_SCHEMA,
        "generated_by": "polymorphic-tensile/tools/param_graph_build.py",
        "sources": {
            "validParameters": os.path.relpath(tl / "Common/ValidParameters.py", REPO),
            "defaults": os.path.relpath(tl / "Common/GlobalParameters.py", REPO),
            "constraints_and_derivations": os.path.relpath(
                tl / "SolutionStructs/Solution.py", REPO),
            "codegen": [os.path.relpath(p, REPO) for p in codegen_roots],
            "shipped_stats": sorted(stats),
        },
        "thresholds": {"min_nmi": args.min_nmi, "min_codegen": args.min_codegen,
                       "min_n": args.min_n},
        "caveats": {
            "empirical": (
                "NMI is measured over all shipped solutions of an arch pooled together, "
                "across every problem type and data type. Two parameters can show high NMI "
                "only because each is set differently per data type or per logic file, with "
                "no direct interaction. Where present, nmi_cond measures the same thing "
                "within problem classes and is the figure to trust; a 'family-structure' "
                "verdict means the pooled number was an artefact. Treat an empirical edge "
                "as a lead to check against the constraint/derivation/codegen evidence, "
                "never as a causal claim."
            ),
            "constraint_derivation": (
                "Extracted statically from Solution.py. Guards are attributed from the two "
                "innermost enclosing `if` tests and from single-assignment local aliases, so "
                "an edge can name a parameter that the guard reads but that does not decide "
                "the outcome. Every edge carries the path:line to check."
            ),
        },
        "counts": {"nodes": len(nodes), "edges": len(edges), **kinds},
        "nodes": nodes,
        "edges": edges,
    }
    with open(args.out, "w") as fh:
        json.dump(graph, fh, indent=1, sort_keys=True)
    print(f"wrote {args.out}: {len(nodes)} nodes, {len(edges)} edges {dict(kinds)}",
          file=sys.stderr)


if __name__ == "__main__":
    main()
