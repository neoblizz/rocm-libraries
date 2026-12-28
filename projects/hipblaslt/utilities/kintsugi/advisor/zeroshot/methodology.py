# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The GPU evaluation methodology of a frozen zero-shot job: the default Kintsugi ships, how a
caller changes it, and how its commands are rendered. Nothing here runs a GPU, reads a dataset
or tests a kernel's output.

A methodology (``kintsugi.eval-methodology/2``) holds command templates (``steps``) and named
``settings``. Every entry names a ``source`` and a ``status``: documented, owner-instruction,
inferred, or override (set by an override that gave no source). The default is
``default_methodology.json`` beside this module: the product team's hipblaslt-bench recipe, one
copy for every architecture. What depends on the architecture or the problem (the bench's
names of a problem's types, the iteration count of a case) is derived when a plan is rendered,
and recorded there.

``resolve`` layers a server's and a call's choices over the default: a complete replacement,
or overrides merged entry by entry (JSON merge patch: objects merge, ``null`` removes, any
other value replaces). An override that names an unknown step, setting or field is refused,
and the merged document is checked like any other (``check``). The result records the
effective document, where it comes from and every value an override changed.

``SETTINGS`` and ``STEPS`` are registries. A new setting is one entry there and one in the
default; neither the merge nor the record names a setting.
"""

from __future__ import annotations

import functools
import hashlib
import json
import math
import re
import string
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable

SCHEMA = "kintsugi.eval-methodology/2"
OVERRIDE = "override"
STATUSES = ("documented", "owner-instruction", "inferred", OVERRIDE)
DEFAULT_FILE = Path(__file__).with_name("default_methodology.json")
HEADER = ("schema", "name", "version", "description")
PROVENANCE = ("source", "status", "note")
FIELDS = {
    "steps": ("command", "bench", *PROVENANCE),
    "settings": ("value", "flag", *PROVENANCE),
}
CONTENT = {"steps": "command", "settings": "value"}  # what an entry of a section must hold
TYPE_NAMES = ("a_type", "b_type", "c_type", "d_type", "compute_type")
# Placeholders a timing case gives a template, besides those of the settings.
CASE = (
    "m",
    "n",
    "k",
    "batch",
    "type",
    "layout",
    "trans_a",
    "trans_b",
    "library_dir",
    "side",
    "output",
)
FREE = {"library_dir", "output"}  # the ones with a value outside a timing case
TYPE_FIELDS = ({"type"}, set(TYPE_NAMES))
LAYOUT_FIELDS = ({"layout"}, {"trans_a", "trans_b"})


class EvaluationError(RuntimeError):
    """A methodology, a plan or a results ingest that is refused."""


def _sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def canonical(document):
    """sha256 of a JSON document, whatever the order of its keys."""
    return _sha(json.dumps(document, sort_keys=True))


def _same(a, b):
    # JSON equality: true is not 1.
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def _fields(template):
    try:
        return {name for _, name, _, _ in string.Formatter().parse(template) if name}
    except ValueError as error:
        raise EvaluationError(f"malformed template {template!r}: {error}") from None


def _flags(template):
    text = re.sub(r"\{[^}]*\}", " ", template)
    return {token.split("=")[0] for token in text.split() if token.startswith("-")}


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _name(value):
    # One token: a value is rendered into a command and must not carry a flag of its own.
    return isinstance(value, str) and bool(re.fullmatch(r"[A-Za-z0-9_.]+", value))


def _count(value, minimum=0):
    return type(value) is int and value >= minimum


def _number(value, *, positive=False):
    if type(value) not in (int, float) or not math.isfinite(value):
        return False
    return value > 0 if positive else value >= 0


# --- settings --------------------------------------------------------------------------------


@dataclass(frozen=True)
class Step:
    """A command template: what it must bind, and whether it runs once per timing case."""

    binds: frozenset
    per_case: bool = True


@dataclass(frozen=True)
class Setting:
    """A named setting. ``problem(entry)`` says what is wrong with an entry, or None.
    ``placeholders`` are what it gives the timing command (None: its own name; empty: it only
    describes). ``render(entry, case, rendering)`` gives their values for one case; without
    it the value is rendered as it is, and a true or false one as its ``flag`` or nothing."""

    problem: Callable
    required: bool = True
    placeholders: tuple | None = None
    render: Callable | None = None
    per_case: bool = False  # recorded in every timing entry


def _value(valid, wanted):
    return lambda entry: None if valid(entry["value"]) else f"value must be {wanted}"


def _switch(entry):
    if type(entry["value"]) is not bool:
        return "value must be true or false"
    flag = entry.get("flag")
    if not isinstance(flag, str) or not re.fullmatch(r"--?[A-Za-z][\w-]*", flag):
        return "a switch names the one flag it renders when true (flag)"
    return None


RULE = {"target_ms", "overhead_us", "device"}
DEVICE = {"hbm_gbps", "peak_tflops"}  # the device limits the rule reads


def _limits(device):
    """Whether ``device`` holds only limits the iteration rule reads, each a positive number."""
    if not isinstance(device, dict) or not device or not set(device) <= DEVICE:
        return False
    peaks = device.get("peak_tflops", {"f16": 1})
    return (
        _number(device.get("hbm_gbps", 1), positive=True)
        and isinstance(peaks, dict)
        and bool(peaks)
        and all(_text(name) and _number(peak, positive=True) for name, peak in peaks.items())
    )


def _iterations(entry):
    value = entry["value"]
    if _count(value, 1):
        return None
    rule = (
        isinstance(value, dict)
        and {"target_ms", "overhead_us"} <= set(value) <= RULE
        and _number(value["target_ms"], positive=True)
        and _number(value["overhead_us"])
        and ("device" not in value or _limits(value["device"]))
    )
    if rule:
        return None
    return (
        "value must be a positive integer, or {target_ms, overhead_us} with an optional device "
        "{hbm_gbps, peak_tflops by type class}"
    )


def _warmup(entry):
    value = entry["value"]
    ratio = (
        isinstance(value, dict)
        and set(value) == {"iterations_divided_by"}
        and _count(value["iterations_divided_by"], 1)
    )
    if _count(value) or ratio:
        return None
    return "value must be a non-negative integer, or {iterations_divided_by: a positive integer}"


def _type_names(entry):
    value = entry["value"]
    tables = isinstance(value, dict) and set(value) == {"storage", "compute"}
    if tables and all(
        isinstance(table, dict) and table and all(_name(k) and _name(v) for k, v in table.items())
        for table in value.values()
    ):
        return None
    return "value must be {storage, compute}: the bench's name of each TensileLite type"


def _device(rule, rendering):
    """The device limits an iteration rule sizes with: the architecture's nominal ones, with
    the rule's own on top. Recorded in ``rendering.derived``."""
    if rendering.device is None:
        from .. import models

        given = rule.get("device") or {}
        try:
            nominal = models.hardware(rendering.arch)
        except ValueError:
            nominal = None
        hbm = given.get("hbm_gbps", nominal and nominal.hbm_gbps)
        # A rate given for one type class keeps the nominal rates of the others.
        peaks = {**(nominal.peak_tflops if nominal else {}), **given.get("peak_tflops", {})}
        if hbm is None or not peaks:
            raise EvaluationError(
                f"the iteration rule has no device limits for {rendering.arch}: give the rule a "
                "device with hbm_gbps and peak_tflops, or set iterations to a count"
            )
        if nominal is None:
            source = "given with the rule"
            device = models.Hardware(rendering.arch, rendering.arch, 0, 0.0, hbm, 0, peaks)
        else:
            source = f"{nominal.source} (advisor/models.py)"
            source += ", with the rule's device on top" if given else ""
            device = replace(nominal, hbm_gbps=hbm, peak_tflops=peaks)
        rendering.device = device
        rendering.derived["device"] = {
            "name": device.name,
            "hbm_gbps": hbm,
            "peak_tflops": peaks,
            "source": source,
            "use": "sizes the iteration count of each case; it is not a measurement",
        }
    return rendering.device


def _problem_type(label, what):
    """The ProblemType fields of a label; EvaluationError if TensileLite has no such type."""
    from . import coverage

    try:
        return coverage.fields(label)
    except KeyError:
        raise EvaluationError(
            f"{what} {label}: it is not a problem type of TensileLite's table"
        ) from None


def _render_iterations(entry, case, rendering):
    rule = entry["value"]
    if type(rule) is int:
        return {"iterations": rule}
    from .. import models

    device = _device(rule, rendering)
    fields = _problem_type(case["type"], "the iteration rule cannot size")
    try:
        types = models.Types.of(fields)
        problem = {name: case[name] for name in ("m", "n", "k", "batch")}
        # The roofline time of one launch plus the rule's overhead, in microseconds.
        each = models.ideal_us(problem, types, replace(device, launch_us=rule["overhead_us"]))
        return {"iterations": max(1, math.ceil(rule["target_ms"] * 1000 / each))}
    except KeyError:
        raise EvaluationError(
            f"the iteration rule cannot size {case['type']}: the device has no peak rate for "
            "its type class and no f16 rate to derive one from (add it to the rule's device, "
            "or set iterations to a count)"
        ) from None


def _render_warmup(entry, case, rendering):
    value = entry["value"]
    if type(value) is int:
        return {"warmup_iterations": value}
    return {"warmup_iterations": math.ceil(case["iterations"] / value["iterations_divided_by"])}


def _render_type_names(entry, case, rendering):
    label = case["type"]
    fields = _problem_type(label, "type_names cannot name")
    a, d = fields["DataType"], fields["DestDataType"]
    compute = "X" if fields.get("F32XdlMathOp") else fields["ComputeDataType"]
    wanted = {
        "a_type": ("storage", a),
        "b_type": ("storage", fields.get("DataTypeB", a)),
        "c_type": ("storage", d),
        "d_type": ("storage", d),
        "compute_type": ("compute", compute),
    }
    tables = entry["value"]
    missing = sorted(
        {f"{kind} type {char}" for kind, char in wanted.values() if char not in tables[kind]}
    )
    if missing:
        raise EvaluationError(
            f"type_names has no bench name for the {', '.join(missing)} of {label}: add it with "
            "an override of settings.type_names"
        )
    return {name: tables[kind][char] for name, (kind, char) in wanted.items()}


STEPS = {
    "timing": Step(frozenset({"m", "n", "k", "library_dir"})),
    "library_load_proof": Step(frozenset({"library_dir"}), per_case=False),
}
# In rendering order: a setting can read what an earlier one rendered for the case.
SETTINGS = {
    "initialization": Setting(_value(_name, "a name")),
    "rotating_buffer": Setting(_value(_count, "a non-negative integer (0: no rotation)")),
    "icache_flush": Setting(_switch),
    "gpu_timer": Setting(_switch, required=False),
    "iterations": Setting(_iterations, render=_render_iterations, per_case=True),
    "warmup_iterations": Setting(_warmup, render=_render_warmup, per_case=True),
    "type_names": Setting(
        _type_names, required=False, placeholders=TYPE_NAMES, render=_render_type_names
    ),
    "uid_capture": Setting(
        _value(lambda v: _text(v) or v is True, "true or a description of the capture"),
        placeholders=(),
    ),
    "aggregation": Setting(
        _value(lambda v: v == "geomean", '"geomean", the aggregate the results compute'),
        placeholders=(),
    ),
}
SECTIONS = {"steps": STEPS, "settings": SETTINGS}


def _placeholders(name):
    found = SETTINGS[name].placeholders
    return (name,) if found is None else found


# --- check -----------------------------------------------------------------------------------


def check(document, help_text=None):
    """``(steps, settings, validation)`` of a methodology; EvaluationError if it is incomplete,
    names something unknown or a step does not bind what it is about. ``validation`` is
    ``{"validated", "detail"}``: true only when a bench ``--help`` capture holds every flag of
    every bench step."""
    if not isinstance(document, dict) or document.get("schema") != SCHEMA:
        raise EvaluationError(f"the methodology must be a {SCHEMA} document")
    steps, settings = (document.get(section) or {} for section in ("steps", "settings"))
    if not isinstance(steps, dict) or not isinstance(settings, dict):
        raise EvaluationError("methodology refused: steps and settings must be objects")
    problems = []
    unknown = sorted(set(document) - set(HEADER) - set(SECTIONS))
    if unknown:
        problems.append(f"unknown fields {unknown}")
    for section, entries in (("steps", steps), ("settings", settings)):
        for name in sorted(set(entries) - set(SECTIONS[section])):
            problems.append(
                f"{section[:-1]} {name}: unknown; known: {', '.join(SECTIONS[section])}"
            )

    def declared(section, name, item):
        kind, needs = section[:-1], CONTENT[section]
        if not isinstance(item, dict):
            problems.append(f"{kind} {name}: missing")
            return False
        extra = sorted(set(item) - set(FIELDS[section]))
        if extra:
            problems.append(f"{kind} {name}: unknown fields {extra}")
        if item.get("status") not in STATUSES:
            problems.append(f"{kind} {name}: status must be one of {', '.join(STATUSES)}")
        if not _text(item.get("source")):
            problems.append(f"{kind} {name}: no source for its {item.get('status')} status")
        if "note" in item and not _text(item["note"]):
            problems.append(f"{kind} {name}: a note is text")
        if needs not in item or item[needs] in (None, "", []):
            problems.append(f"{kind} {name}: no {needs}")
            return False
        return True

    for name, setting in SETTINGS.items():
        entry = settings.get(name)
        if name not in settings and not setting.required:
            continue
        if not declared("settings", name, entry):
            continue
        if "flag" in entry and type(entry["value"]) is not bool:
            problems.append(f"setting {name}: only a true or false setting has a flag")
        found = setting.problem(entry)
        if found:
            problems.append(f"setting {name}: {found}")
    owner = {field: name for name in SETTINGS for field in _placeholders(name)}
    flags = {}
    for name, step in STEPS.items():
        entry = steps.get(name)
        if not declared("steps", name, entry):
            continue
        command = entry["command"]
        if not isinstance(command, str):
            problems.append(f"step {name}: the command must be text")
            continue
        if type(entry.get("bench", True)) is not bool:
            problems.append(f"step {name}: bench must be true or false")
        elif step.per_case and not entry.get("bench", True):
            # Its flags are what the --help capture validates.
            problems.append(f"step {name}: it is a bench command (bench cannot be false)")
        used = _fields(command)
        unknown = used - set(CASE) - set(owner)
        if unknown:
            problems.append(f"step {name}: unknown placeholders {sorted(unknown)}")
        if not step.per_case and used - unknown - FREE:
            problems.append(
                f"step {name}: placeholders with no value in this step "
                f"{sorted(used - unknown - FREE)}"
            )
        undeclared = sorted({owner[field] for field in used & set(owner)} - set(settings))
        if undeclared:
            problems.append(f"step {name}: placeholders of undeclared settings {undeclared}")
        unbound = sorted(step.binds - used)
        if step.per_case:
            for what, choices in (("type", TYPE_FIELDS), ("layout", LAYOUT_FIELDS)):
                if not any(choice <= used for choice in choices):
                    unbound.append(what)
            # A declared setting the command does not use would be a claim nothing executes.
            unbound += [
                setting
                for setting in SETTINGS
                if setting in settings
                and _placeholders(setting)
                and not used & set(_placeholders(setting))
            ]
        if unbound:
            problems.append(f"step {name}: the command does not bind {', '.join(unbound)}")
        if entry.get("bench", True) is not False:
            switches = {
                settings[owner[field]].get("flag")
                for field in used & set(owner)
                if isinstance(settings.get(owner[field]), dict)
            }
            flags[name] = _flags(command) | {flag for flag in switches if _text(flag)}
    if problems:
        raise EvaluationError("methodology refused: " + "; ".join(problems))
    if help_text is None or not help_text.strip():
        return steps, settings, {"validated": False, "detail": "no bench --help capture"}
    absent = sorted(
        flag
        for flag in set().union(*flags.values())
        if not re.search(rf"(?<![\w-]){re.escape(flag)}(?![\w-])", help_text)
    )
    if absent:
        raise EvaluationError(f"flags absent from the bench --help capture: {absent}")
    bare = [name for name in STEPS if name in flags and not flags[name]]
    if bare or not flags:
        detail = f"no flag to check in {', '.join(bare)}" if bare else "no bench step"
        return steps, settings, {"validated": False, "detail": detail}
    other = [name for name in STEPS if name not in flags]
    detail = "every flag is in the capture"
    if other:
        detail += f"; not a bench command: {', '.join(other)}"
    return steps, settings, {"validated": True, "detail": detail}


# --- the default and its overrides -----------------------------------------------------------


@functools.lru_cache(maxsize=1)
def _default_text():
    return DEFAULT_FILE.read_text()


def default():
    """A copy of the methodology Kintsugi ships."""
    return json.loads(_default_text())


def default_identity():
    """``{name, version, sha256}`` of the shipped default."""
    document = default()
    return {
        "name": document["name"],
        "version": document["version"],
        "sha256": canonical(document),
    }


def _without_nulls(value):
    if not isinstance(value, dict):
        return value
    return {key: _without_nulls(item) for key, item in value.items() if item is not None}


def _merge(base, patch, path, changes):
    """``base`` with ``patch`` merged in (JSON merge patch); every changed leaf is appended to
    ``changes`` as ``{path, from, to}`` (``from`` null: absent; ``to`` null: removed)."""
    merged = dict(base)
    for key, value in patch.items():
        where = f"{path}.{key}" if path else key
        if value is None:
            if key in merged:
                changes.append({"path": where, "from": merged.pop(key), "to": None})
        elif isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge(merged[key], value, where, changes)
        elif key not in merged or not _same(merged[key], value):
            changes.append({"path": where, "from": merged.get(key), "to": _without_nulls(value)})
            merged[key] = _without_nulls(value)
    return merged


def check_overrides(overrides):
    """EvaluationError unless ``overrides`` is a partial methodology of known steps, settings
    and fields. Its values are checked once merged (``check``)."""
    if not isinstance(overrides, dict):
        raise EvaluationError("overrides refused: give an object holding steps or settings")
    problems = []
    for section, entries in overrides.items():
        if section not in SECTIONS:
            problems.append(f"unknown section {section!r}; overrides hold {' and '.join(SECTIONS)}")
            continue
        if not isinstance(entries, dict):
            problems.append(f"{section} must be an object")
            continue
        kind = section[:-1]
        for name, entry in entries.items():
            if name not in SECTIONS[section]:
                problems.append(f"unknown {kind} {name!r}; known: {', '.join(SECTIONS[section])}")
            elif entry is not None and not isinstance(entry, dict):
                problems.append(f"{kind} {name} must be an object of fields, or null to remove it")
            elif entry:
                extra = sorted(set(entry) - set(FIELDS[section]))
                if extra:
                    problems.append(
                        f"{kind} {name}: unknown fields {extra}; an entry holds "
                        f"{', '.join(FIELDS[section])}"
                    )
    if problems:
        raise EvaluationError("overrides refused: " + "; ".join(problems))


def _apply(document, overrides, by):
    """``(document with the overrides merged in, changes)``."""
    check_overrides(overrides)
    changes = []
    merged = _merge(document, overrides, "", changes)
    for section, entries in overrides.items():
        for name, given in entries.items():
            entry = merged[section].get(name)
            if not isinstance(entry, dict) or not isinstance(given, dict):
                continue
            before = (document.get(section) or {}).get(name) or {}
            content = [field for field in FIELDS[section] if field not in PROVENANCE]
            if all(_same(before.get(field), entry.get(field)) for field in content):
                continue
            # A changed value no longer has the earlier source: say whose it is.
            if "status" not in given:
                entry["status"] = OVERRIDE
            if "source" not in given:
                entry["source"] = f"{by} override"
    return merged, [dict(change, by=by) for change in changes]


def select(methodology=None, overrides=None, server=None):
    """The layers ``resolve`` reads: a call's complete ``methodology`` or its ``overrides``,
    over the ``server``'s own (``{"methodology", "overrides"}``), over the default. A call's
    complete methodology replaces the server's layers too, and says so."""
    server = server or {}
    if methodology is not None and overrides is not None:
        raise EvaluationError("give a complete methodology or overrides of the default, not both")
    if methodology is not None:
        skipped = [f"server {name}" for name in ("methodology", "overrides") if server.get(name)]
        return {
            "base": {"by": "call", "document": methodology},
            "overrides": [],
            "not_applied": skipped,
        }
    base = server.get("methodology")
    given = (("server", server.get("overrides")), ("call", overrides))
    return {
        "base": None if base is None else {"by": "server", "document": base},
        "overrides": [{"by": by, "document": found} for by, found in given if found is not None],
        "not_applied": [],
    }


def resolve(layers=None):
    """The effective methodology of ``layers`` (``select``; none: the default) and where it
    comes from: ``{sha256, name, document, source, base, overrides, overridden, not_applied}``.
    ``overridden`` lists every leaf an override changed, with who changed it. The merged
    document is not checked here (``check``)."""
    layers = layers or select()
    base = layers.get("base")
    if base is None:
        document, origin = default(), dict(default_identity(), by="default")
        source = "built-in default"
    else:
        document = base["document"]
        check(document)  # a replacement is complete before anything is merged into it
        origin = {"by": base["by"], "sha256": canonical(document), "document": document}
        source = f"replacement ({base['by']})"
    overridden = []
    for layer in layers.get("overrides") or []:
        document, changes = _apply(document, layer["document"], layer["by"])
        overridden += changes
    return {
        "sha256": canonical(document),
        "name": document.get("name"),
        "document": document,
        "source": source + (" with overrides" if overridden else ""),
        "base": origin,
        "overrides": [
            dict(layer, sha256=canonical(layer["document"]))
            for layer in layers.get("overrides") or []
        ],
        "overridden": overridden,
        "not_applied": list(layers.get("not_applied") or []),
    }


def layers_of(record):
    """The layers a recorded methodology was resolved from, so ``resolve`` reproduces it.
    EvaluationError if it was resolved from another default than the one shipped here."""
    base = record["base"]
    if base["by"] == "default":
        shipped = default_identity()
        if any(base.get(key) != value for key, value in shipped.items()):
            raise EvaluationError(
                f"it was issued under default methodology version {base.get('version')} "
                f"({str(base.get('sha256'))[:12]}); this Kintsugi ships version "
                f"{shipped['version']} ({shipped['sha256'][:12]})"
            )
    return {
        "base": None if base["by"] == "default" else {k: base[k] for k in ("by", "document")},
        "overrides": [{k: layer[k] for k in ("by", "document")} for layer in record["overrides"]],
        "not_applied": record.get("not_applied") or [],
    }


def summary(record):
    """What a result and a tool reply repeat of a methodology record: the effective document,
    its source and what was overridden, without the layers it was resolved from."""
    kept = ("sha256", "name", "source", "overridden", "not_applied", "derived", "document")
    return {key: record[key] for key in kept if key in record}


# --- rendering -------------------------------------------------------------------------------


class Rendering:
    """The settings of a checked methodology rendered for the cases of one architecture.
    ``derived`` holds what was derived from the architecture, for the plan."""

    def __init__(self, document, arch):
        self.settings, self.arch = document["settings"], arch
        self.device = None
        self.derived = {"arch": arch}

    def case(self, label, layout, size):
        """``(values, per_case)`` of one timing case: every setting placeholder, and the
        values that differ from case to case."""
        case = {name: size[name] for name in ("m", "n", "k")}
        case.update(batch=size.get("batch", 1), type=label, layout=layout)
        values, per_case = {}, {}
        for name, setting in SETTINGS.items():
            entry = self.settings.get(name)
            if entry is None or not _placeholders(name):
                continue
            if setting.render:
                found = setting.render(entry, case, self)
            else:
                value = entry["value"]
                found = {name: (entry["flag"] if value else "") if type(value) is bool else value}
            values.update(found)
            case.update(found)
            if setting.per_case:
                per_case.update(found)
        return values, per_case
