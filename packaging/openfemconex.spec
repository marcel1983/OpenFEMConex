# -*- mode: python ; coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0-or-later
# PyInstaller spec, one-folder build:  pyinstaller packaging/openfemconex.spec
#
# A CalculiX executable is bundled when one is found: $OPENFEMCONEX_CCX or ccx on PATH;
# and the CalculiX with PaStiX of packaging/build_ccx_pastix.sh when $OPENFEMCONEX_CCX_PASTIX
# names it (optional solver, see openfemconex.runner.find_ccx_pastix).
import os
import shutil
import sys
from pathlib import Path

import gmsh
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

root = Path(SPECPATH).parent
libname = {"win32": "gmsh-4.15.dll", "darwin": "libgmsh.4.15.dylib"}.get(sys.platform,
                                                                        "libgmsh.so.4.15")
gmsh_dir = Path(gmsh.__file__).resolve().parent
gmsh_lib = next(p for p in (gmsh_dir / libname, gmsh_dir / "lib" / libname,
                            gmsh_dir.parent / libname, gmsh_dir.parent / "lib" / libname,
                            gmsh_dir.parent.parent / libname,
                            gmsh_dir.parent.parent / "lib" / libname,
                            gmsh_dir.parent.parent / "bin" / libname,
                            gmsh_dir.parent.parent / "Lib" / libname) if p.exists())
binaries = [(str(gmsh_lib), ".")]
ccx = os.environ.get("OPENFEMCONEX_CCX") or shutil.which("ccx")
if ccx:
    binaries.append((ccx, "ccx"))
    if sys.platform == "win32":
        # ccx.exe loads its DLLs from its own folder: take the numerical libraries
        # installed next to it, and the gfortran/ARPACK runtime that conda-forge keeps
        # in Library/mingw-w64/bin
        here = Path(ccx).parent
        for dll in here.glob("*.dll"):
            if any(k in dll.name.lower() for k in ("arpack", "blas", "lapack", "spooles",
                                                    "gfortran", "quadmath", "gomp", "omp",
                                                    "winpthread", "gcc", "flang")):
                binaries.append((str(dll), "ccx"))
        mingw = here.parent / "mingw-w64" / "bin"
        for dll in mingw.glob("*.dll") if mingw.is_dir() else ():
            binaries.append((str(dll), "ccx"))
ccx_pastix = os.environ.get("OPENFEMCONEX_CCX_PASTIX")
if ccx_pastix and Path(ccx_pastix).is_file():
    # its libraries (OpenBLAS as libopenblas_ilp64seq, hwloc, gfortran) are found by
    # PyInstaller and land next to the others, on the library path of the application
    binaries.append((ccx_pastix, "ccx-pastix"))
    if ccx_pastix.lower().endswith(".exe"):
        # on Windows the build script leaves the DLLs it needs next to it
        for dll in Path(ccx_pastix).parent.glob("*.dll"):
            binaries.append((str(dll), "ccx-pastix"))

datas = (collect_data_files("openconex") + collect_data_files("pyvista")
         + collect_data_files("latex2mathml") + collect_data_files("pint")
         + collect_data_files("docx") + collect_data_files("openfemconex"))
# openfemconex too: free_joint_catalog and drawing import modules by name, which PyInstaller
# does not see
hidden = (collect_submodules("openconex") + collect_submodules("openfemconex")
          + ["vtkmodules.all", "pyvistaqt"])

a = Analysis(
    [str(root / "packaging" / "launch.py")],
    pathex=[str(root / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden,
    excludes=["tkinter", "matplotlib.tests", "IPython", "PySide6.QtWebEngineCore",
              "PySide6.QtWebEngineWidgets", "PySide6.QtQml", "PySide6.QtQuick"],
)
if sys.platform.startswith("linux"):
    # Use the C++ and GCC runtimes of the system: the copies of the build machine are
    # older than what the system's OpenGL drivers (Mesa) need on newer distributions,
    # and VTK then cannot create its GLX context ("GLXBadFBConfig"/symbol errors).
    SYSTEM_LIBS = ("libstdc++.so", "libgcc_s.so")
    a.binaries = [b for b in a.binaries
                  if not Path(b[0]).name.startswith(SYSTEM_LIBS)]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="openfemconex", console=False,
          upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="openfemconex", upx=False)
if sys.platform == "darwin":
    app = BUNDLE(coll, name="OpenFEMConex.app", bundle_identifier="org.openfemconex.app",
                 info_plist={"NSHighResolutionCapable": True})
