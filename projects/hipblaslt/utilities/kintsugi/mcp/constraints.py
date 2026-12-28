# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Resolve a zero-shot request against the labels and domains the driver can build."""

from ..advisor import models, problem_words, spec
from ..advisor.zeroshot import always_on, coverage, driver, oracle, shapes

# A ProblemType field is a constraint on a generated label. A probe or an optional
# post-selection attachment alone cannot satisfy it.
PROBLEM_FIELDS = {
    **problem_words.SPEC_FLAGS,
    **problem_words.PROBLEM_FLAGS,
    **problem_words.MX_PARAMS,
    "scale_ab_mode": "UseScaleAB",
    "bias_source": "BiasSrc",
    "activation_type": "ActivationType",
}
UNUSED = {
    "max_kernels": "the certificate sets the kernel count, with no kernel cap",
    "target_efficiency": "the certificate has fixed regret targets",
    "time_budget_s": "synthesis has no caller time budget",
    "basis": "the certificate compares against synthesized kernels",
    "backend": "the build uses its own runtime scoring model",
    "compute_units": "the device profile supplies the CU count",
    "hardware": "the build uses the target's device profile",
    "problems": "the sampler chooses its own M, N, K and batch sizes",
    **dict.fromkeys(
        problem_words.TYPE_KEYS, "a type needs a value in a_type, b_type, d_type or compute_type"
    ),
}
NO_FORMS = "the driver builds no variant. A coverage probe does not generate a library"


def _defaults():
    try:
        from tensilelite.SolutionStructs.Problem import _defaultProblemType
    except ImportError:
        return None
    return _defaultProblemType


def _sentence(text):
    return text[:1].upper() + text[1:]


def _fixed_batch():
    """The count a sampler without a batch axis gives every shape, if it draws only one."""
    try:
        counts = {shape["batch"] for shape in shapes.sobol(8, 0)}
    except (AttributeError, KeyError, TypeError, ValueError):
        return None
    return counts.pop() if len(counts) == 1 else None


def _batch_reason(arch, label, batch):
    domain = getattr(shapes, "domain", None)
    try:
        box = domain(arch, label)["box"] if domain else getattr(shapes, "BOX", {})
        if "batch" not in box:
            fixed = _fixed_batch()
            if fixed is None:
                return "the shape sampler has no batch axis"
            if batch != fixed:
                return f"the shape sampler has no batch axis and draws batch {fixed} only"
            return None
        low, high = box["batch"]
        if not low <= batch <= high:
            return f"the sampled batch range is {low} through {high}"
    except (KeyError, TypeError, ValueError, RuntimeError, ImportError, OSError) as error:
        return f"the sampler cannot report a batch range for {label} ({error})"
    return None


def _label_fields(row):
    if "fields" in row:
        return row["fields"]
    try:
        return coverage.fields(row["type"])
    except (KeyError, ValueError, ImportError):
        return {}


def _match_type(row, fields, resolved, problem):
    # A converted label has storage types distinct from its typed-GEMM (MAC) key.
    key = row.get("key")
    if key:
        a, b, d, compute = key[:4]
        base = dict(DataType=a, DataTypeB=b, DestDataType=d, ComputeDataType=compute)
        if key[4:] == ["X"]:
            base["F32XdlMathOp"] = "x"
        fields = {**base, **fields}
    actual = models.Types.of(fields)
    return (
        (resolved.a is None or (actual.a, actual.b) == (resolved.a, resolved.b))
        and (problem.d is None or actual.d == resolved.d)
        and (problem.compute is None or actual.compute == resolved.compute)
    )


def _match_layout(layout, problem):
    return all(
        flag is None or op == ("T" if flag else "N")
        for flag, op in zip((problem.trans_a, problem.trans_b), layout)
    )


def _match_problem(fields, filters):
    if not fields:
        return False
    defaults = _defaults()
    if defaults is None:
        # A negative requirement needs evidence about omitted fields too.
        if False in filters.values():
            return False
        defaults = {}
    for name, requested in filters.items():
        key = PROBLEM_FIELDS.get(name, name)
        declared = {**defaults, **fields} if requested is False else fields
        if name == "mx":
            value = any(declared.get(f"MXBlock{side}") for side in "AB")
        elif name == "swizzle":
            value = any(declared.get(f"SwizzleTensor{side}") for side in "AB")
        else:
            value = declared.get(key)
        if name == key and requested is True and value == defaults.get(key):
            # A bare ProblemType key asks for more than TensileLite's default.
            return False
        if name in ("bias_source", "activation_type") and isinstance(value, str):
            value = value.lower()
        if isinstance(requested, bool):
            value = bool(value)
        if requested != value:
            return False
    return True


def _problem_reason(filters, settings):
    keys = {PROBLEM_FIELDS.get(name, name) for name in filters}
    patterns = [name for name, fields in always_on.PATTERNS.items() if keys.intersection(fields)]
    optional = [name for name in patterns if name in settings.post_selection]
    if optional:
        return f"always_on post_selection {', '.join(optional)} can attach or refuse these fields"
    if not settings.post_selection and keys.intersection(oracle.EPILOGUE):
        return "The generator can refuse the default epilogue, so the build cannot guarantee this setting"
    return None


class Selection:
    """Consume the stated fields once for both parse and build. Unhandled fields are questions."""

    def __init__(self, request, stated, settings):
        self.request = request
        self.stated = stated
        self.settings = settings
        self.variants = None
        self.questions = []
        pending = dict(stated)
        # The MCP has already parsed the description and chosen the CPU library path.
        for key in ("description", "arch", "mode", "no_gpu", "all_types", "always_on"):
            pending.pop(key, None)
        self.filters = pending.copy()
        # Named variants add libraries to the selected types. They do not filter the types.
        self.named = None
        if "variants" in pending:
            normalize = getattr(coverage, "form_selection", None)
            if normalize and getattr(coverage, "FORMS_BUILT", False):
                self.named = normalize(pending.pop("variants"))
            else:
                self.questions.append(f"Build without variants? {_sentence(NO_FORMS)}.")
                del pending["variants"]
        self.architecture = request.all_types and not pending
        self.types = {name: pending.pop(name) for name in spec.TYPE_FIELDS if name in pending}
        self.layout = {
            name: pending.pop(name)
            for name in ("transpose", "trans_a", "trans_b")
            if name in pending
        }
        self.batch = pending.pop("batch", None)
        self.problem = {
            name: pending.pop(name)
            for name in (*PROBLEM_FIELDS, "mx", "swizzle", *problem_words.WORDS)
            if name in pending and name not in problem_words.TYPE_KEYS
        }
        for name in sorted(pending):
            reason = UNUSED.get(name, "the driver has no selector for this field")
            self.questions.append(f"Build without {name}? In zero-shot mode {reason}.")
        if self.batch is not None and not getattr(shapes, "domain", None):
            reason = _batch_reason(request.arch, None, self.batch)
            if reason:
                self.questions.append(f"Build without batch={self.batch}? {_sentence(reason)}.")
        reason = _problem_reason(
            {k: v for k, v in self.problem.items() if v is False or settings.post_selection},
            settings,
        )
        if reason:
            self.questions.append(f"Build without {', '.join(self.problem)}? {reason}.")

    def _catalog(self, served):
        """The forms the driver builds for these labels, or None without a generation path."""
        buildable = getattr(coverage, "buildable", None)
        if not buildable or not getattr(coverage, "FORMS_BUILT", False) or not served:
            return None
        return buildable(self.request.arch, types=sorted(row["type"] for row in served))

    def _matching_forms(self, served, fields):
        """Form names by base label. A probe without a generation path is insufficient."""
        if all(value is False for value in self.problem.values()):
            return {}
        catalog = self._catalog(served)
        if catalog is None:
            return {}
        by_label = {row["type"]: row for row in served}
        resolved = self.request.spec.resolved(self.request.arch)
        matches = {}
        for group in catalog["classes"].values():
            for name, form in group["forms"].items():
                # A single form must satisfy all fields together.
                if not _match_problem(form["fields"], self.problem):
                    continue
                for label, layouts in form["types"].items():
                    if label not in by_label or not layouts:
                        continue
                    if not all(_match_layout(layout, self.request.spec) for layout in layouts):
                        continue
                    actual = {**fields[label], **form["fields"]}
                    if _match_type(by_label[label], actual, resolved, self.request.spec):
                        matches.setdefault(label, set()).add(name)
        return matches

    def _named_reason(self, served):
        """Why a named class or form adds no library to the selected types (None: each does)."""
        catalog = self._catalog(served)
        if catalog is None:
            return NO_FORMS
        classes = catalog["classes"]
        forms = {name: cls for cls, group in classes.items() for name in group["forms"]}
        if self.named["all"]:
            return None if forms else "no variant has a kernel for the selected types"
        for name in (*self.named["classes"], *self.named["forms"]):
            if name not in classes and name not in forms:
                found = catalog.get("not_buildable", {})
                found = found.get(name) or next((g[name] for g in found.values() if name in g), {})
                why = "; ".join(sorted({str(v["reason"]) for v in _leaves(found)}))
                return f"{name} has no kernel for the selected types" + (f" ({why})" if why else "")
        return None

    def resolve(self):
        request = self.request
        served, excluded = driver.served_types(request.arch)
        forms = {}
        if self.types or self.problem:
            fields = {r["type"]: _label_fields(r) for r in (*served, *excluded)}
        if self.types:
            resolved = request.spec.resolved(request.arch)

            def matches_type(row):
                return _match_type(row, fields[row["type"]], resolved, request.spec)

            served = list(filter(matches_type, served))
            excluded = list(filter(matches_type, excluded))
        if self.problem:
            try:
                forms = self._matching_forms(served, fields)
            except (KeyError, ValueError, RuntimeError, ImportError) as error:
                return self._excluded(f"the build cannot list its variants ({error})")
            served = [
                r
                for r in served
                if r["type"] in forms or _match_problem(fields[r["type"]], self.problem)
            ]
            if not served:
                return self._excluded(
                    _problem_reason(self.problem, self.settings)
                    or "no matching variant is built. A coverage probe does not generate a library"
                )
        if self.batch is not None:
            kept = []
            for row in served:
                reason = _batch_reason(request.arch, row["type"], self.batch)
                if reason:
                    excluded.append(dict(row, status="excluded", reason=reason))
                else:
                    kept.append(row)
            served = kept
        if self.layout:
            kept = []
            for row in served:
                matches = [
                    _match_layout(layout, request.spec)
                    for layout, verdict in row["layouts"].items()
                    if verdict["status"] == "served"
                ]
                if any(matches):
                    if not all(matches):
                        return self._excluded(
                            "the driver builds every served layout of a type. "
                            f"{row['type']} would include other layouts"
                        )
                    kept.append(row)
            if not kept:
                return self._excluded("no matching layout is served by the requested types")
            served = kept
        if not served and not excluded:
            return self._excluded("no matching row of TensileLite's typed-GEMM table")
        names = {name for row in served for name in forms.get(row["type"], ())}
        everything = False
        if self.named and served:
            try:
                reason = self._named_reason(served)
            except (KeyError, ValueError, RuntimeError, ImportError) as error:
                reason = f"the build cannot list its variants ({error})"
            if reason:
                return self._excluded(reason)
            names.update(self.named["classes"], self.named["forms"])
            everything = self.named["all"]
        if names or everything:
            # The driver's own normal form, as it records it in the scope.
            normalize = getattr(coverage, "form_selection", lambda value: value)
            self.variants = normalize("all" if everything else sorted(names))
        return served, excluded

    def _excluded(self, reason):
        return [], [{"type": "request", "status": "excluded", "reason": reason}]

    def labels(self, served):
        return None if self.architecture else sorted(row["type"] for row in served)


def _leaves(value):
    """The status records of one class or form in ``buildable(...)["not_buildable"]``."""
    if isinstance(value, dict) and "reason" in value:
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _leaves(item)
