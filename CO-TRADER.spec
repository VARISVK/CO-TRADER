# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

# Production optimizations - exclude unused modules for smaller size
excludes_list = [
    'pytest', 'unittest', 'pdb', 'pydoc', 'doctest',
    'IPython', 'jupyter', 'notebook',
    'scipy', 'sklearn', 'tensorflow', 'torch',
    'PySide2', 'PySide6', 'PyQt5', 'PyQt6'
]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('requirements.txt', '.'),
        ('README.md', '.'),
        ('sl_learning.html', '.'),
        ('tp_learning.html', '.'),
        ('*.py', '.'),
    ],
    hiddenimports=[
        'tkinter',
        'tkinter.ttk',
        'tkinter.filedialog',
        'tkinter.messagebox',
        'matplotlib',
        'matplotlib.pyplot',
        'matplotlib.backends.backend_tkagg',
        'pandas',
        'numpy',
        'requests',
        'sqlite3',
        'websockets',
        'websockets.exceptions',
        'aiohttp',
        'aiohttp.web',
        'asyncio',
        'dotenv',
        'python-dotenv',
        'typing',
        'pathlib',
        'threading',
        'subprocess',
        'logging',
        'json',
        'time',
        'datetime',
        'os',
        'sys',
        'production_config'
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes_list,  # Exclude unused modules
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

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
    strip=True,  # Strip debug symbols for production
    upx=True,
    upx_exclude=[
        'vcruntime*.dll',
        'msvcp*.dll'
    ],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)