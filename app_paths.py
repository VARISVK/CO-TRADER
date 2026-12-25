"""Locate bundled files and start the helper processes, from source or from the exe."""

import os
import runpy
import sys
from typing import List

CHILD_MODULES = ("listener_precise", "ui", "live_pnl_tracker")
_CHILD_FLAG = "--child"


def resource_path(name: str) -> str:
    """Absolute path of a file shipped with the app."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), name)


def child_command(module: str) -> List[str]:
    """Command that runs a helper module in a new process.

    In the packaged exe, sys.executable is the app itself rather than Python.
    """
    if getattr(sys, "frozen", False):
        return [sys.executable, _CHILD_FLAG, module]
    return [sys.executable, resource_path(f"{module}.py")]


def run_child_if_requested(argv: List[str]) -> bool:
    """Run the helper named on the exe's command line. False if none was asked for."""
    if len(argv) != 3 or argv[1] != _CHILD_FLAG or argv[2] not in CHILD_MODULES:
        return False
    runpy.run_module(argv[2], run_name="__main__")
    return True
