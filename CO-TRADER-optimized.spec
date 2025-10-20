# -*- mode: python ; coding: utf-8 -*-
# CO-TRADER Production Build Configuration
# Optimized for maximum performance and minimal size

import sys
from pathlib import Path

block_cipher = None

# Production optimizations
excludes_list = [
    # Development and testing modules
    'pytest', 'unittest', 'doctest', 'pdb', 'pydoc',
    # Unused standard library modules
    'email', 'xml.sax', 'xml.dom', 'xml.parsers.expat',
    'turtle', 'curses', 'distutils', 'setuptools',
    # Large unused modules
    'scipy', 'sklearn', 'tensorflow', 'torch',
    # Debugging modules
    'IPython', 'jupyter', 'notebook',
    # Unused GUI frameworks
    'PySide2', 'PySide6', 'PyQt5', 'PyQt6',
    # Development tools
    'pylint', 'flake8', 'black', 'mypy'
]

# Essential hidden imports for production
production_hiddenimports = [
    # Core GUI
    'tkinter', 'tkinter.ttk', 'tkinter.filedialog', 'tkinter.messagebox',
    # Data processing
    'pandas', 'numpy', 'matplotlib', 'mplfinance',
    # Networking
    'requests', 'websockets', 'aiohttp', 'asyncio',
    # Database
    'sqlite3',
    # Environment
    'python-dotenv', 'dotenv',
    # System
    'threading', 'subprocess', 'pathlib',
    'json', 'time', 'datetime', 'os', 'sys',
    # Core Python types
    'typing', 'collections',
    # Matplotlib backends (optimized)
    'matplotlib.backends.backend_tkagg'
]

a = Analysis(
    ['main.py'],
    pathex=[str(Path.cwd())],
    binaries=[],
    datas=[
        ('requirements.txt', '.'),
        ('README.md', '.'),
        ('sl_learning.html', '.'),
        ('tp_learning.html', '.'),
        ('*.py', '.'),
    ],
    hiddenimports=production_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes_list,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# Remove unnecessary files and optimize
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='CO-TRADER',
    debug=False,
    bootloader_ignore_signals=False,
    strip=True,  # Strip debug symbols for smaller size
    upx=True,    # Enable UPX compression
    upx_exclude=[
        # Exclude these from UPX compression to prevent issues
        'vcruntime*.dll',
        'msvcp*.dll',
        'python*.dll'
    ],
    runtime_tmpdir=None,
    console=False,  # No console window for production
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,  # Add icon=None or specify a .ico file
)