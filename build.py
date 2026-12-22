"""Build a standalone Windows folder: python build.py [output folder]. Needs: pip install pyinstaller"""
import sys
from pathlib import Path

import PyInstaller.__main__

root = Path(__file__).resolve().parent
out = Path(sys.argv[1] if len(sys.argv) > 1 else root / "dist").resolve()
unused = ("QtWebEngineCore", "QtQml", "QtQuick", "Qt3DCore", "QtCharts", "QtMultimedia", "QtPdf", "QtNetwork")
icon = root / "assets" / "stay-here.ico"
args = ["--noconfirm", "--windowed", "--name", "Stay Here", "--paths", str(root), "--icon", str(icon)]
args += ["--distpath", str(out), "--workpath", str(out / "work"), "--specpath", str(out / "work")]
# pymobiledevice3 loads data files and modules by name; PyInstaller cannot see those on its own.
for package in ("pymobiledevice3", "pmd_pytcp", "pytun_pmd3"):
    args += ["--collect-all", package]
args += ["--recursive-copy-metadata", "pymobiledevice3"]
for m in unused:
    args += ["--exclude-module", f"PySide6.{m}"]
PyInstaller.__main__.run([*args, str(root / "stay_here" / "__main__.py")])
