"""
ui/main_window.py
──────────────────
Main application window.
Builds the header, tab bar, status bar and wires all screens together.
UI only — no business logic, no database calls.
"""

import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QTabWidget, QStatusBar, QMessageBox
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap, QFont

from utils.constants import APP_NAME, APP_SUB, LOGO_FILE, C
from utils.helpers import get_stylesheet

# ── Screen imports (built one by one) ────────────────────────
from ui.screens.purchase_screen   import PurchaseScreen
from ui.screens.stock_screen      import StockScreen
from ui.screens.ledger_screen     import LedgerScreen
from ui.screens.reports_screen    import ReportsScreen
from ui.screens.master_screen     import MasterScreen
from ui.screens.alerts_screen     import AlertsScreen
from ui.screens.recycle_bin_screen import RecycleBinScreen


class HeaderWidget(QWidget):
    """Header bar — solid medium green, logo with black removed, title, export button."""

    def __init__(self, on_export):
        super().__init__()
        self.setFixedHeight(80)
        # Single solid medium green — not too dark, not too light
        self.setStyleSheet("background: #2e7d32;")

        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 8, 16, 8)

        # Logo — strip black background before display
        logo_path = os.path.join(os.path.dirname(__file__), '..', LOGO_FILE)
        if os.path.exists(logo_path):
            lbl_logo = QLabel()
            pix = self._remove_black_bg(logo_path)
            lbl_logo.setPixmap(pix)
            lbl_logo.setStyleSheet("background:transparent;")
            lay.addWidget(lbl_logo)
            lay.addSpacing(12)

        # Title block
        title_block = QVBoxLayout()
        title_block.setSpacing(2)

        lbl_app = QLabel(APP_NAME)
        lbl_app.setFont(QFont("Segoe UI", 18, QFont.Bold))
        lbl_app.setStyleSheet("color: white; background:transparent;")

        lbl_sub = QLabel(APP_SUB)
        lbl_sub.setFont(QFont("Segoe UI", 10))
        lbl_sub.setStyleSheet("color: #c8e6c9; background:transparent;")

        title_block.addWidget(lbl_app)
        title_block.addWidget(lbl_sub)
        lay.addLayout(title_block)
        lay.addStretch()

        # Export button — blue
        self.export_btn = QPushButton("  📥 Export Full Data  ")
        self.export_btn.setFixedHeight(38)
        self.export_btn.setStyleSheet("""
            QPushButton {
                background: #1565c0; color: white;
                border: none; border-radius: 5px;
                padding: 6px 18px; font-weight: bold; font-size: 13px;
            }
            QPushButton:hover  { background: #0d47a1; color: white; }
            QPushButton:pressed { background: #0a3880; color: white; }
        """)
        self.export_btn.clicked.connect(on_export)
        lay.addWidget(self.export_btn)

    def _remove_black_bg(self, logo_path, target_size=56):
        """Load logo and convert near-black pixels to transparent."""
        from PyQt5.QtGui import QImage, QPixmap, QColor
        from PyQt5.QtCore import Qt

        img = QImage(logo_path).convertToFormat(QImage.Format_ARGB32)
        for y in range(img.height()):
            for x in range(img.width()):
                c = QColor(img.pixel(x, y))
                # If pixel is near-black (r,g,b all < 40), make transparent
                if c.red() < 40 and c.green() < 40 and c.blue() < 40:
                    img.setPixel(x, y, 0x00000000)
        pix = QPixmap.fromImage(img)
        return pix.scaled(
            target_size, target_size,
            Qt.KeepAspectRatio, Qt.SmoothTransformation
        )


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} — {APP_SUB}")
        self.setMinimumSize(1200, 760)
        self.resize(1380, 880)
        self.setStyleSheet(get_stylesheet())
        self._build()

    def _build(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Status bar first so screens can call set_status during __init__
        self.status = QStatusBar()
        self.status.setFixedHeight(28)
        self.setStatusBar(self.status)

        # Refresh button in status bar
        self.refresh_btn = QPushButton("  🔄 Refresh All  ")
        self.refresh_btn.setFixedHeight(24)
        self.refresh_btn.setStyleSheet("""
            QPushButton {
                background: #2e7d32; color: white; border: none;
                border-radius: 3px; padding: 0 10px;
                font-size: 11px; font-weight: bold;
            }
            QPushButton:hover  { background: #1b5e20; color: white; }
            QPushButton:pressed { background: #0d3b11; color: white; }
        """)
        self.refresh_btn.clicked.connect(self._refresh_all)
        self.status.addPermanentWidget(self.refresh_btn)

        # Header
        header = HeaderWidget(on_export=self._do_export)
        root.addWidget(header)

        # Tabs
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        root.addWidget(self.tabs)

        # Build all screens
        self.purchase_scr    = PurchaseScreen(self.set_status)
        self.stock_scr       = StockScreen(self.set_status)
        self.ledger_scr      = LedgerScreen(self.set_status)
        self.reports_scr     = ReportsScreen(self.set_status)
        self.master_scr      = MasterScreen(self._on_master_change)
        self.alerts_scr      = AlertsScreen(self.set_status)
        self.recycle_scr     = RecycleBinScreen(self.set_status)

        # Add tabs
        self.tabs.addTab(self.purchase_scr,  "  📦 Purchase Entry  ")
        self.tabs.addTab(self.stock_scr,     "  📋 Stock Taking  ")
        self.tabs.addTab(self.ledger_scr,    "  📒 Inventory Ledger  ")
        self.tabs.addTab(self.reports_scr,   "  📊 Reports  ")
        self.tabs.addTab(self.master_scr,    "  ⚙ Master Data  ")
        self.tabs.addTab(self.alerts_scr,    "  ⚠ Drift Alerts  ")
        self.tabs.addTab(self.recycle_scr,   "  🗑 Recycle Bin  ")

        self.tabs.currentChanged.connect(self._on_tab_change)

        self.set_status(f"Welcome to {APP_NAME}  |  PostgreSQL Connected")

    # ── Tab change handler ─────────────────────────────────────
    def _on_tab_change(self, idx):
        try:
            if idx == 0:
                self.purchase_scr.reload_combos()
            elif idx == 1:
                self.stock_scr.reload_combos()
            elif idx == 2:
                self.ledger_scr.reload()
            elif idx == 3:
                self.reports_scr.reload()
            elif idx == 4:
                self.master_scr.reload()
            elif idx == 5:
                self.alerts_scr.refresh_all()
            elif idx == 6:
                self.recycle_scr.reload()
        except Exception as e:
            self.set_status(f"Error refreshing tab: {e}")

    # ── Master data changed — refresh dependent screens ────────
    def _on_master_change(self):
        try:
            self.purchase_scr.reload_combos()
            self.stock_scr.reload_combos()
            self.ledger_scr.reload()
            self.reports_scr.reload()
            self.set_status("Master data updated — all screens refreshed.")
        except Exception as e:
            self.set_status(f"Refresh error: {e}")

    # ── Refresh all screens ────────────────────────────────────
    def _refresh_all(self):
        try:
            self.purchase_scr.reload_combos()
            self.stock_scr.reload_combos()
            self.ledger_scr.reload()
            self.reports_scr.reload()
            self.master_scr.reload()
            self.alerts_scr.refresh_all()
            self.recycle_scr.reload()
            self.set_status("✅  All screens refreshed.")
        except Exception as e:
            QMessageBox.critical(self, "Refresh Error", str(e))

    # ── Export ─────────────────────────────────────────────────
    def _do_export(self):
        try:
            from services.purchase_service     import get_all_purchases
            from services.stock_service        import get_all_stock_entries, get_all_balances
            from services.transaction_service  import get_all_transactions
            from utils.helpers                 import export_tables_to_excel

            path = export_tables_to_excel(self, {
                "Purchases":     get_all_purchases(),
                "Stock Entries": get_all_stock_entries(),
                "Ledger":        get_all_transactions(),
                "Balances":      get_all_balances(),
            })
            if path:
                self.set_status(f"Exported → {path}")
                QMessageBox.information(
                    self, "Export Complete",
                    f"Data exported to:\n{path}\n\n"
                    "This file is a read-only snapshot.\n"
                    "All edits must be made inside the app."
                )
        except Exception as e:
            QMessageBox.critical(self, "Export Error", str(e))

    # ── Status bar ─────────────────────────────────────────────
    def set_status(self, msg):
        self.status.showMessage(f"  {msg}")
