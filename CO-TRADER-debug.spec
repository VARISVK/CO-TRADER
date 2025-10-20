# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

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
        'aiohttp',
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
    excludes=[],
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
    strip=False,  # Disable stripping temporarily for debugging
    upx=False,   # Disable UPX temporarily
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,  # Enable console for debugging
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)