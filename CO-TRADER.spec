# -*- mode: python ; coding: utf-8 -*-
# Build with: pyinstaller --clean CO-TRADER.spec
from PyInstaller.utils.hooks import collect_submodules

a = Analysis(
    ["main.py"],
    datas=[("sl_learning.html", "."), ("tp_learning.html", ".")],
    hiddenimports=[
        # Helper processes, started by name (see app_paths.py).
        "listener_precise",
        "ui",
        "live_pnl_tracker",
        "openpyxl",
        *collect_submodules("google.genai"),
    ],
    excludes=["pytest", "IPython", "jupyter", "notebook", "scipy", "sklearn", "torch", "tensorflow"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name="CO-TRADER",
    console=False,
    upx=False,
)
