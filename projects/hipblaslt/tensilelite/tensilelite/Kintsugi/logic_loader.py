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
    logic, _ = _load_with_type(logic_file)
    return logic


def _load_with_type(logic_file: str | Path) -> tuple[LibraryIO.LibraryLogic, str]:
    """Retain the matching mode that LibraryIO normalizes to Matching."""
    filename = str(logic_file)
    data = LibraryIO.read(filename, customizedLoader=True)
    if isinstance(data, list):
        data = LibraryIO.parseLibraryLogicList(data, filename)
    if not isinstance(data, dict) or data.get("ArchitectureName") != "gfx942":
        raise ValueError("Kintsugi expects gfx942 library logic")
    if data.get("ExactLogic") and data.get("IndexOrder") != [2, 3, 0, 1]:
        raise ValueError("Expected M, N, batch, K exact logic (IndexOrder [2, 3, 0, 1])")
    if not isinstance(data.get("Solutions"), list):
        raise ValueError("Expected a Solutions list")
    for ordinal, row in enumerate(data.get("ExactLogic") or []):
        match row:
            case [[dim_m, dim_n, batch, dim_k, *_], [slot, *_]]:
                if type(slot) is not int or not 0 <= slot < len(data["Solutions"]):
                    raise ValueError(f"ExactLogic[{ordinal}] references an invalid solution slot")
                if any(type(dim) is not int for dim in (dim_m, dim_n, batch, dim_k)):
                    raise ValueError(f"ExactLogic[{ordinal}] requires integer dimensions")
            case _:
                raise ValueError(f"Invalid ExactLogic[{ordinal}] row")
    library_type = data.get("LibraryType")
    if library_type == "Matching":
        library = data.get("Library")
        library_type = library.get("distance") if isinstance(library, dict) else None
    if not isinstance(library_type, str) or not library_type:
        raise ValueError("Expected a library type or matching distance")
    compiler = validateToolchain(ToolchainDefaults.CXX_COMPILER)
    assembler = Assembler(Path(compiler), globalParameters["CodeObjectVersion"])
    capabilities = makeIsaInfoMap([gfxToIsa("gfx942")], compiler)
    logic = LibraryIO.parseLibraryLogicData(
        data,
        filename,
        assembler,
        splitGSU=False,
        printSolutionRejectionReason=False,
        printIndexAssignmentInfo=False,
        isaInfoMap=capabilities,
        lazyLibraryLoading=False,
    )
    if len(logic.solutions) != len(data["Solutions"]):
        raise ValueError("LibraryIO skipped a solution; exact row positions are no longer safe")
    return logic, library_type
