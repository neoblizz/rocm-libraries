# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""ProblemType spellings in requests, independent of generator availability.

An empty alias still recognizes the TensileLite key. The catalog test compares the keys with
Problem._defaultProblemType. These are names, not a list of supported combinations.
"""

import re

ALIASES = {
    "OperationType": r"tensor[ _-]?contraction|convolution\w*",
    "DataType": "",
    "DataTypeA": "",
    "DataTypeB": "",
    "MacDataTypeA": r"compute[ _-]?input[ _-]?type[ _-]?a|converted[ -]inputs?|input conversion",
    "MacDataTypeB": r"compute[ _-]?input[ _-]?type[ _-]?b",
    "DataTypeE": r"aux[ _-]?type",
    "DataTypeAmaxD": r"amax[ _-]?d[ _-]?type",
    "DestDataType": "",
    "ComputeDataType": "",
    "F32XdlMathOp": r"xdl[ _-]?math|tf32x[13]",
    "UseBeta": r"beta|betai",
    "UseE": r"aux(?:iliary)?(?:[ _-]+(?:input|output))?",
    "Gradient": r"gradients?|backward|bgrad[ab]?|dgrad|wgrad|grad|dgelu|drelu",
    "UseBias": r"bias(?:es)?(?:[ _-]+vector)?|bias[ _-]?type",
    "UseGateResidual": r"gate[ _-]?residual",
    "BiasSrc": r"bias[ _-]?source",
    "UseScaleAB": (
        r"scale[ _-]?a(?:[ _/-]*(?:and[ _-]*)?b)?|scale[ _-]?b|"
        r"scal(?:e[sd]?|ing)\s+(?:for\s+)?(?:a|b)(?:\s*(?:/|and|&)\s*b)?|"
        r"(?:a\s*(?:/|and|&)\s*b|a|b|per[- ]tensor|scalar|vector)[ -]+scal(?:es?|ing)(?!_)|scaled"
    ),
    "ScaleBlockSizesA": r"w4a16|group[ -]?scal\w*",
    "ScaleZeroPointA": r"zero[ _-]?points?",
    "Int4EncodingA": r"int4|i4|unsigned_bias8|a_int4_encoding",
    "UseScaleCD": (
        r"scale[ _-]?c(?:[ _/-]*(?:and[ _-]*)?d)?|scale[ _-]+d|"
        r"scal(?:e|ing)\s+a/b/c/d|"
        r"scal(?:e[sd]?|ing)\s+(?:for\s+)?(?:c|d)(?:\s*(?:/|and|&)\s*d)?|"
        r"(?:c\s*(?:/|and|&)\s*d|c|d)[ -]+scal\w*"
    ),
    "UseScaleAlphaVec": (
        r"(?:scale[ _-]*)?alpha[ _-]*vec(?:tor)?|per[- ](?:channel|row|column)\s+alpha|vector\s+alpha"
    ),
    "HighPrecisionAccumulate": r"hpa|high[ -]precision accumulat\w*",
    "SilentHighPrecisionAccumulate": r"silent[ _-]?hpa",
    "Sparse": r"sparsity|structured[ -]sparse|sparse[ _-]?[ab]",
    "ComplexConjugateA": r"conjugat\w*(?:\s+transpose)?(?:\s+a)?",
    "ComplexConjugateB": r"conjugat\w*(?:\s+transpose)?\s+b",
    "StochasticRounding": r"stochastic[ _-]rounding",
    "TransposeA": r"transa",
    "TransposeB": r"transb",
    "Batched": r"batch(?:ed|ing)|batch[ _-]mode",
    "StridedBatched": r"strided[ _-]batch\w*|pointer[ _-]array|general[ _-]batch\w*",
    "GroupedGemm": r"grouped(?:[ _-]?(?:gemms?|matmul))?|hipblasltgroupedmatrixlayoutcreate",
    "IndexAssignmentsA": "",
    "IndexAssignmentsB": "",
    "NumIndicesC": "",
    "UseInitialStridesAB": r"initial[ _-]?strides?[ _-]?ab",
    "UseInitialStridesCD": r"initial[ _-]?strides?[ _-]?cd",
    "AllowNoFreeDims": r"no free dim\w*",
    "SetConstStrideA": r"stride[ _-]?a|lda",
    "SetConstStrideB": r"stride[ _-]?b|ldb",
    "SetConstStrideBias": r"bias[ _-]?stride",
    "SetConstStrideGate": r"gate[ _-]?stride",
    "MirrorDimsA": "",
    "MirrorDimsMXSA": "",
    "MirrorDimsB": "",
    "MirrorDimsMXSB": "",
    "MirrorDimsMetadata": "",
    "NumIndicesLD": "",
    "IndexAssignmentsLD": r"stride[ _-]?[cde]|ld[cde]|leading dimensions?",
    "TileAwareSelection": r"tile[ -]aware",
    "Activation": r"activations?|relu|gelu|silu|swish|sigmoid|tanh|clamp|dgelu|drelu",
    "ActivationNoGuard": "",
    "OutputAmaxD": r"amax(?:[ _-]*(?:of\s+)?d)?|abs(?:olute)?[ _-]?max(?:imum)? of d",
    "OutputPeerD": r"peer[ _-]?d",
    "FusedA2A": r"a2a|all[ -]to[ -]all|gemma2a|a2agemm",
    "SupportUserArgs": r"(?:device[ _-]*)?user[ _-]?arg(?:ument)?s?",
    "SwizzleTensorA": r"swizzl(?:ed?|ing)[ _-]*(?:(?:input|tensor)[ _-]?)?a|a swizzled",
    "SwizzleTensorB": r"swizzl(?:ed?|ing)[ _-]*(?:(?:input|tensor)[ _-]?)?b|b swizzled",
    "isMixMode": r"mix[ _-]?mode",
    "MetadataLayout": "",
    "MXBlockA": r"mx[ _-]?block[ _-]?a",
    "MXBlockB": r"mx[ _-]?block[ _-]?b",
    "MXBlockFreeA": "",
    "MXBlockFreeB": "",
    "DataTypeMXSA": r"mx[ _-]?scale[ _-]?type[ _-]?a|mxsa",
    "DataTypeMXSB": r"mx[ _-]?scale[ _-]?type[ _-]?b|mxsb",
}

# Read through a_type, b_type, d_type and compute_type. A bare mention carries no value.
TYPE_KEYS = ("DataType", "DataTypeA", "DataTypeB", "DestDataType", "ComputeDataType")

# The same flag names are used by the MCP and the prose parser.
SPEC_FLAGS = {
    "bias": "UseBias",
    "gradient": "Gradient",
    "activation": "Activation",
    "aux": "UseE",
    "scale_ab": "UseScaleAB",
    "scale_alpha_vector": "UseScaleAlphaVec",
}
PROBLEM_FLAGS = {
    "grouped_gemm": "GroupedGemm",
    "amax_d": "OutputAmaxD",
    "scale_cd": "UseScaleCD",
    "swizzle_a": "SwizzleTensorA",
    "swizzle_b": "SwizzleTensorB",
}
MX_PARAMS = {
    f"mx_{name}_{side.lower()}": key + side
    for side in "AB"
    for name, key in (
        ("block", "MXBlock"),
        ("block_free", "MXBlockFree"),
        ("scale_type", "DataTypeMXS"),
    )
}


def _spellings(key, aliases):
    # Avoid interpreting "all data types" as a DataType assignment.
    parts = re.split(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", key)
    name = (r"[_-]*" if key == "DataType" else r"[ _-]*").join(parts).lower()
    return name + ("|" + aliases if aliases else "")


WORDS = {key: _spellings(key, aliases) for key, aliases in ALIASES.items()}

# Bench selectors without a corresponding ProblemType field.
BENCH_WORDS = {
    "amaxScaleA": r"amax[ _-]?scale[ _-]?a",
    "amaxScaleB": r"amax[ _-]?scale[ _-]?b",
    "device_scalar_alpha": r"device[ _-]scalar[ _-]alpha",
    "scale_type": r"(?<!mx[ _-])scale[ _-]type",
    "c_type": r"c_type",
    "activation_arg1": r"activation_arg1",
    "activation_arg2": r"activation_arg2",
}

MX = (
    r"mx(?:(?:[bf]p?)?\d+|scale\w*|block\w*)?|microscal\w*|block[ -]scal\w*|"
    r"b(?:16|32|128)u?e(?:8(?:m0)?|5m3|4m3)|u?e(?:8(?:m0)?|5m3)|ue4m3"
)


def scale_code(value):
    code = value.upper().removeprefix("U")
    return {"E4M3": "F8", "E8M0": "E8"}.get(code, code)


def mx_fields(low, enabled):
    """Read MX separately from the storage types, including a shared block or scale type."""
    extra = {}
    if enabled is not None:
        extra["mx"] = enabled
    if re.search(r"mx[ _-]*scale[ _-]*format", low):
        extra["MXScaleFormat"] = True
    for name, key in MX_PARAMS.items():
        prefix = rf"(?<![a-z0-9])(?:{WORDS[key]})\s*(?:=|:|of|is)?\s*"
        value = r"([a-z]\w*)" if "scale_type" in name else r"(\d+)"
        found = re.search(prefix + value, low)
        if found:
            extra[name] = scale_code(found[1]) if "scale_type" in name else int(found[1])
    if extra:
        block = re.search(r"\bmx[ _-]*block(?:[ _-]*size)?\s*[=:]?\s*(\d+)", low)
        scale = re.search(r"(?<![a-z0-9])(?:b(16|32|128))?u?(e8(?:m0)?|e5m3|e4m3)(?![a-z0-9])", low)
        for side in "ab":
            if block:
                extra[f"mx_block_{side}"] = int(block[1])
            if scale and not re.search(r"mxs[ab]|scale[ _-]?type[ _-]?[ab]\b", low):
                if scale[1]:
                    extra[f"mx_block_{side}"] = int(scale[1])
                extra[f"mx_scale_type_{side}"] = scale_code(scale[2])
    return extra
