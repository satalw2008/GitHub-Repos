"""
ui/screens/ledger_screen.py
────────────────────────────
Inventory Ledger screen.
Shows full transaction history per item with running balance.
Also allows manual consumption and adjustment entries.
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QTableWidget, QTableWidgetItem, QPushButton, QLabel,
    QLineEdit, QComboBox, QGroupBox, QGridLayout,
    QMessageBox, QDoubleSpinBox, QDateEdit,
    QHeaderView, QShortcut, QTabWidget
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QColor, QKeySequence, QFont

from utils.helpers import setup_table, qdate_to_date
from utils.constants import C, TXN_TYPE_LABELS
from services.transaction_service import (
    get_transactions_by_item_with_running_balance,
    get_transactions_filtered,
    get_all_transactions,
    get_balance,
    add_consumption,
    add_opening_balance,
    add_manual_adjustment,
    delete_transaction,
    get_balance_map,
)
from services.item_service import get_item_names, get_category_names


class LedgerScreen(QWidget):
    def __init__(self, status_cb):
        super().__init__()
        self.status_cb = status_cb
        self._selected_txn_id = None
        self._build()

    # ══════════════════════════════════════════════════════════
    # BUILD UI
    # ══════════════════════════════════════════════════════════
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)

        lbl = QLabel("📒  Inventory Ledger")
        lbl.setStyleSheet(
            f"font-size:16px;font-weight:bold;color:{C['primary']};padding:4px 0 8px 0;"
        )
        root.addWidget(lbl)

        # Inner tabs
        self.inner_tabs = QTabWidget()
        root.addWidget(self.inner_tabs)

        self.inner_tabs.addTab(self._build_ledger_tab(),   "  📒 Item Ledger  ")
        self.inner_tabs.addTab(self._build_entry_tab(),    "  ✏ Manual Entry  ")
        self.inner_tabs.addTab(self._build_all_txn_tab(),  "  📋 All Transactions  ")

    # ══════════════════════════════════════════════════════════
    # TAB 1 — ITEM LEDGER (running balance per item)
    # ══════════════════════════════════════════════════════════
    def _build_ledger_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)

        # Filter row
        filter_row = QHBoxLayout()

        filter_row.addWidget(QLabel("Item:"))
        self.ledger_item_cb = QComboBox()
        self.ledger_item_cb.setEditable(True)
        self.ledger_item_cb.setMinimumWidth(200)
        filter_row.addWidget(self.ledger_item_cb)

        load_btn = QPushButton("📒 Load Ledger")
        load_btn.clicked.connect(self._load_item_ledger)
        filter_row.addWidget(load_btn)

        filter_row.addStretch()

        # Balance display
        filter_row.addWidget(QLabel("Current Balance:"))
        self.lbl_current_balance = QLabel("—")
        self.lbl_current_balance.setFont(QFont("Segoe UI", 13, QFont.Bold))
        self.lbl_current_balance.setStyleSheet(f"color:{C['primary']};padding:0 12px;")
        filter_row.addWidget(self.lbl_current_balance)

        lay.addLayout(filter_row)

        # Ledger table
        self.ledger_table = QTableWidget()
        setup_table(self.ledger_table)
        lay.addWidget(self.ledger_table)

        return w

    # ══════════════════════════════════════════════════════════
    # TAB 2 — MANUAL ENTRY
    # ══════════════════════════════════════════════════════════
    def _build_entry_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(8, 8, 8, 8)

        form_box = QGroupBox("Post Manual Transaction")
        grid = QGridLayout(form_box)
        grid.setSpacing(8)
        grid.setColumnMinimumWidth(1, 200)

        grid.addWidget(QLabel("Transaction Type *"), 0, 0)
        self.entry_type_cb = QComboBox()
        self.entry_type_cb.addItems([
            "CONSUMPTION", "OPENING", "ADJUSTMENT"
        ])
        self.entry_type_cb.currentTextChanged.connect(self._on_entry_type_changed)
        grid.addWidget(self.entry_type_cb, 0, 1)

        grid.addWidget(QLabel("Date *"), 1, 0)
        self.entry_date = QDateEdit(QDate.currentDate())
        self.entry_date.setCalendarPopup(True)
        self.entry_date.setDisplayFormat("dd-MM-yyyy")
        grid.addWidget(self.entry_date, 1, 1)

        grid.addWidget(QLabel("Item *"), 2, 0)
        self.entry_item_cb = QComboBox()
        self.entry_item_cb.setEditable(True)
        self.entry_item_cb.currentTextChanged.connect(self._update_entry_balance)
        grid.addWidget(self.entry_item_cb, 2, 1)

        grid.addWidget(QLabel("Quantity *"), 3, 0)
        self.entry_qty_spin = QDoubleSpinBox()
        self.entry_qty_spin.setRange(-999999, 999999)
        self.entry_qty_spin.setDecimals(3)
        grid.addWidget(self.entry_qty_spin, 3, 1)

        grid.addWidget(QLabel("Unit"), 4, 0)
        self.entry_unit_cb = QComboBox()
        grid.addWidget(self.entry_unit_cb, 4, 1)

        grid.addWidget(QLabel("Notes / Reason"), 5, 0)
        self.entry_notes = QLineEdit()
        self.entry_notes.setPlaceholderText("Required for ADJUSTMENT type...")
        grid.addWidget(self.entry_notes, 5, 1)

        # Balance info
        grid.addWidget(QLabel("Current Balance:"), 6, 0)
        self.entry_lbl_balance = QLabel("—")
        self.entry_lbl_balance.setFont(QFont("Segoe UI", 12, QFont.Bold))
        self.entry_lbl_balance.setStyleSheet(f"color:{C['primary']};")
        grid.addWidget(self.entry_lbl_balance, 6, 1)

        lay.addWidget(form_box)

        # Buttons
        btn_row = QHBoxLayout()

        post_btn = QPushButton("📝 Post Transaction  [Ctrl+S]")
        post_btn.clicked.connect(self._post_entry)
        QShortcut(QKeySequence("Ctrl+S"), self).activated.connect(self._post_entry)

        clear_btn = QPushButton("✖ Clear")
        clear_btn.clicked.connect(self._clear_entry_form)
        clear_btn.setStyleSheet(
            f"QPushButton{{background:{C['muted']};color:white;border:none;border-radius:5px;"
            f"padding:8px 16px;font-weight:bold;font-size:13px;}}"
            f"QPushButton:hover{{background:#475569;color:white;}}"
        )

        btn_row.addWidget(post_btn)
        btn_row.addWidget(clear_btn)
        btn_row.addStretch()

        # Hint label
        self.entry_type_hint = QLabel("")
        self.entry_type_hint.setStyleSheet(f"color:{C['muted']};font-size:12px;")
        btn_row.addWidget(self.entry_type_hint)

        lay.addLayout(btn_row)
        lay.addStretch()

        self._on_entry_type_changed("CONSUMPTION")
        return w

    # ══════════════════════════════════════════════════════════
    # TAB 3 — ALL TRANSACTIONS
    # ══════════════════════════════════════════════════════════
    def _build_all_txn_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)

        # Filter row
        filter_row = QHBoxLayout()

        filter_row.addWidget(QLabel("Item:"))
        self.all_item_cb = QComboBox()
        self.all_item_cb.setEditable(True)
        self.all_item_cb.setMinimumWidth(160)
        filter_row.addWidget(self.all_item_cb)

        filter_row.addWidget(QLabel("Type:"))
        self.all_type_cb = QComboBox()
        self.all_type_cb.addItems(["All", "PURCHASE", "CONSUMPTION",
                                   "STOCK_TAKING", "ADJUSTMENT", "OPENING"])
        filter_row.addWidget(self.all_type_cb)

        filter_row.addWidget(QLabel("From:"))
        self.all_start = QDateEdit()
        self.all_start.setCalendarPopup(True)
        self.all_start.setDisplayFormat("dd-MM-yyyy")
        self.all_start.setDate(QDate.currentDate().addMonths(-1))
        filter_row.addWidget(self.all_start)

        filter_row.addWidget(QLabel("To:"))
        self.all_end = QDateEdit()
        self.all_end.setCalendarPopup(True)
        self.all_end.setDisplayFormat("dd-MM-yyyy")
        self.all_end.setDate(QDate.currentDate())
        filter_row.addWidget(self.all_end)

        apply_btn = QPushButton("🔍 Apply")
        apply_btn.clicked.connect(self._load_all_txns)
        filter_row.addWidget(apply_btn)

        clear_btn = QPushButton("✖ All")
        clear_btn.setFixedWidth(60)
        clear_btn.clicked.connect(self._clear_all_filter)
        clear_btn.setStyleSheet(
            f"QPushButton{{background:{C['muted']};color:white;border:none;border-radius:5px;"
            f"padding:8px 10px;font-weight:bold;font-size:13px;}}"
            f"QPushButton:hover{{background:#475569;color:white;}}"
        )
        filter_row.addWidget(clear_btn)

        del_btn = QPushButton("🗑 Delete Selected")
        del_btn.clicked.connect(self._delete_selected_txn)
        del_btn.setStyleSheet(
            f"QPushButton{{background:{C['danger']};color:white;border:none;border-radius:5px;"
            f"padding:8px 16px;font-weight:bold;font-size:13px;}}"
            f"QPushButton:hover{{background:#b91c1c;color:white;}}"
        )
        filter_row.addWidget(del_btn)
        filter_row.addStretch()

        lay.addLayout(filter_row)

        self.all_txn_table = QTableWidget()
        setup_table(self.all_txn_table)
        self.all_txn_table.itemSelectionChanged.connect(self._on_txn_selected)
        lay.addWidget(self.all_txn_table)

        return w

    # ══════════════════════════════════════════════════════════
    # LOAD DATA
    # ══════════════════════════════════════════════════════════
    def _load_item_ledger(self):
        item_name = self.ledger_item_cb.currentText().strip()
        if not item_name:
            QMessageBox.warning(self, "Required", "Select an item to view its ledger.")
            return

        txns = get_transactions_by_item_with_running_balance(item_name)

        col_keys = ["id", "date", "transaction_type", "quantity",
                    "running_balance", "reference", "notes"]
        col_hdrs = ["ID", "Date", "Type", "Quantity",
                    "Running Balance", "Reference", "Notes"]

        self.ledger_table.setRowCount(0)
        self.ledger_table.setColumnCount(len(col_hdrs))
        self.ledger_table.setHorizontalHeaderLabels(col_hdrs)

        for t in txns:
            r = self.ledger_table.rowCount()
            self.ledger_table.insertRow(r)
            for c, key in enumerate(col_keys):
                val = t.get(key, "")
                if key == "transaction_type":
                    val = TXN_TYPE_LABELS.get(str(val), val)
                it = QTableWidgetItem(str(val) if val is not None else "")
                it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)

                # Color quantity column
                if key == "quantity":
                    try:
                        qty = float(val)
                        it.setForeground(QColor(C["success"] if qty >= 0 else C["danger"]))
                    except Exception:
                        pass

                # Color running balance
                if key == "running_balance":
                    try:
                        bal = float(val)
                        if bal < 0:
                            it.setForeground(QColor(C["danger"]))
                        elif bal == 0:
                            it.setForeground(QColor(C["blue"]))
                    except Exception:
                        pass

                self.ledger_table.setItem(r, c, it)

        self.ledger_table.resizeColumnsToContents()
        self.ledger_table.horizontalHeader().setStretchLastSection(True)
        self.ledger_table.setAlternatingRowColors(True)

        # Update balance label
        bal = get_balance(item_name)
        color = C["success"] if bal > 0 else (C["danger"] if bal < 0 else C["blue"])
        self.lbl_current_balance.setText(f"{bal}")
        self.lbl_current_balance.setStyleSheet(
            f"color:{color};font-size:13px;font-weight:bold;padding:0 12px;"
        )
        self.status_cb(f"Ledger for '{item_name}': {len(txns)} transactions. Balance: {bal}")

    def _load_all_txns(self):
        item_name = self.all_item_cb.currentText().strip() or None
        txn_type  = self.all_type_cb.currentText()
        txn_type  = None if txn_type == "All" else txn_type

        txns = get_transactions_filtered(
            item_name        = item_name,
            transaction_type = txn_type,
            start_date       = qdate_to_date(self.all_start.date()),
            end_date         = qdate_to_date(self.all_end.date()),
        )

        col_keys = ["id", "date", "item", "transaction_type",
                    "quantity", "unit", "reference", "notes"]
        col_hdrs = ["ID", "Date", "Item", "Type",
                    "Quantity", "Unit", "Reference", "Notes"]

        self.all_txn_table.setRowCount(0)
        self.all_txn_table.setColumnCount(len(col_hdrs))
        self.all_txn_table.setHorizontalHeaderLabels(col_hdrs)

        for t in txns:
            r = self.all_txn_table.rowCount()
            self.all_txn_table.insertRow(r)
            for c, key in enumerate(col_keys):
                val = t.get(key, "")
                if key == "transaction_type":
                    val = TXN_TYPE_LABELS.get(str(val), val)
                it = QTableWidgetItem(str(val) if val is not None else "")
                it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                if key == "quantity":
                    try:
                        qty = float(t.get("quantity", 0))
                        it.setForeground(QColor(C["success"] if qty >= 0 else C["danger"]))
                    except Exception:
                        pass
                self.all_txn_table.setItem(r, c, it)

        self.all_txn_table.resizeColumnsToContents()
        self.all_txn_table.horizontalHeader().setStretchLastSection(True)
        self.all_txn_table.setAlternatingRowColors(True)
        self.status_cb(f"Transactions: {len(txns)} records.")

    def _clear_all_filter(self):
        self.all_item_cb.setCurrentIndex(0)
        self.all_type_cb.setCurrentIndex(0)
        txns = get_all_transactions()
        self._fill_all_txn_table(txns)

    def _fill_all_txn_table(self, txns):
        col_keys = ["id", "date", "item", "transaction_type",
                    "quantity", "unit", "reference", "notes"]
        col_hdrs = ["ID", "Date", "Item", "Type",
                    "Quantity", "Unit", "Reference", "Notes"]
        self.all_txn_table.setRowCount(0)
        self.all_txn_table.setColumnCount(len(col_hdrs))
        self.all_txn_table.setHorizontalHeaderLabels(col_hdrs)
        for t in txns:
            r = self.all_txn_table.rowCount()
            self.all_txn_table.insertRow(r)
            for c, key in enumerate(col_keys):
                val = t.get(key, "")
                if key == "transaction_type":
                    val = TXN_TYPE_LABELS.get(str(val), val)
                it = QTableWidgetItem(str(val) if val is not None else "")
                it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                self.all_txn_table.setItem(r, c, it)
        self.all_txn_table.resizeColumnsToContents()
        self.all_txn_table.horizontalHeader().setStretchLastSection(True)
        self.all_txn_table.setAlternatingRowColors(True)
        self.status_cb(f"Transactions: {len(txns)} records.")

    # ══════════════════════════════════════════════════════════
    # MANUAL ENTRY
    # ══════════════════════════════════════════════════════════
    def _on_entry_type_changed(self, txn_type):
        hints = {
            "CONSUMPTION": "Quantity will be stored as negative (stock going out).",
            "OPENING":     "Sets the initial stock balance. Only one opening entry per item.",
            "ADJUSTMENT":  "Positive = add stock, Negative = remove. Notes/reason required.",
        }
        self.entry_type_hint.setText(hints.get(txn_type, ""))

        # Adjustment allows negative quantity
        if txn_type == "ADJUSTMENT":
            self.entry_qty_spin.setRange(-999999, 999999)
        else:
            self.entry_qty_spin.setRange(0, 999999)

    def _update_entry_balance(self):
        item_name = self.entry_item_cb.currentText().strip()
        if not item_name:
            self.entry_lbl_balance.setText("—")
            return
        try:
            bal = get_balance(item_name)
            color = C["success"] if bal > 0 else (C["danger"] if bal < 0 else C["blue"])
            self.entry_lbl_balance.setText(str(bal))
            self.entry_lbl_balance.setStyleSheet(
                f"color:{color};font-size:12px;font-weight:bold;"
            )
        except Exception:
            self.entry_lbl_balance.setText("—")

    def _post_entry(self):
        txn_type  = self.entry_type_cb.currentText()
        item_name = self.entry_item_cb.currentText().strip()
        qty       = self.entry_qty_spin.value()
        notes     = self.entry_notes.text().strip()
        entry_date = qdate_to_date(self.entry_date.date())

        if not item_name:
            QMessageBox.warning(self, "Required", "Please select an item.")
            return
        if qty == 0 and txn_type != "OPENING":
            QMessageBox.warning(self, "Required", "Quantity cannot be zero.")
            return
        if txn_type == "ADJUSTMENT" and not notes:
            QMessageBox.warning(self, "Required", "Notes/reason is required for adjustments.")
            return

        try:
            if txn_type == "CONSUMPTION":
                tid = add_consumption(item_name, qty,
                                      consumption_date=entry_date, notes=notes)
            elif txn_type == "OPENING":
                tid = add_opening_balance(item_name, qty,
                                          opening_date=entry_date, notes=notes)
            elif txn_type == "ADJUSTMENT":
                tid = add_manual_adjustment(item_name, qty, notes,
                                            adjustment_date=entry_date)
            else:
                raise ValueError(f"Unknown transaction type: {txn_type}")

            self._clear_entry_form()
            self.status_cb(f"✅  {txn_type} posted for '{item_name}' (Txn #{tid}).")
            QMessageBox.information(
                self, "Posted",
                f"{TXN_TYPE_LABELS.get(txn_type, txn_type)} posted successfully.\n"
                f"Item: {item_name}\nQuantity: {qty}"
            )
        except ValueError as e:
            QMessageBox.warning(self, "Error", str(e))
        except Exception as e:
            QMessageBox.critical(self, "Post Error", str(e))

    def _clear_entry_form(self):
        self.entry_item_cb.setCurrentIndex(0)
        self.entry_qty_spin.setValue(0)
        self.entry_notes.clear()
        self.entry_date.setDate(QDate.currentDate())
        self.entry_lbl_balance.setText("—")

    # ══════════════════════════════════════════════════════════
    # DELETE TRANSACTION
    # ══════════════════════════════════════════════════════════
    def _on_txn_selected(self):
        row = self.all_txn_table.currentRow()
        if row < 0:
            return
        it = self.all_txn_table.item(row, 0)
        try:
            self._selected_txn_id = int(it.text()) if it else None
        except Exception:
            self._selected_txn_id = None

    def _delete_selected_txn(self):
        if not self._selected_txn_id:
            QMessageBox.warning(self, "No Selection", "Select a transaction to delete.")
            return
        reply = QMessageBox.question(
            self, "Confirm Delete",
            f"Delete Transaction #{self._selected_txn_id}?\n"
            "This will directly affect the stock balance.",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            delete_transaction(self._selected_txn_id)
            self._selected_txn_id = None
            self._load_all_txns()
            self.status_cb(f"🗑  Transaction deleted.")

    # ══════════════════════════════════════════════════════════
    # RELOAD
    # ══════════════════════════════════════════════════════════
    def reload(self):
        items = [""] + get_item_names()
        for cb in [self.ledger_item_cb, self.entry_item_cb, self.all_item_cb]:
            cb.blockSignals(True)
            current = cb.currentText()
            cb.clear()
            cb.addItems(items)
            idx = cb.findText(current)
            cb.setCurrentIndex(idx if idx >= 0 else 0)
            cb.blockSignals(False)

        from services.item_service import get_unit_names
        units = [""] + get_unit_names()
        self.entry_unit_cb.blockSignals(True)
        self.entry_unit_cb.clear()
        self.entry_unit_cb.addItems(units)
        self.entry_unit_cb.blockSignals(False)
