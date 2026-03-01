"""
ui/screens/alerts_screen.py
────────────────────────────
Drift Alerts screen — displays all 4 alert types.
Read-only display — no editing here.
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTableWidgetItem, QPushButton,
    QLabel, QGroupBox, QScrollArea, QFrame
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont

from utils.helpers import setup_table, tint_rows
from utils.constants import C
from services.alert_service import (
    alert_stale_stock_taking,
    alert_negative_balance,
    alert_repeated_variance,
    alert_zero_without_consumption,
)


class AlertsScreen(QWidget):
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

        # Header row
        hdr_row = QHBoxLayout()
        lbl = QLabel("⚠  Drift Alerts")
        lbl.setStyleSheet(
            f"font-size:16px;font-weight:bold;color:{C['primary']};padding:4px 0 8px 0;"
        )
        hdr_row.addWidget(lbl)
        hdr_row.addStretch()

        refresh_all_btn = QPushButton("🔄 Refresh All Alerts")
        refresh_all_btn.clicked.connect(self.refresh_all)
        hdr_row.addWidget(refresh_all_btn)
        root.addLayout(hdr_row)

        # Scroll area for all 4 alert sections
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        root.addWidget(scroll)

        container = QWidget()
        scroll.setWidget(container)
        lay = QVBoxLayout(container)
        lay.setSpacing(14)

        # ── Alert 1 ───────────────────────────────────────────
        box1, self.tbl_stale, btn1 = self._alert_section(
            "🕐  Alert 1 — Stale Stock Taking",
            "Items not physically counted in over 30 days — sorted most stale first.",
            ["Item", "Category", "Last Count Date", "Days Since Last Count"],
            C["warning"],
        )
        btn1.clicked.connect(self.refresh_stale)
        lay.addWidget(box1)

        # ── Alert 2 ───────────────────────────────────────────
        box2, self.tbl_negative, btn2 = self._alert_section(
            "📉  Alert 2 — Negative Balance",
            "Items whose ledger balance has gone below zero.",
            ["Item", "Category", "Current Balance", "Unit"],
            C["danger"],
        )
        btn2.clicked.connect(self.refresh_negative)
        lay.addWidget(box2)

        # ── Alert 3 ───────────────────────────────────────────
        box3, self.tbl_variance, btn3 = self._alert_section(
            "🔁  Alert 3 — Repeated Variance",
            "Items with 3 or more consecutive stock-taking shortages.",
            ["Item", "Category", "Consecutive Shortages", "Avg Shortage Qty"],
            C["purple"],
        )
        btn3.clicked.connect(self.refresh_variance)
        lay.addWidget(box3)

        # ── Alert 4 ───────────────────────────────────────────
        box4, self.tbl_zero, btn4 = self._alert_section(
            "⭕  Alert 4 — Zero Without Consumption",
            "Items at zero balance with no consumption recorded in the last 7 days.",
            ["Item", "Category", "Last Transaction Date"],
            C["blue"],
        )
        btn4.clicked.connect(self.refresh_zero)
        lay.addWidget(box4)

        lay.addStretch()

    # ══════════════════════════════════════════════════════════
    # ALERT SECTION BUILDER
    # ══════════════════════════════════════════════════════════
    def _alert_section(self, title, description, columns, color):
        """Build a single alert group box with table and refresh button."""
        box = QGroupBox()
        box.setStyleSheet(
            f"QGroupBox{{border:2px solid {color};border-radius:8px;"
            f"margin-top:14px;padding:14px 12px 10px 12px;"
            f"background:{C['surface']};}}"
        )
        lay = QVBoxLayout(box)

        # Title row
        title_row = QHBoxLayout()

        lbl_title = QLabel(title)
        lbl_title.setFont(QFont("Segoe UI", 13, QFont.Bold))
        lbl_title.setStyleSheet(f"color:{color};")
        title_row.addWidget(lbl_title)
        title_row.addStretch()

        # Count badge
        count_lbl = QLabel("—")
        count_lbl.setStyleSheet(
            f"background:{color};color:white;border-radius:10px;"
            f"padding:2px 10px;font-weight:bold;font-size:12px;"
        )
        title_row.addWidget(count_lbl)

        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.setFixedWidth(90)
        refresh_btn.setStyleSheet(
            f"QPushButton{{background:{color};color:white;border:none;"
            f"border-radius:5px;padding:6px 12px;font-weight:bold;font-size:12px;}}"
            f"QPushButton:hover{{opacity:0.85;}}"
        )
        title_row.addWidget(refresh_btn)
        lay.addLayout(title_row)

        # Description
        lbl_desc = QLabel(description)
        lbl_desc.setStyleSheet(f"color:{C['muted']};font-size:12px;padding:2px 0 6px 0;")
        lay.addWidget(lbl_desc)

        # Table
        tbl = QTableWidget()
        tbl.setColumnCount(len(columns))
        tbl.setHorizontalHeaderLabels(columns)
        tbl.setMaximumHeight(200)
        tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        tbl.setSelectionBehavior(QTableWidget.SelectRows)
        tbl.setAlternatingRowColors(True)
        tbl.verticalHeader().setVisible(False)
        tbl.horizontalHeader().setStretchLastSection(True)
        tbl.setStyleSheet(
            f"QHeaderView::section{{background:{color};color:white;"
            f"padding:6px;border:none;font-weight:bold;font-size:12px;}}"
        )
        lay.addWidget(tbl)

        # Store count label reference on table for updating
        tbl._count_lbl = count_lbl

        return box, tbl, refresh_btn

    # ══════════════════════════════════════════════════════════
    # REFRESH METHODS
    # ══════════════════════════════════════════════════════════
    def refresh_stale(self):
        data = alert_stale_stock_taking()
        self._fill_alert_table(
            self.tbl_stale, data,
            ["item", "category", "last_count_date", "days_since_last_count"],
            ["Item", "Category", "Last Count Date", "Days Since Last Count"],
            C["warning"]
        )
        self.status_cb(f"Stale Stock Taking: {len(data)} item(s) flagged.")

    def refresh_negative(self):
        data = alert_negative_balance()
        self._fill_alert_table(
            self.tbl_negative, data,
            ["item", "category", "current_balance", "unit"],
            ["Item", "Category", "Current Balance", "Unit"],
            C["danger"]
        )
        self.status_cb(f"Negative Balance: {len(data)} item(s) flagged.")

    def refresh_variance(self):
        data = alert_repeated_variance()
        self._fill_alert_table(
            self.tbl_variance, data,
            ["item", "category", "consecutive_shortages", "avg_shortage_qty"],
            ["Item", "Category", "Consecutive Shortages", "Avg Shortage Qty"],
            C["purple"]
        )
        self.status_cb(f"Repeated Variance: {len(data)} item(s) flagged.")

    def refresh_zero(self):
        data = alert_zero_without_consumption()
        self._fill_alert_table(
            self.tbl_zero, data,
            ["item", "category", "last_transaction_date"],
            ["Item", "Category", "Last Transaction Date"],
            C["blue"]
        )
        self.status_cb(f"Zero Without Consumption: {len(data)} item(s) flagged.")

    def refresh_all(self):
        self.refresh_stale()
        self.refresh_negative()
        self.refresh_variance()
        self.refresh_zero()
        self.status_cb("✅  All drift alerts refreshed.")

    # ══════════════════════════════════════════════════════════
    # FILL ALERT TABLE
    # ══════════════════════════════════════════════════════════
    def _fill_alert_table(self, tbl, data, keys, headers, color):
        tbl.setRowCount(0)
        tbl.setColumnCount(len(headers))
        tbl.setHorizontalHeaderLabels(headers)

        for row_data in data:
            r = tbl.rowCount()
            tbl.insertRow(r)
            for c, key in enumerate(keys):
                val = row_data.get(key, "")
                it = QTableWidgetItem(str(val) if val is not None else "")
                it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                tbl.setItem(r, c, it)

        # Tint rows
        tint_rows(tbl, color, alpha=20)

        tbl.resizeColumnsToContents()
        tbl.horizontalHeader().setStretchLastSection(True)

        # Update count badge
        count = len(data)
        if hasattr(tbl, "_count_lbl"):
            tbl._count_lbl.setText(f"{count} item{'s' if count != 1 else ''}")
