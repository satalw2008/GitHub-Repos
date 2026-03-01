"""
ui/screens/recycle_bin_screen.py
─────────────────────────────────
Recycle Bin screen.
Shows soft-deleted purchases and stock entries.
Allows restore (coming soon) or permanent delete awareness.
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTableWidgetItem, QPushButton,
    QLabel, QTabWidget, QMessageBox
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor

from utils.helpers import setup_table
from utils.constants import C
from services.purchase_service import get_all_purchases
from services.stock_service import get_all_stock_entries


class RecycleBinScreen(QWidget):
    def __init__(self, status_cb):
        super().__init__()
        self.status_cb = status_cb
        self._build()

    # ══════════════════════════════════════════════════════════
    # BUILD UI
    # ══════════════════════════════════════════════════════════
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)

        # Header
        hdr_row = QHBoxLayout()
        lbl = QLabel("🗑  Recycle Bin")
        lbl.setStyleSheet(
            f"font-size:16px;font-weight:bold;color:{C['primary']};padding:4px 0 8px 0;"
        )
        hdr_row.addWidget(lbl)
        hdr_row.addStretch()

        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(self.reload)
        hdr_row.addWidget(refresh_btn)
        root.addLayout(hdr_row)

        # Info label
        info = QLabel(
            "Records deleted from Purchase Entry and Stock Taking are listed here.\n"
            "They are soft-deleted — data is preserved and ledger entries are reversed."
        )
        info.setStyleSheet(
            f"color:{C['muted']};font-size:12px;"
            f"background:{C['warn_bg']};border:1px solid #fde68a;"
            f"border-radius:6px;padding:8px 12px;margin-bottom:6px;"
        )
        root.addWidget(info)

        # Tabs
        self.tabs = QTabWidget()
        root.addWidget(self.tabs)

        self.tabs.addTab(self._build_purchases_tab(), "  📦 Deleted Purchases  ")
        self.tabs.addTab(self._build_stock_tab(),     "  📋 Deleted Stock Entries  ")

    # ══════════════════════════════════════════════════════════
    # TAB 1 — DELETED PURCHASES
    # ══════════════════════════════════════════════════════════
    def _build_purchases_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)

        btn_row = QHBoxLayout()
        self.p_count_lbl = QLabel("Deleted purchases: —")
        self.p_count_lbl.setStyleSheet(
            f"color:{C['danger']};font-weight:bold;font-size:12px;"
        )
        btn_row.addWidget(self.p_count_lbl)
        btn_row.addStretch()

        restore_btn = QPushButton("♻ Restore Selected")
        restore_btn.clicked.connect(self._restore_purchase)
        restore_btn.setStyleSheet(
            f"QPushButton{{background:{C['success']};color:white;border:none;"
            f"border-radius:5px;padding:8px 16px;font-weight:bold;font-size:13px;}}"
            f"QPushButton:hover{{background:#15803d;color:white;}}"
        )
        btn_row.addWidget(restore_btn)
        lay.addLayout(btn_row)

        self.del_purchase_table = QTableWidget()
        setup_table(self.del_purchase_table)
        lay.addWidget(self.del_purchase_table)

        return w

    # ══════════════════════════════════════════════════════════
    # TAB 2 — DELETED STOCK ENTRIES
    # ══════════════════════════════════════════════════════════
    def _build_stock_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)

        btn_row = QHBoxLayout()
        self.s_count_lbl = QLabel("Deleted stock entries: —")
        self.s_count_lbl.setStyleSheet(
            f"color:{C['danger']};font-weight:bold;font-size:12px;"
        )
        btn_row.addWidget(self.s_count_lbl)
        btn_row.addStretch()
        lay.addLayout(btn_row)

        self.del_stock_table = QTableWidget()
        setup_table(self.del_stock_table)
        lay.addWidget(self.del_stock_table)

        return w

    # ══════════════════════════════════════════════════════════
    # LOAD DATA
    # ══════════════════════════════════════════════════════════
    def reload(self):
        self._load_deleted_purchases()
        self._load_deleted_stock()

    def _load_deleted_purchases(self):
        deleted = get_all_purchases(include_deleted=True)
        deleted = [p for p in deleted if p.get("is_deleted")]

        col_keys = ["id", "date", "item", "category", "quantity",
                    "unit", "total_price", "vendor", "payment_type", "notes"]
        col_hdrs = ["ID", "Date", "Item", "Category", "Quantity",
                    "Unit", "Total Price", "Vendor", "Payment", "Notes"]

        self.del_purchase_table.setRowCount(0)
        self.del_purchase_table.setColumnCount(len(col_hdrs))
        self.del_purchase_table.setHorizontalHeaderLabels(col_hdrs)

        for p in deleted:
            r = self.del_purchase_table.rowCount()
            self.del_purchase_table.insertRow(r)
            for c, key in enumerate(col_keys):
                val = p.get(key, "")
                it = QTableWidgetItem(str(val) if val is not None else "")
                it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                it.setForeground(QColor(C["muted"]))
                self.del_purchase_table.setItem(r, c, it)

        self.del_purchase_table.resizeColumnsToContents()
        self.del_purchase_table.horizontalHeader().setStretchLastSection(True)
        self.del_purchase_table.setAlternatingRowColors(True)

        self.p_count_lbl.setText(f"Deleted purchases: {len(deleted)}")
        self.status_cb(f"Recycle Bin — Purchases: {len(deleted)} deleted records.")

    def _load_deleted_stock(self):
        deleted = get_all_stock_entries(include_deleted=True)
        deleted = [e for e in deleted if e.get("is_deleted")]

        col_keys = ["id", "date", "item", "physical_stock", "unit", "reason_type", "notes"]
        col_hdrs = ["ID", "Date", "Item", "Physical Stock", "Unit", "Reason", "Notes"]

        self.del_stock_table.setRowCount(0)
        self.del_stock_table.setColumnCount(len(col_hdrs))
        self.del_stock_table.setHorizontalHeaderLabels(col_hdrs)

        for e in deleted:
            r = self.del_stock_table.rowCount()
            self.del_stock_table.insertRow(r)
            for c, key in enumerate(col_keys):
                val = e.get(key, "")
                it = QTableWidgetItem(str(val) if val is not None else "")
                it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                it.setForeground(QColor(C["muted"]))
                self.del_stock_table.setItem(r, c, it)

        self.del_stock_table.resizeColumnsToContents()
        self.del_stock_table.horizontalHeader().setStretchLastSection(True)
        self.del_stock_table.setAlternatingRowColors(True)
        self.status_cb(f"Recycle Bin — Stock Entries: {len(deleted)} deleted records.")

    # ══════════════════════════════════════════════════════════
    # RESTORE
    # ══════════════════════════════════════════════════════════
    def _restore_purchase(self):
        row = self.del_purchase_table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "No Selection", "Select a purchase to restore.")
            return

        it = self.del_purchase_table.item(row, 0)
        if not it:
            return
        try:
            purchase_id = int(it.text())
        except Exception:
            return

        reply = QMessageBox.question(
            self, "Restore Purchase",
            f"Restore Purchase #{purchase_id}?\n"
            "It will reappear in Purchase Entry and the ledger entry will be re-posted.",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            try:
                from database.connection import get_session
                from database.models import Purchase, InventoryTransaction
                from datetime import date

                with get_session() as session:
                    p = session.query(Purchase).filter(Purchase.id == purchase_id).first()
                    if p:
                        p.is_deleted = False
                        # Re-post ledger entry if missing
                        existing = session.query(InventoryTransaction).filter(
                            InventoryTransaction.purchase_id == purchase_id
                        ).first()
                        if not existing:
                            txn = InventoryTransaction(
                                date             = p.date,
                                item_id          = p.item_id,
                                transaction_type = "PURCHASE",
                                quantity         = float(p.quantity),
                                unit_id          = p.unit_id,
                                reference        = f"Purchase #{p.id} (Restored)",
                                purchase_id      = p.id,
                            )
                            session.add(txn)
                        session.commit()

                self._load_deleted_purchases()
                self.status_cb(f"✅  Purchase #{purchase_id} restored.")
                QMessageBox.information(self, "Restored",
                                        f"Purchase #{purchase_id} has been restored successfully.")
            except Exception as e:
                QMessageBox.critical(self, "Restore Error", str(e))
