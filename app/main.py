"""
OpenFEA Desktop Application Main Entry Point
Launches the PySide6 Qt GUI application with offline environment setup.
"""

import os
import sys

# Ensure local packages in scratch/openfea are in sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from app.main_window import MainWindow


def main():
    # High-DPI support
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    app = QApplication(sys.argv)
    app.setApplicationName("OpenFEA Studio")
    app.setOrganizationName("OpenFEA Engineering")

    window = MainWindow()

    # If STEP file passed via command line argument, auto-load it
    if len(sys.argv) > 1 and sys.argv[1].lower().endswith((".step", ".stp")):
        step_arg = os.path.abspath(sys.argv[1])
        if os.path.exists(step_arg):
            window.geom_panel.load_step_path(step_arg)

    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
