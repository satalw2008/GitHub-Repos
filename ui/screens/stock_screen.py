"""
ui/screens/stock_screen.py
───────────────────────────
Stock Taking screen.
Record physical stock counts — auto-posts adjustment to ledger.
Shows current balance vs physical count discrepancy before saving.
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QTableWidget, QTableWidgetItem, QPushButton, QLabel,
    QLineEdit, QComboBox, QGroupBox, QGridLayout,
    QMessageBox, QDoubleSpinBox, QDateEdit,
    QAbstractItemView, QHeaderView, QShortcut, QFrame
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QColor, QKeySequence, QFont

from utils.helpers import setup_table, tint_rows, qdate_to_date
from utils.constants import C
from services.stock_service import (
    add_stock_entry, get_all_stock_entries,
    get_stock_entries_by_item, soft_delete_stock_entry,
    get_current_balance, get_all_balances,
    get_shortage_reasons, get_surplus_reasons,
)
from services.item_service import (
    get_item_names, get_category_names, get_unit_names, get_item_by_name,
)


class StockScreen(QWidget):
    def __init__(self, status_cb):
        super().__init__()
        self.status_cb = status_cb
        self._selected_entry_id = None
        self._build()
        self.reload_combos()
        self._load_stock()

    # ══════════════════════════════════════════════════════════
    # BUILD UI
    # ══════════════════════════════════════════════════════════
    def _build(self):
        from PyQt5.QtWidgets import QTabWidget
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(6)

        lbl = QLabel("📋  Stock Taking")
        lbl.setStyleSheet(f"font-size:16px;font-weight:bold;color:{C['primary']};padding:4px 0 8px 0;")
        root.addWidget(lbl)

        # ── Outer vertical splitter: top row (3 columns) / bottom (history) ──
        outer = QSplitter(Qt.Vertical)
        root.addWidget(outer, 1)  # stretch=1 so it fills all remaining height

        # ══ TOP HALF: horizontal 3-column splitter ══════════════
        top_widget = QWidget()
        top_lay = QVBoxLayout(top_widget)
        top_lay.setContentsMargins(0, 0, 0, 0)
        top_lay.setSpacing(0)

        h_splitter = QSplitter(Qt.Horizontal)
        top_lay.addWidget(h_splitter)

        # ── Column 1: Stock Entry form + action buttons ────────
        col1 = QWidget()
        col1_lay = QVBoxLayout(col1)
        col1_lay.setContentsMargins(0, 0, 4, 0)
        col1_lay.setSpacing(8)

        form_box = QGroupBox("Stock Entry")
        grid = QGridLayout(form_box)
        grid.setSpacing(8)
        grid.setColumnStretch(1, 1)

        grid.addWidget(QLabel("Date *"), 0, 0)
        self.date_edit = QDateEdit(QDate.currentDate())
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd-MM-yyyy")
        grid.addWidget(self.date_edit, 0, 1)

        grid.addWidget(QLabel("Item *"), 1, 0)
        self.item_cb = QComboBox()
        self.item_cb.setEditable(True)
        self.item_cb.currentTextChanged.connect(self._on_item_changed)
        grid.addWidget(self.item_cb, 1, 1)

        grid.addWidget(QLabel("Unit"), 2, 0)
        self.unit_cb = QComboBox()
        grid.addWidget(self.unit_cb, 2, 1)

        grid.addWidget(QLabel("Physical Stock *"), 3, 0)
        self.physical_spin = QDoubleSpinBox()
        self.physical_spin.setRange(0, 999999)
        self.physical_spin.setDecimals(3)
        self.physical_spin.valueChanged.connect(self._update_preview)
        grid.addWidget(self.physical_spin, 3, 1)

        col1_lay.addWidget(form_box)

        btn_row = QHBoxLayout()
        self.save_btn = QPushButton("💾 Save  [Ctrl+S]")
        self.save_btn.clicked.connect(self._save_entry)
        QShortcut(QKeySequence("Ctrl+S"), self).activated.connect(self._save_entry)

        self.del_btn = QPushButton("🗑 Delete")
        self.del_btn.clicked.connect(self._delete_entry)
        self.del_btn.setStyleSheet(
            f"QPushButton{{background:{C['danger']};color:white;border:none;border-radius:5px;"
            f"padding:8px 16px;font-weight:bold;font-size:13px;}}"
            f"QPushButton:hover{{background:#b91c1c;color:white;}}"
        )

        self.clear_btn = QPushButton("✖ Clear")
        self.clear_btn.clicked.connect(self.clear_form)
        self.clear_btn.setStyleSheet(
            f"QPushButton{{background:{C['muted']};color:white;border:none;border-radius:5px;"
            f"padding:8px 16px;font-weight:bold;font-size:13px;}}"
            f"QPushButton:hover{{background:#475569;color:white;}}"
        )
        QShortcut(QKeySequence("Escape"), self).activated.connect(self.clear_form)

        btn_row.addWidget(self.save_btn)
        btn_row.addWidget(self.del_btn)
        btn_row.addWidget(self.clear_btn)
        col1_lay.addLayout(btn_row)
        col1_lay.addStretch()

        h_splitter.addWidget(col1)

        # ── Column 2: Additional Details ───────────────────────
        col2 = QWidget()
        col2_lay = QVBoxLayout(col2)
        col2_lay.setContentsMargins(4, 0, 4, 0)
        col2_lay.setSpacing(8)

        extra_box = QGroupBox("Additional Details")
        extra_grid = QGridLayout(extra_box)
        extra_grid.setSpacing(8)
        extra_grid.setColumnStretch(1, 1)

        extra_grid.addWidget(QLabel("Min Stock Alert"), 0, 0)
        self.min_alert_spin = QDoubleSpinBox()
        self.min_alert_spin.setRange(0, 999999)
        self.min_alert_spin.setDecimals(3)
        extra_grid.addWidget(self.min_alert_spin, 0, 1)

        extra_grid.addWidget(QLabel("Reason"), 1, 0)
        self.reason_cb = QComboBox()
        extra_grid.addWidget(self.reason_cb, 1, 1)

        extra_grid.addWidget(QLabel("Notes"), 2, 0)
        self.notes_edit = QLineEdit()
        self.notes_edit.setPlaceholderText("Optional notes...")
        extra_grid.addWidget(self.notes_edit, 2, 1)

        col2_lay.addWidget(extra_box)
        col2_lay.addStretch()

        h_splitter.addWidget(col2)

        # ── Column 3: Discrepancy Preview ─────────────────────
        col3 = QWidget()
        col3_lay = QVBoxLayout(col3)
        col3_lay.setContentsMargins(4, 0, 0, 0)
        col3_lay.setSpacing(6)

        preview_box = QGroupBox("Discrepancy Preview")
        prev_grid = QGridLayout(preview_box)
        prev_grid.setSpacing(2)
        prev_grid.setContentsMargins(8, 6, 8, 6)
        prev_grid.setColumnStretch(1, 1)

        prev_grid.addWidget(QLabel("Current Ledger Balance:"), 0, 0)
        self.lbl_balance = QLabel("—")
        self.lbl_balance.setFont(QFont("Segoe UI", 12, QFont.Bold))
        self.lbl_balance.setStyleSheet(f"color:{C['primary']};")
        self.lbl_balance.setMinimumWidth(100)
        prev_grid.addWidget(self.lbl_balance, 0, 1)

        prev_grid.addWidget(QLabel("Physical Count:"), 1, 0)
        self.lbl_physical = QLabel("—")
        self.lbl_physical.setFont(QFont("Segoe UI", 12, QFont.Bold))
        self.lbl_physical.setMinimumWidth(100)
        prev_grid.addWidget(self.lbl_physical, 1, 1)

        prev_grid.addWidget(QLabel("Adjustment:"), 2, 0)
        self.lbl_adjustment = QLabel("—")
        self.lbl_adjustment.setFont(QFont("Segoe UI", 13, QFont.Bold))
        self.lbl_adjustment.setMinimumWidth(100)
        prev_grid.addWidget(self.lbl_adjustment, 2, 1)

        col3_lay.addWidget(preview_box)
        col3_lay.addStretch()

        h_splitter.addWidget(col3)

        # Equal-ish column widths: 35% / 35% / 30%
        h_splitter.setSizes([350, 350, 300])

        outer.addWidget(top_widget)

        # ══ BOTTOM HALF: stock history + balances tabs ══════════
        bot_tabs = QTabWidget()

        # Stock history tab
        hist_widget = QWidget()
        hist_lay = QVBoxLayout(hist_widget)
        hist_lay.setContentsMargins(4, 4, 4, 4)

        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("Filter by Item:"))
        self.filter_item_cb = QComboBox()
        self.filter_item_cb.setEditable(True)
        self.filter_item_cb.setMinimumWidth(180)
        self.filter_item_cb.currentTextChanged.connect(self._apply_filter)
        filter_row.addWidget(self.filter_item_cb)
        clear_f = QPushButton("✖ All")
        clear_f.setFixedWidth(60)
        clear_f.clicked.connect(self._clear_filter)
        clear_f.setStyleSheet(
            f"QPushButton{{background:{C['muted']};color:white;border:none;border-radius:5px;"
            f"padding:6px 10px;font-weight:bold;font-size:12px;}}"
            f"QPushButton:hover{{background:#475569;color:white;}}"
        )
        filter_row.addWidget(clear_f)
        filter_row.addStretch()
        hist_lay.addLayout(filter_row)

        self.history_table = QTableWidget()
        setup_table(self.history_table)
        self.history_table.itemSelectionChanged.connect(self._on_row_selected)
        hist_lay.addWidget(self.history_table)
        bot_tabs.addTab(hist_widget, "  📋 Stock History  ")

        # Current balances tab
        bal_widget = QWidget()
        bal_lay = QVBoxLayout(bal_widget)
        bal_lay.setContentsMargins(4, 4, 4, 4)

        bal_btn_row = QHBoxLayout()
        refresh_bal_btn = QPushButton("🔄 Refresh Balances")
        refresh_bal_btn.clicked.connect(self._load_balances)
        bal_btn_row.addWidget(refresh_bal_btn)

        self.bal_filter_cb = QComboBox()
        self.bal_filter_cb.addItems(["All", "LOW", "ZERO", "NEGATIVE", "OK"])
        self.bal_filter_cb.currentTextChanged.connect(self._load_balances)
        bal_btn_row.addWidget(QLabel("Status:"))
        bal_btn_row.addWidget(self.bal_filter_cb)
        bal_btn_row.addStretch()
        bal_lay.addLayout(bal_btn_row)

        self.balance_table = QTableWidget()
        setup_table(self.balance_table)
        bal_lay.addWidget(self.balance_table)
        bot_tabs.addTab(bal_widget, "  📊 Current Balances  ")

        outer.addWidget(bot_tabs)

        # Vertical split: top form ~280px, bottom history ~520px
        outer.setSizes([280, 520])

    # ══════════════════════════════════════════════════════════
    # COMBO LOADING
    # ══════════════════════════════════════════════════════════
    def reload_combos(self):
        items   = [""] + get_item_names()
        units   = [""] + get_unit_names()
        reasons = [""] + get_shortage_reasons() + get_surplus_reasons()

        for cb, vals in [
            (self.item_cb,        items),
            (self.unit_cb,        units),
            (self.reason_cb,      reasons),
            (self.filter_item_cb, items),
        ]:
            cb.blockSignals(True)
            current = cb.currentText()
            cb.clear()
            cb.addItems(vals)
            idx = cb.findText(current)
            cb.setCurrentIndex(idx if idx >= 0 else 0)
            cb.blockSignals(False)

    # ══════════════════════════════════════════════════════════
    # LOAD DATA
    # ══════════════════════════════════════════════════════════
    def _load_stock(self, entries=None):
        if entries is None:
            entries = get_all_stock_entries()

        col_keys = ["id", "date", "item", "physical_stock", "unit",
                    "min_stock_alert", "reason_type", "notes"]
        col_hdrs = ["ID", "Date", "Item", "Physical Stock", "Unit",
                    "Min Alert", "Reason", "Notes"]

        self.history_table.setRowCount(0)
        self.history_table.setColumnCount(len(col_hdrs))
        self.history_table.setHorizontalHeaderLabels(col_hdrs)

        for e in entries:
            r = self.history_table.rowCount()
            self.history_table.insertRow(r)
            for c, key in enumerate(col_keys):
                val = e.get(key, "")
                it = QTableWidgetItem(str(val) if val is not None else "")
                it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                self.history_table.setItem(r, c, it)

        self.history_table.resizeColumnsToContents()
        self.history_table.horizontalHeader().setStretchLastSection(True)
        self.history_table.setAlternatingRowColors(True)
        self.status_cb(f"Stock entries: {len(entries)} records.")

    def _load_balances(self):
        all_bal = get_all_balances()
        status_filter = self.bal_filter_cb.currentText()
        if status_filter != "All":
            all_bal = [b for b in all_bal if b["status"] == status_filter]

        col_keys = ["item", "category", "balance", "unit", "min_alert", "status"]
        col_hdrs = ["Item", "Category", "Balance", "Unit", "Min Alert", "Status"]

        from utils.constants import STATUS_COLORS
        self.balance_table.setRowCount(0)
        self.balance_table.setColumnCount(len(col_hdrs))
        self.balance_table.setHorizontalHeaderLabels(col_hdrs)

        for b in all_bal:
            r = self.balance_table.rowCount()
            self.balance_table.insertRow(r)
            for c, key in enumerate(col_keys):
                val = b.get(key, "")
                it = QTableWidgetItem(str(val) if val is not None else "")
                it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                # Color status cell
                if key == "status":
                    color = STATUS_COLORS.get(str(val), "")
                    if color:
                        it.setForeground(QColor(color))
                self.balance_table.setItem(r, c, it)

        self.balance_table.resizeColumnsToContents()
        self.balance_table.horizontalHeader().setStretchLastSection(True)
        self.balance_table.setAlternatingRowColors(True)

    # ══════════════════════════════════════════════════════════
    # SAVE / DELETE
    # ══════════════════════════════════════════════════════════
    def _save_entry(self):
        item_name = self.item_cb.currentText().strip()
        physical  = self.physical_spin.value()

        if not item_name:
            QMessageBox.warning(self, "Required", "Please select an item.")
            return

        try:
            result = add_stock_entry(
                item_name      = item_name,
                physical_stock = physical,
                stock_date     = qdate_to_date(self.date_edit.date()),
                unit_name      = self.unit_cb.currentText() or None,
                min_stock_alert = self.min_alert_spin.value() or None,
                reason_type    = self.reason_cb.currentText() or None,
                notes          = self.notes_edit.text().strip() or None,
            )
            direction = result["direction"]
            adj       = result["adjustment"]
            color     = C["success"] if direction == "surplus" else C["danger"]
            sign      = "+" if adj >= 0 else ""

            self.clear_form()
            self._load_stock()
            self._load_balances()
            self.status_cb(
                f"✅  Stock entry saved. Adjustment: {sign}{adj} ({direction})"
            )
            QMessageBox.information(
                self, "Stock Entry Saved",
                f"Item: {item_name}\n"
                f"Physical Count: {result['physical_stock']}\n"
                f"Previous Balance: {result['previous_balance']}\n"
                f"Adjustment: {sign}{adj} ({direction.upper()})"
            )
        except ValueError as e:
            QMessageBox.warning(self, "Error", str(e))
        except Exception as e:
            QMessageBox.critical(self, "Save Error", str(e))

    def _delete_entry(self):
        if not self._selected_entry_id:
            QMessageBox.warning(self, "No Selection", "Select a stock entry to delete.")
            return
        reply = QMessageBox.question(
            self, "Confirm Delete",
            f"Delete stock entry #{self._selected_entry_id}?\n"
            "The ledger adjustment will also be removed.",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            soft_delete_stock_entry(self._selected_entry_id)
            self.clear_form()
            self._load_stock()
            self._load_balances()
            self.status_cb(f"🗑  Stock entry #{self._selected_entry_id} deleted.")

    # ══════════════════════════════════════════════════════════
    # ROW SELECTION
    # ══════════════════════════════════════════════════════════
    def _on_row_selected(self):
        row = self.history_table.currentRow()
        if row < 0:
            return
        def _cell(c):
            it = self.history_table.item(row, c)
            return it.text() if it else ""
        try:
            self._selected_entry_id = int(_cell(0))
        except Exception:
            return

        try:
            from datetime import datetime
            d = datetime.strptime(_cell(1), "%d-%m-%Y")
            self.date_edit.setDate(QDate(d.year, d.month, d.day))
        except Exception:
            pass

        self._set_combo(self.item_cb,   _cell(2))
        self._safe_spin(self.physical_spin, _cell(3))
        self._set_combo(self.unit_cb,   _cell(4))
        self._safe_spin(self.min_alert_spin, _cell(5))
        self._set_combo(self.reason_cb, _cell(6))
        self.notes_edit.setText(_cell(7))
        self._update_preview()

    # ══════════════════════════════════════════════════════════
    # ITEM CHANGED → update balance preview
    # ══════════════════════════════════════════════════════════
    def _on_item_changed(self, item_name):
        item_name = item_name.strip()
        if item_name:
            item = get_item_by_name(item_name)
            if item:
                unit = item.get("default_unit", "")
                if unit:
                    self._set_combo(self.unit_cb, unit)
                self.min_alert_spin.setValue(item.get("min_stock_alert", 0) or 0)
        self._update_preview()

    def _update_preview(self):
        item_name = self.item_cb.currentText().strip()
        if not item_name:
            self.lbl_balance.setText("—")
            self.lbl_physical.setText("—")
            self.lbl_adjustment.setText("—")
            return

        try:
            balance  = get_current_balance(item_name)
            physical = self.physical_spin.value()
            adj      = round(physical - balance, 3)
            sign     = "+" if adj >= 0 else ""
            color    = C["success"] if adj >= 0 else C["danger"]

            self.lbl_balance.setText(f"{balance}")
            self.lbl_physical.setText(f"{physical}")
            self.lbl_adjustment.setText(f"{sign}{adj}")
            self.lbl_adjustment.setStyleSheet(f"color:{color};font-size:13px;font-weight:bold;")
        except Exception:
            pass

    # ══════════════════════════════════════════════════════════
    # FILTER
    # ══════════════════════════════════════════════════════════
    def _apply_filter(self):
        item_name = self.filter_item_cb.currentText().strip()
        if item_name:
            entries = get_stock_entries_by_item(item_name)
        else:
            entries = get_all_stock_entries()
        self._load_stock(entries)

    def _clear_filter(self):
        self.filter_item_cb.setCurrentIndex(0)
        self._load_stock()

    # ══════════════════════════════════════════════════════════
    # HELPERS
    # ══════════════════════════════════════════════════════════
    def _set_combo(self, cb, val):
        idx = cb.findText(val)
        if idx >= 0:
            cb.setCurrentIndex(idx)
        else:
            cb.setEditText(val)

    def _safe_spin(self, spin, val):
        try:
            spin.setValue(float(val))
        except Exception:
            spin.setValue(0)

    def clear_form(self):
        self._selected_entry_id = None
        self.date_edit.setDate(QDate.currentDate())
        self.item_cb.setCurrentIndex(0)
        self.unit_cb.setCurrentIndex(0)
        self.physical_spin.setValue(0)
        self.min_alert_spin.setValue(0)
        self.reason_cb.setCurrentIndex(0)
        self.notes_edit.clear()
        self.lbl_balance.setText("—")
        self.lbl_physical.setText("—")
        self.lbl_adjustment.setText("—")
        self.history_table.clearSelection()
        self.status_cb("Form cleared — ready for new stock entry.")
