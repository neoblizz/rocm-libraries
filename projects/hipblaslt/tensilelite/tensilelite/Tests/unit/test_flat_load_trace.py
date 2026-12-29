# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""The wave interpreter of flat_load_trace on hand-written text: what it reads, what it refuses,
and the instruction details the kernels' address arithmetic depends on.

The quoted descriptions are the AMD ISA's, as gem5 quotes them for each instruction
(github.com/gem5/gem5, src/arch/amdgpu/vega/insts). Results are observed the way a kernel's
are: as the address of a global read.
"""

import pytest

from flat_load_trace import UNKNOWN, Kernel, TraceError, trace_wave

pytestmark = pytest.mark.unit

_HEAD = """
.amdgcn_target "amdgcn-amd-amdhsa--gfx950"
.text
.amdhsa_kernel wave
  .amdhsa_user_sgpr_kernarg_segment_ptr 1
  .amdhsa_system_sgpr_workgroup_id_x 1
  .amdhsa_system_sgpr_workgroup_id_y 1
  .amdhsa_system_sgpr_workgroup_id_z 1
  .amdhsa_system_vgpr_workitem_id 0
  .amdhsa_user_sgpr_count %(user)d
  .amdhsa_user_sgpr_kernarg_preload_length %(preload)d
  .amdhsa_user_sgpr_kernarg_preload_offset 0
.end_amdhsa_kernel
.amdgpu_metadata
---
amdhsa.kernels:
  - .name: wave
    .args:
      - .name:            first
        .size:            4
        .offset:          0
        .value_kind:      by_value
        .value_type:      u32
    .kernarg_segment_size:    16
    .max_flat_workgroup_size: 256
    .wavefront_size:          64
...
.end_amdgpu_metadata
wave:
"""
_TAIL = "\nlabel_Summation_End_1:\ns_endpgm\n"
_KERNARG = bytes(range(16))


def _kernel(body, preload=0):
    return Kernel(_HEAD % {"user": 2 + preload, "preload": preload} + body + _TAIL)


def _run(body, preload=0, **options):
    return trace_wave(_kernel(body, preload), _KERNARG, **options)


def _lanes(body, source, **options):
    """What every lane holds after ``body`` in ``source``: a 64-bit VGPR or SGPR pair, or a 32-bit value."""
    if source.startswith("s["):
        low = int(source[2:source.index(":")])
        body, source = body + "\nv_mov_b32 v250, s%d\nv_mov_b32 v251, s%d" % (low, low + 1), "v[250:251]"
    elif ":" not in source:
        body, source = body + "\nv_mov_b32 v250, %s\nv_mov_b32 v251, 0" % source, "v[250:251]"
    return list(_run(body + "\nglobal_load_dword v252, %s, off" % source, **options).reads[-1].addresses)


def _value(body, source, **options):
    lanes = _lanes(body, source, **options)
    assert len(set(lanes)) == 1
    return lanes[0]


def _scc(body):
    return _value(body + "\ns_cselect_b32 s100, 1, 0", "s100")


def _mask(body):
    return _value(body + "\ns_mov_b64 s[100:101], vcc", "s[100:101]")


# ---- the text ----------------------------------------------------------------------------------

def test_symbols_have_the_value_of_the_last_set_above_their_use():
    """A register named through ``.set`` symbols and an expression is resolved line by line."""
    body = """
    .set sgprBase, 4
    .set sgprCount, sgprBase+2      // a comment
    /* another comment, with // inside */
    s_mov_b32 s[sgprCount+1], 0x10
    .set sgprCount, 20
    s_mov_b32 s[sgprCount], 5
    s_add_u32 s9, s7, s[sgprBase+16]
    """
    assert _value(body, "s9") == 0x15


def test_a_released_symbol_is_reported_and_refused():
    """``.set name, UNDEF`` releases a register name: the assembler refuses a later use, and so does the trace."""
    body = """
    .set sgprLoop, 4
    s_mov_b32 s[sgprLoop], 1
    .set sgprLoop, UNDEF
    s_mov_b32 s[sgprLoop], 2
    s_mov_b32 s[sgprNever+1], 3
    """
    kernel = _kernel(body)
    assert [(symbol, text) for _, symbol, text in kernel.undefined] == [
        ("sgprLoop", "s_mov_b32 s[sgprLoop], 2"), ("sgprNever", "s_mov_b32 s[sgprNever+1], 3")]
    with pytest.raises(TraceError, match="symbol sgprLoop is not defined"):
        trace_wave(kernel, _KERNARG)


@pytest.mark.parametrize("line, message", [
    ("v_frobnicate_b32 v1, v2", "v_frobnicate_b32 v1, v2: no model for v_frobnicate_b32"),
    ("s_lshl2_add_u32 s4, s5, s6", "no model for s_lshl2_add_u32"),
    ("s_mov_b64 s[4:5], 0x12345", "no model for the 64-bit literal"),
    ("global_load_dword v4, v5, s[6:7]", "only a 64-bit VGPR address without an SGPR base"),
])
def test_an_instruction_without_a_model_is_refused(line, message):
    """Nothing is guessed: the error names the line and the instruction."""
    with pytest.raises(TraceError, match=message) as error:
        _run("s_mov_b32 s5, 1\ns_mov_b32 s6, 2\ns_mov_b32 s7, 0\nv_mov_b32 v5, 0\n" + line)
    assert str(error.value).startswith("line ")


def test_an_operand_is_a_whole_expression():
    """The words of an expression are one operand: ``4 + 4`` is 8, not 4 and two words left over."""
    assert _value("s_mov_b32 s4, 4 + 4", "s4") == 8
    assert _value(".set sgprX, 6\ns_mov_b32 s[sgprX + 1], 2 * (3 + 4) - 1", "s7") == 13


@pytest.mark.parametrize("line, message", [
    ("v_mfma_frobnicate v4, v0", "no model for v_mfma_frobnicate"),
    ("ds_read_b16 v4, v0", "no model for ds_read_b16"),
    ("s_mov_b32 s4, 4 frobnicate", "no model for the modifier frobnicate"),
    ("s_mov_b32 s4, 4 offset:8", "no model for the modifier offset:8"),
    ("v_mfma_f64_16x16x4_f64 acc[0:7], v[6:7], v[6:7], acc[0:7] cbsz:1", "no model for the modifier cbsz:1"),
    ("ds_read_b64 v[8:9], v5 offset:0 frobnicate:1", "no model for the modifier frobnicate:1"),
    ("global_load_dword v4, v[6:7], off glc", "no model for the modifier glc"),
    ("s_waitcnt frobcnt(0)", "symbol frobcnt is not defined here"),
])
def test_a_family_member_or_a_modifier_without_a_model_is_refused(line, message):
    """A name that looks like a modelled family's, and a word behind an operand, are not passed over."""
    with pytest.raises(TraceError, match=message) as error:
        _run("v_mov_b32 v5, 0\nv_mov_b32 v6, 0x1000\nv_mov_b32 v7, 0\n" + line)
    assert str(error.value).startswith("line ")


def test_a_descriptor_field_without_a_model_is_refused():
    """The kernel descriptor says how a wave starts: a field the launch has no model for is not passed over."""
    head = _HEAD % {"user": 2, "preload": 0}
    assert ".end_amdhsa_kernel" in head
    with pytest.raises(TraceError, match="no model for .amdhsa_frobnicate 1 in the kernel descriptor"):
        Kernel(head.replace(".end_amdhsa_kernel", ".amdhsa_frobnicate 1\n.end_amdhsa_kernel") + _TAIL)
    for field in ("next_free_vgpr 160", "group_segment_fixed_size 99328", "float_denorm_mode_32 3"):
        kernel = Kernel(head.replace(".end_amdhsa_kernel", ".amdhsa_%s\n.end_amdhsa_kernel" % field) + _TAIL)
        assert trace_wave(kernel, _KERNARG).end == "summation end"


def test_a_select_does_not_read_the_source_it_does_not_take():
    """D = SCC ? S0 : S1: a register never written on the side SCC does not select leaves D known."""
    assert _value("s_cmp_eq_u32 s0, s0\ns_cselect_b32 s6, 7, s90", "s6") == 7
    assert _value("s_cmp_lg_u32 s0, s0\ns_cselect_b32 s6, s90, 9", "s6") == 9
    with pytest.raises(TraceError, match="the address of a read is UNKNOWN"):
        _value("s_cmp_lg_u32 s0, s0\ns_cselect_b32 s6, 7, s90", "s6")


def test_operand_data_reaches_only_the_lanes_that_are_on():
    """A read of LDS writes the lanes that are on: with none on, every lane keeps what it holds."""
    body = "v_mov_b32 v6, 0x1000\nv_mov_b32 v7, 0\ns_mov_b64 s[4:5], exec\n%s\nds_read_b32 v6, v7 offset:0\n"
    restore = "s_mov_b64 exec, s[4:5]"
    assert _value(body % "s_mov_b64 exec, 0" + restore, "v[6:7]") == 0x1000
    read = _run(body % "s_mov_b64 exec, 5" + "s_mov_b64 exec, 2\nglobal_load_dword v8, v[6:7], off").reads[0]
    assert (read.addresses[0], read.addresses[1], sum(read.active)) == (UNKNOWN, 0x1000, 1)
    with pytest.raises(TraceError, match="the address of a read is UNKNOWN"):
        _run(body % "s_mov_b64 exec, 5" + "global_load_dword v8, v[6:7], off")


@pytest.mark.parametrize("directive", [".macro GLOBAL_OFFSET_A vgprAddr:req", ".if 1", ".endm"])
def test_a_directive_without_a_model_is_refused(directive):
    """The text TensileLite writes holds no macro and no conditional (rocisa expands them)."""
    with pytest.raises(TraceError, match="no model for the directive"):
        _kernel(directive)


def test_operand_data_is_unknown_and_stops_at_a_branch_exec_or_an_address():
    """A read gives UNKNOWN data. It may flow through arithmetic; it must not decide anything."""
    read = "v_mov_b32 v4, 0x1000\nv_mov_b32 v5, 0\nglobal_load_dwordx2 v[6:7], v[4:5], off\n"
    assert _run(read + "v_add_u32 v8, v6, v7\nds_write_b64 v4, v[6:7] offset:0").reads[0].nbytes == 8
    for use, message in [
        ("v_cmp_eq_u32 vcc, v6, 0\ns_cbranch_vccz label_Summation_End_1", "VCC is UNKNOWN at a branch"),
        ("v_readfirstlane_b32 s4, v6\ns_cmp_eq_u32 s4, 0\ns_cbranch_scc1 label_Summation_End_1",
         "SCC is UNKNOWN at a branch"),
        ("v_cmpx_eq_u32 vcc, v6, 0", "EXEC would be UNKNOWN"),
        ("global_load_dword v8, v[6:7], off", "the address of a read is UNKNOWN"),
        ("v_mfma_f64_16x16x4_f64 acc[0:7], v[6:7], v[6:7], acc[0:7]\nv_mov_b32 v9, 0\n"
         "v_accvgpr_write acc8, 0\nds_read_b64 v[8:9], v4 offset:0\nglobal_load_dword v10, v[8:9], off",
         "the address of a read is UNKNOWN"),
    ]:
        with pytest.raises(TraceError, match=message):
            _run(read + use)


def test_a_register_never_written_is_unknown():
    with pytest.raises(TraceError, match="SCC is UNKNOWN at a branch"):
        _run("s_cmp_eq_u32 s40, 0\ns_cbranch_scc1 label_Summation_End_1")


# ---- the launch and the end --------------------------------------------------------------------

def test_a_wave_starts_as_the_kernel_descriptor_asks():
    """LLVM, "Initial Kernel Execution State": the enabled user SGPRs first (here the address of
    the argument block), then the work-group ids; v0 is the work-item id; every lane is on."""
    body = "v_mov_b32 v4, s2\nv_mov_b32 v5, s3\nglobal_load_dword v6, v[4:5], off\n" \
           "v_mov_b32 v5, s4\nglobal_load_dword v6, v[4:5], off\n" \
           "v_mov_b32 v4, v0\nv_mov_b32 v5, s1\nglobal_load_dword v6, v[4:5], off"
    reads = _run(body, work_group=(7, 8, 9), wave=3, kernarg_address=0x123400005678).reads
    assert set(reads[0].addresses) == {8 << 32 | 7} and set(reads[1].addresses) == {9 << 32 | 7}
    assert list(reads[2].addresses) == [0x1234 << 32 | 3 * 64 + lane for lane in range(64)]
    assert all(reads[2].active) and _value("", "s0", kernarg_address=0x123400005678) == 0x5678


def test_scalar_loads_read_the_argument_block():
    """S_LOAD_DWORD*: address = (base + offset) & ~3. Memory behind the block is UNKNOWN."""
    body = "s_load_dwordx2 s[4:5], s[0:1], 0x6\ns_mov_b32 s7, 12\ns_load_dword s6, s[0:1], s7\n" \
           "s_load_dwordx4 s[8:11], s[0:1], 8"
    assert [_value(body, register) for register in ("s4", "s5", "s6", "s9")] == [
        0x07060504, 0x0b0a0908, 0x0f0e0d0c, 0x0f0e0d0c]
    with pytest.raises(TraceError, match="outside the kernel-argument block"):
        _run("s_mov_b32 s5, 0x100\ns_load_dword s6, s[0:1], s5")
    with pytest.raises(TraceError, match="SCC is UNKNOWN"):
        _run(body + "\ns_cmp_eq_u32 s10, 0\ns_cbranch_scc1 label_Summation_End_1")


def test_the_preload_entry_starts_with_the_first_arguments_in_sgprs():
    """A loader that preloads arguments enters 256 bytes behind the kernel's entry, with the
    first dwords of the argument block in the user SGPRs behind its address."""
    body = "s_mov_b32 s20, 1\ns_branch label_Join\nlabel_Preload_Offset_Start:\ns_mov_b32 s20, s3\n" \
           "label_Join:\ns_mov_b32 s21, s5"
    assert _value(body, "s20") == 1
    assert _value(body, "s20", preload=2, entry="preload") == 0x07060504
    # The work-group id stands behind the preloaded arguments.
    assert _value(body, "s21", preload=3, entry="preload", work_group=11) == 11


def test_the_long_branch_goes_to_its_label():
    """s_getpc_b64 gives "the byte address of the next instruction"; the label operand assembles
    to label - address of its literal, the word behind the instruction, hence the 4."""
    body = """
    s_mov_b32 s9, 1
    s_getpc_b64 s[4:5]
    s_add_i32 s6, label_Far, 4
    s_add_u32 s4, s4, s6
    s_addc_u32 s5, s5, 0
    s_setpc_b64 s[4:5]
    s_mov_b32 s9, 2
    label_Far:
    """
    assert _value(body, "s9") == 1
    with pytest.raises(TraceError, match="not the address of an instruction"):
        _run(body.replace("label_Far, 4", "label_Far, 8"))
    with pytest.raises(TraceError, match="a code address is used"):
        _run("s_getpc_b64 s[4:5]\ns_lshl_b32 s6, s4, 1")


def test_the_trace_ends_where_the_summation_ends():
    """Nothing behind the end label runs, and a text that could read behind it is refused."""
    trace = _run("s_mov_b32 s4, 1")
    assert trace.end == "summation end" and len(trace.lines) == 1
    assert _run("s_endpgm\ns_mov_b32 s4, 1").end == "s_endpgm"
    load = "\nv_mov_b32 v4, 0\nv_mov_b32 v5, 0\nglobal_load_dword v6, v[4:5], off"
    for tail in (load, "\ns_branch label_Before"):
        kernel = Kernel(_HEAD % {"user": 2, "preload": 0} + "label_Before:\ns_nop 0" + _TAIL[:-10] + tail)
        assert kernel.reads_after_summation()
        with pytest.raises(TraceError, match="an operand read can follow the end of the summation"):
            trace_wave(kernel, _KERNARG)


# ---- scalar instructions -----------------------------------------------------------------------

def test_scalar_carry_chain():
    """S_ADD_U32: "SCC = unsigned overflow/carry-out for S_ADDC_U32"; S_ADDC_U32: "D.u = S0.u + S1.u + SCC";
    S_SUB_U32: "SCC = (S1.u > S0.u ? 1 : 0)"; S_SUBB_U32: "D.u = S0.u - S1.u - SCC"."""
    add = "s_mov_b32 s4, 0xfffffff0\ns_mov_b32 s5, 7\ns_add_u32 s6, s4, 0x20\ns_addc_u32 s7, s5, 0"
    assert (_value(add, "s6"), _value(add, "s7"), _scc(add)) == (0x10, 8, 0)
    assert _scc("s_mov_b32 s4, -1\ns_mov_b32 s5, 0\ns_cmp_eq_u32 s5, 0\ns_addc_u32 s6, s4, s5") == 1
    sub = "s_mov_b32 s4, 5\ns_mov_b32 s5, 9\ns_sub_u32 s6, s4, 6\ns_subb_u32 s7, s5, 0"
    assert (_value(sub, "s6"), _value(sub, "s7")) == (0xffffffff, 8)


def test_scalar_products():
    """S_MUL_I32: "D.i = S0.i * S1.i" (the low half); S_MUL_HI_U32: "D.u = (S0.u * S1.u) >> 32". Neither sets SCC."""
    body = "s_mov_b32 s4, 0x01000001\ns_mov_b32 s5, 0x100\ns_cmp_eq_u32 s4, s4\n" \
           "s_mul_i32 s6, s4, s5\ns_mul_hi_u32 s7, s4, s5"
    assert (_value(body, "s6"), _value(body, "s7"), _scc(body)) == (0x100, 1, 1)
    assert _value("s_mov_b32 s4, -1\ns_mul_hi_u32 s7, s4, s4", "s7") == 0xfffffffe


def test_scalar_shift_counts_are_masked():
    """S_LSHL_B32: "D.u = S0.u << S1.u[4:0]"; S_LSHL_B64: "D.u64 = S0.u64 << S1.u[5:0]";
    S_LSHR_B32: "D.u = S0.u >> S1.u[4:0]"; each "SCC = 1 if result is non-zero"."""
    assert _value("s_mov_b32 s4, 3\ns_mov_b32 s5, 33\ns_lshl_b32 s6, s4, s5", "s6") == 6
    assert _value("s_mov_b32 s4, 0x80000003\ns_mov_b32 s5, 33\ns_lshr_b32 s6, s4, s5", "s6") == 0x40000001
    wide = "s_mov_b32 s4, 0x80000001\ns_mov_b32 s5, 0\ns_mov_b32 s8, 67\ns_lshl_b64 s[6:7], s[4:5], s8"
    assert (_value(wide, "s6"), _value(wide, "s7"), _scc(wide)) == (8, 4, 1)
    assert _scc("s_mov_b32 s4, 0x80000000\ns_lshl_b32 s6, s4, 1") == 0


def test_scalar_selects():
    """S_CMOV_B32: "(SCC) then D.u = S0.u; else NOP"; S_CSELECT_B32: "D.u = SCC ? S0.u : S1.u"."""
    body = "s_mov_b32 s4, 1\ns_mov_b32 s5, 2\ns_cmp_%s_u32 s4, 1\ns_cmov_b32 s5, 9\ns_cselect_b32 s6, s4, s5"
    assert (_value(body % "eq", "s5"), _value(body % "eq", "s6")) == (9, 1)
    assert (_value(body % "lg", "s5"), _value(body % "lg", "s6")) == (2, 2)


def test_scalar_bit_fields():
    """S_BFM_B32: "D.u = ((1 << S0.u[4:0]) - 1) << S1.u[4:0]"; S_BFE_U32: "S1[4:0] is field offset,
    S1[22:16] is field width"; S_FF1_I32_B32: "the bit position of the first one from the LSB",
    "If no ones are found, return -1"; S_SEXT_I32_I16; S_ABS_I32: "SCC = 1 if result is non-zero"."""
    assert _value("s_mov_b32 s4, 3\ns_bfm_b32 s6, s4, 4", "s6") == 0x70
    assert _value("s_mov_b32 s4, 0xabcd1234\ns_bfe_u32 s6, s4, 0x80008", "s6") == 0x12
    assert _value("s_mov_b32 s4, 0x50\ns_ff1_i32_b32 s6, s4", "s6") == 4
    assert _value("s_mov_b32 s4, 0\ns_ff1_i32_b32 s6, s4", "s6") == 0xffffffff
    assert _value("s_mov_b32 s4, 0x1fff8\ns_sext_i32_i16 s6, s4", "s6") == 0xfffffff8
    assert _value("s_mov_b32 s4, -8\ns_abs_i32 s6, s4", "s6") == 8 and _scc("s_mov_b32 s4, 0\ns_abs_i32 s6, s4") == 0


def test_scalar_comparisons_are_signed_or_unsigned_by_name():
    for name, a, b, expected in [("gt_u32", -1, 1, 1), ("gt_i32", -1, 1, 0), ("ge_i32", 0, 0, 1), ("lt_u32", 1, 2, 1),
                                 ("le_i32", -2, -3, 0), ("lg_u32", 5, 5, 0), ("eq_i32", 5, 5, 1)]:
        assert _scc("s_mov_b32 s4, %d\ns_mov_b32 s5, %d\ns_cmp_%s s4, s5" % (a, b, name)) == expected, name
    assert _scc("s_mov_b32 s4, 1\ns_cmpk_eq_u32 s4, 1") == 1 and _scc("s_mov_b32 s4, 7\ns_cmpk_gt_u32 s4, 7") == 0
    wide = "s_mov_b64 s[4:5], -1\ns_mov_b32 s6, -1\ns_mov_b32 s7, %d\ns_cmp_eq_u64 s[4:5], s[6:7]"
    assert _scc(wide % -1) == 1 and _scc(wide % 0) == 0


def test_minimum_and_maximum_report_which_operand_won():
    """S_MIN_U32: "SCC = 1 if S0 is chosen as the minimum value"; S_MAX_I32 likewise for the maximum."""
    smaller = "s_mov_b32 s4, 3\ns_min_u32 s6, s4, 9"
    assert _value(smaller, "s6") == 3 and _scc(smaller) == 1
    assert _scc("s_mov_b32 s4, 9\ns_min_u32 s6, s4, 9") == 0
    assert _value("s_mov_b32 s4, -3\ns_max_i32 s6, s4, 2", "s6") == 2


_PAIRS = "s_mov_b32 s4, 0xf0f0\ns_mov_b32 s5, 3\ns_mov_b32 s6, 0xff00\ns_mov_b32 s7, 1\n"


@pytest.mark.parametrize("body, source, expected", [
    (_PAIRS + "s_and_b64 s[8:9], s[4:5], s[6:7]", "s[8:9]", 0x10000f000),
    (_PAIRS + "s_or_b64 s[8:9], s[4:5], s[6:7]", "s[8:9]", 0x30000fff0),
    (_PAIRS + "s_xor_b64 s[8:9], s[4:5], s[6:7]", "s[8:9]", 0x200000ff0),
    (_PAIRS + "s_mov_b32 s8, 68\ns_lshr_b64 s[8:9], s[4:5], s8", "s[8:9]", 0x30000f0f),   # the count is S1[5:0]
    (_PAIRS + "s_or_b32 s8, s4, s6", "s8", 0xfff0),
    (_PAIRS + "s_xor_b32 s8, s4, s6", "s8", 0x0ff0),
    (_PAIRS + "s_not_b32 s8, s4", "s8", 0xffff0f0f),
    ("s_mov_b32 s4, 0x80000000\ns_ashr_i32 s8, s4, 36", "s8", 0xf8000000),                 # the sign fills
    ("s_mov_b32 s4, 0x180\ns_sext_i32_i8 s8, s4", "s8", 0xffffff80),
    ("s_mov_b32 s4, 3\ns_max_u32 s8, s4, 9", "s8", 9),
    ("s_mov_b32 s4, -3\ns_min_i32 s8, s4, 2", "s8", 0xfffffffd),
])
def test_bitwise_and_wide_scalar_instructions(body, source, expected):
    """The remaining scalar instructions with a model, each as the ISA describes it."""
    assert _value(body, source) == expected


def test_bit_tests_and_branches_on_masks():
    """S_BITCMP1_B32: "SCC = (S0.u[S1.u[4:0]] == 1)"; S_CBRANCH_EXECZ: "if (EXEC == 0)";
    S_CBRANCH_VCCNZ: "if (VCC != 0)"."""
    bit = "s_mov_b32 s4, 0x10\ns_bitcmp%d_b32 s4, 36"
    assert _scc(bit % 1) == 1 and _scc(bit % 0) == 0
    body = """
    s_mov_b32 s9, 1
    v_cmpx_gt_u32 vcc, v0, 99
    s_cbranch_execnz label_Wrong
    s_cbranch_vccnz label_Wrong
    s_cbranch_execz label_Right
    label_Wrong:
    s_mov_b32 s9, 2
    label_Right:
    s_mov_b64 exec, -1
    v_cmpx_lt_u32 vcc, v0, 5
    s_cbranch_execz label_Wrong
    s_cbranch_vccnz label_Done
    s_mov_b32 s9, 3
    label_Done:
    s_mov_b64 exec, -1
    """
    assert _value(body, "s9") == 1


# ---- vector instructions -----------------------------------------------------------------------

def test_vector_carry_chain_is_per_lane():
    """V_ADD_CO_U32: "VCC[threadId] = unsigned overflow or carry-out for V_ADDC_U32";
    V_ADDC_CO_U32: "D.u = S0.u + S1.u + VCC[threadId]". A lane carries when its low sum passes 2^32."""
    body = "v_lshlrev_b32 v4, 28, v0\nv_mov_b32 v5, 1\n" \
           "v_add_co_u32 v6, vcc, v4, v4\nv_addc_co_u32 v7, vcc, v5, 0, vcc"
    low = [(lane % 16) << 29 for lane in range(64)]     # twice v4, before it is cut to 32 bits
    assert _lanes(body, "v[6:7]") == [x & 0xffffffff | (1 + (x >> 32)) << 32 for x in low]
    assert _mask(body) == 0
    assert _mask("v_lshlrev_b32 v4, 28, v0\nv_add_co_u32 v6, vcc, v4, v4") == sum(
        1 << lane for lane in range(64) if low[lane] >> 32)
    borrow = "v_sub_co_u32 v6, vcc, v0, 8\nv_mov_b32 v5, 5\nv_subb_co_u32 v7, vcc, v5, 0, vcc"
    assert _lanes(borrow, "v[6:7]")[7:9] == [0xffffffff | 4 << 32, 5 << 32]


def test_a_carry_that_is_not_the_lower_halfs_is_reported():
    """The upper half of a sum must find in VCC what the lower half, the register below it, left there."""
    pair = "v_add_co_u32 v6, vcc, v0, v0\n%sv_addc_co_u32 v7, vcc, v0, 0, vcc"
    assert _run(pair % "v_mov_b32 v9, v0\ns_nop 0\n").stray_carries == []
    stray = _run(pair % "v_cmp_eq_u32 vcc, v0, 1\n").stray_carries
    assert len(stray) == 1 and "takes the VCC of line" in stray[0] and stray[0].endswith(": v_cmp_eq_u32 vcc, v0, 1")
    assert len(_run(pair.replace("v7", "v8") % "").stray_carries) == 1


def test_vector_products_and_shifts():
    """V_MUL_LO_U32, V_MUL_HI_U32: "(S0.u * S1.u) >> 32"; V_MUL_U32_U24: "S0.u[23:0] * S1.u[23:0]";
    V_LSHLREV_B32: "D.u = S1.u << S0.u[4:0]"; V_LSHLREV_B64: "D.u64 = S1.u64 << S0.u[5:0]";
    V_LSHL_ADD_U32: "D.u = (S0.u << S1.u[4:0]) + S2.u"."""
    body = "s_mov_b32 s4, 0x80000001\nv_mul_lo_u32 v4, s4, v0\nv_mul_hi_u32 v5, s4, v0"
    assert _lanes(body, "v[4:5]") == [0x80000001 * lane for lane in range(64)]
    assert _value("v_mov_b32 v4, 0xff000003\nv_mul_u32_u24 v5, v4, 0x40", "v5") == 0xc0
    assert _value("v_mov_b32 v4, 3\nv_lshlrev_b32 v5, 33, v4", "v5") == 6
    assert _value("v_mov_b32 v4, 0xc0000001\nv_lshrrev_b32 v5, 34, v4", "v5") == 0x30000000
    wide = "v_mov_b32 v4, 0xc0000001\nv_mov_b32 v5, 1\nv_lshlrev_b64 v[4:5], 67, v[4:5]"
    assert _value(wide, "v[4:5]") == 0xe00000008
    assert _lanes("v_lshl_add_u32 v4, v0, 35, v0", "v4") == [9 * lane for lane in range(64)]


def test_cmpx_writes_exec_and_only_lanes_that_are_on_take_part():
    """V_CMPX_*: "EXEC,D.u64[threadID] = (S0 < S1); D = VCC in VOPC encoding". A lane that is off
    reads nothing and keeps its registers; s_mov_b64 exec, -1 turns every lane on again."""
    body = "v_mov_b32 v4, 0x4000\nv_mov_b32 v5, 0\nv_mov_b32 v6, 7\nv_cmpx_lt_u32 vcc, v0, 16\n" \
           "v_mov_b32 v6, 9\nglobal_load_dword v8, v[4:5], off\nv_cmpx_ge_u32 exec, v0, 8\n" \
           "global_load_dword v8, v[4:5], off\ns_mov_b64 exec, -1\nv_mov_b32 v9, v6"
    trace = _run(body + "\nv_mov_b32 v7, 0\nglobal_load_dword v8, v[6:7], off")
    assert [sum(read.active) for read in trace.reads] == [16, 8, 64]
    assert list(trace.reads[1].active) == [8 <= lane < 16 for lane in range(64)]
    assert list(trace.reads[2].addresses) == [9 if lane < 16 else 7 for lane in range(64)]
    assert _value("v_cmpx_lt_u32 vcc, v0, 16\ns_mov_b64 s[10:11], vcc\ns_mov_b64 exec, -1", "s[10:11]") == 0xffff
    wide = "v_mov_b32 v4, v0\nv_mov_b32 v5, 1\nv_mov_b32 v6, 3\nv_mov_b32 v7, 1\nv_cmpx_lt_u64 vcc, v[4:5], v[6:7]\n" \
           "s_or_saveexec_b64 vcc, s[20:21]"
    assert _mask("s_mov_b64 s[20:21], -1\n" + wide) == 7


def test_saveexec_keeps_the_old_exec():
    """S_OR_SAVEEXEC_B64: "D.u64 = EXEC; EXEC = S0.u64 | EXEC; SCC = 1 if the new value of EXEC is non-zero";
    S_AND_SAVEEXEC_B64 with &."""
    body = "s_mov_b64 s[20:21], -1\nv_cmpx_lt_u32 vcc, v0, 4\ns_or_saveexec_b64 s[22:23], s[20:21]\n" \
           "v_mov_b32 v4, 0\nv_mov_b32 v5, 0\nglobal_load_dword v8, v[4:5], off"
    assert sum(_run(body).reads[0].active) == 64 and _value(body, "s[22:23]") == 15 and _scc(body) == 1
    body = "v_cmp_lt_u32 s[20:21], v0, 4\nv_cmp_gt_u32 s[22:23], v0, 1\ns_mov_b64 exec, s[22:23]\n" \
           "s_and_saveexec_b64 s[24:25], s[20:21]\nv_mov_b32 v4, 0\nv_mov_b32 v5, 0\n" \
           "global_load_dword v8, v[4:5], off\ns_mov_b64 exec, -1"
    assert list(_run(body).reads[0].active) == [lane in (2, 3) for lane in range(64)]
    assert _value(body, "s[24:25]") == 0xfffffffffffffffc


def test_selection_by_mask_and_reading_one_lane():
    """V_CNDMASK_B32: "D.u = (VCC[i] ? S1.u : S0.u)"; V_READFIRSTLANE_B32: "Lane# = FindFirst1fromLSB(exec)
    (Lane# = 0 if exec is zero)"."""
    body = "v_cmp_lt_u32 s[16:17], v0, 3\nv_mov_b32 v4, 100\nv_cndmask_b32 v5, v4, v0, s[16:17]"
    assert _lanes(body, "v5") == [lane if lane < 3 else 100 for lane in range(64)]
    first = "v_cmpx_ge_u32 exec, v0, 5\nv_readfirstlane_b32 s4, v0\ns_mov_b64 exec, -1"
    assert _value(first, "s4") == 5 and _value("v_readlane_b32 s4, v0, 9", "s4") == 9


@pytest.mark.parametrize("body, source, expected", [
    ("v_add3_u32 v4, v0, v0, 5", "v4", lambda lane: 2 * lane + 5),
    ("v_add_lshl_u32 v4, v0, 1, 34", "v4", lambda lane: (lane + 1) << 2),                  # the count is S2[4:0]
    ("v_mov_b32 v4, 0x80000000\nv_ashrrev_i32 v5, 36, v4", "v5", lambda lane: 0xf8000000),
    ("v_mov_b32 v4, 0xf0\nv_mov_b32 v5, 3\nv_lshrrev_b64 v[6:7], 68, v[4:5]", "v[6:7]", lambda lane: 0x3000000f),
    ("v_min_u32 v4, v0, 7", "v4", lambda lane: min(lane, 7)),
    ("v_max_u32 v4, v0, 7", "v4", lambda lane: max(lane, 7)),
    ("v_not_b32 v4, v0", "v4", lambda lane: ~lane & 0xffffffff),
    ("v_or_b32 v4, v0, 0x100", "v4", lambda lane: lane | 0x100),
    ("v_subrev_u32 v4, v0, 100", "v4", lambda lane: 100 - lane),                          # D = S1 - S0
])
def test_more_vector_instructions(body, source, expected):
    """The remaining vector instructions with a model, each as the ISA describes it."""
    assert _lanes(body, source) == [expected(lane) for lane in range(64)]


@pytest.mark.parametrize("body, expected", [
    ("v_mov_b32 v4, -1\nv_cmp_lt_i32 vcc, v4, 0", 0xffffffffffffffff),
    ("v_mov_b32 v4, -1\nv_cmp_lt_u32 vcc, v4, 0", 0),
    ("v_cmp_ne_u32 vcc, v0, 3", 0xfffffffffffffff7),
    ("v_mov_b32 v4, v0\nv_mov_b32 v5, -1\nv_cmp_lt_i64 vcc, v[4:5], 0", 0xffffffffffffffff),
    ("v_mov_b32 v4, v0\nv_mov_b32 v5, -1\nv_cmp_le_u64 vcc, v[4:5], 0", 0),
    ("v_mov_b32 v4, v0\nv_mov_b32 v5, 0\nv_mov_b32 v6, 9\nv_mov_b32 v7, 0\nv_cmp_ge_u64 vcc, v[4:5], v[6:7]",
     0xfffffffffffffe00),
    ("v_cmpx_ne_u32 vcc, v0, 3\ns_mov_b64 s[10:11], exec\ns_mov_b64 exec, -1\ns_mov_b64 vcc, s[10:11]",
     0xfffffffffffffff7),
])
def test_vector_comparisons_are_signed_or_unsigned_and_32_or_64_bits_by_name(body, expected):
    assert _mask(body) == expected


_DIVIDE_F32 = """
s_mov_b32 s16, %(divisor)d
s_mov_b32 s17, %(dividend)d
v_cvt_f32_u32 v30, s16
v_rcp_iflag_f32 v30, v30
v_mov_b32 v31, 0x4f7ffffe
v_mul_f32 v30, v31, v30
v_cvt_u32_f32 v30, v30
v_mul_lo_u32 v31, v30, s16
v_sub_u32 v31, 0, v31
v_mul_hi_u32 v31, v30, v31
v_add_u32 v30, v30, v31
v_mul_hi_u32 v30, s17, v30
v_mul_lo_u32 v31, v30, s16
v_sub_u32 v31, s17, v31
v_cmpx_ge_u32 exec, v31, s16
v_add_u32 v30, 1, v30
v_sub_u32 v31, v31, s16
s_mov_b64 exec, -1
v_cmpx_ge_u32 exec, v31, s16
v_add_u32 v30, 1, v30
v_sub_u32 v31, v31, s16
s_mov_b64 exec, -1
v_readfirstlane_b32 s18, v30
v_readfirstlane_b32 s19, v31
"""
_DIVIDE_F64 = """
s_mov_b32 s16, %(divisor)d
s_mov_b32 s17, %(dividend)d
v_cvt_f64_u32 v[30:31], s16
v_rcp_f64 v[30:31], v[30:31]
v_cvt_f64_u32 v[32:33], s17
v_mul_f64 v[30:31], v[30:31], v[32:33]
v_cvt_u32_f64 v30, v[30:31]
v_mul_lo_u32 v31, v30, s16
v_sub_u32 v32, s17, v31
v_cmpx_ge_u32 exec, v32, s16
v_add_u32 v30, v30, 1
s_mov_b64 exec, -1
v_mul_lo_u32 v31, v30, s16
v_sub_u32 v32, s17, v31
v_readfirstlane_b32 s18, v30
v_readfirstlane_b32 s19, v32
"""
_DIVISIONS = [(0, 1), (1, 1), (7, 8), (8, 8), (9, 8), (255, 16), (1000, 7), (4095, 4095), (4096, 4095), (65535, 3),
              (16777215, 5), (16777217, 3), (100000007, 10007), (0xffffffff, 1), (0xffffffff, 3), (0xffffffff, 7),
              (0xffffffff, 0xffff), (0xfffffffe, 0xffffffff), (0xffffffff, 0xffffffff), (0x80000000, 0x7fffffff),
              (0xdeadbeef, 12345), (3 * 715827882, 3), (3 * 715827882 + 2, 3)]


@pytest.mark.parametrize("reciprocal", ["nearest", "below", "above"])
@pytest.mark.parametrize("text", [_DIVIDE_F32, _DIVIDE_F64], ids=["v_rcp_iflag_f32", "v_rcp_f64"])
def test_the_kernels_integer_divisions_do_not_depend_on_how_the_reciprocal_rounds(text, reciprocal):
    """The two division sequences TensileLite writes (around a single and a double reciprocal) give
    the quotient and the remainder whichever float next to 1/divisor the hardware returns."""
    for dividend, divisor in _DIVISIONS:
        body = text % {"dividend": dividend, "divisor": divisor}
        got = _value(body, "s18", reciprocal=reciprocal), _value(body, "s19", reciprocal=reciprocal)
        assert got == divmod(dividend, divisor), (dividend, divisor)


def test_float_conversions_used_by_the_divisions():
    """V_CVT_F32_U32: "D.f = (float)S0.u"; V_CVT_U32_F32: "Out-of-range floating point values
    (including infinity) saturate. NaN is converted to 0"; V_CMP_EQ_F64 for the test of alpha."""
    assert _value("v_mov_b32 v4, 16777217\nv_cvt_f32_u32 v5, v4", "v5") == 0x4b800000   # rounds to even
    assert _value("v_mov_b32 v4, 0x4f800000\nv_cvt_u32_f32 v5, v4", "v5") == 0xffffffff
    assert _value("v_mov_b32 v4, 0x7fc00000\nv_cvt_u32_f32 v5, v4", "v5") == 0
    assert _value("v_mov_b32 v4, 0x40f00000\nv_cvt_u32_f32 v5, v4", "v5") == 7             # 7.5 truncates
    zero = "s_mov_b32 s4, 0\ns_mov_b32 s5, %s\nv_cmp_eq_f64 vcc, s[4:5], 0.0"
    assert _mask(zero % "0x80000000") == 0xffffffffffffffff and _mask(zero % "0x3ff00000") == 0


def test_a_read_records_address_bytes_and_operand():
    """global_load_dword*: the address is the 64-bit VGPR pair plus the signed 13-bit offset."""
    body = """
    .set vgprGlobalReadAddrB, 4
    v_mov_b32 v[vgprGlobalReadAddrB+2+0], 0xfffffff0
    v_mov_b32 v[vgprGlobalReadAddrB+2+1], 0x7f
    global_load_dwordx4 v[8:11], v[vgprGlobalReadAddrB+2:vgprGlobalReadAddrB+2+1], off
    global_load_dwordx2 v[8:9], v[6:7], off offset:-16
    """
    first, second = _run(body).reads
    assert (first.tensor, first.nbytes, first.index, first.addresses[5]) == ("B", 16, 0, 0x7ffffffff0)
    assert (second.tensor, second.nbytes, second.addresses[5]) == ("", 8, 0x7fffffffe0)
    assert first.text.startswith("global_load_dwordx4 v[8:11]") and UNKNOWN not in first.addresses
