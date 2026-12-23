# -*- mode: python ; coding: utf-8 -*-

import os
import sys

block_cipher = None

BASE_DIR = os.path.abspath(os.path.join(SPECPATH, ".."))
VENV_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "venv"))

# Locate gmsh dll
gmsh_dll = os.path.join(VENV_DIR, "Lib", "gmsh-4.15.dll")
if not os.path.exists(gmsh_dll):
    # Search in site-packages
    import gmsh
    gmsh_dll = os.path.join(os.path.dirname(gmsh.__file__), "gmsh-4.15.dll")

binaries = []
if os.path.exists(gmsh_dll):
    binaries.append((gmsh_dll, "."))
    binaries.append((gmsh_dll, "gmsh"))

# Include sample test geometries so the application can be tested immediately
datas = [
    (os.path.join(BASE_DIR, "tests", "cantilever_beam.step"), "sample_models"),
    (os.path.join(BASE_DIR, "tests", "tensile_bar.step"), "sample_models"),
    (os.path.join(BASE_DIR, "tests", "plate_with_hole.step"), "sample_models"),
    (os.path.join(BASE_DIR, "tests", "l_bracket.step"), "sample_models"),
]

hidden_imports = [
    "vtkmodules",
    "vtkmodules.all",
    "vtkmodules.qt.QVTKRenderWindowInteractor",
    "vtkmodules.util",
    "vtkmodules.util.numpy_support",
    "pyvista",
    "pyvistaqt",
    "gmsh",
    "scipy.sparse",
    "scipy.sparse.linalg",
    "scipy.spatial",
    "matplotlib.backends.backend_qtagg",
    "PySide6.QtCore",
    "PySide6.QtGui",
    "PySide6.QtWidgets",
    "PySide6.QtOpenGL",
    "PySide6.QtOpenGLWidgets",
]

a = Analysis(
    [os.path.join(BASE_DIR, "app", "main.py")],
    pathex=[BASE_DIR],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "IPython", "jupyter", "tornado"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="OpenFEA",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # Windowed GUI application
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="OpenFEA",
)
