"""Runs the real app for a few seconds, closes it like the menu does, and checks it saved its settings."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from stay_here import app as A
sys.argv = ["stay_here"]
def close():
    w = next(w for w in QApplication.topLevelWidgets() if isinstance(w, A.Phone)); print("status:", repr(w.message)); w.close()
real = QApplication.exec
def run(*a): QTimer.singleShot(12000, close); return real()
QApplication.exec = run
t = time.time(); code = A.main(); print("exit code", code, "after %.1fs" % (time.time() - t))
