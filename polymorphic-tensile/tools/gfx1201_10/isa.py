#!/usr/bin/env python3
"""Usage: tools/gfx1201_10/cpu.sh -m gfx1201_10.isa. CPU-only source probes; no target assembly or launch."""

from contextlib import contextmanager, redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
import re

import rocisa
from emit_test_helpers import emit_asm
from test_TDMFuse import _isaWithGfx1250Caps
from toolchain_test_helpers import shared_assembler, shared_isa_info_map
from tensilelite.Common.Architectures import gfxToIsa
from tensilelite.Common.GlobalParameters import assignGlobalParameters

from feature_enable import LOGIC_ROOT, edited_params, load_states
from gfx1201_10.panel import DATA
from graph_origami.evidence import encode, require, sha


FAMILY = LOGIC_ROOT / 'gfx1250/gfx1250'
REFERENCE = gfxToIsa('gfx1250')
VERSION = (12, 6, 0)
FIELDS = ('asmCaps', 'archCaps', 'regCaps', 'asmBugs')
FIXTURES = {
    'ga2': ('Equality/gfx1250_Cijk_Alik_Bljk_BBS_BH_UserArgs.yaml', 0),
    'ga3': ('Equality/gfx1250_Cijk_Alik_Bljk_BBS_BH_UserArgs.yaml', 8),
    'grouped': ('GridBased/gfx1250_Cijk_Alik_Bljk_HHS_BH_Bias_GG_HA_S_SAV_UserArgs.yaml', 0),
    'fp64': ('GridBased/gfx1250_Cijk_Alik_Bljk_D_B_UserArgs.yaml', 0),
}


@contextmanager
def fixture():
    assembler = shared_assembler()
    reference = shared_isa_info_map('gfx1250')
    target, caps = _isaWithGfx1250Caps(reference, VERSION)
    with redirect_stdout(StringIO()):
        assignGlobalParameters({}, reference)
    engine = rocisa.rocIsa.getInstance()
    original = engine.getData()
    key = next(key for key in original if tuple(key) == REFERENCE)
    borrowed = type(key)()
    for position, value in enumerate(target):
        borrowed[position] = value
    require(tuple(borrowed) == VERSION and not any(tuple(name) == VERSION for name in original), 'unexpected cache')
    engine.setData({**original, borrowed: original[key]})
    try:
        native = {tuple(key): info for key, info in engine.getData().items()}
        require(all(getattr(native[VERSION], field) == getattr(native[REFERENCE], field)
                    == getattr(caps[target], field) for field in FIELDS), 'capability mismatch')
        yield assembler, caps, target
    finally:
        engine.setData(original)


def generate(assembler, caps, problem, state, isa, edits=None):
    params = edited_params(deepcopy(state), deepcopy(problem), edits or {})
    params['ISA'] = isa
    params['AssignedDerivedParameters'] = params['AssignedProblemIndependentDerivedParameters'] = False
    log = StringIO()
    try:
        with redirect_stdout(log):
            solution, source = emit_asm(caps, assembler, params)
    except Exception as error:
        reasons = re.findall(r'reject: (.+)', log.getvalue())
        if reasons and 'Any rejection of a LibraryLogic' in str(error):
            return None, None, reasons[0]
        raise
    if not solution.get('Valid'):
        return None, None, str(solution.get('RejectReason', 'invalid'))
    require(tuple(solution['ISA']) == tuple(isa), 'silent ISA change')
    require(f'.amdgcn_target "amdgcn-amd-amdhsa--gfx12{isa[1]}0"' in source, 'missing or wrong target')
    return solution, source, None


def capability_record(caps, target):
    return dict(reference=list(REFERENCE), target=list(target),
                copied={field: sha(encode(dict(getattr(caps[target], field)))) for field in FIELDS},
                native_binding=sha(Path(rocisa._rocisa.__file__).read_bytes()),
                scheduler={str(tuple(isa)): rocisa.isSupportedByStinkyTofu(tuple(isa)) for isa in (REFERENCE, target)})


if __name__ == '__main__':
    with fixture() as (assembler, caps, target):
        print(capability_record(caps, target), flush=True)
        for name, (path, index) in FIXTURES.items():
            problem, _, states = load_states(FAMILY / path)
            for isa in (REFERENCE, target):
                solution, source, reason = generate(assembler, caps, problem, states[index], isa)
                print(name, tuple(isa), reason or len(source), flush=True)
                if source:
                    (DATA / f'{name}-{isa[1]}.s').write_text(source)
