"""
ui/screens/reports_screen.py
─────────────────────────────
Reports screen.
Purchase summary, stock balances, spend by vendor, spend by category.
Optional charts if matplotlib is available.
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTableWidgetItem, QPushButton, QLabel,
    QComboBox, QGroupBox, QDateEdit, QTabWidget,
    QHeaderView, QSizePolicy, QMessageBox
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QColor, QFont

from utils.helpers import setup_table, qdate_to_date, export_tables_to_excel
from utils.constants import C, STATUS_COLORS

try:
    import matplotlib
    matplotlib.use("Qt5Agg")
    from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
    from matplotlib.figure import Figure
    HAS_MPL = True
except ImportError:
    HAS_MPL = False

from services.purchase_service import (
    get_purchases_filtered, get_total_spend_by_vendor,
    get_total_spend_by_category, get_credit_outstanding,
)
from services.stock_service import get_all_balances, get_low_stock_items
from services.item_service import get_item_names, get_vendor_names, get_category_names


class ReportsScreen(QWidget):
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

        lbl = QLabel("📊  Reports")
        lbl.setStyleSheet(
            f"font-size:16px;font-weight:bold;color:{C['primary']};padding:4px 0 8px 0;"
        )
        root.addWidget(lbl)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs)

        self.tabs.addTab(self._build_purchase_tab(),  "  📦 Purchase Summary  ")
        self.tabs.addTab(self._build_balance_tab(),   "  📊 Stock Balances  ")
        self.tabs.addTab(self._build_vendor_tab(),    "  🏪 Spend by Vendor  ")
        self.tabs.addTab(self._build_category_tab(),  "  📂 Spend by Category  ")
        self.tabs.addTab(self._build_credit_tab(),    "  💳 Credit Outstanding  ")

    # ══════════════════════════════════════════════════════════
    # TAB 1 — PURCHASE SUMMARY
    # ══════════════════════════════════════════════════════════
    def _build_purchase_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)

        # Filter row
        filter_row = QHBoxLayout()

        filter_row.addWidget(QLabel("Item:"))
        self.p_item_cb = QComboBox()
        self.p_item_cb.setEditable(True)
        self.p_item_cb.setMinimumWidth(160)
        filter_row.addWidget(self.p_item_cb)

        filter_row.addWidget(QLabel("Vendor:"))
        self.p_vendor_cb = QComboBox()
        self.p_vendor_cb.setEditable(True)
        self.p_vendor_cb.setMinimumWidth(140)
        filter_row.addWidget(self.p_vendor_cb)

        filter_row.addWidget(QLabel("Category:"))
        self.p_cat_cb = QComboBox()
        self.p_cat_cb.setMinimumWidth(120)
        filter_row.addWidget(self.p_cat_cb)

        filter_row.addWidget(QLabel("From:"))
        self.p_start = QDateEdit()
        self.p_start.setCalendarPopup(True)
        self.p_start.setDisplayFormat("dd-MM-yyyy")
        self.p_start.setDate(QDate.currentDate().addMonths(-1))
        filter_row.addWidget(self.p_start)

        filter_row.addWidget(QLabel("To:"))
        self.p_end = QDateEdit()
        self.p_end.setCalendarPopup(True)
        self.p_end.setDisplayFormat("dd-MM-yyyy")
        self.p_end.setDate(QDate.currentDate())
        filter_row.addWidget(self.p_end)

        apply_btn = QPushButton("🔍 Apply")
        apply_btn.clicked.connect(self._load_purchases)
        filter_row.addWidget(apply_btn)

        all_btn = QPushButton("✖ All")
        all_btn.setFixedWidth(60)
        all_btn.clicked.connect(self._load_all_purchases)
        all_btn.setStyleSheet(
            f"QPushButton{{background:{C['muted']};color:white;border:none;"
            f"border-radius:5px;padding:8px 10px;font-weight:bold;font-size:13px;}}"
            f"QPushButton:hover{{background:#475569;color:white;}}"
        )
        filter_row.addWidget(all_btn)

        export_btn = QPushButton("📥 Export")
        export_btn.clicked.connect(self._export_purchases)
        filter_row.addWidget(export_btn)

        filter_row.addStretch()
        lay.addLayout(filter_row)

        # Summary labels
        summary_row = QHBoxLayout()
        self.p_lbl_count = self._summary_label("Records: —")
        self.p_lbl_total = self._summary_label("Total Spend: —")
        summary_row.addWidget(self.p_lbl_count)
        summary_row.addWidget(self.p_lbl_total)
        summary_row.addStretch()
        lay.addLayout(summary_row)

        # Table
        self.purchase_table = QTableWidget()
        setup_table(self.purchase_table)
        lay.addWidget(self.purchase_table)

        return w

    # ══════════════════════════════════════════════════════════
    # TAB 2 — STOCK BALANCES
    # ══════════════════════════════════════════════════════════
    def _build_balance_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)

        btn_row = QHBoxLayout()

        refresh_btn = QPushButton("🔄 Refresh Balances")
        refresh_btn.clicked.connect(self._load_balances)
        btn_row.addWidget(refresh_btn)

        btn_row.addWidget(QLabel("Status:"))
        self.bal_status_cb = QComboBox()
        self.bal_status_cb.addItems(["All", "LOW", "ZERO", "NEGATIVE", "OK"])
        self.bal_status_cb.currentTextChanged.connect(self._load_balances)
        btn_row.addWidget(self.bal_status_cb)

        btn_row.addWidget(QLabel("Category:"))
        self.bal_cat_cb = QComboBox()
        self.bal_cat_cb.currentTextChanged.connect(self._load_balances)
        btn_row.addWidget(self.bal_cat_cb)

        export_btn = QPushButton("📥 Export")
        export_btn.clicked.connect(self._export_balances)
        btn_row.addWidget(export_btn)

        btn_row.addStretch()

        # Summary counts
        self.bal_lbl_low      = self._summary_label("LOW: —", C["warning"])
        self.bal_lbl_negative = self._summary_label("NEGATIVE: —", C["danger"])
        self.bal_lbl_zero     = self._summary_label("ZERO: —", C["blue"])
        btn_row.addWidget(self.bal_lbl_low)
        btn_row.addWidget(self.bal_lbl_negative)
        btn_row.addWidget(self.bal_lbl_zero)

        lay.addLayout(btn_row)

        self.balance_table = QTableWidget()
        setup_table(self.balance_table)
        lay.addWidget(self.balance_table)

        return w

    # ══════════════════════════════════════════════════════════
    # TAB 3 — SPEND BY VENDOR
    # ══════════════════════════════════════════════════════════
    def _build_vendor_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)

        btn_row = QHBoxLayout()
        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(self._load_vendor_spend)
        btn_row.addWidget(refresh_btn)
        btn_row.addStretch()
        lay.addLayout(btn_row)

        if HAS_MPL:
            splitter_lay = QHBoxLayout()
            self.vendor_table = QTableWidget()
            setup_table(self.vendor_table)
            splitter_lay.addWidget(self.vendor_table, 1)
            self.vendor_fig    = Figure(figsize=(5, 4), facecolor=C["bg"])
            self.vendor_canvas = FigureCanvas(self.vendor_fig)
            splitter_lay.addWidget(self.vendor_canvas, 1)
            lay.addLayout(splitter_lay)
        else:
            self.vendor_table = QTableWidget()
            setup_table(self.vendor_table)
            lay.addWidget(self.vendor_table)

        return w

    # ══════════════════════════════════════════════════════════
    # TAB 4 — SPEND BY CATEGORY
    # ══════════════════════════════════════════════════════════
    def _build_category_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)

        btn_row = QHBoxLayout()
        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(self._load_category_spend)
        btn_row.addWidget(refresh_btn)
        btn_row.addStretch()
        lay.addLayout(btn_row)

        if HAS_MPL:
            splitter_lay = QHBoxLayout()
            self.cat_table = QTableWidget()
            setup_table(self.cat_table)
            splitter_lay.addWidget(self.cat_table, 1)
            self.cat_fig    = Figure(figsize=(5, 4), facecolor=C["bg"])
            self.cat_canvas = FigureCanvas(self.cat_fig)
            splitter_lay.addWidget(self.cat_canvas, 1)
            lay.addLayout(splitter_lay)
        else:
            self.cat_table = QTableWidget()
            setup_table(self.cat_table)
            lay.addWidget(self.cat_table)

        return w

    # ══════════════════════════════════════════════════════════
    # TAB 5 — CREDIT OUTSTANDING
    # ══════════════════════════════════════════════════════════
    def _build_credit_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)

        btn_row = QHBoxLayout()
        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(self._load_credit)
        btn_row.addWidget(refresh_btn)

        self.credit_lbl_total = self._summary_label("Total Outstanding: —", C["danger"])
        btn_row.addWidget(self.credit_lbl_total)
        btn_row.addStretch()
        lay.addLayout(btn_row)

        self.credit_table = QTableWidget()
        setup_table(self.credit_table)
        lay.addWidget(self.credit_table)

        return w

    # ══════════════════════════════════════════════════════════
    # LOAD DATA
    # ══════════════════════════════════════════════════════════
    def _load_purchases(self):
        purchases = get_purchases_filtered(
            item_name         = self.p_item_cb.currentText() or None,
            vendor_name       = self.p_vendor_cb.currentText() or None,
            category_name     = self.p_cat_cb.currentText() or None,
            start_date        = qdate_to_date(self.p_start.date()),
            end_date          = qdate_to_date(self.p_end.date()),
        )
        self._fill_purchase_table(purchases)

    def _load_all_purchases(self):
        from services.purchase_service import get_all_purchases
        purchases = get_all_purchases()
        self.p_item_cb.setCurrentIndex(0)
        self.p_vendor_cb.setCurrentIndex(0)
        self.p_cat_cb.setCurrentIndex(0)
        self._fill_purchase_table(purchases)

    def _fill_purchase_table(self, purchases):
        col_keys = ["id", "date", "item", "category", "quantity", "unit",
                    "unit_price", "total_price", "payment_type", "vendor", "brand", "notes"]
        col_hdrs = ["ID", "Date", "Item", "Category", "Quantity", "Unit",
                    "Unit Price", "Total Price", "Payment", "Vendor", "Brand", "Notes"]

        self.purchase_table.setRowCount(0)
        self.purchase_table.setColumnCount(len(col_hdrs))
        self.purchase_table.setHorizontalHeaderLabels(col_hdrs)

        total_spend = 0.0
        for p in purchases:
            r = self.purchase_table.rowCount()
            self.purchase_table.insertRow(r)
            for c, key in enumerate(col_keys):
                val = p.get(key, "")
                it = QTableWidgetItem(str(val) if val is not None else "")
                it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                self.purchase_table.setItem(r, c, it)
            try:
                total_spend += float(p.get("total_price") or 0)
            except Exception:
                pass

        self.purchase_table.resizeColumnsToContents()
        self.purchase_table.horizontalHeader().setStretchLastSection(True)
        self.purchase_table.setAlternatingRowColors(True)

        self.p_lbl_count.setText(f"Records: {len(purchases)}")
        self.p_lbl_total.setText(f"Total Spend: ₹{total_spend:,.2f}")
        self.status_cb(f"Purchase report: {len(purchases)} records | Total: ₹{total_spend:,.2f}")

    def _load_balances(self):
        all_bal = get_all_balances()
        status_filter = self.bal_status_cb.currentText()
        cat_filter    = self.bal_cat_cb.currentText()

        if status_filter != "All":
            all_bal = [b for b in all_bal if b["status"] == status_filter]
        if cat_filter and cat_filter != "All":
            all_bal = [b for b in all_bal if b["category"] == cat_filter]

        col_keys = ["item", "category", "balance", "unit", "min_alert", "status"]
        col_hdrs = ["Item", "Category", "Balance", "Unit", "Min Alert", "Status"]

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
                if key == "status":
                    color = STATUS_COLORS.get(str(val), "")
                    if color:
                        it.setForeground(QColor(color))
                self.balance_table.setItem(r, c, it)

        self.balance_table.resizeColumnsToContents()
        self.balance_table.horizontalHeader().setStretchLastSection(True)
        self.balance_table.setAlternatingRowColors(True)

        # Update summary counts
        full = get_all_balances()
        self.bal_lbl_low.setText(f"LOW: {sum(1 for b in full if b['status']=='LOW')}")
        self.bal_lbl_negative.setText(f"NEGATIVE: {sum(1 for b in full if b['status']=='NEGATIVE')}")
        self.bal_lbl_zero.setText(f"ZERO: {sum(1 for b in full if b['status']=='ZERO')}")
        self.status_cb(f"Stock balances: {len(all_bal)} items shown.")

    def _load_vendor_spend(self):
        data = get_total_spend_by_vendor()
        col_hdrs = ["Vendor", "Total Spend (Rs.)"]

        self.vendor_table.setRowCount(0)
        self.vendor_table.setColumnCount(2)
        self.vendor_table.setHorizontalHeaderLabels(col_hdrs)

        for row in data:
            r = self.vendor_table.rowCount()
            self.vendor_table.insertRow(r)
            self.vendor_table.setItem(r, 0, QTableWidgetItem(str(row["vendor"])))
            self.vendor_table.setItem(r, 1, QTableWidgetItem(f"₹{row['total_spend']:,.2f}"))

        self.vendor_table.resizeColumnsToContents()
        self.vendor_table.horizontalHeader().setStretchLastSection(True)
        self.vendor_table.setAlternatingRowColors(True)

        if HAS_MPL and data:
            self._draw_bar_chart(
                self.vendor_fig, self.vendor_canvas,
                [d["vendor"] for d in data[:10]],
                [d["total_spend"] for d in data[:10]],
                "Top 10 Vendors by Spend", C["primary"]
            )
        self.status_cb(f"Vendor spend: {len(data)} vendors.")

    def _load_category_spend(self):
        data = get_total_spend_by_category()
        col_hdrs = ["Category", "Total Spend (Rs.)"]

        self.cat_table.setRowCount(0)
        self.cat_table.setColumnCount(2)
        self.cat_table.setHorizontalHeaderLabels(col_hdrs)

        for row in data:
            r = self.cat_table.rowCount()
            self.cat_table.insertRow(r)
            self.cat_table.setItem(r, 0, QTableWidgetItem(str(row["category"])))
            self.cat_table.setItem(r, 1, QTableWidgetItem(f"₹{row['total_spend']:,.2f}"))

        self.cat_table.resizeColumnsToContents()
        self.cat_table.horizontalHeader().setStretchLastSection(True)
        self.cat_table.setAlternatingRowColors(True)

        if HAS_MPL and data:
            self._draw_pie_chart(
                self.cat_fig, self.cat_canvas,
                [d["category"] for d in data],
                [d["total_spend"] for d in data],
                "Spend by Category"
            )
        self.status_cb(f"Category spend: {len(data)} categories.")

    def _load_credit(self):
        data = get_credit_outstanding()
        col_keys = ["id", "date", "item", "vendor", "total_price", "payment_type", "notes"]
        col_hdrs = ["ID", "Date", "Item", "Vendor", "Amount (Rs.)", "Payment Type", "Notes"]

        self.credit_table.setRowCount(0)
        self.credit_table.setColumnCount(len(col_hdrs))
        self.credit_table.setHorizontalHeaderLabels(col_hdrs)

        total = 0.0
        for p in data:
            r = self.credit_table.rowCount()
            self.credit_table.insertRow(r)
            for c, key in enumerate(col_keys):
                val = p.get(key, "")
                it = QTableWidgetItem(str(val) if val is not None else "")
                it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                self.credit_table.setItem(r, c, it)
            try:
                total += float(p.get("total_price") or 0)
            except Exception:
                pass

        self.credit_table.resizeColumnsToContents()
        self.credit_table.horizontalHeader().setStretchLastSection(True)
        self.credit_table.setAlternatingRowColors(True)
        self.credit_lbl_total.setText(f"Total Outstanding: ₹{total:,.2f}")
        self.status_cb(f"Credit outstanding: {len(data)} records | ₹{total:,.2f}")

    # ══════════════════════════════════════════════════════════
    # CHARTS
    # ══════════════════════════════════════════════════════════
    def _draw_bar_chart(self, fig, canvas, labels, values, title, color):
        fig.clear()
        ax = fig.add_subplot(111)
        bars = ax.bar(range(len(labels)), values, color=color, alpha=0.8)
        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
        ax.set_title(title, fontsize=11, color=C["primary"])
        ax.set_ylabel("Rs.", fontsize=9)
        ax.tick_params(axis="y", labelsize=8)
        fig.patch.set_facecolor(C["bg"])
        ax.set_facecolor(C["surface"])
        fig.tight_layout()
        canvas.draw()

    def _draw_pie_chart(self, fig, canvas, labels, values, title):
        fig.clear()
        ax = fig.add_subplot(111)
        colors = ["#1a5c3a", "#2e7d32", "#16a34a", "#4ade80",
                  "#d97706", "#dc2626", "#7c3aed", "#0891b2",
                  "#b45309", "#1565c0"]
        ax.pie(values, labels=labels, autopct="%1.1f%%",
               colors=colors[:len(labels)], startangle=90,
               textprops={"fontsize": 8})
        ax.set_title(title, fontsize=11, color=C["primary"])
        fig.patch.set_facecolor(C["bg"])
        fig.tight_layout()
        canvas.draw()

    # ══════════════════════════════════════════════════════════
    # EXPORT
    # ══════════════════════════════════════════════════════════
    def _export_purchases(self):
        from services.purchase_service import get_all_purchases
        path = export_tables_to_excel(self, {"Purchases": get_all_purchases()})
        if path:
            self.status_cb(f"Exported → {path}")

    def _export_balances(self):
        path = export_tables_to_excel(self, {"Stock Balances": get_all_balances()})
        if path:
            self.status_cb(f"Exported → {path}")

    # ══════════════════════════════════════════════════════════
    # RELOAD COMBOS
    # ══════════════════════════════════════════════════════════
    def reload(self):
        items   = [""] + get_item_names()
        vendors = [""] + get_vendor_names()
        cats    = ["All"] + get_category_names()

        for cb, vals in [
            (self.p_item_cb,   items),
            (self.p_vendor_cb, vendors),
            (self.p_cat_cb,    cats),
            (self.bal_cat_cb,  cats),
        ]:
            cb.blockSignals(True)
            current = cb.currentText()
            cb.clear()
            cb.addItems(vals)
            idx = cb.findText(current)
            cb.setCurrentIndex(idx if idx >= 0 else 0)
            cb.blockSignals(False)

        self._load_balances()

    # ══════════════════════════════════════════════════════════
    # HELPER
    # ══════════════════════════════════════════════════════════
    def _summary_label(self, text, color=None):
        lbl = QLabel(text)
        color = color or C["primary"]
        lbl.setStyleSheet(
            f"color:{color};font-weight:bold;font-size:12px;"
            f"background:{C['surface']};border:1px solid {C['border']};"
            f"border-radius:4px;padding:4px 10px;"
        )
        return lbl
