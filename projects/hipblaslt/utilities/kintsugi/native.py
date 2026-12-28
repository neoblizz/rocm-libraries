# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""One in-process copy of the scorer's native module per file.

The module registers its types when it is executed, so every caller shares the copy made by
the first one. Nothing is added to ``sys.modules`` or ``sys.path``.
"""

import importlib.machinery
import importlib.util
from pathlib import Path

_EXTENSIONS = {}


def extension(path, name):
    """The extension module in the file ``path``, executed once per process."""
    key = str(Path(path).resolve())
    if key not in _EXTENSIONS:
        loader = importlib.machinery.ExtensionFileLoader(name, key)
        spec = importlib.util.spec_from_file_location(name, key, loader=loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        _EXTENSIONS[key] = module
    return _EXTENSIONS[key]


def is_type_field(key):
    """Whether a problem-type key holds a data type, by the rule the scorer module applies:
    every such field must hold ids of TensileLite's type table, read by a ranking or not."""
    return "DataType" in key or key == "F32XdlMathOp"
