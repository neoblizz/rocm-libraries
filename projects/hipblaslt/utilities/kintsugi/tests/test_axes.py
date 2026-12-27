# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The classification of TensileLite's ProblemType keys, the request forms and the header gate.

The tables that copy hipBLASLt's API are compared with its sources; the probes need
TensileLite's generator and the ROCm assembler. CPU only.
"""

import copy
import importlib
import re
from pathlib import Path

import pytest
from kintsugi.advisor.zeroshot import axes, coverage, driver, oracle

from . import zeroshot_fakes as fakes
from .advisor_cases import needs_generator
from .test_coverage import library, row, write_logic

ROOT = Path(__file__).resolve().parents[3]
F16, BF16, F8, F32C = "f16->f16/f32", "bf16->bf16/f32", "f8->bf16/f32", "f32c->f32c/f32c"

pytestmark = needs_generator


def source(name):
    return (ROOT / axes.SOURCES[name]).read_text()


def problem():
    return importlib.import_module("tensilelite.SolutionStructs.Problem")


def function(text, name):
    """The body of the C++ function whose definition starts with ``name``."""
    body = text[text.index(name) :]
    return body[: body.index("\n    }\n" if body.index("{") > body.index("\n") else "\n}\n")]


def cases(body):
    """``{returned expression: [case labels]}`` of a switch."""
    out, pending = {}, []
    for line in body.splitlines():
        found = re.match(r"\s*case (\w+):", line)
        if found:
            pending.append(found.group(1))
        returned = re.match(r"\s*return (.+);", line)
        if returned and pending:
            out.setdefault(returned.group(1), []).extend(pending)
            pending = []
    return out


# --- the classification ----------------------------------------------------------------------


def test_every_problem_type_key_is_classified_once():
    defaults = set(problem()._defaultProblemType)
    table = axes.classification()
    assert {key for key, axis in table.items() if not axis.config} == defaults
    # The config keys ProblemType reads beside its defaults are classified too.
    text = source("problem")
    init = text[
        text.index("class ProblemType(Mapping):") : text.index("def _checkIfSupportedGEMMType")
    ]
    read = set(re.findall(r'"(\w+)" in config', init)) | set(re.findall(r'config\["(\w+)"\]', init))
    read |= set(re.findall(r'config\.get\("(\w+)"', init))
    assert read - defaults == {key for key, axis in table.items() if axis.config}
    for axis in table.values():
        assert axis.kind in axes.KINDS and axis.match in axes.MATCHES and axis.reason
        assert (axis.kind == "delegated") == bool(axis.owner)
        assert not axis.pins or axis.kind == "enumerated"


def test_an_unclassified_key_stops_the_gate(tmp_path, monkeypatch):
    module, defaults = problem(), problem()._defaultProblemType
    logic = write_logic(tmp_path, "gfxX", F16, "NN")
    # A copy, so the generator's own table keeps its order for every other test.
    monkeypatch.setattr(module, "_defaultProblemType", {**defaults, "BrandNewKey": False})
    with pytest.raises(axes.Unclassified, match="BrandNewKey"):
        axes.classification()
    report = coverage.report("gfxX", [row(F16, "served")])
    assert not report["passes"] and not report["architecture_complete"]
    assert "BrandNewKey" in report["reasons"][0] and "BrandNewKey" in report["axes"]["unclassified"]
    assert "BrandNewKey" in coverage.artifact_problem("gfxX", F16, "NN", logic, tmp_path)
    # A key TensileLite drops is as unclassified as one it adds.
    dropped = {k: v for k, v in defaults.items() if k != "TileAwareSelection"}
    monkeypatch.setattr(module, "_defaultProblemType", dropped)
    with pytest.raises(axes.Unclassified, match="TileAwareSelection"):
        axes.classification()


def test_every_reason_has_evidence_that_holds():
    extra = axes.SWIZZLE_EVIDENCE + axes.IMPLIED_EVIDENCE
    texts = {}
    for owner, evidence in [(a.key, a.evidence) for a in axes.AXES.values()] + [("api", extra)]:
        assert evidence, f"{owner} has a reason without evidence"
        for path, text, present in evidence:
            assert path in axes.SOURCES.values(), (owner, path)
            texts.setdefault(path, (ROOT / path).read_text())
            assert (text in texts[path]) == present, (owner, path, text, present)
    # An exclusion rests on the absence of a request, not only on a predicate existing.
    for axis in axes.AXES.values():
        if axis.kind == "excluded":
            assert any(not present for _, _, present in axis.evidence), axis.key


def test_enumerated_domains_come_from_the_generator_and_the_api():
    module, alpha = problem(), importlib.import_module("tensilelite.Common.ScaleAlphaVec")
    for key, axis in axes.AXES.items():
        if axis.kind == "enumerated":
            values = axes.domain(key)
            assert len(values) >= 1 and set(axes.requests(key)) - set(values) <= {4}, key
            default = module._defaultProblemType.get(key)
            if isinstance(default, (bool, str)) and key not in ("DataTypeMXSA", "DataTypeMXSB"):
                assert default in values, key
    assert axes.domain("UseScaleAlphaVec") == tuple(alpha.VALID_SCALE_ALPHA_VEC_MODES)
    assert axes.domain("FusedA2A") == tuple(module.FUSED_A2A_MODES)
    assert axes.domain("Int4EncodingA") == tuple(module._INT4_ENCODING_CHAR)
    assert set(axes.domain("DataType")) == {t for r in module._validGEMMTypes for t in r[:2]}
    assert f"biasSrcList = {list(axes.domain('BiasSrc'))!r}".replace("'", '"') in source("problem")
    assert axes.domain("UseBias") == (0, 1, 2, 3)
    assert '"UseBias": 0,  # =1 support bias vector on M direction, =2' in source("problem")
    assert "=3 support bias vector on both M,N direction" in source("problem")
    assert axes.domain("F32XdlMathOp") == ("S", "X")
    assert 'self["F32XdlMathOp"] = DataType(DataTypeEnum.Float)' in source("problem")
    groups = ", ".join(str(g) for g in axes.INT4_GROUPS)
    assert f"g not in ({groups})" in source("contractions")
    # The least library value that admits each request: a device-scalar alpha needs mode 5.
    assert axes.library_values("UseScaleAlphaVec") == (0, 1, 5)
    assert axes.library_values("UseBias") == (0, 1)
    assert axes.serves("UseScaleAB", "Scalar", "") and not axes.serves("UseScaleAB", "", "Scalar")
    assert not axes.serves("UseScaleAB", "Vector", "Scalar")
    assert axes.serves("UseScaleAlphaVec", 5, 4) and not axes.serves("UseScaleAlphaVec", 1, 4)
    assert not axes.serves("OutputAmaxD", True, False)
    with pytest.raises(KeyError):
        axes.domain("UseBeta")


def test_api_tables_match_hipblaslt_sources():
    DataType = importlib.import_module("tensilelite.Common.DataType").DataType
    char = {DataType(r["char"]).toName(): r["char"] for r in DataType.properties}
    host, utility = source("host"), source("utility")
    storage = cases(function(source("type_map"), "hipDataType_to_tensile_type"))
    assert {char[e.split("::")[-1]] for e in storage if "None" not in e} == set(axes.API_STORAGE)
    fast = {}
    for index, name in enumerate(("roc2TensileComputeInputTypeA", "roc2TensileComputeInputTypeB")):
        body = function(host, f"        {name}(")
        for returned, labels in cases(body[: body.index("default:")]).items():
            for label in labels:
                mode = label.removeprefix("rocblaslt_compute_f32_fast_")
                fast.setdefault(mode, [None, None])[index] = char[returned.split("::")[-1]]
        narrow = re.findall(r"type[AB] == rocisa::DataType::(\w+)", body[body.rindex("if(type") :])
        assert {char[n] for n in narrow} == set(axes.API_NARROW)
        assert "if(typeA == rocisa::DataType::Int4)" in body
        assert "TensileLite::DataTypeInfo::Get(typeA).elementSize" in body
    assert {mode: tuple(pair) for mode, pair in fast.items()} == axes.API_FAST_COMPUTE
    scale = function(host, "inline void setTensileScaleAB(")
    assert set(re.findall(r'setUseScaleAB\("(\w*)"\)', scale)) == set(axes.API_SCALE_AB)
    # Epilogues: every enumerator, and what each of the five helpers says about it.
    names = re.findall(r"ROCBLASLT_EPILOGUE_(\w+)\s*=", source("types"))
    assert set(names) == set(axes.API_EPILOGUES)

    def enabled(function_name, text):
        body = function(text, f"inline bool {function_name}(")
        return {label.removeprefix("ROCBLASLT_EPILOGUE_") for label in cases(body).get("true", [])}

    flags = [enabled(f"is_{n}_enabled", utility) for n in ("act", "bias", "e", "grad")]
    sources = cases(function(host, "getBiasSrc(rocblaslt_epilogue epilogue)"))
    bias_source = {
        label.removeprefix("ROCBLASLT_EPILOGUE_"): returned.split("::")[-1]
        for returned, labels in sources.items()
        for label in labels
    }
    for name in names:
        expected = (*(name in flag for flag in flags), bias_source.get(name, "D"))
        assert axes.API_EPILOGUES[name] == expected, name
    assert (
        "setUseScaleAlphaVec(prob.deviceScalarAlpha ? TensileLite::ScaleAlphaVecDeviceScalarBit"
        in host
    )
    # The requests: no alpha vector, one along M (a flag), or the device-scalar bit.
    alpha = importlib.import_module("tensilelite.Common.ScaleAlphaVec")
    assert axes.API_ALPHA_REQUESTS == (0, 1, alpha.SCALE_ALPHA_DEVICE_SCALAR_BIT)
    assert ": prob.scaleAlphaVec != nullptr);" in host


def test_api_mac_types_follow_the_host_rules():
    assert axes.api_mac("H", "H") == ("H", "H") and axes.api_mac("H", "S") == ("H", "H")
    assert axes.api_mac("S", "H") == ("H", "H") and axes.api_mac("F8", "B8") == ("F8", "B8")
    assert axes.api_mac("H", "F8") == ("F8", "F8") and axes.api_mac("I4", "B") == ("B", "B")
    assert axes.api_mac("H", "H", "f8_fnuz") == ("F8N", "F8N")
    assert not axes.api_hpa("S", "S") and axes.api_hpa("H", "S") and axes.api_hpa("I4", "S")
    # Every type the API reaches is the MAC type of its own storage, with the label's HPA.
    for label, item in coverage.candidates().items():
        if not item["api_unreachable"]:
            a, b, _, compute = item["key"][:4]
            assert axes.api_mac(a, b) == (a, b), label
            assert item["fields"]["HighPrecisionAccumulate"] == axes.api_hpa(a, compute), label
    reach = axes.api_storage("F8N", "F8N", "S")
    assert reach[("H", "H")] == "compute mode f32_fast_f8_fnuz"  # both operands converted
    assert ("H", "H") not in axes.api_storage("F8N", "F8N", "H")
    assert "no fast compute mode" in axes.api_storage("H", "H", "S")[("H", "S")]


# --- labels and forms ------------------------------------------------------------------------


def test_a_label_carries_its_form_and_refuses_what_is_not_enumerated():
    label = f"{F16}+UseScaleAB=Scalar+UseScaleCD"
    assert axes.split(label) == (F16, {"UseScaleAB": "Scalar", "UseScaleCD": True})
    assert axes.join(F16, {"UseScaleCD": True, "UseScaleAB": "Scalar"}) == label
    assert coverage.base(label) == F16 and coverage.known(label) and coverage.known(F16)
    assert coverage.fields(label) == dict(
        coverage.fields(F16), UseScaleAB="Scalar", UseScaleCD=True
    )
    assert coverage.layouts(f"{F32C}+GroupedGemm") == coverage.layouts(F32C)
    converted = coverage.fields(f"{F8}+DataTypeA=f16+DataTypeB=f16")
    assert (converted["DataTypeA"], converted["MacDataTypeA"]) == ("H", "F8")
    assert converted["HighPrecisionAccumulate"] is True
    # A stored as fp32 is as wide as the compute type: hipBLASLt then turns HPA off.
    assert coverage.fields(f"{F16}+DataTypeA=f32")["HighPrecisionAccumulate"] is False
    assert coverage.mi_shapes(converted) == coverage.mi_shapes(coverage.fields(F8))
    aux = coverage.fields(f"{F16}+UseE")
    assert aux["Activation"] is True and aux["ActivationType"] == "hipblaslt_all"
    assert coverage.fields(f"{F16}+Gradient+BiasSrc=A")["UseBias"] == 1
    for bad, why in (
        (f"{F16}+UseBeta", "fixed"),
        (f"{F16}+Sparse=1", "excluded"),
        (f"{F16}+MXBlockA=32", "mx stage report"),
        (f"{F16}+UseScaleAB=Tensor", "not a value"),
        (f"{F16}+DataTypeA=f128", "not a value"),
        (f"{F16}+UseScaleCD=1", "flag"),
        (f"{F16}+UseScaleAB", "needs a value"),
        (f"{F16}+NoSuchKey", "not a ProblemType key"),
        (f"{F16}+UseScaleCD+UseScaleCD", "twice"),
    ):
        with pytest.raises(ValueError, match=why):
            axes.split(bad)
        assert not coverage.known(bad)
    assert not coverage.known("f128->f128/f128+UseScaleCD")


def test_forms_list_every_request_class_per_layout():
    forms = {form.name: form for form in axes.forms(F16, "TN")}
    assert len(forms) == len(axes.forms(F16, "TN"))  # names are unique
    classes = {form.cls for form in forms.values()}
    assert classes >= {"scale", "epilogue", "conversion", "int4", "swizzle", "amax", "grouped"}
    assert classes >= {"aux", "gradient", "peer", "a2a"}
    scale = [name for name, form in forms.items() if form.cls == "scale"]
    assert sorted(scale) == sorted(
        ["UseScaleCD", "UseScaleAB=Scalar", "UseScaleAB=Scalar+UseScaleCD"]
        + ["UseScaleAB=Vector", "UseScaleAB=Vector+UseScaleCD"]
    )
    assert forms["OutputAmaxD"].pins == {"GlobalSplitU": 1, "StreamK": 0}
    assert forms["SwizzleTensorA"].pins == {"DirectToVgprA": True}  # a bool to TensileLite
    both = forms["SwizzleTensorA+SwizzleTensorB"]
    assert both.pins == {"DirectToVgprA": True, "DirectToVgprB": True}
    assert not any(form.unreachable for form in forms.values())  # TN: A transposed, B not
    # The same forms elsewhere: the API refuses a swizzled A that is not transposed.
    nn = {form.name: form for form in axes.forms(F16, "NN")}
    assert "validateMatmulSwizzleArgs" in nn["SwizzleTensorA"].unreachable
    assert not nn["SwizzleTensorB"].unreachable
    assert (
        "validateMatmulSwizzleArgs"
        in {f.name: f for f in axes.forms(F16, "TT")}["SwizzleTensorB"].unreachable
    )
    # The gradient and aux classes are those of the API's epilogues.
    assert {name for name, form in forms.items() if form.cls == "gradient"} == {
        "UseE+Gradient",
        "Gradient+BiasSrc=A",
        "Gradient+BiasSrc=B",
    }
    assert "UseE" in forms and forms["DataTypeE=f32+UseE"].fields["DataTypeE"] == "S"
    assert forms["UseScaleAlphaVec=5"].cls == "epilogue"
    int4 = [form for form in forms.values() if form.cls == "int4"]
    assert len(int4) == 4 and all(f.fields["ScaleBlockSizesA"] == [32, 64, 128] for f in int4)
    # Every form is named by its own fields: the label parses back to them.
    for name, form in forms.items():
        explicit = axes.split(f"{F16}+{name}")[1]
        assert axes.complete(coverage.candidates()[F16]["key"], explicit) == form.fields, name


def test_converted_inputs_cover_one_operand_and_both():
    single = {form.name: form for form in axes.conversions(F8, "NN")}
    assert "DataTypeA=f16" in single and "DataTypeB=f16" in single
    assert "no fast compute mode" in single["DataTypeA=f16"].via  # fp8 B is its own MAC type
    assert not any("DataTypeA" in name and "DataTypeB" in name for name in single)
    pairs = {form.name: form for form in axes.conversions(F8, "NN", both=True)}
    assert pairs["DataTypeA=f16+DataTypeB=f16"].via == "compute mode f32_fast_f8"
    assert len(pairs) > len(single)
    # Only pairs whose two halves each have a kernel are probed.
    halves = {"DataTypeA=f16", "DataTypeB=f16", "DataTypeB=bf16"}
    assert sorted(form.name for form in axes.conversions(F8, "NN", pairs_of=halves)) == [
        "DataTypeA=f16+DataTypeB=bf16",
        "DataTypeA=f16+DataTypeB=f16",
    ]
    # A foreign 8-bit encoding is not a storage type of the target.
    native = [t for t in axes.API_STORAGE if not t.endswith("N")]
    assert not any("f8n" in form.name for form in axes.conversions(F16, "NN", native))
    assert any("f8n" in form.name for form in axes.conversions(F16, "NN"))


def test_the_mx_keys_wait_for_their_owner(monkeypatch):
    delegated = {key for key, axis in axes.AXES.items() if axis.kind == "delegated"}
    assert delegated == {
        k for k in problem()._defaultProblemType if "MX" in k and "Mirror" not in k
    }
    assert not axes.summary()["delegated"]["MXBlockA"]["registered"]
    with pytest.raises(KeyError):
        axes.register_owner("nobody", lambda label, layout: [])
    mine = axes.Form("MXBlockA=32", "mx", {"MXBlockA": 32})
    monkeypatch.setattr(axes, "OWNERS", {})
    axes.register_owner("mx", lambda label, layout: [mine] if layout == "TN" else [])
    assert axes.summary()["delegated"]["MXBlockA"]["registered"]
    assert mine in axes.forms(F8, "TN") and mine not in axes.forms(F8, "NN")
    assert axes.split(f"{F8}+MXBlockA=32") == (F8, {"MXBlockA": 32})


# --- the header gate -------------------------------------------------------------------------


def _other(value):
    if isinstance(value, bool):
        return not value
    if isinstance(value, int):
        return value + 1
    if isinstance(value, str):
        return "Scalar" if value == "" else value + "x"
    return [*value, 1]


@pytest.mark.parametrize("label,layout", [(F16, "NN"), (F32C, "CT"), (f"{F16}+OutputAmaxD", "TN")])
def test_the_gate_reads_every_key_as_tensilelite_does(label, layout):
    request = oracle.problem_type(label, layout, False)
    header = axes.state(request)
    assert axes.header_problem(label, layout, header) is None
    assert (
        axes.header_problem(label, layout, axes.state(oracle.problem_type(label, layout))) is None
    )
    table = axes.classification()
    for key in problem()._defaultProblemType:
        changed = dict(copy.deepcopy(header), **{key: _other(header[key])})
        try:
            same = axes.state(changed, header=True) == header
        except ValueError:
            same = False
        why = axes.header_problem(label, layout, changed)
        if same:  # TensileLite ignores the header's value: the classification says why
            assert table[key].kind == "fixed" or key in axes.CONDITIONAL, key
            assert why is None, key
        else:
            assert why is not None, key
    # A fixed key holds its one value in every request.
    for key, axis in table.items():
        if axis.kind == "fixed" and axis.value is not None:
            assert header[key] == axis.value, key


def test_the_default_epilogue_never_moves_a_form_to_another_class():
    plain = oracle.problem_type(f"{F16}+Gradient+BiasSrc=A", "NN", False)
    full = oracle.problem_type(f"{F16}+Gradient+BiasSrc=A", "NN", True)
    # An activation would turn the bias gradient into an activation gradient (UseE).
    assert "Activation" not in full and full["UseScaleAlphaVec"] == 1
    assert axes.same_class(axes.state(plain), axes.state(full))
    assert oracle.problem_type(F16, "NN", True) == dict(
        oracle.problem_type(F16, "NN", False), **oracle.EPILOGUE
    )
    aux = oracle.problem_type(f"{F16}+UseE", "NN", True)
    assert aux["UseBias"] == 1 and aux["UseE"] is True
    # The epilogue never replaces a value the form sets itself.
    assert oracle.problem_type(f"{F16}+UseScaleAlphaVec=5", "NN", True)["UseScaleAlphaVec"] == 5


def test_a_library_admits_a_request_as_the_predicates_do():
    def state(label):
        return axes.state(oracle.problem_type(label, "NN", False))

    base, scaled, amax = (
        state(F16),
        state(f"{F16}+UseScaleAB=Scalar+UseScaleCD"),
        state(f"{F16}+OutputAmaxD"),
    )
    assert axes.admits(scaled, base) and axes.admits(scaled, state(f"{F16}+UseScaleCD"))
    assert not axes.admits(base, scaled) and not axes.admits(
        scaled, state(f"{F16}+UseScaleAB=Vector")
    )
    assert not axes.admits(base, amax) and not axes.admits(amax, base)
    epilogue = axes.state(oracle.problem_type(F16, "NN", True))
    assert axes.admits(epilogue, base) and axes.admits(epilogue, state(f"{F16}+UseBias=1"))
    assert axes.admits(epilogue, state(f"{F16}+Activation")) and not axes.admits(base, epilogue)
    assert not axes.admits(epilogue, state(f"{F16}+UseScaleAlphaVec=5"))
    assert axes.admits(state(f"{F16}+UseScaleAlphaVec=5"), state(f"{F16}+UseScaleAlphaVec=1"))
    assert not axes.admits(state(F16), state(BF16))


# --- the report and the job plan -------------------------------------------------------------


def form_row(label, name, cls, **layouts):
    return {
        "type": label,
        "variant": name,
        "class": cls,
        "label": f"{label}+{name}",
        "status": next(s for s in coverage.VARIANT_STATUSES if s in layouts.values()),
        "layouts": layouts,
        "reasons": {status: f"{status} because" for status in layouts.values()},
    }


def test_the_report_counts_the_classes_and_completeness_needs_them(tmp_path):
    rows = [row(F16, "served", layouts=("NN", "TN"))]
    forms = [
        form_row(F16, "UseBias=1", "epilogue", NN="scoped", TN="scoped"),
        form_row(F16, "OutputAmaxD", "amax", NN="scoped", TN="unresolved"),
        form_row(F16, "SwizzleTensorA", "swizzle", NN="unreachable", TN="refused"),
    ]
    probe = coverage.report("gfxX", rows)
    assert probe["passes"] and not probe["architecture_complete"]
    assert probe["incomplete"] == ["forms not probed: ask for the variants"]
    assert probe["axes"]["counts"]["excluded"] == len(probe["axes"]["excluded"]) >= 1
    assert "Sparse" in probe["axes"]["excluded"] and "MXBlockA" in probe["axes"]["delegated"]
    assert all(e["evidence"] and e["reason"] for e in probe["axes"]["excluded"].values())
    probe = coverage.report("gfxX", rows, variant_list=forms)
    found = probe["variants"]
    assert found["counts"] == {"scoped": 3, "unresolved": 1, "refused": 1, "unreachable": 1}
    assert found["classes"]["amax"] == {"scoped": 1, "unresolved": 1}
    assert found["unserved"]["count"] == 3 and not probe["architecture_complete"]
    assert probe["passes"]  # the probe's own scope has no failing verdict
    # A job with the default epilogue serves the bias form; AmaxD still has no library.
    libs = [
        library(
            F16,
            layout,
            write_logic(
                tmp_path,
                "gfxX",
                F16,
                layout,
                **{k: v for k, v in axes.state(oracle.problem_type(F16, layout)).items()},
            ),
        )
        for layout in ("NN", "TN")
    ]
    gate = coverage.report("gfxX", rows, libs, out_dir=tmp_path, variant_list=forms)
    assert gate["passes"] and gate["counts"]["covered"] == 2
    assert gate["variants"]["unserved"]["count"] == 1 and not gate["architecture_complete"]
    assert gate["variants"]["unserved"]["examples"] == [
        {"type": F16, "variant": "OutputAmaxD", "layout": "NN"}
    ]
    assert gate["incomplete"] == ["1 supported forms without a library"]
    # Nothing supported is left without a library: complete.
    done = coverage.report("gfxX", rows, libs, out_dir=tmp_path, variant_list=forms[:1] + forms[2:])
    assert done["architecture_complete"] and done["incomplete"] == []
    # A subset scope lists its own types' forms and still judges the whole architecture.
    other = [*rows, row(BF16, "served", layouts=("NN",))]
    more = [*forms, form_row(BF16, "GroupedGemm", "grouped", NN="scoped")]
    scoped = coverage.report("gfxX", other, types={BF16}, variant_list=more)
    assert [v["type"] for v in scoped["variants"]["rows"]] == [BF16]
    assert scoped["variants"]["unserved"]["count"] == 4


def test_the_gate_accepts_a_form_library_only_under_its_own_label(tmp_path):
    amax = f"{F16}+OutputAmaxD"
    logic = write_logic(tmp_path, "gfxX", amax, "NN")
    assert coverage.artifact_problem("gfxX", amax, "NN", logic, tmp_path) is None
    assert "OutputAmaxD" in coverage.artifact_problem("gfxX", F16, "NN", logic, tmp_path)
    plain = write_logic(tmp_path, "gfxX", F16, "NN")
    assert "OutputAmaxD" in coverage.artifact_problem("gfxX", amax, "NN", plain, tmp_path)
    for field in ("GroupedGemm", "SwizzleTensorA", "SwizzleTensorB", "OutputAmaxD"):
        wrong = write_logic(tmp_path / field, "gfxX", F16, "NN", **{field: True})
        assert field in coverage.artifact_problem("gfxX", F16, "NN", wrong, tmp_path), field
    assert "unknown problem type" in coverage.artifact_problem(
        "gfxX", f"{F16}+UseBeta", "NN", plain, tmp_path
    )


def test_a_full_architecture_job_plans_complex_types_in_conjugate_layouts(tmp_path, monkeypatch):
    assert coverage.layouts(F32C) == coverage.LAYOUTS + coverage.CONJUGATE_LAYOUTS
    complex_labels = [
        label
        for label, item in coverage.candidates().items()
        if any(t in ("C", "Z") for t in item["key"][:2])
    ]
    assert complex_labels and all(len(coverage.layouts(label)) == 9 for label in complex_labels)
    fakes.install(monkeypatch, labels=())
    rows = [
        row(label, "served", layouts=coverage.layouts(label)) for label in (F16, *complex_labels)
    ]
    monkeypatch.setattr(coverage, "_MATRIX", {"gfx1201": rows})
    result = driver.build_all("gfx1201", tmp_path / "job", progress=lambda _m: None)
    planned = {(lib["type"], lib["layout"]) for lib in result["libraries"]}
    for label in complex_labels:
        assert {(label, layout) for layout in coverage.CONJUGATE_LAYOUTS} <= planned
    assert len(planned) == 4 + 9 * len(complex_labels)
    assert result["scope"] == {"all_types": True, "types": sorted([F16, *complex_labels])}


# --- probes (generator and assembler) --------------------------------------------------------


def served_row(label, instruction, layouts):
    return {
        "type": label,
        "key": coverage.candidates()[label]["key"],
        "origami_scoreable": bool(instruction),
        "seeding": {"matrix_instruction": instruction},
        "layouts": {layout: {"status": "served"} for layout in layouts},
    }


def probed(arch, label, instruction, layouts):
    rows = coverage._variants_of(
        arch, served_row(label, instruction, layouts), coverage._native_storage(arch)
    )
    return {entry["variant"]: entry for entry in rows}


def test_forms_are_probed_in_every_served_layout_with_their_pins():
    found = probed("gfx942", BF16, [16, 16, 16, 1], ("NN", "TN"))
    assert found["OutputAmaxD"]["layouts"] == {"NN": "scoped", "TN": "scoped"}
    assert found["GroupedGemm"]["layouts"] == {"NN": "scoped", "TN": "scoped"}
    assert found["UseE"]["status"] == found["Gradient+BiasSrc=A"]["status"] == "scoped"
    assert found["UseScaleAB=Vector+UseScaleCD"]["class"] == "scale"
    swizzle = found["SwizzleTensorA"]
    assert swizzle["layouts"] == {"NN": "unreachable", "TN": "scoped"}
    assert "validateMatmulSwizzleArgs" in swizzle["reasons"]["unreachable"]
    assert found["SwizzleTensorA"]["label"] == f"{BF16}+SwizzleTensorA"
    # Both operands converted are probed where each one alone has a kernel.
    pair = [e for name, e in found.items() if "DataTypeA" in name and "DataTypeB=" in name]
    assert pair and all("via" in entry or entry["class"] == "conversion" for entry in pair)
    assert coverage._variant_counts(found.values())["classes"]["scale"] == {"scoped": 10}


def test_worker_processes_probe_the_same_rows_under_a_guard():
    rows = [served_row(F16, [16, 16, 16, 1], ("NN",)), served_row(BF16, [16, 16, 16, 1], ("NN",))]
    alone = coverage.variants("gfx1201", rows)
    assert coverage.variants("gfx1201", rows, workers=2) == alone
    assert {entry["type"] for entry in alone} == {F16, BF16}


def test_both_operands_converted_assemble_on_a_fnuz_target():
    found = probed("gfx942", "f8n->f16/f32", [32, 32, 16, 1], ("TN",))
    assert found["DataTypeA=f16+DataTypeB=f16"]["layouts"] == {"TN": "scoped"}
    assert found["DataTypeA=f16+DataTypeB=f16"]["via"] == "compute mode f32_fast_f8_fnuz"
    assert "DataTypeA=f8" not in found and "DataTypeB=bf8" not in found  # OCP is foreign
    skipped = found["DataTypeA=*+DataTypeB=*"]
    assert skipped["status"] == "refused" and skipped["count"]["TN"] > 0


def test_a_generator_exit_refuses_a_form_and_a_crash_leaves_it_unresolved():
    found = probed("gfx1201", F16, [16, 16, 16, 1], ("TN",))
    wide = found["DataTypeA=f64"]
    assert wide["status"] == "refused" and "Unsupported combination" in wide["reasons"]["refused"]
    assert found["SwizzleTensorA"]["status"] == "unresolved"
    assert found["OutputPeerD"]["status"] == "unresolved"
    assert "OutputPeerD needs" in found["OutputPeerD"]["reasons"]["unresolved"]
