# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Load gfx942 incumbents without selecting, compiling or launching a kernel."""

from pathlib import Path

from .. import LibraryIO
from ..Common.Architectures import gfxToIsa
from ..Common.Capabilities import makeIsaInfoMap
from ..Common.GlobalParameters import globalParameters
from ..Toolchain.Component import Assembler
from ..Toolchain.Validators import ToolchainDefaults, validateToolchain


def load_logic(logic_file: str | Path) -> LibraryIO.LibraryLogic:
    """Use TensileLite's library creation path, including per-library defaults."""
    compiler = validateToolchain(ToolchainDefaults.CXX_COMPILER)
    assembler = Assembler(Path(compiler), globalParameters["CodeObjectVersion"])
    capabilities = makeIsaInfoMap([gfxToIsa("gfx942")], compiler)
    return LibraryIO.parseLibraryLogicFile(
        str(logic_file),
        assembler,
        splitGSU=False,
        printSolutionRejectionReason=False,
        printIndexAssignmentInfo=False,
        isaInfoMap=capabilities,
        lazyLibraryLoading=False,
    )
