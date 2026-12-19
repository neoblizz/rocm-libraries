# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Display fields from `python -m tensilelite.Kintsugi` on one shipped Equality file."""

LOGIC_FILE = (
    "projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/"
    "aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml"
)

_FIRST = {
    "exact_index": 0,
    "solution_index": 0,
    "problem": {"m": 4096, "n": 1024, "batch": 1, "k": 16384},
    "kernel_name": (
        "Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs_MT256x128x64_MI16x16x1_SN_LDSB1_GRVWA8_GRVWB8_"
        "GSUAMB_K1_LBSPPA4096_LBSPPB1024_LPA0_LPB16_LRVW8_MIWT4_8_NLCA1_SVW4_VWA4_VWB8_WG64_4_1"
    ),
    "solution_name": (
        "Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs_MT256x128x64_MI16x16x1_SN_LDSB1_GRVWA8_GRVWB8_"
        "GSU2_GSUAMB_GSUC0_GSUWGMRR0_K1_LBSPPA4096_LBSPPB1024_LPA0_LPB16_LRVW8_MIWT4_8_"
        "NLCA1_SU0_SUM1_SUS0_SVW4_VWA4_VWB8_WG64_4_1_WGM8_WGMXCC8_WGMXCCG304"
    ),
    "legal": True,
    "runtime_expressible": True,
    "reject_reasons": [],
}
_SECOND = {
    "exact_index": 1,
    "solution_index": 1,
    "problem": {"m": 6144, "n": 1024, "batch": 1, "k": 24576},
    "kernel_name": (
        "Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs_MT192x128x64_MI16x16x1_SN_LDSB1_GRVWA8_GRVWB8_"
        "GSUAMBSK_K1_LBSPPA3072_LBSPPB512_LPA32_LPB16_LRVW8_MIWT6_4_NLCA3_SVW2_VWA2_VWB4_WG32_8_1"
    ),
    "solution_name": (
        "Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs_MT192x128x64_MI16x16x1_SN_LDSB1_GRVWA8_GRVWB8_"
        "GSU1_GSUAMBSK_GSUC0_GSUWGMRR0_K1_LBSPPA3072_LBSPPB512_LPA32_LPB16_LRVW8_MIWT6_4_"
        "NLCA3_SU16_SUM0_SUS128_SVW2_VWA2_VWB4_WG32_8_1_WGM8_WGMXCC8_WGMXCCG304"
    ),
    "legal": True,
    "runtime_expressible": True,
    "reject_reasons": [],
}

EDITS = [
    {
        **_FIRST,
        "id": "27a7ad49a04bc99de5d7344765eb90de58cb028b4159a2b702af264386a41e5a",
        "param": "GlobalSplitU",
        "from": 2,
        "to": 1,
        "derived_changes": {"WorkspaceCheck": [[4, 0, 2], [4, 0, 1]]},
    },
    {
        **_FIRST,
        "id": "30b2ae402929a93e802afde367609a16c9819805f98ec2481b59159d2c46b985",
        "param": "WorkGroupMapping",
        "from": 8,
        "to": 1,
        "derived_changes": {},
    },
    {
        **_SECOND,
        "id": "eee57ced72b5c992b855fcfe240a774999f5c47fe0948d77a1f6607958f37227",
        "param": "GlobalSplitU",
        "from": 1,
        "to": 2,
        "derived_changes": {"WorkspaceCheck": [[4, 0, 1], [4, 0, 2]]},
    },
    {
        **_SECOND,
        "id": "6b77fe7f7c0bd535589f6b589136e66e2eb894e49b73852612f77a16a37c522b",
        "param": "WorkGroupMapping",
        "from": 8,
        "to": 1,
        "derived_changes": {},
    },
]
