# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Resolve a zero-shot request against the labels and domains the driver can build."""

from ..advisor import problem_words, spec
from ..advisor.zeroshot import always_on, coverage, driver, oracle, shapes

# A ProblemType field is a constraint on a generated label. A probe or an optional
# post-selection attachment alone cannot satisfy it.
PROBLEM_FIELDS = {
    **problem_words.SPEC_FLAGS,
    **problem_words.PROBLEM_FLAGS,
    **problem_words.MX_PARAMS,
    "scale_ab_mode": "UseScaleAB",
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
    "activation_type": "activation is a runtime choice",
    "bias_source": "the build has no selector for a bias source",
}


def _batch_reason(arch, label, batch):
    domain = getattr(shapes, "domain", None)
    try:
        box = domain(arch, label)["box"] if domain else getattr(shapes, "BOX", {})
        if "batch" not in box:
            return "the shape sampler has no batch axis"
        low, high = box["batch"]
        if not low <= batch <= high:
            return f"the sampled batch range is {low} through {high}"
    except (KeyError, TypeError, ValueError, RuntimeError, ImportError, OSError) as error:
        return f"the sampler cannot report a batch range for {label} ({error})"
    return None


def _match_type(row, resolved, problem):
    key = row.get("key") or coverage.candidates().get(row["type"], {}).get("key")
    if not key:
        return False
    a, b, d, compute = key[:4]
    if resolved.a:
        if ("X" in (resolved.a, resolved.b)) != (key[4:] == ["X"]):
            return False
        if [a, b] != ["S" if t == "X" else t for t in (resolved.a, resolved.b)]:
            return False
    return (problem.d is None or resolved.d == d) and (
        problem.compute is None or resolved.compute == compute
    )


def _match_layout(layout, problem):
    return all(
        flag is None or op == ("T" if flag else "N")
        for flag, op in zip((problem.trans_a, problem.trans_b), layout)
    )


def _match_problem(row, filters, variants):
    label = row["type"]
    fields = variants.get(label) or row.get("fields")
    if fields is None:
        try:
            fields = coverage.fields(label)
        except (KeyError, ImportError):
            return False
    if False in filters.values():
        # A negative requirement needs evidence about omitted fields too.
        try:
            from tensilelite.SolutionStructs.Problem import _defaultProblemType
        except ImportError:
            return False
        fields = {**_defaultProblemType, **fields}
    for name, requested in filters.items():
        if name == "mx":
            value = any(fields.get(f"MXBlock{side}") for side in "AB")
        elif name == "swizzle":
            value = any(fields.get(f"SwizzleTensor{side}") for side in "AB")
        else:
            value = fields.get(PROBLEM_FIELDS[name])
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
        pending = dict(stated)
        # The MCP has already parsed the description and chosen the CPU library path.
        for key in ("description", "arch", "mode", "no_gpu", "all_types", "always_on"):
            pending.pop(key, None)
        self.architecture = request.all_types and not pending
        self.filters = pending.copy()
        self.types = {name: pending.pop(name) for name in spec.TYPE_FIELDS if name in pending}
        self.layout = {
            name: pending.pop(name)
            for name in ("transpose", "trans_a", "trans_b")
            if name in pending
        }
        self.batch = pending.pop("batch", None)
        self.problem = {
            name: pending.pop(name)
            for name in (*PROBLEM_FIELDS, "mx", "swizzle")
            if name in pending
        }
        self.questions = []
        for name in sorted(pending):
            reason = UNUSED.get(name, "the driver has no selector for this field")
            self.questions.append(f"Build without {name}? In zero-shot mode {reason}.")
        if self.batch is not None and not getattr(shapes, "domain", None):
            reason = _batch_reason(request.arch, None, self.batch)
            if reason:
                self.questions.append(f"Build without batch={self.batch}? {reason.capitalize()}.")
        reason = _problem_reason(self.problem, settings)
        if reason:
            self.questions.append(f"Build without {', '.join(self.problem)}? {reason}.")

    def resolve(self):
        request = self.request
        served, excluded = driver.served_types(request.arch)
        if self.types:
            resolved = request.spec.resolved(request.arch)
            served = [r for r in served if _match_type(r, resolved, request.spec)]
            excluded = [r for r in excluded if _match_type(r, resolved, request.spec)]
        if self.problem:
            # Only labels the driver serves can satisfy a variant. The variant_rows probe
            # includes legal kernels for which the driver has no generation path.
            describe = getattr(coverage, "buildable_variants", None)
            variants = describe(request.arch) if describe else {}
            served = [r for r in served if _match_problem(r, self.problem, variants)]
            if not served:
                return self._excluded(
                    "no matching variant is built. A coverage probe does not generate a library"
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
        return served, excluded

    def _excluded(self, reason):
        return [], [{"type": "request", "status": "excluded", "reason": reason}]

    def labels(self, served):
        return None if self.architecture else sorted(row["type"] for row in served)
