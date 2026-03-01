"""
main.py
────────
Application entry point.
Run this file to start the Kansha Mess Inventory System.

Usage (from Anaconda Prompt):
    python main.py
"""

import sys
import os

# Ensure project root is in path
sys.path.insert(0, os.path.dirname(__file__))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QIcon
from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Kansha Mess Inventory")
    app.setOrganizationName("Kansha Solutions")

    # App icon (if logo exists)
    logo_path = os.path.join(os.path.dirname(__file__), "Kansha_Solutions_logo.png")
    if os.path.exists(logo_path):
        app.setWindowIcon(QIcon(logo_path))

    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
