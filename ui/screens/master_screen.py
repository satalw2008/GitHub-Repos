"""
ui/screens/master_screen.py
────────────────────────────
Master Data screen — manage Items, Categories, Vendors, Brands, Units.
All data operations go through item_service — no direct DB calls here.
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
    QTableWidget, QTableWidgetItem, QPushButton, QLabel,
    QLineEdit, QComboBox, QGroupBox, QGridLayout,
    QMessageBox, QInputDialog, QDoubleSpinBox, QSpinBox,
    QHeaderView, QAbstractItemView, QSizePolicy
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor

from utils.helpers import fill_table, setup_table, tint_rows
from utils.constants import C, ITEM_COLS
from services.item_service import (
    get_all_items, get_item_by_id,
    add_item, update_item, soft_delete_item,
    get_category_names, get_unit_names, get_brand_names, get_vendor_names,
    add_category, add_unit, add_brand, add_vendor,
)


class MasterScreen(QWidget):
    def __init__(self, on_change_cb):
        """on_change_cb: called when master data changes so other screens refresh."""
        super().__init__()
        self.on_change_cb = on_change_cb
        self._build()
        self.reload()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)

        lbl = QLabel("⚙  Master Data Management")
        lbl.setStyleSheet(f"font-size:16px;font-weight:bold;color:{C['primary']};padding:4px 0 8px 0;")
        root.addWidget(lbl)

        self.inner_tabs = QTabWidget()
        root.addWidget(self.inner_tabs)

        self.inner_tabs.addTab(self._build_items_tab(),      "  Items  ")
        self.inner_tabs.addTab(self._build_simple_tab("categories", "Categories"), "  Categories  ")
        self.inner_tabs.addTab(self._build_simple_tab("vendors",    "Vendors"),    "  Vendors  ")
        self.inner_tabs.addTab(self._build_simple_tab("brands",     "Brands"),     "  Brands  ")
        self.inner_tabs.addTab(self._build_simple_tab("units",      "Units"),      "  Units  ")

    # ══════════════════════════════════════════════════════════
    # ITEMS TAB
    # ══════════════════════════════════════════════════════════
    def _build_items_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(8, 8, 8, 8)

        # ── Form ──────────────────────────────────────────────
        form_box = QGroupBox("Item Details")
        form_grid = QGridLayout(form_box)
        form_grid.setSpacing(8)

        # Row 0
        form_grid.addWidget(QLabel("Item Name *"), 0, 0)
        self.item_name_edit = QLineEdit()
        self.item_name_edit.setPlaceholderText("Enter item name")
        form_grid.addWidget(self.item_name_edit, 0, 1)

        form_grid.addWidget(QLabel("Category"), 0, 2)
        self.item_cat_cb = QComboBox()
        form_grid.addWidget(self.item_cat_cb, 0, 3)

        # Row 1
        form_grid.addWidget(QLabel("Default Unit"), 1, 0)
        self.item_unit_cb = QComboBox()
        form_grid.addWidget(self.item_unit_cb, 1, 1)

        form_grid.addWidget(QLabel("Brand"), 1, 2)
        self.item_brand_cb = QComboBox()
        form_grid.addWidget(self.item_brand_cb, 1, 3)

        # Row 2
        form_grid.addWidget(QLabel("Vendor"), 2, 0)
        self.item_vendor_cb = QComboBox()
        form_grid.addWidget(self.item_vendor_cb, 2, 1)

        form_grid.addWidget(QLabel("Min Stock Alert"), 2, 2)
        self.item_min_alert = QDoubleSpinBox()
        self.item_min_alert.setRange(0, 999999)
        self.item_min_alert.setDecimals(3)
        form_grid.addWidget(self.item_min_alert, 2, 3)

        # Row 3
        form_grid.addWidget(QLabel("Order Unit"), 3, 0)
        self.item_order_unit_cb = QComboBox()
        form_grid.addWidget(self.item_order_unit_cb, 3, 1)

        form_grid.addWidget(QLabel("Order Conv. Factor"), 3, 2)
        self.item_conv_factor = QDoubleSpinBox()
        self.item_conv_factor.setRange(0, 999999)
        self.item_conv_factor.setDecimals(4)
        self.item_conv_factor.setValue(1.0)
        form_grid.addWidget(self.item_conv_factor, 3, 3)

        lay.addWidget(form_box)

        # ── Buttons ───────────────────────────────────────────
        btn_row = QHBoxLayout()

        self.item_add_btn = QPushButton("➕ Add Item")
        self.item_add_btn.clicked.connect(self._add_item)

        self.item_update_btn = QPushButton("✏ Update Selected")
        self.item_update_btn.clicked.connect(self._update_item)
        self.item_update_btn.setStyleSheet(
            f"QPushButton{{background:{C['teal']};color:white;border:none;border-radius:5px;"
            f"padding:8px 16px;font-weight:bold;font-size:13px;}}"
            f"QPushButton:hover{{background:#0e7490;color:white;}}"
        )

        self.item_del_btn = QPushButton("🗑 Delete Selected")
        self.item_del_btn.clicked.connect(self._delete_item)
        self.item_del_btn.setStyleSheet(
            f"QPushButton{{background:{C['danger']};color:white;border:none;border-radius:5px;"
            f"padding:8px 16px;font-weight:bold;font-size:13px;}}"
            f"QPushButton:hover{{background:#b91c1c;color:white;}}"
        )

        self.item_clear_btn = QPushButton("✖ Clear Form")
        self.item_clear_btn.clicked.connect(self._clear_item_form)
        self.item_clear_btn.setStyleSheet(
            f"QPushButton{{background:{C['muted']};color:white;border:none;border-radius:5px;"
            f"padding:8px 16px;font-weight:bold;font-size:13px;}}"
            f"QPushButton:hover{{background:#475569;color:white;}}"
        )

        self.item_search = QLineEdit()
        self.item_search.setPlaceholderText("🔍 Search items...")
        self.item_search.textChanged.connect(self._search_items)

        btn_row.addWidget(self.item_add_btn)
        btn_row.addWidget(self.item_update_btn)
        btn_row.addWidget(self.item_del_btn)
        btn_row.addWidget(self.item_clear_btn)
        btn_row.addStretch()
        btn_row.addWidget(QLabel("Search:"))
        btn_row.addWidget(self.item_search)
        lay.addLayout(btn_row)

        # ── Table ─────────────────────────────────────────────
        self.items_table = QTableWidget()
        setup_table(self.items_table)
        self.items_table.itemSelectionChanged.connect(self._on_item_selected)
        lay.addWidget(self.items_table)

        self._selected_item_id = None
        return w

    # ══════════════════════════════════════════════════════════
    # SIMPLE LIST TAB (Categories / Vendors / Brands / Units)
    # ══════════════════════════════════════════════════════════
    def _build_simple_tab(self, tab_key, label):
        """Generic tab for single-column lookup lists."""
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(8, 8, 8, 8)

        # Input + buttons
        row = QHBoxLayout()
        edit = QLineEdit()
        edit.setPlaceholderText(f"New {label[:-1]} name...")
        edit.setMaximumWidth(300)

        add_btn = QPushButton(f"➕ Add {label[:-1]}")
        del_btn = QPushButton(f"🗑 Delete Selected")
        del_btn.setStyleSheet(
            f"QPushButton{{background:{C['danger']};color:white;border:none;border-radius:5px;"
            f"padding:8px 16px;font-weight:bold;font-size:13px;}}"
            f"QPushButton:hover{{background:#b91c1c;color:white;}}"
        )

        row.addWidget(QLabel(f"{label[:-1]} Name:"))
        row.addWidget(edit)
        row.addWidget(add_btn)
        row.addWidget(del_btn)
        row.addStretch()
        lay.addLayout(row)

        # Table
        tbl = QTableWidget()
        setup_table(tbl)
        tbl.setColumnCount(1)
        tbl.setHorizontalHeaderLabels([label[:-1]])
        tbl.horizontalHeader().setStretchLastSection(True)
        lay.addWidget(tbl)

        # Wire up
        add_fn_map = {
            "categories": add_category,
            "vendors":    add_vendor,
            "brands":     add_brand,
            "units":      add_unit,
        }
        get_fn_map = {
            "categories": get_category_names,
            "vendors":    get_vendor_names,
            "brands":     get_brand_names,
            "units":      get_unit_names,
        }

        add_fn = add_fn_map[tab_key]
        get_fn = get_fn_map[tab_key]

        def _load():
            names = get_fn()
            tbl.setRowCount(0)
            for name in names:
                r = tbl.rowCount()
                tbl.insertRow(r)
                it = QTableWidgetItem(name)
                it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                tbl.setItem(r, 0, it)

        def _add():
            name = edit.text().strip()
            if not name:
                QMessageBox.warning(w, "Input Required", "Please enter a name.")
                return
            try:
                add_fn(name)
                edit.clear()
                _load()
                self._reload_item_combos()
                self.on_change_cb()
            except ValueError as e:
                QMessageBox.warning(w, "Duplicate", str(e))

        def _delete():
            rows = tbl.selectedItems()
            if not rows:
                QMessageBox.warning(w, "No Selection", "Select a row to delete.")
                return
            name = rows[0].text()
            reply = QMessageBox.question(
                w, "Confirm Delete",
                f"Delete '{name}'?\nThis cannot be undone.",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                QMessageBox.information(
                    w, "Not Implemented",
                    "Deletion of lookup values will be added in the next update.\n"
                    "Items linked to this value will not be affected."
                )

        add_btn.clicked.connect(_add)
        del_btn.clicked.connect(_delete)
        edit.returnPressed.connect(_add)

        # Store load function for reload
        setattr(self, f"_load_{tab_key}", _load)
        _load()

        return w

    # ══════════════════════════════════════════════════════════
    # ITEM OPERATIONS
    # ══════════════════════════════════════════════════════════
    def _add_item(self):
        name = self.item_name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Required", "Item name is required.")
            return
        try:
            add_item(
                name                    = name,
                category_name           = self.item_cat_cb.currentText() or None,
                default_unit_name       = self.item_unit_cb.currentText() or None,
                brand_name              = self.item_brand_cb.currentText() or None,
                vendor_name             = self.item_vendor_cb.currentText() or None,
                min_stock_alert         = self.item_min_alert.value(),
                order_unit_name         = self.item_order_unit_cb.currentText() or None,
                order_conversion_factor = self.item_conv_factor.value(),
            )
            self._clear_item_form()
            self._load_items()
            self.on_change_cb()
            QMessageBox.information(self, "Success", f"Item '{name}' added successfully.")
        except ValueError as e:
            QMessageBox.warning(self, "Duplicate", str(e))

    def _update_item(self):
        if not self._selected_item_id:
            QMessageBox.warning(self, "No Selection", "Select an item from the table first.")
            return
        name = self.item_name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Required", "Item name is required.")
            return
        try:
            update_item(
                item_id                 = self._selected_item_id,
                name                    = name,
                category_name           = self.item_cat_cb.currentText() or None,
                default_unit_name       = self.item_unit_cb.currentText() or None,
                brand_name              = self.item_brand_cb.currentText() or None,
                vendor_name             = self.item_vendor_cb.currentText() or None,
                min_stock_alert         = self.item_min_alert.value(),
                order_unit_name         = self.item_order_unit_cb.currentText() or None,
                order_conversion_factor = self.item_conv_factor.value(),
            )
            self._clear_item_form()
            self._load_items()
            self.on_change_cb()
            QMessageBox.information(self, "Success", "Item updated successfully.")
        except ValueError as e:
            QMessageBox.warning(self, "Error", str(e))

    def _delete_item(self):
        if not self._selected_item_id:
            QMessageBox.warning(self, "No Selection", "Select an item from the table first.")
            return
        name = self.item_name_edit.text().strip()
        reply = QMessageBox.question(
            self, "Confirm Delete",
            f"Delete item '{name}'?\nIt will be moved to the Recycle Bin.",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            soft_delete_item(self._selected_item_id)
            self._clear_item_form()
            self._load_items()
            self.on_change_cb()

    def _on_item_selected(self):
        rows = self.items_table.selectedItems()
        if not rows:
            return
        row = self.items_table.currentRow()
        item_id_str = self.items_table.item(row, 0)
        if not item_id_str:
            return
        try:
            item_id = int(item_id_str.text())
        except Exception:
            return
        item = get_item_by_id(item_id)
        if not item:
            return

        self._selected_item_id = item_id
        self.item_name_edit.setText(item["name"])
        self._set_combo(self.item_cat_cb,        item["category"])
        self._set_combo(self.item_unit_cb,        item["default_unit"])
        self._set_combo(self.item_brand_cb,       item["brand"])
        self._set_combo(self.item_vendor_cb,      item["vendor"])
        self._set_combo(self.item_order_unit_cb,  item["order_unit"])
        self.item_min_alert.setValue(item["min_stock_alert"] or 0)
        self.item_conv_factor.setValue(item["order_conversion_factor"] or 1)

    def _set_combo(self, combo, value):
        idx = combo.findText(str(value))
        if idx >= 0:
            combo.setCurrentIndex(idx)
        else:
            combo.setCurrentIndex(0)

    def _clear_item_form(self):
        self._selected_item_id = None
        self.item_name_edit.clear()
        self.item_cat_cb.setCurrentIndex(0)
        self.item_unit_cb.setCurrentIndex(0)
        self.item_brand_cb.setCurrentIndex(0)
        self.item_vendor_cb.setCurrentIndex(0)
        self.item_order_unit_cb.setCurrentIndex(0)
        self.item_min_alert.setValue(0)
        self.item_conv_factor.setValue(1)
        self.items_table.clearSelection()

    def _search_items(self, text):
        self._load_items(search=text)

    # ══════════════════════════════════════════════════════════
    # LOAD / RELOAD
    # ══════════════════════════════════════════════════════════
    def _load_items(self, search=""):
        items = get_all_items()
        if search:
            s = search.lower()
            items = [i for i in items if s in i["name"].lower() or s in i["category"].lower()]

        col_keys    = ["id", "name", "category", "default_unit", "brand", "vendor", "min_stock_alert", "order_unit", "order_conversion_factor"]
        col_headers = ["ID", "Item", "Category", "Default Unit", "Brand", "Vendor", "Min Alert", "Order Unit", "Conv. Factor"]

        self.items_table.setRowCount(0)
        self.items_table.setColumnCount(len(col_headers))
        self.items_table.setHorizontalHeaderLabels(col_headers)

        for item in items:
            r = self.items_table.rowCount()
            self.items_table.insertRow(r)
            for c, key in enumerate(col_keys):
                val = item.get(key, "")
                it = QTableWidgetItem(str(val) if val is not None else "")
                it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                self.items_table.setItem(r, c, it)

        self.items_table.resizeColumnsToContents()
        self.items_table.horizontalHeader().setStretchLastSection(True)
        self.items_table.setAlternatingRowColors(True)

    def _reload_item_combos(self):
        """Reload all combo boxes in the item form."""
        cats    = [""] + get_category_names()
        units   = [""] + get_unit_names()
        brands  = [""] + get_brand_names()
        vendors = [""] + get_vendor_names()

        for cb, items in [
            (self.item_cat_cb,       cats),
            (self.item_unit_cb,      units),
            (self.item_brand_cb,     brands),
            (self.item_vendor_cb,    vendors),
            (self.item_order_unit_cb, units),
        ]:
            cb.blockSignals(True)
            cb.clear()
            cb.addItems(items)
            cb.blockSignals(False)

    def reload(self):
        """Called when tab becomes active."""
        self._reload_item_combos()
        self._load_items()
        self._load_categories()
        self._load_vendors()
        self._load_brands()
        self._load_units()
